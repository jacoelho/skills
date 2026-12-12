"""Build the bollard from references/asset-design.md: every value derives from the contract, and the check spec is written from the same values.

Usage: blender -b --factory-startup --python-exit-code 1 --python build_bollard.py -- --out bollard.blend [--distance 4.0]
Writes bollard.blend and bollard.spec.json.
"""
import argparse
import json
import math
import sys
from itertools import combinations

import bmesh
import bpy
from mathutils import Matrix

FINISHES = {"steel": ((0.62, 0.63, 0.65, 1), 1.0, 0.35), "paint": ((0.85, 0.55, 0.05, 1), 0.0, 0.45),
            "rubber": ((0.03, 0.03, 0.03, 1), 0.0, 0.9)}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="build_bollard.py")
    parser.add_argument("--out", required=True)
    parser.add_argument("--distance", type=float, default=4.0, help="closest gameplay camera distance in metres")
    return parser.parse_args(argv)


def contract_for(distance):
    return {
        "collision": {"radius": 0.10, "height": 0.90},
        "camera": {"distance": distance, "fov_deg": 60.0, "resolution_y": 1080, "elevation_deg": 35.0},
        "max_triangles": 600,
    }


def pixels_per_metre(camera):
    return camera["resolution_y"] / (2 * camera["distance"] * math.tan(math.radians(camera["fov_deg"]) / 2))


def segments(radius, chord):
    n = math.ceil(math.pi / math.acos(1 - min(chord / radius, 1.0)))
    return max(8, 4 * math.ceil(n / 4))


def detail_sizes(sheet):
    """Smallest visible dimension of each optional detail; the budget keeps larger details first."""
    return {"bevel": sheet["bevel"], "bolts": min(2 * sheet["bolt_r"], sheet["bolt_h"]), "collar": 2 * sheet["collar_minor"]}


def derive(contract, chord, dropped=()):
    px_per_m = pixels_per_metre(contract["camera"])
    min_detail = 2 / px_per_m
    r = contract["collision"]["radius"]
    sheet = {"chord": chord, "plate_h": 0.02, "plate_margin": 0.08, "cap_h": 0.04, "cap_overhang": 0.015,
             "collar_minor": 0.012, "bolts": 4, "bolt_h": 0.012, "bevel": 0.004, "sharp_deg": 30.0, "uvs": False}
    sheet["post_r"] = r
    sheet["post_h"] = contract["collision"]["height"] - sheet["plate_h"] - sheet["cap_h"]
    sheet["plate_w"] = 2 * (r + sheet["plate_margin"])
    sheet["cap_r"] = r + sheet["cap_overhang"]
    sheet["collar_major"] = r + sheet["collar_minor"]
    sheet["bolt_ring"] = (sheet["collar_major"] + sheet["collar_minor"] + sheet["plate_w"] / 2) / 2
    sheet["bolt_r"] = 0.3 * (sheet["plate_w"] / 2 - sheet["bolt_ring"])
    sheet["round_segments"] = max(segments(x, chord) for x in (sheet["post_r"], sheet["cap_r"], sheet["collar_major"] + sheet["collar_minor"]))
    sheet["bolt_segments"] = segments(sheet["bolt_r"], chord)
    sheet["collar_minor_segments"] = segments(sheet["collar_minor"], chord)
    sizes = detail_sizes(sheet)
    sheet["use_bevel"] = sizes["bevel"] * px_per_m >= 1 and "bevel" not in dropped
    sheet["use_collar"] = sizes["collar"] >= min_detail and "collar" not in dropped
    sheet["use_bolts"] = sizes["bolts"] >= min_detail and "bolts" not in dropped
    return sheet


def material(name):
    colour, metallic, roughness = FINISHES[name]
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = colour
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color, mat.metallic, mat.roughness = colour, metallic, roughness
    mat.use_backface_culling = True
    return mat


def finish_mesh(mesh, finish, sheet):
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(sheet["sharp_deg"]))
    if finish:
        mesh.materials.append(material(finish))
    return mesh


def mesh_from(name, build, finish, sheet):
    bm = bmesh.new()
    build(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return finish_mesh(mesh, finish, sheet)


def box(w, d, h, sheet):
    return lambda bm: bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((w, d, h, 1)), calc_uvs=sheet["uvs"])


def cylinder(radius, h, n, sheet):
    return lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=radius, radius2=radius, depth=h,
                                            calc_uvs=sheet["uvs"])


def place(name, mesh, z, x=0.0, y=0.0):
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (x, y, z)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bevel(obj, sheet):
    if sheet["use_bevel"]:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = sheet["bevel"]
        mod.limit_method = "ANGLE"


