"""Render orthographic, three-quarter and game-camera views of the scene, or of one collection, into one PNG contact sheet.

Usage: blender -b -q model.blend --python-exit-code 1 --python render_views.py -- --out sheet.png [--spec spec.json] [--frame N] [--size 512] [--collection NAME]
Layout: top | front (from -Y) | side (from +X) on the first row; front three-quarter | rear three-quarter | game camera on the second.
The game tile needs a spec with "camera": {"distance", "fov_deg", "resolution_y", "elevation_deg"}; it shows the asset at its on-screen pixel size.
Collision proxies appear as a magenta wire cage in the orthographic row only, so the other tiles show the surface the player sees.
"""
import argparse
import json
import math
import os
import re
import sys
import tempfile

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asset_parts import is_part, is_proxy, visible_geometry  # noqa: E402  # blender --python does not put the script's folder on sys.path
VIEWS = (
    ("top", Vector((0, 0, 1)), "ORTHO"),
    ("front", Vector((0, -1, 0)), "ORTHO"),
    ("side", Vector((1, 0, 0)), "ORTHO"),
    ("front three-quarter", Vector((1, -1.4, 0.9)).normalized(), "PERSP"),
    ("rear three-quarter", Vector((-1, 1.4, 0.9)).normalized(), "PERSP"),
)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="render_views.py")
    parser.add_argument("--out", required=True)
    parser.add_argument("--spec", help="JSON with a 'camera' entry for the game-camera tile")
    parser.add_argument("--frame", type=int, help="scene frame to render; defaults to the spec's rest_frame, else the saved frame")
    parser.add_argument("--size", type=int, default=512, help="pixel size of each square view")
    parser.add_argument("--collection")
    return parser.parse_args(argv)


def family(name):
    """Metaballs named Ball.001, Ball.002 render as part of the base object Ball, which must stay renderable with them."""
    return re.sub(r"\.\d+$", "", name)


def scene_bounds(objects):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    corners = [obj.evaluated_get(depsgraph).matrix_world @ Vector(c)
               for obj in objects for c in obj.evaluated_get(depsgraph).bound_box]
    if not corners:
        raise SystemExit("render_views.py: no visible geometry to render")
    low = Vector(tuple(min(c[i] for c in corners) for i in range(3)))
    high = Vector(tuple(max(c[i] for c in corners) for i in range(3)))
    return low, high


def flat_material(name, colour):
    material = bpy.data.materials.new(name)
    material.diffuse_color = colour
    material.metallic = 0.0
    material.roughness = 0.6
    return material


def add_ground(scene, low, high):
    extent = max((high - low).xy) * 0.75 + 0.01
    centre = (low + high) / 2
    z = min(low.z, 0.0)
    mesh = bpy.data.meshes.new("_ground")
    mesh.from_pydata([(centre.x - extent, centre.y - extent, z), (centre.x + extent, centre.y - extent, z),
                      (centre.x + extent, centre.y + extent, z), (centre.x - extent, centre.y + extent, z)],
                     [], [(0, 1, 2, 3)])
    mesh.materials.append(flat_material("_ground", (0.35, 0.45, 0.55, 1.0)))
    ground = bpy.data.objects.new("_ground", mesh)
    scene.collection.objects.link(ground)
    return ground


def add_cages(scene, proxies, thickness):
    magenta = flat_material("_cage", (1.0, 0.0, 1.0, 1.0))
    cages = []
    for proxy in proxies:
        cage = bpy.data.objects.new("_cage_" + proxy.name, proxy.data.copy())
        cage.matrix_world = proxy.matrix_world
        cage.data.materials.clear()
        cage.data.materials.append(magenta)
        wire = cage.modifiers.new("Cage", "WIREFRAME")
        wire.thickness = thickness
        wire.use_even_offset = True
        scene.collection.objects.link(cage)
        proxy.hide_render = True
        cages.append(cage)
    return cages


def configure(scene, size):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.view_settings.use_curve_mapping = False
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.show_object_outline = True
    shading.show_backface_culling = True
    shading.show_specular_highlight = False
    shading.background_type = "VIEWPORT"
    shading.background_color = (0.92, 0.92, 0.92)


def aim(camera, centre, direction, distance):
    camera.location = centre + direction * distance
    camera.rotation_euler = (0, 0, 0) if direction.z > 0.99 else (-direction).to_track_quat("-Z", "Y").to_euler()


