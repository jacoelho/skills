"""Check a model's geometry against values derived from its dimension sheet; exit 1 when a check fails.

Usage: blender -b -q model.blend --python-exit-code 1 --python check_model.py -- [--spec spec.json] [--collection NAME] [--out report.json]
"""
import argparse
import fnmatch
import json
import math
import os
import sys
from collections import defaultdict
from itertools import combinations, product

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asset_parts import is_part, is_proxy, matches, visible_geometry  # noqa: E402  # blender --python does not put the script's folder on sys.path

MAX_TRIANGLE_PAIRS = 2_000_000
MAX_EDGE_CROSSINGS = 16
MAX_RAY_HITS = 256
NORMAL_CELL = 3e-3
RAY_DIRECTIONS = tuple(Vector(d).normalized() for d in ((0.5773, 0.5774, 0.5776), (-0.7071, 0.0012, 0.7071), (0.0021, -0.8, -0.6)))


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="check_model.py")
    parser.add_argument("--spec", help="JSON with expected values derived from the dimension sheet")
    parser.add_argument("--collection", help="check only the objects in this collection")
    parser.add_argument("--out", help="write the JSON report to this file")
    return parser.parse_args(argv)


def load_spec(path):
    spec = {"tolerance": 1e-4, "surface_tolerance": 5e-4, "ground_z": 0.0, "moving": [], "open": [], "rotated": [],
            "repeats": {}, "bounds": None, "envelope": None, "max_triangles": None,
            "require_uv": False, "frames": [], "rest_frame": None}
    if path:
        with open(path, encoding="utf-8") as handle:
            spec.update(json.load(handle))
    if spec["envelope"] and not isinstance(spec["envelope"].get("proxy"), list):
        raise SystemExit("check_model.py: envelope.proxy must be a list of proxy object names")
    return spec


def listed(name, entries):
    """open, rotated and moving name any object, proxies included; repeats and protrusion name parts only."""
    return any(fnmatch.fnmatchcase(name, e) for e in entries)


def lookup(name, table, default=None):
    for entry, value in table.items():
        if matches(name, entry):
            return value
    return default


def target_objects(collection_name):
    objects = bpy.data.collections[collection_name].all_objects if collection_name else bpy.context.scene.objects
    return [o for o in visible_geometry(objects) if is_part(o.name) or is_proxy(o.name)]