def build(contract, sheet):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    n = sheet["round_segments"]
    top = 0.0
    plate = place("Plate", mesh_from("Plate", box(sheet["plate_w"], sheet["plate_w"], sheet["plate_h"], sheet), "steel", sheet),
                  top + sheet["plate_h"] / 2)
    bevel(plate, sheet)
    top += sheet["plate_h"]

    if sheet["use_bolts"]:
        bolt = mesh_from("Bolt", cylinder(sheet["bolt_r"], sheet["bolt_h"], sheet["bolt_segments"], sheet), "steel", sheet)
        for i in range(sheet["bolts"]):
            a = math.tau * i / sheet["bolts"] + math.pi / 4
            place(f"Bolt.{i}", bolt, top + sheet["bolt_h"] / 2, sheet["bolt_ring"] * math.cos(a), sheet["bolt_ring"] * math.sin(a))

    if sheet["use_collar"]:
        bpy.ops.mesh.primitive_torus_add(major_radius=sheet["collar_major"], minor_radius=sheet["collar_minor"], major_segments=n,
                                         minor_segments=sheet["collar_minor_segments"], generate_uvs=sheet["uvs"],
                                         location=(0, 0, top + sheet["collar_minor"]))
        collar = bpy.context.active_object
        collar.name = collar.data.name = "Collar"
        finish_mesh(collar.data, "rubber", sheet)

    place("Post", mesh_from("Post", cylinder(sheet["post_r"], sheet["post_h"], n, sheet), "paint", sheet), top + sheet["post_h"] / 2)
    top += sheet["post_h"]
    cap = place("Cap", mesh_from("Cap", cylinder(sheet["cap_r"], sheet["cap_h"], n, sheet), "steel", sheet), top + sheet["cap_h"] / 2)
    bevel(cap, sheet)
    top += sheet["cap_h"]
    height = contract["collision"]["height"]
    assert abs(top - height) < 1e-9

    proxy = place("Bollard-convcolonly", mesh_from("Bollard-convcolonly", cylinder(contract["collision"]["radius"], height, n, sheet), None, sheet),
                  height / 2)
    proxy.display_type = "WIRE"
    proxy.hide_render = True
    return proxy


def visible_triangles(proxy):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    total = 0
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH" and obj is not proxy:
            mesh = obj.evaluated_get(depsgraph).to_mesh()
            mesh.calc_loop_triangles()
            total += len(mesh.loop_triangles)
            obj.evaluated_get(depsgraph).to_mesh_clear()
    return total


def spec_for(contract, sheet, proxy_name):
    r, height = contract["collision"]["radius"], contract["collision"]["height"]
    half = sheet["plate_w"] / 2
    parts = ["Plate", "Post", "Cap"] + (["Collar"] if sheet["use_collar"] else []) + (["Bolt.*"] if sheet["use_bolts"] else [])
    return {
        "tolerance": 1e-4,
        "surface_tolerance": sheet["chord"],
        "rest_frame": 1,
        "repeats": {"Bolt.*": sheet["bolts"]} if sheet["use_bolts"] else {},
        "bounds": {"min": [-half, -half, 0.0], "max": [half, half, height]},
        "max_triangles": contract["max_triangles"],
        "envelope": {"proxy": [proxy_name], "standoff": 0.0, "protrusion": {
            "Plate": math.hypot(half, half) - r,
            "Bolt.*": sheet["bolt_ring"] + sheet["bolt_r"] - r,
            "Collar": 2 * sheet["collar_minor"],
            "Cap": sheet["cap_overhang"]}},
        "units": {
            "Bollard": {"parts": parts, "pivot": [0, 0, 0], "primitives": 3 if sheet["use_collar"] else 2,
                        "min": [-half, -half, 0.0], "max": [half, half, height]},
            proxy_name: {"pivot": [0, 0, 0], "primitives": 1,
                         "min": [-r, -r, 0.0], "max": [r, r, height]}},
        "camera": contract["camera"],
    }


def kept_details(sheet):
    return [name for name in ("bevel", "bolts", "collar") if sheet["use_" + name]]


def fit_budget(contract):
    """Readability outranks detail: keep the details that fit, larger first, then widen the chord only when no set of details fits.

    At one chord every subset of the details is built; a fitting subset beats another when its kept sizes, largest first,
    compare higher, so one larger detail outranks any number of smaller ones; equal sizes go to the subset with more triangles.
    """
    chord = 0.5 / pixels_per_metre(contract["camera"])
    for _ in range(13):
        sizes = detail_sizes(derive(contract, chord))
        fitting = []
        for count in range(len(sizes) + 1):
            for kept in combinations(sizes, count):
                sheet = derive(contract, chord, [name for name in sizes if name not in kept])
                triangles = visible_triangles(build(contract, sheet))
                if triangles <= contract["max_triangles"]:
                    rank = sorted((sizes[name] for name in kept_details(sheet)), reverse=True)
                    fitting.append((rank, triangles, sheet))
        if fitting:
            return chord, max(fitting, key=lambda fit: fit[:2])[2]
        chord *= 1.25
    raise SystemExit(f"build_bollard.py: cannot meet {contract['max_triangles']} triangles; the contract's budget and camera conflict")


def main():
    args = parse_args()
    contract = contract_for(args.distance)
    chord, sheet = fit_budget(contract)
    proxy = build(contract, sheet)
    triangles = visible_triangles(proxy)
    with open(args.out.removesuffix(".blend") + ".spec.json", "w", encoding="utf-8") as handle:
        json.dump(spec_for(contract, sheet, proxy.name), handle, indent=2)
    summary = {k: sheet[k] for k in ("round_segments", "bolt_segments", "collar_minor_segments", "use_bevel", "use_collar", "use_bolts")}
    print(f"build_bollard.py: px_per_m={pixels_per_metre(contract['camera']):.1f} chord={chord * 1000:.2f}mm triangles={triangles}", summary)
    bpy.ops.wm.save_as_mainfile(filepath=args.out)


main()
