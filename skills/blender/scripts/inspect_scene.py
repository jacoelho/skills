"""Print a JSON summary of the open .blend file.

Usage: blender -b -q --factory-startup file.blend --python-exit-code 1 --python inspect_scene.py [-- --out report.json]
Evaluated triangle counts cover the file's active scene; objects in other scenes report null.
"""
import argparse
import json
import os
import sys

import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="inspect_scene.py")
    parser.add_argument("--out", help="write the report to this file instead of stdout")
    return parser.parse_args(argv)


def triangle_count(obj, depsgraph):
    if depsgraph is None:
        return None
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    evaluated.to_mesh_clear()
    return count


def object_report(obj, depsgraph):
    report = {
        "name": obj.name,
        "type": obj.type,
        "parent": obj.parent.name if obj.parent else None,
        "collections": [c.name for c in obj.users_collection],
        "location": list(obj.location),
        "rotation_euler": list(obj.rotation_euler),
        "scale": list(obj.scale),
        "hide_render": obj.hide_render,
        "modifiers": [{"name": m.name, "type": m.type} for m in obj.modifiers],
        "materials": [s.material.name if s.material else None for s in obj.material_slots],
    }
    if obj.type == "MESH":
        mesh = obj.data
        report["mesh"] = {
            "name": mesh.name,
            "users": mesh.users,
            "vertices": len(mesh.vertices),
            "faces": len(mesh.polygons),
            "evaluated_triangles": triangle_count(obj, depsgraph),
            "uv_maps": [uv.name for uv in mesh.uv_layers],
            "shape_keys": [k.name for k in mesh.shape_keys.key_blocks] if mesh.shape_keys else [],
        }
    anim = obj.animation_data
    if anim:
        report["animation"] = {
            "action": anim.action.name if anim.action else None,
            "slot": anim.action_slot.identifier if anim.action_slot else None,
            "nla_tracks": [t.name for t in anim.nla_tracks],
            "drivers": len(anim.drivers),
        }
    return report


def tile_path(path, number):
    """Blender's EXPAND_TOKENS lists only the tile files on disk, so it cannot reveal a missing tile."""
    u, v = (number - 1001) % 10 + 1, (number - 1001) // 10 + 1
    return path.replace("<UDIM>", str(number)).replace("<UVTILE>", f"u{u}_v{v}")


def missing_files():
    missing = []

    def visit(id_, path, _meta):
        tiled = isinstance(id_, bpy.types.Image) and id_.source == "TILED"
        files = [tile_path(path, t.number) for t in id_.tiles] if tiled else [path]
        absent = [f for f in files if not os.path.exists(bpy.path.abspath(f, library=id_.library))]
        if absent:
            missing.append({"id": id_.name, "type": type(id_).__name__, "path": path, **({"missing_tiles": absent} if tiled else {})})

    bpy.data.file_path_foreach(visit, flags={"SKIP_PACKED", "SKIP_WEAK_REFERENCES"})
    return missing


def render_report(scene):
    render = scene.render
    settings = render.image_settings
    report = {
        "engine": render.engine,
        "resolution": [render.resolution_x, render.resolution_y, render.resolution_percentage],
        "frame_range": [scene.frame_start, scene.frame_end, scene.frame_step],
        "fps": render.fps / render.fps_base,
        "filepath": render.filepath,
        "media_type": settings.media_type,
        "file_format": settings.file_format,
        "view_transform": scene.view_settings.view_transform,
        "look": scene.view_settings.look,
        "camera": scene.camera.name if scene.camera else None,
        "world": scene.world.name if scene.world else None,
    }
    if render.engine == "CYCLES":
        report["cycles"] = {
            "device": scene.cycles.device,
            "samples": scene.cycles.samples,
            "use_denoising": scene.cycles.use_denoising,
        }
    elif render.engine == "BLENDER_EEVEE":
        report["eevee"] = {"taa_render_samples": scene.eevee.taa_render_samples}
    return report


def scene_report(scene):
    depsgraph = bpy.context.evaluated_depsgraph_get() if scene == bpy.context.scene else None
    return {
        "name": scene.name,
        "render": render_report(scene),
        "view_layers": [vl.name for vl in scene.view_layers],
        "compositor_effects": [
            {
                "name": e.name,
                "node_group": e.node_group.name if e.node_group else None,
                "enable_for_render": e.enable_for_render,
            }
            for e in scene.compositor_effects
        ],
        "objects": [object_report(obj, depsgraph) for obj in scene.objects],
    }


def main():
    args = parse_args()
    data = bpy.data
    report = {
        "blender": bpy.app.version_string,
        "file": data.filepath or None,
        "scenes": [scene_report(scene) for scene in data.scenes],
        "materials": [{"name": m.name, "users": m.users} for m in data.materials],
        "images": [
            {"name": i.name, "filepath": i.filepath, "packed": i.packed_file is not None, "colorspace": i.colorspace_settings.name}
            for i in data.images
            if i.source in {"FILE", "SEQUENCE", "TILED"}
        ],
        "actions": [{"name": a.name, "users": a.users, "slots": [s.identifier for s in a.slots]} for a in data.actions],
        "libraries": [lib.filepath for lib in data.libraries],
        "missing_files": missing_files(),
        "orphans": sorted(id_.name for id_ in data.all_ids if id_.users == 0 and not id_.use_fake_user),
    }
    text = json.dumps(report, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
    else:
        print(text)


main()