def world_geometry(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.transform(evaluated.matrix_world)
        bm.normal_update()
        verts = [v.co.copy() for v in bm.verts]
        edges = [(e.verts[0].co.copy(), e.verts[1].co.copy()) for e in bm.edges]
        samples = verts + [f.calc_center_median() for f in bm.faces]
        triangles = [tuple(l.vert.co.copy() for l in loops) for loops in bm.calc_loop_triangles()]
        boundary = sum(1 for e in bm.edges if e.is_boundary)
        non_manifold = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
        volume = bm.calc_volume(signed=True)
        bvh = BVHTree.FromBMesh(bm) if bm.faces else None
        uv_layers = len(mesh.uv_layers)
        bm.free()
    finally:
        evaluated.to_mesh_clear()
    if not triangles:
        return None
    return {"low": Vector(tuple(min(v[i] for v in verts) for i in range(3))),
            "high": Vector(tuple(max(v[i] for v in verts) for i in range(3))),
            "samples": samples, "edges": edges, "triangles": triangles, "bvh": bvh, "boundary": boundary,
            "non_manifold": non_manifold, "volume": volume, "uv_layers": uv_layers}


def boxes_touch(a, b, margin):
    return all(a["low"][i] <= b["high"][i] + margin and b["low"][i] <= a["high"][i] + margin for i in range(3))


def crossings(point, direction, bvh):
    count, start = 0, point
    for _ in range(MAX_RAY_HITS):
        location = bvh.ray_cast(start, direction)[0]
        if location is None:
            break
        count += 1
        start = location + direction * 1e-6
    return count


def inside(point, target):
    """Ray parity, by majority over three directions: the nearest face's normal misjudges points beside an acute edge or tip."""
    return sum(crossings(point, d, target["bvh"]) % 2 for d in RAY_DIRECTIONS) >= 2


def signed_distances(points, target):
    """Distance from each point to target's closed surface, negative inside."""
    for point in points:
        distance = target["bvh"].find_nearest(point)[3]
        yield -distance if inside(point, target) else distance


def unsigned_distances(points, target):
    """An open surface has no inside, so ray parity cannot sign the distance."""
    return [target["bvh"].find_nearest(point)[3] for point in points]


def in_box(point, box, margin):
    return all(box["low"][i] - margin <= point[i] <= box["high"][i] + margin for i in range(3))


def crossing_points(inner, outer, margin):
    """Midpoints between successive crossings of inner's edges through outer's surface.

    A rod through a post has no vertex or face centre inside it; the middle of its edge does.
    """
    for p, q in inner["edges"]:
        if not boxes_touch({"low": Vector(map(min, p, q)), "high": Vector(map(max, p, q))}, outer, margin):
            continue
        direction = q - p
        length = direction.length
        if length < 1e-9:
            continue
        direction /= length
        cuts, start = [0.0], 0.0
        for _ in range(MAX_EDGE_CROSSINGS):
            location, _normal, _index, distance = outer["bvh"].ray_cast(p + direction * start, direction, length - start)
            if location is None:
                break
            start += distance
            cuts.append(start)
            start += 1e-5
            if start >= length:
                break
        cuts.append(length)
        for t0, t1 in zip(cuts, cuts[1:]):
            yield p + direction * ((t0 + t1) / 2)


def is_closed(geometry):
    return not geometry["boundary"] and geometry["volume"] > 0


def penetration_depth(a, b, spec, names):
    """Deepest point of either part inside the other, from vertices, face centres and edge crossings.

    An embedded part (a column sunk into its wall) has no sample near the other surface, so overlap links it.
    """
    tol, depth = spec["surface_tolerance"], 0.0
    for inner, outer, outer_name in ((a, b, names[1]), (b, a, names[0])):
        if listed(outer_name, spec["open"]) or not is_closed(outer):
            continue
        points = [p for p in inner["samples"] if in_box(p, outer, tol)] + list(crossing_points(inner, outer, tol))
        depth = max([depth] + [-d for d in signed_distances(points, outer)])
    return depth


def surface_gap(a, b):
    nearest = [b["bvh"].find_nearest(p)[3] for p in a["samples"]] + [a["bvh"].find_nearest(p)[3] for p in b["samples"]]
    return min(nearest)


def r6(value):
    return round(value, 6)


def check_transforms(objects, spec):
    negative, unapplied, rotated = [], [], []
    for obj in objects:
        basis = obj.matrix_world.to_3x3()
        if basis.determinant() < 0:
            negative.append(obj.name)
            continue
        if any(abs(s - 1.0) > 1e-6 for s in basis.to_scale()):
            unapplied.append(obj.name)
        if not listed(obj.name, spec["rotated"]) and basis.to_quaternion().angle > 1e-6:
            rotated.append(obj.name)
    return {"ok": not (negative or unapplied or rotated), "negative_scale": negative,
            "unapplied_scale": unapplied, "unlisted_rotation": rotated}


def fingerprint(mesh):
    coords = sorted(tuple(round(c, 5) for c in v.co) for v in mesh.vertices)
    return (len(mesh.vertices), len(mesh.polygons), hash(tuple(coords)))


def check_shared(objects, spec):
    meshes = [o for o in objects if o.type == "MESH" and len(o.data.vertices) and is_part(o.name)]
    groups = defaultdict(set)
    for obj in meshes:
        groups[fingerprint(obj.data)].add(obj.data.name)
    duplicated = sorted(sorted(names) for names in groups.values() if len(names) > 1)
    repeats = {}
    for prefix, count in spec["repeats"].items():
        members = [o for o in meshes if matches(o.name, prefix)]
        data = {o.data.name for o in members}
        if len(members) != count or len(data) != 1:
            repeats[prefix] = {"expected": count, "found": len(members), "meshes": sorted(data)}
    return {"ok": not duplicated and not repeats, "identical_unlinked_meshes": duplicated, "repeats": repeats}


def check_grounded(parts, spec):
    tol, ground = spec["tolerance"], spec["ground_z"]
    stationary = [g for n, g in parts.items() if not listed(n, spec["moving"])]
    if not stationary:
        return {"ok": False, "detail": "no stationary parts"}
    lowest = min(g["low"].z for g in stationary)
    sunk = sorted(n for n, g in parts.items() if g["low"].z < ground - tol)
    return {"ok": abs(lowest - ground) <= tol and not sunk, "lowest_z": r6(lowest), "expected_z": ground, "below_ground": sunk}


def check_supported(parts, spec):
    tol, ground = spec["surface_tolerance"], spec["ground_z"]
    names = list(parts)
    links = defaultdict(set)
    for a, b in combinations(names, 2):
        if not boxes_touch(parts[a], parts[b], tol):
            continue
        if surface_gap(parts[a], parts[b]) <= tol or penetration_depth(parts[a], parts[b], spec, (a, b)) > tol:
            links[a].add(b)
            links[b].add(a)
    reached = {n for n in names if parts[n]["low"].z <= ground + tol}
    frontier = list(reached)
    while frontier:
        for other in links[frontier.pop()] - reached:
            reached.add(other)
            frontier.append(other)
    floating = {}
    for name in sorted(set(names) - reached):
        gaps = [(surface_gap(parts[name], parts[o]), o) for o in reached]
        gap, nearest = min(gaps) if gaps else (None, None)
        floating[name] = {"nearest_part": nearest, "gap": None if gap is None else r6(gap), "height_above_ground": r6(parts[name]["low"].z - ground)}
    return {"ok": not floating, "floating": floating}


def plane_basis(normal):
    helper = Vector((1, 0, 0)) if abs(normal.x) < 0.9 else Vector((0, 1, 0))
    u = normal.cross(helper).normalized()
    return u, normal.cross(u)


def triangles_overlap(a, b, eps):
    for poly in (a, b):
        for i in range(3):
            p, q = poly[i], poly[(i + 1) % 3]
            axis = (q[1] - p[1], p[0] - q[0])
            pa = [axis[0] * x + axis[1] * y for x, y in a]
            pb = [axis[0] * x + axis[1] * y for x, y in b]
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= eps * (math.hypot(*axis) or 1.0):
                return False
    return True


def clip(subject, triangle):
    """Intersection of a convex polygon with a triangle, both as 2D point lists (Sutherland-Hodgman)."""
    area = (triangle[1][0] - triangle[0][0]) * (triangle[2][1] - triangle[0][1]) - (triangle[1][1] - triangle[0][1]) * (triangle[2][0] - triangle[0][0])
    corners = triangle if area > 0 else triangle[::-1]
    for a, b in zip(corners, corners[1:] + corners[:1]):
        side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        kept = []
        for p, q in zip(subject, subject[1:] + subject[:1]):
            sp, sq = side(p), side(q)
            if sp >= 0:
                kept.append(p)
            if (sp >= 0) != (sq >= 0):
                t = sp / (sp - sq)
                kept.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        subject = kept
        if not subject:
            break
    return subject


def buried(point, parts, skip, spec):
    if point.z < spec["ground_z"]:
        return True
    return any(name not in skip and is_closed(g) and in_box(point, g, 0.0) and next(signed_distances([point], g)) < 0
               for name, g in parts.items())


def check_coplanar(parts, spec):
    """Same-facing overlapping faces of two parts z-fight unless the space in front of the overlap is inside a third part or the ground.

    Cells are at least twice the plane tolerance and each face also probes the neighbour cell on its nearer side,
    so two faces within tolerance meet even when they fall either side of a cell boundary.
    """
    tol = spec["tolerance"]
    planes, faces = defaultdict(lambda: defaultdict(list)), []
    for name, geometry in parts.items():
        for tri in geometry["triangles"]:
            normal = (tri[1] - tri[0]).cross(tri[2] - tri[0])
            if normal.length < 1e-12:
                continue
            normal.normalize()
            offset = normal.dot(tri[0])
            scaled = [c / NORMAL_CELL for c in normal] + [offset / (2 * max(tol, 1e-6))]
            cell = tuple(math.floor(x) for x in scaled)
            near = [(c,) + ((c + 1,) if x - c >= 0.5 else (c - 1,)) for x, c in zip(scaled, cell)]
            faces.append((name, tri, normal, offset, near))
            planes[cell][name].append(len(faces) - 1)
    clashes, tested = set(), 0
    for name_a, tri_a, normal, offset_a, near in faces:
        others = [(b, indices) for key in product(*near) for b, indices in planes.get(key, {}).items() if b != name_a]
        for index in (i for name_b, indices in others if tuple(sorted((name_a, name_b))) not in clashes for i in indices):
            name_b, tri_b, normal_b, offset_b, _ = faces[index]
            pair = tuple(sorted((name_a, name_b)))
            if pair in clashes or normal.dot(normal_b) < 1 - 1e-6 or abs(offset_a - offset_b) > tol:
                continue
            tested += 1
            if tested > MAX_TRIANGLE_PAIRS:
                return {"ok": False, "detail": "too many coplanar triangles to compare", "pairs": sorted(clashes)}
            u, v = plane_basis(normal)
            flat = lambda tri: [(p.dot(u), p.dot(v)) for p in tri]
            if not triangles_overlap(flat(tri_a), flat(tri_b), tol):
                continue
            overlap = clip(flat(tri_a), flat(tri_b))
            if not overlap:
                continue
            x, y = (sum(c) / len(overlap) for c in zip(*overlap))
            in_front = normal * (normal.dot(tri_a[0]) + 10 * tol) + u * x + v * y
            if not buried(in_front, parts, pair, spec):
                clashes.add(pair)
    return {"ok": not clashes, "pairs": [list(p) for p in sorted(clashes)]}


def check_surfaces(geometry, spec):
    problems = {}
    for name, g in geometry.items():
        is_open = listed(name, spec["open"])
        issue = {}
        if g["non_manifold"]:
            issue["non_manifold_edges"] = g["non_manifold"]
        if g["boundary"] and not is_open:
            issue["boundary_edges"] = g["boundary"]
        if not is_open and not g["boundary"] and g["volume"] <= 0:
            issue["signed_volume"] = r6(g["volume"])
        if issue:
            problems[name] = issue
    return {"ok": not problems, "parts": problems}


def check_bounds(parts, spec):
    tol, bounds = spec["tolerance"], spec["bounds"]
    low = [min(g["low"][i] for g in parts.values()) for i in range(3)]
    high = [max(g["high"][i] for g in parts.values()) for i in range(3)]
    ok = all(abs(low[i] - bounds["min"][i]) <= tol and abs(high[i] - bounds["max"][i]) <= tol for i in range(3))
    return {"ok": ok, "min": [r6(c) for c in low], "max": [r6(c) for c in high],
            "expected_min": bounds["min"], "expected_max": bounds["max"]}


def check_envelope(parts, proxies, spec):
    tol, envelope = spec["surface_tolerance"], spec["envelope"]
    missing = [n for n in envelope["proxy"] if n not in proxies]
    if missing:
        return {"ok": False, "detail": f"proxies {missing} not found"}
    shapes = [(proxies[n], listed(n, spec["open"])) for n in envelope["proxy"]]
    standoff = envelope.get("standoff", 0.0)
    protrusions, excess = {}, {}
    for name, g in parts.items():
        allowed = lookup(name, envelope.get("protrusion", {}), 0.0)
        outside = max(min(d) for d in zip(*(unsigned_distances(g["samples"], s) if is_open else signed_distances(g["samples"], s)
                                            for s, is_open in shapes)))
        protrusions[name] = r6(outside)
        if outside > allowed + tol:
            excess[name] = {"outside_proxy": r6(outside), "allowed": allowed}
    uncovered = 0
    worst = 0.0
    for point in (p for s, _ in shapes for p in s["samples"]):
        gap = max(0.0, min(next(signed_distances([point], g)) if is_closed(g) and not listed(n, spec["open"])
                           else g["bvh"].find_nearest(point)[3] for n, g in parts.items()))
        worst = max(worst, gap)
        uncovered += gap > standoff + tol
    return {"ok": not excess and not uncovered, "parts_outside_proxy": excess, "protrusion": protrusions,
            "proxy_points_off_visible_surface": uncovered, "proxy_max_gap": r6(worst), "standoff": standoff}


def check_triangles(geometry, spec):
    counts = {n: len(g["triangles"]) for n, g in geometry.items()}
    visible = sum(c for n, c in counts.items() if is_part(n))
    budget = spec["max_triangles"]
    return {"ok": budget is None or visible <= budget, "visible_total": visible, "budget": budget, "per_part": counts}


def check_uvs(parts):
    missing = sorted(n for n, g in parts.items() if g["uv_layers"] == 0)
    return {"ok": not missing, "without_uv_map": missing}


def geometry_checks(objects, spec):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    geometry = {o.name: world_geometry(o, depsgraph) for o in objects}
    faceless = sorted(n for n, g in geometry.items() if g is None)
    geometry = {n: g for n, g in geometry.items() if n not in faceless}
    parts = {n: g for n, g in geometry.items() if is_part(n)}
    proxies = {n: g for n, g in geometry.items() if is_proxy(n)}
    faces = {"ok": not faceless, "without_faces": faceless}
    if not parts:
        return {"faces": faces, "parts": {"ok": False, "detail": "no parts with faces"}}
    results = {
        "faces": faces,
        "transforms": check_transforms(objects, spec),
        "shared_meshes": check_shared(objects, spec),
        "grounded": check_grounded(parts, spec),
        "supported": check_supported(parts, spec),
        "coplanar_overlap": check_coplanar(parts, spec),
        "surfaces": check_surfaces(geometry, spec),
        "triangles": check_triangles(geometry, spec),
    }
    if spec["bounds"]:
        results["bounds"] = check_bounds(parts, spec)
    if spec["envelope"]:
        results["envelope"] = check_envelope(parts, proxies, spec)
    if spec["require_uv"]:
        results["uv"] = check_uvs(parts)
    return results


def main():
    args = parse_args()
    spec = load_spec(args.spec)
    scene = bpy.context.scene
    objects = target_objects(args.collection)
    report = {"objects": len(objects), "proxies": sorted(o.name for o in objects if is_proxy(o.name)), "checks": {}}
    if not any(is_part(o.name) for o in objects):
        report["checks"]["objects"] = {"ok": False, "detail": "no visible geometry to check"}
    else:
        frames = spec["frames"] or [scene.frame_current if spec["rest_frame"] is None else spec["rest_frame"]]
        for frame in frames:
            scene.frame_set(frame)
            for name, result in geometry_checks(objects, spec).items():
                report["checks"][f"{name}@{frame}" if spec["frames"] else name] = result
    report["ok"] = all(r["ok"] for r in report["checks"].values())
    text = json.dumps(report, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    else:
        print(text)
    for name, result in report["checks"].items():
        print(f"{'PASS' if result['ok'] else 'FAIL'} {name}")
    sys.exit(0 if report["ok"] else 1)


main()
