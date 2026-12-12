# Scripting and data API

How to run scripts headless, pass arguments, reach data without operators, and use operators when you must.

## Running scripts

```bash
blender -b --factory-startup --python-exit-code 1 --python build.py -- --out /tmp/out/asset.blend
blender -b scene.blend --python-exit-code 1 --python report.py
blender -b --factory-startup --python-exit-code 1 --python-expr "import bpy; print(bpy.app.version_string)"
```

- Arguments run in the order given. Put the `.blend` path before `--python` so the script sees the loaded file.
- Everything after `--` is left to the script in `sys.argv`; Blender stops parsing there. Without `--`, Blender tries to read the script's flags as its own.
- `-c` / `--command` runs a bundled command (`blender -c help` lists them: `extension`, `asset_listing`, `maketx`) and implies `-b`.
- `--factory-startup` loads the default startup scene: objects `Cube`, `Camera` and `Light`, engine EEVEE, view transform AgX. A script that builds a scene from nothing removes them first.
- Logging uses `--log-level info|debug|trace` and `--log <pattern>` (`--log-list-categories` lists them); a render logs lines such as `00:02.011  render | Saved: '/tmp/out/r_0001.png'`. Check the output files rather than parsing these lines.

Script skeleton:

```python
import argparse
import sys

import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(prog="build.py")
    parser.add_argument("--out", required=True)
    return parser.parse_args(argv)


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    bpy.data.orphans_purge(do_recursive=True)


def main():
    args = parse_args()
    clear_scene()
    mesh = bpy.data.meshes.new("Plate")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    obj = bpy.data.objects.new("Plate", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.ops.wm.save_as_mainfile(filepath=args.out)
    print(f"saved={args.out} objects={len(bpy.data.objects)}")


if __name__ == "__main__":
    main()
```

`argparse` calls `sys.exit(2)` on bad arguments, which Blender reports as an exit code; an uncaught exception exits 0 unless `--python-exit-code` is set.

## Data API

- `bpy.data.objects.remove(obj)` unlinks and deletes in one call. `bpy.data.orphans_purge(do_recursive=True)` then deletes meshes, materials and images left without users and returns the count.
- A Python reference to a removed ID, or to any ID after `bpy.ops.wm.open_mainfile`, `wm.read_homefile` or undo, raises `ReferenceError` on use. Look data up again after these calls.
- Adding items to a collection property (`mesh.vertices.add`, `obj.modifiers.new`, `tree.nodes.new`) can reallocate it and invalidate references to its other items. Re-fetch items after adding instead of holding them across additions.
- Edit-mode data is not synced to `obj.data` until the mode changes. Keep scripts in object mode; in edit mode use `bmesh.from_edit_mesh(obj.data)` or call `obj.update_from_editmode()` before reading.
- In background mode the `gpu` module needs `gpu.init()` before creating offscreen buffers or shaders.
- Blender runs its own bundled Python (3.13 in Blender 5.3), not the system one; `numpy` is included.
- `bpy` is not thread-safe. Do not call it from Python threads; use `bpy.app.timers` inside a running Blender.

## Operators and context

An operator reads its inputs from context: active object, selection, area, mode. In background mode there is no window or area, so operators whose poll needs a 3D Viewport fail. Prefer the data API; when you need the operator, override only the members it reads:

```python
import bpy

obj = bpy.data.objects["Cube"]
obj.modifiers.new("Bevel", "BEVEL")
with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
    bpy.ops.object.modifier_apply(modifier="Bevel")
print(len(obj.data.vertices))
```

To find which members an operator reads, enable logging on the override (`with bpy.context.temp_override(...) as override: override.logging_set(True)`) or run with `--log context`.

An operator returns a set such as `{'FINISHED'}` or `{'CANCELLED'}`; a cancelled import or export does not raise. Check the result and the output file.

## Custom properties and registered properties

- `obj["key"] = value` stores a user custom property; it is saved, shows in the UI, and exports as glTF extras with `export_extras=True`.
- Properties registered with `bpy.props` (`bpy.types.Object.my_value = bpy.props.FloatProperty()`) live in separate storage. Read them as attributes (`obj.my_value`); `obj["my_value"]` does not reach them, and neither does `scene["cycles"]`.

