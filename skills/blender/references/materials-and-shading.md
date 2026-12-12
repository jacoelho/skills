# Materials and shading

Node-based materials, textures and color spaces, worlds, and what game exporters can read.

## Principled material

`bpy.data.materials.new()` returns a material whose node tree already holds `Principled BSDF` linked to `Material Output`; there is nothing to enable first.

```python
import bpy
from mathutils import Color

def srgb(hex_value):
    rgb = Color(tuple(int(hex_value[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    return (*rgb.from_srgb_to_scene_linear(), 1.0)

mat = bpy.data.materials.new("Painted Metal")
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = srgb("C0392B")
bsdf.inputs["Metallic"].default_value = 1.0
bsdf.inputs["Roughness"].default_value = 0.35
bsdf.inputs["Coat Weight"].default_value = 0.5
mat.diffuse_color = bsdf.inputs["Base Color"].default_value

obj = bpy.data.objects["Cube"]
obj.data.materials.clear()
obj.data.materials.append(mat)
print(bsdf.inputs["Base Color"].default_value[:])
```

- Input names on Principled BSDF: `Base Color`, `Metallic`, `Roughness`, `IOR`, `Alpha`, `Normal`, `Subsurface Weight`, `Subsurface Radius`, `Specular IOR Level`, `Specular Tint`, `Anisotropic`, `Transmission Weight`, `Coat Weight`, `Coat Roughness`, `Sheen Weight`, `Emission Color`, `Emission Strength`, `Thin Film Thickness`. Print `[s.name for s in bsdf.inputs]` for the full list.
- Emission is off until `Emission Strength` is above 0; setting only `Emission Color` does nothing.
- Look nodes up by the reference returned from `nodes.new()`. The default node names (`Principled BSDF`, `Material Output`) are the UI labels in English and can differ in files made by other people.
- `mat.diffuse_color` is the viewport and Workbench color only; renders and exporters read the node tree.

## Slots and per-face materials

`obj.data.materials` stores slots on the mesh, so every object sharing that mesh gets them. To give one object its own material on a shared mesh, set the slot link to the object: `obj.material_slots[0].link = "OBJECT"` then `obj.material_slots[0].material = mat`.

Per-face assignment uses the face's `material_index`:

```python
import bpy

obj = bpy.data.objects["Cube"]
red = bpy.data.materials.new("Red")
blue = bpy.data.materials.new("Blue")
obj.data.materials.clear()
obj.data.materials.append(red)
obj.data.materials.append(blue)
for poly in obj.data.polygons:
    poly.material_index = 1 if poly.normal.z > 0.5 else 0
print([p.material_index for p in obj.data.polygons])
```

## Image textures and color spaces

```python
import bpy

image = bpy.data.images.new("Checker", 64, 64)
image.generated_type = "COLOR_GRID"
normal_image = bpy.data.images.new("Normal", 64, 64, is_data=True)

mat = bpy.data.materials.new("Textured")
nodes = mat.node_tree.nodes
links = mat.node_tree.links
bsdf = nodes["Principled BSDF"]

albedo = nodes.new("ShaderNodeTexImage")
albedo.image = image
links.new(albedo.outputs["Color"], bsdf.inputs["Base Color"])

normal_tex = nodes.new("ShaderNodeTexImage")
normal_tex.image = normal_image
normal_map = nodes.new("ShaderNodeNormalMap")
links.new(normal_tex.outputs["Color"], normal_map.inputs["Color"])
links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])
print(image.colorspace_settings.name, normal_image.colorspace_settings.name)
```

- Load files with `bpy.data.images.load(path, check_existing=True)`; `check_existing` reuses an image already loaded from that path.
- Color textures (albedo, emission) stay `sRGB`. Data textures (normal, roughness, metallic, AO, height) must be non-color: set `image.colorspace_settings.interop_id = "data"` after loading, or pass `is_data=True` to `images.new`. `interop_id` takes config-independent identifiers (`data`, `srgb_rec709_scene`, `lin_rec709_scene`); `colorspace_settings.name` takes the display name from the OCIO config (`Non-Color`, `sRGB`), which a custom config can rename.
- Pixels written to an image from Python (including bake results) are lost when the `.blend` is reopened unless the image is packed (`image.pack()`) or saved to disk (`image.filepath_raw = path`, `image.file_format = "PNG"`, `image.save()`).
- Image Texture `interpolation` (`Linear`, `Closest`, `Cubic`, `Smart`) and `extension` (`REPEAT`, `EXTEND`, `CLIP`, `MIRROR`) are node properties; use `Closest` for pixel art.

## What exporters read

glTF and FBX exporters translate a fixed set of node patterns and drop the rest without error. For glTF:

- An Image Texture linked straight into a Principled input (through a Normal Map node for `Normal`) exports as that texture.
- Metallic and roughness packed in one image: link a Separate Color node, `Blue` to `Metallic` and `Green` to `Roughness`.
- `Base Color` set as a value exports as a factor. A procedural texture, a Mix node or a color ramp in front of a Principled input exports nothing for that input.

To ship procedural materials to a game engine, bake them to images and rewire the material to those images. Baking needs the Cycles engine, a UV map, and the target Image Texture node set as `mat.node_tree.nodes.active`; then run `bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})` with the object overridden as `object`, `active_object` and in `selected_objects`. The result stays in the image until you save or pack it.

## Transparency

- Alpha comes from the `Alpha` input. EEVEE renders it with `mat.surface_render_method`: `DITHERED` (default, sorted correctly, noisy at low samples) or `BLENDED` (sorted per object, use for glass and UI-like planes).
- glTF writes `alphaMode` from the node setup: alpha linked or below 1 gives `BLEND`, and a Math node `Greater Than`/`Less Than` in front of `Alpha` gives `MASK` with that cutoff.
- `mat.use_backface_culling` affects the viewport and EEVEE; glTF maps it to `doubleSided = false`.

## World

A new world already has a node tree with `Background` linked to `World Output`:

```python
import bpy

world = bpy.data.worlds.new("Sky")
bpy.context.scene.world = world
background = world.node_tree.nodes["Background"]
background.inputs["Color"].default_value = (0.05, 0.07, 0.1, 1.0)
background.inputs["Strength"].default_value = 1.0

env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.new("Sky HDR", 32, 16, float_buffer=True)
world.node_tree.links.new(env.outputs["Color"], background.inputs["Color"])
print([n.bl_idname for n in world.node_tree.nodes])
```

Load an HDRI with `bpy.data.images.load("/path/sky.exr")` in place of `images.new`. Rotate it with a Mapping node on the environment's `Vector` input fed by Texture Coordinate `Generated`.
