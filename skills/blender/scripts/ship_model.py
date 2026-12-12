"""Join each rigid unit into one triangulated object at its pivot and export a GLB.

Usage: blender -b -q model.blend --python-exit-code 1 --python ship_model.py -- --spec spec.json --out model.glb [--save shipped.blend] [--collection NAME]
Run check_model.py first: joining parts hides the per-part defects it finds.
Animated scenes need "rest_frame" in the spec: the GLB holds that pose, and the engine drives the motion.
"""
import argparse
import json
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asset_parts import is_part, matches, unit_errors, visible_geometry  # noqa: E402  # blender --python does not put the script's folder on sys.path


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="ship_model.py")
    parser.add_argument("--spec", required=True, help="JSON whose 'units' maps each unit to its parts and pivot")
    parser.add_argument("--out", required=True, help="GLB path")
    parser.add_argument("--save", help="also save the joined scene as this .blend")
    parser.add_argument("--collection", help="ship only the objects in this collection")
    return parser.parse_args(argv)


def assign_units(objects, units):
    """A part joins the one unit whose globs match it; an engine-only object (proxy, navmesh, occluder) ships alone as the unit of its own name."""
    unassigned, claimed = [], {}
    for obj in objects:
        if is_part(obj.name):
            found = [u for u, unit in units.items() if is_part(u) and any(matches(obj.name, p) for p in unit["parts"])]
        else:
            found = [obj.name] if obj.name in units else []
        if len(found) != 1:
            unassigned.append((obj.name, found))
        else:
            claimed.setdefault(found[0], []).append(obj)
    if unassigned:
        raise SystemExit(f"ship_model.py: each visible object needs exactly one unit, got {unassigned}")
    empty = sorted(set(units) - set(claimed))
    if empty:
        raise SystemExit(f"ship_model.py: units with no parts: {empty}")
    return claimed


def join(name, parts, pivot, depsgraph):
    to_pivot = Matrix.Translation(-Vector(pivot))
    materials, bm = [], bmesh.new()
    for obj in parts:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(evaluated)
        mesh.transform(to_pivot @ obj.matrix_world)
        first = len(bm.faces)
        bm.from_mesh(mesh)
        bm.faces.ensure_lookup_table()
        slots = [slot.material and slot.material.original for slot in evaluated.material_slots]
        for face in bm.faces[first:]:
            material = slots[face.material_index] if face.material_index < len(slots) else None
            if material is None:
                if is_part(obj.name):
                    raise SystemExit(f"ship_model.py: part {obj.name} has faces without a material; give every face a finish")
                continue
            if material not in materials:
                materials.append(material)
            face.material_index = materials.index(material)
        bpy.data.meshes.remove(mesh)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    joined = bpy.data.meshes.new(name)
    bm.to_mesh(joined)
    bm.free()
    for material in materials:
        material.use_backface_culling = True
        joined.materials.append(material)
    unit = bpy.data.objects.new(name, joined)
    unit.location = pivot
    return unit


def animated(obj):
    keys = getattr(obj.data, "shape_keys", None)
    return bool(obj.animation_data or (keys and keys.animation_data))


def main():
    args = parse_args()
    with open(args.spec, encoding="utf-8") as handle:
        spec = json.load(handle)
    errors = unit_errors(spec)
    if errors:
        raise SystemExit("ship_model.py: invalid spec: " + "; ".join(errors))
    units = spec["units"]
    scene = bpy.context.scene
    source = bpy.data.collections[args.collection].all_objects if args.collection else scene.objects
    rest = spec.get("rest_frame")
    if rest is None and any(animated(o) for o in source):
        raise SystemExit("ship_model.py: the scene is animated; set 'rest_frame' in the spec to the pose to export")
    if rest is not None:
        scene.frame_set(rest)
    objects = visible_geometry(source)
    claimed = assign_units(objects, units)
    shipped_parts = {obj for parts in claimed.values() for obj in parts}
    taken = sorted(n for n in claimed if n in bpy.data.objects and bpy.data.objects[n] not in shipped_parts)
    if taken:
        raise SystemExit(f"ship_model.py: unit names already used by objects that are not shipped: {taken}; rename those objects or the units")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    shipped = bpy.data.collections.new("Shipped")
    scene.collection.children.link(shipped)
    joined = {name: join(name + ".tmp", parts, units[name].get("pivot", (0, 0, 0)), depsgraph) for name, parts in claimed.items()}
    data = {obj.data for obj in shipped_parts}
    for obj in shipped_parts:
        bpy.data.objects.remove(obj)
    bpy.data.batch_remove([d for d in data if d.users == 0])
    for name, unit in joined.items():
        unit.name = name
        unit.data.name = name
        shipped.objects.link(unit)
    result = bpy.ops.export_scene.gltf(filepath=args.out, export_format="GLB", collection=shipped.name)
    if result != {"FINISHED"}:
        raise SystemExit(f"ship_model.py: export returned {result}")
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=args.save)
    print(f"ship_model.py: wrote {args.out} with units {sorted(claimed)}")


main()