## Bulk data

Per-element Python loops over meshes with more than a few thousand elements are slow. Move arrays with `foreach_get` and `foreach_set`, which take flat sequences:

```python
import bpy
import numpy as np

mesh = bpy.data.objects["Cube"].data
count = len(mesh.vertices)
co = np.empty(count * 3, dtype=np.float32)
mesh.vertices.foreach_get("co", co)
co = co.reshape(count, 3)
co[:, 2] += 0.5
mesh.vertices.foreach_set("co", co.ravel())
mesh.update()

height = mesh.attributes.new(name="height", type="FLOAT", domain="POINT")
height.data.foreach_set("value", co[:, 2])
print(sorted(a.name for a in mesh.attributes))
```

- Built-in geometry is also exposed as attributes: `position` (point), `.edge_verts`, `.corner_vert`, and `sharp_face` and `material_index` (face, present once set). Names starting with `.` are internal; read them, but do not create your own.
- Attribute `type` values include `FLOAT`, `INT`, `FLOAT_VECTOR`, `FLOAT_COLOR`, `BYTE_COLOR`, `BOOLEAN`, `FLOAT2`, `QUATERNION`, `FLOAT4X4`; `domain` is `POINT`, `EDGE`, `FACE` or `CORNER`. The `foreach` key is `vector` for `FLOAT_VECTOR` and `FLOAT2`, `color` (scene-linear) or `color_srgb` for color types, and `value` for the rest.
- `mathutils` types expose a float32 buffer, so `np.array(matrix)` works without copying element by element.

## Evaluated data

`obj.data` is the original mesh, without modifiers, shape keys or geometry nodes. For what renders and exports, read the evaluated object:

```python
import bpy

obj = bpy.data.objects["Cube"]
obj.modifiers.new("Subdivide", "SUBSURF").levels = 1
depsgraph = bpy.context.evaluated_depsgraph_get()
obj_eval = obj.evaluated_get(depsgraph)
mesh_eval = obj_eval.to_mesh()
print(len(obj.data.polygons), len(mesh_eval.polygons))
obj_eval.to_mesh_clear()

baked = bpy.data.meshes.new_from_object(obj_eval)
```

`to_mesh()` returns a temporary mesh freed by `to_mesh_clear()`; `bpy.data.meshes.new_from_object()` returns a real data-block you can assign to an object. Call `bpy.context.view_layer.update()` after changing data in the same script and before reading evaluated results.

## Libraries and appending

```python
import bpy

path = "/tmp/out/library.blend"
with bpy.data.libraries.load(path, link=False) as (data_from, data_to):
    data_to.objects = [name for name in data_from.objects if name.startswith("Rock")]

for obj in data_to.objects:
    if obj is not None:
        bpy.context.scene.collection.objects.link(obj)
print([obj.name for obj in data_to.objects if obj is not None])
```

Inside the `with` block the lists hold names; after it they hold the loaded IDs, or `None` for names that failed. `link=True` links instead of appending; linked data is read-only.

## File paths

- `//` at the start of a path means relative to the open `.blend`. Resolve with `bpy.path.abspath(path)`; it returns the path unchanged when the file is unsaved.
- List every external file the `.blend` uses, and find missing ones:

```python
import os

import bpy

missing = []

def visit(id_, path, meta):
    if not os.path.exists(bpy.path.abspath(path, library=id_.library)):
        missing.append((id_.name, path))

bpy.data.file_path_foreach(visit)
print(missing)
```

Returning a string from the callback replaces that path, which relinks textures in bulk.

## Saving

- `bpy.ops.wm.save_as_mainfile(filepath=path)` saves and makes `path` the current file; add `copy=True` to write a copy and keep the current file path.
- Relative paths are remapped to the new location unless `relative_remap=False`.
- Opening many files in one Blender process lets state leak between them (registered handlers, orphan data, memory). For batch jobs run one Blender process per file from a shell loop or a small driver script, and write each result to a new path.
