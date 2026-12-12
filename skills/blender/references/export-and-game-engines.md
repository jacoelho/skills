# Export and game engines

glTF is the format to ship to game engines, Godot included; FBX remains for engines and tools that need it. Every exporter is an operator that works in background mode without a context override.

## Prepare the scene

- Apply rotation and scale on exported objects, or engines inherit odd transforms and physics shapes scale wrongly. For a single-user mesh without parent: `obj.data.transform(obj.matrix_basis.to_3x3().to_4x4())` then `obj.matrix_basis = Matrix.Translation(obj.location)`, which keeps the origin where it was; see [modeling](modeling.md#transforms-origin-and-parenting).
- Triangulate before export so the engine does not pick its own split of quads and n-gons. Triangulate the mesh data (`bmesh.ops.triangulate`); a Triangulate modifier with `export_apply=True` also works but gives every linked duplicate its own exported mesh. `ship_model.py` in [asset design](asset-design.md#ship) does this.
- Reset armatures to the rest pose before export; a mesh exported while deformed imports deformed.
- Units, up axis, front and origins: see [asset design](asset-design.md#frame-and-origin).
- Name objects, meshes, materials and actions for what the engine should show; names are the node and resource names on import.
- Exporters read the evaluated scene. Modifiers apply only when asked (`export_apply`, `apply_modifiers`, `use_mesh_modifiers`), and only node patterns described in [materials](materials-and-shading.md#what-exporters-read) survive.

## glTF

```python
import json
import struct

import bpy

scene = bpy.context.scene
asset = bpy.data.collections.new("Crate")
scene.collection.children.link(asset)
asset.objects.link(bpy.data.objects["Cube"])
bpy.data.objects["Cube"].modifiers.new("Bevel", "BEVEL")

path = "/tmp/out/crate.glb"
result = bpy.ops.export_scene.gltf(
    filepath=path,
    export_format="GLB",
    collection=asset.name,
    export_apply=True,
    export_extras=True,
    export_animation_mode="ACTIONS",
)
assert result == {"FINISHED"}, result

with open(path, "rb") as glb:
    data = glb.read()
json_length = struct.unpack_from("<I", data, 12)[0]
gltf = json.loads(data[20:20 + json_length])
print([n["name"] for n in gltf["nodes"]], len(gltf["meshes"]), len(gltf["accessors"]))
```

- `export_format`: `GLB` (one binary file) or `GLTF_SEPARATE` (`.gltf` JSON, `.bin` and texture files).
- Scope: `collection=<name>` exports one collection, `use_selection`, `use_visible`, `use_renderable` and `use_active_collection` filter the scene. With none set, every object in the scene is exported; cameras and lights only when `export_cameras` / `export_lights` are on (both default off).
- `export_apply` (default off) bakes modifiers, except Armature, into the exported mesh, and then exports no shape keys.
- `export_yup` (default on) converts Blender's Z-up to glTF's Y-up. Leave it on.
- `export_extras=True` writes custom properties (`obj["key"]`) as glTF `extras`.

Animations: with `export_animation_mode="ACTIONS"` each action becomes one glTF animation, but only the action assigned to the object and actions in its NLA tracks are found. Store each clip as a muted NLA track holding that action:

```python
import json

import bpy
from bpy_extras import anim_utils

obj = bpy.data.objects["Cube"]
anim = obj.animation_data_create()
for name, height in (("Idle", 0.1), ("Jump", 2.0)):
    action = bpy.data.actions.new(name)
    slot = action.slots.new(id_type="OBJECT", name=obj.name)
    curve = anim_utils.action_ensure_channelbag_for_slot(action, slot).fcurves.new("location", index=2)
    curve.keyframe_points.insert(1, 0.0)
    curve.keyframe_points.insert(12, height)
    track = anim.nla_tracks.new()
    track.name = name
    track.strips.new(name, 1, action)
    track.mute = True
anim.action = None

bpy.ops.export_scene.gltf(filepath="/tmp/out/clips.gltf", export_format="GLTF_SEPARATE", export_animation_mode="ACTIONS")
print([a["name"] for a in json.load(open("/tmp/out/clips.gltf"))["animations"]])
```

`NLA_TRACKS` exports one animation per NLA track name; `ACTIVE_ACTIONS` exports the assigned actions as one animation; `SCENE` samples the scene timeline as one animation.

- Armatures: `export_def_bones=True` exports only deform bones; control rigs stay behind. Bake constraints and IK first (see [animation](animation.md#baking-and-clips-for-export)) or set `export_bake_animation=True`.
- Size: `export_image_format` (`AUTO`, `JPEG`, `WEBP`, `NONE`), `export_draco_mesh_compression_enable` and `export_meshopt_compression_enable`. Check that the target engine decodes the extension before enabling compression.
- The exporter logs warnings (missing textures, unsupported nodes) to stdout and still returns `{'FINISHED'}`. Read the log and the output.

## FBX, OBJ, STL, USD

```python
import bpy

bpy.ops.export_scene.fbx(
    filepath="/tmp/out/crate.fbx",
    use_selection=False,
    object_types={"MESH", "ARMATURE", "EMPTY"},
    apply_scale_options="FBX_SCALE_ALL",
    mesh_smooth_type="FACE",
    add_leaf_bones=False,
    use_armature_deform_only=True,
    bake_anim_use_nla_strips=False,
    bake_anim_use_all_actions=True,
    path_mode="COPY",
    embed_textures=True,
)
bpy.ops.wm.obj_export(filepath="/tmp/out/crate.obj", apply_modifiers=True, export_triangulated_mesh=True, forward_axis="NEGATIVE_Z", up_axis="Y")
bpy.ops.wm.stl_export(filepath="/tmp/out/crate.stl", apply_modifiers=True)
bpy.ops.wm.usd_export(filepath="/tmp/out/crate.usdc", export_materials=True)
print("exported")
```

- FBX defaults (`FBX_SCALE_NONE`, `add_leaf_bones=True`, `mesh_smooth_type="OFF"`) suit round trips into Blender, not engines. `FBX_SCALE_ALL` writes unit scale into the transforms; leaf bones add an extra bone per chain end; `FACE` writes smoothing groups that Unity and Unreal expect.
- OBJ, STL, PLY and USD exporters live in `bpy.ops.wm` (`wm.obj_export`, `wm.stl_export`, `wm.ply_export`, `wm.usd_export`, `wm.alembic_export`) and their importers beside them. Collada is not available.
- Importers: `bpy.ops.import_scene.gltf(filepath=...)`, `bpy.ops.wm.fbx_import(filepath=...)`, `bpy.ops.wm.obj_import(filepath=...)`. Imported objects are selected afterwards, so `bpy.context.selected_objects` lists them.

## Collection exporters

A collection can store exporter settings in the `.blend`, so the same export reruns from the UI or a script:

```python
import bpy

collection = bpy.data.collections.new("Export")
bpy.context.scene.collection.children.link(collection)
collection.objects.link(bpy.data.objects["Cube"])
exporter = collection.exporters.new("IO_FH_gltf2", name="glTF")
exporter.export_properties.filepath = "/tmp/out/collection.glb"
exporter.export_properties.export_format = "GLB"
with bpy.context.temp_override(collection=collection):
    print(bpy.ops.collection.export_all())
```

The first argument is a file handler name; `[t for t in dir(bpy.types) if t.startswith("IO_FH")]` lists those registered (glTF and others enabled by add-ons). `export_properties` takes the same keys as the exporter operator.

## Godot

Godot imports `.glb`/`.gltf` directly, and imports `.blend` files by running Blender's glTF exporter (Editor Settings > FileSystem > Import > Blender > Blender Path). Prefer exporting glTF yourself: the export settings are then explicit, and teammates and the Android and web editors do not need Blender.

Object name suffixes tell Godot's importer what to build. They can be written with `-`, `$` or `_` and are case-insensitive:

| Suffix | Result |
| --- | --- |
| `-col`, `-convcol` | the mesh plus a static collision child with a trimesh or convex shape |
| `-colonly`, `-convcolonly` | a `StaticBody3D` with that collision; the mesh is removed |
| `-rigid` | a `RigidBody3D` |
| `-navmesh` | a navigation mesh; the mesh is removed |
| `-occ`, `-occonly` | an occluder, keeping or replacing the mesh |
| `-noimp` | not imported (nodes and animations) |
| `-vehicle`, `-wheel` | child of a `VehicleBody3D` or `VehicleWheel3D` |

- An action whose name starts or ends with `loop` or `cycle` imports as a looping animation; no separator is needed.
- Material suffixes `-alpha` and `-vcol` set alpha transparency and albedo from vertex color.
- Blender materials default to backface culling off, which Godot imports as cull mode Disabled. Set `mat.use_backface_culling = True` on materials that do not need two sides; the exporter then writes `doubleSided: false`.
- A mesh with shape keys needs `export_def_bones=True`; exporting non-deforming bones leads to incorrect shading.
- Lights import, but Godot's documentation recommends lighting the scene in Godot; leave `export_lights` off.