def render(scene, path):
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_view(scene, camera, direction, kind, low, high, path):
    centre = (low + high) / 2
    radius = max((high - low).length / 2, 1e-3)
    camera.data.type = kind
    camera.data.clip_start = radius * 0.01
    camera.data.clip_end = radius * 20
    camera.data.sensor_fit = "AUTO"
    if kind == "ORTHO":
        camera.data.ortho_scale = radius * 2.3
        aim(camera, centre, direction, radius * 4)
    else:
        camera.data.lens = 50
        aim(camera, centre, direction, radius * 3.2)
    render(scene, path)


def render_game(scene, camera, spec, size, low, high, path):
    """Match the game's pixels per metre: the tile covers size / res_y of the game's vertical field of view."""
    elevation = math.radians(spec["elevation_deg"])
    half_fov = math.radians(spec["fov_deg"]) / 2
    camera.data.type = "PERSP"
    camera.data.sensor_fit = "VERTICAL"
    camera.data.angle_y = 2 * math.atan(size * math.tan(half_fov) / spec["resolution_y"])
    camera.data.clip_start = 0.01
    camera.data.clip_end = spec["distance"] * 10
    aim(camera, (low + high) / 2, Vector((0, -math.cos(elevation), math.sin(elevation))), spec["distance"])
    render(scene, path)
    corners = [Vector((x, y, z)) for x in (low.x, high.x) for y in (low.y, high.y) for z in (low.z, high.z)]
    span = max(max(abs(c.x - 0.5), abs(c.y - 0.5)) * 2 for c in (world_to_camera_view(scene, camera, p) for p in corners))
    return math.ceil(size * span) if span > 1 else None


def compose(paths, size, out, columns=3):
    blank = np.full((size, size, 4), 0.92, dtype=np.float32)
    tiles = []
    for path in paths:
        if path is None:
            tiles.append(blank)
            continue
        image = bpy.data.images.load(path)
        pixels = np.empty(size * size * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        tiles.append(pixels.reshape(size, size, 4))
        bpy.data.images.remove(image)
    while len(tiles) % columns:
        tiles.append(blank)
    gap_v = np.ones((size, 4, 4), dtype=np.float32)
    rows = []
    for start in range(0, len(tiles), columns):
        row = []
        for tile in tiles[start:start + columns]:
            row += [tile, gap_v]
        rows.append(np.concatenate(row[:-1], axis=1))
    gap_h = np.ones((4, rows[0].shape[1], 4), dtype=np.float32)
    stacked = []
    for row in reversed(rows):
        stacked += [row, gap_h]
    sheet = np.concatenate(stacked[:-1], axis=0)
    height, width = sheet.shape[:2]
    result = bpy.data.images.new("contact_sheet", width, height, alpha=True)
    result.pixels.foreach_set(sheet.ravel())
    result.filepath_raw = out
    result.file_format = "PNG"
    result.save()


def main():
    args = parse_args()
    scene = bpy.context.scene
    spec = {}
    if args.spec:
        with open(args.spec, encoding="utf-8") as handle:
            spec = json.load(handle)
    camera_spec = spec.get("camera")
    frame = args.frame if args.frame is not None else spec.get("rest_frame")
    if frame is not None:
        scene.frame_set(frame)
    source = bpy.data.collections[args.collection].all_objects if args.collection else scene.objects
    objects = [o for o in visible_geometry(source) if is_part(o.name) or is_proxy(o.name)]
    families = {o.name for o in objects if o.type == "META"}
    shown = set(objects) | {o for o in source if o.type == "META" and o.visible_get() and family(o.name) in families}
    for obj in scene.objects:
        obj.hide_render = obj not in shown
    low, high = scene_bounds(objects)
    configure(scene, args.size)
    helpers = [add_ground(scene, low, high)]
    cages = add_cages(scene, [o for o in objects if is_proxy(o.name)], (high - low).length * 0.004)
    helpers += cages
    camera = bpy.data.objects.new("_contact_camera", bpy.data.cameras.new("_contact_camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    helpers.append(camera)
    out = os.path.abspath(args.out)
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        overflow = None
        for name, direction, kind in VIEWS:
            for cage in cages:
                cage.hide_render = kind != "ORTHO"
            path = os.path.join(tmp, name.replace(" ", "_") + ".png")
            render_view(scene, camera, direction, kind, low, high, path)
            paths.append(path)
        if camera_spec:
            path = os.path.join(tmp, "game.png")
            overflow = render_game(scene, camera, camera_spec, args.size, low, high, path)
            paths.append(path)
        else:
            paths.append(None)
        compose(paths, args.size, out)
    for helper in helpers:
        bpy.data.objects.remove(helper)
    print(f"render_views.py: wrote {out}" + ("" if camera_spec else " (no game tile: the spec has no camera)"))
    if overflow:
        print(f"render_views.py: warning: the asset overflows the game tile; it needs --size {overflow} to fit at game pixel size")


main()
