# Modeling

Build geometry with mesh data or bmesh, add modifiers, and drive geometry nodes from Python.

## Mesh from arrays

```python
import bpy

verts = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (0, 0, 1.5)]
faces = [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
mesh = bpy.data.meshes.new("Pyramid")
mesh.from_pydata(verts, [], faces)
if mesh.validate(verbose=True):
    print("validate fixed invalid geometry")
mesh.update()
obj = bpy.data.objects.new("Pyramid", mesh)
bpy.context.scene.collection.objects.link(obj)
```

- Wind face indices counter-clockwise seen from outside; that gives outward normals.
- `validate()` returns `True` when it had to fix something (duplicate edges, out-of-range indices). Treat that as a bug in the generator.
- `from_pydata` works only on an empty mesh. To rebuild in place call `mesh.clear_geometry()` first; objects using the mesh keep it.
- Flat versus smooth shading is stored per face: `mesh.shade_smooth()`, `mesh.shade_flat()`, or `mesh.set_sharp_from_angle(angle=math.radians(30))` for auto smooth.

## bmesh

Use bmesh for topology operations such as extrude, bevel, merge and inset:

```python
import bmesh
import bpy
from mathutils import Vector

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=2.0)
top = [f for f in bm.faces if f.normal.z > 0.9]
ret = bmesh.ops.extrude_face_region(bm, geom=top)
bmesh.ops.delete(bm, geom=top, context="FACES_ONLY")
moved = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
bmesh.ops.translate(bm, vec=Vector((0, 0, 1)), verts=moved)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

mesh = bpy.data.meshes.new("Tower")
bm.to_mesh(mesh)
bm.free()
obj = bpy.data.objects.new("Tower", mesh)
bpy.context.scene.collection.objects.link(obj)
print(len(mesh.vertices), len(mesh.polygons))
```

- `create_cube`, `create_uvsphere`, `create_cone`, `create_grid` and `create_circle` take `calc_uvs=True` to write a UV map.
- After adding or removing elements, call `bm.verts.ensure_lookup_table()` (and the same for `edges`, `faces`) before indexing `bm.verts[i]`.
- `extrude_face_region` keeps the original faces inside the new geometry; delete them as above or the mesh is non-manifold.
- `bm.free()` releases the memory; a `BMesh` from `bmesh.from_edit_mesh()` is owned by edit mode and is updated with `bmesh.update_edit_mesh(mesh)` instead.

## Curves

```python
import bpy

curve = bpy.data.curves.new("Pipe", type="CURVE")
curve.dimensions = "3D"
curve.bevel_depth = 0.05
curve.bevel_resolution = 4
curve.use_fill_caps = True
spline = curve.splines.new("POLY")
points = [(0, 0, 0), (1, 0, 0.5), (2, 1, 1)]
spline.points.add(len(points) - 1)
for point, co in zip(spline.points, points):
    point.co = (*co, 1.0)
obj = bpy.data.objects.new("Pipe", curve)
bpy.context.scene.collection.objects.link(obj)
```

`POLY` and `NURBS` points are 4D (`w` is the NURBS weight); `BEZIER` splines use `spline.bezier_points` with 3D `co` and handles. A new spline already has one point, hence `add(n - 1)`. Convert to a mesh with `bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))`.

## Modifiers

```python
import math

import bpy

obj = bpy.data.objects["Cube"]
bevel = obj.modifiers.new("Bevel", "BEVEL")
bevel.width = 0.05
bevel.segments = 3
bevel.limit_method = "ANGLE"
bevel.angle_limit = math.radians(30)
weighted = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
weighted.keep_sharp = True

cutter = bpy.data.objects.new("Cutter", bpy.data.meshes.new_from_object(obj))
cutter.location = (1, 1, 1)
bpy.context.scene.collection.objects.link(cutter)
cutter.hide_render = True
boolean = obj.modifiers.new("Cut", "BOOLEAN")
boolean.operation = "DIFFERENCE"
boolean.solver = "EXACT"
boolean.object = cutter
print([m.type for m in obj.modifiers])
```

- Boolean `solver`: `EXACT` handles coplanar and non-manifold input, `MANIFOLD` is much faster but needs closed manifold meshes on both sides, `FLOAT` is the fast legacy solver.
- Order matters: modifiers run top to bottom. Reorder with `obj.modifiers.move(from_index, to_index)`.
- To keep modifiers live but export the result, set `export_apply=True` on glTF or `apply_modifiers=True` on OBJ. To bake them into the mesh, apply them with the operator (see [scripting](scripting-and-data-api.md#operators-and-context)) or replace the data with the evaluated mesh:

```python
import bpy

obj = bpy.data.objects["Cube"]
obj.modifiers.new("Subdivide", "SUBSURF")
depsgraph = bpy.context.evaluated_depsgraph_get()
baked = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
old = obj.data
obj.modifiers.clear()
obj.data = baked
if old.users == 0:
    bpy.data.meshes.remove(old)
print(len(obj.data.polygons))
```

`new_from_object` bakes every modifier on the stack; `modifier_apply` applies one and fails on a mesh shared by several objects unless given `single_user=True`.

## Transforms, origin and parenting

- `obj.location`, `obj.rotation_euler` (radians), `obj.scale` and `obj.matrix_world` are object data; no operator is needed.
- Apply scale without `transform_apply`: `obj.data.transform(Matrix.Diagonal((*obj.scale, 1.0)))` then `obj.scale = (1, 1, 1)`. Why assets keep unit scale and where origins go: [asset design](asset-design.md#frame-and-origin).
- Apply rotation and scale but keep the origin: `obj.data.transform(obj.matrix_basis.to_3x3().to_4x4())` then `obj.matrix_basis = Matrix.Translation(obj.location)`.
- Move the origin by a local `offset` without moving the geometry: `obj.data.transform(Matrix.Translation(-offset))` then `obj.matrix_world.translation += obj.matrix_world.to_3x3() @ offset`.
- Parent while keeping the world transform: `child.parent = parent` then `child.matrix_parent_inverse = parent.matrix_world.inverted()`.
- `obj.matrix_world` is refreshed on depsgraph evaluation; after setting `location` call `bpy.context.view_layer.update()` before reading it.

## UVs and normals

- `mesh.uv_layers.new(name="UVMap")` adds a UV map; its `data` is per corner (`len(mesh.loops)`), so write it with `foreach_set("uv", flat)`.
- `mesh.normals_split_custom_set(normals_per_corner)` or `normals_split_custom_set_from_vertices(...)` writes custom normals; read the result from `mesh.corner_normals`.
- `mesh.flip_normals()` flips all faces; for a consistent winding use `bmesh.ops.recalc_face_normals`.

## Geometry nodes from Python

A geometry nodes modifier's inputs are reached by socket identifier through `modifier.properties`:

```python
import bpy

tree = bpy.data.node_groups.new("Scatter", "GeometryNodeTree")
tree.is_modifier = True
geo_in = tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
offset = tree.interface.new_socket("Offset", in_out="INPUT", socket_type="NodeSocketFloat")
offset.default_value = 0.5

group_in = tree.nodes.new("NodeGroupInput")
group_out = tree.nodes.new("NodeGroupOutput")
set_pos = tree.nodes.new("GeometryNodeSetPosition")
combine = tree.nodes.new("ShaderNodeCombineXYZ")
tree.links.new(group_in.outputs["Geometry"], set_pos.inputs["Geometry"])
tree.links.new(group_in.outputs["Offset"], combine.inputs["Z"])
tree.links.new(combine.outputs["Vector"], set_pos.inputs["Offset"])
tree.links.new(set_pos.outputs["Geometry"], group_out.inputs["Geometry"])

obj = bpy.data.objects["Cube"]
mod = obj.modifiers.new("Scatter", "NODES")
mod.node_group = tree
inputs = mod.properties.inputs
setattr(getattr(inputs, offset.identifier), "value", 2.0)
print(offset.identifier, getattr(inputs, offset.identifier).value)
```

- Identifiers look like `Socket_2`; display names do not work as keys. Read the identifier from the interface item rather than hard-coding it.
- An input fed from an attribute: set `.type = "ATTRIBUTE"` and `.attribute_name` on the same input object. Named outputs use `mod.properties.outputs.<identifier>.attribute_name`.
- Menu sockets on geometry nodes take the item label, as in the compositor.
