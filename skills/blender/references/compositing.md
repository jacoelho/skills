# Compositing

The scene compositor is a stack of effects. Each effect is a compositor node group: its Group Input `Image` receives the render (or the previous effect's output) and its Group Output `Image` passes the result on. The last output is what gets saved.

## Add an effect

```python
import bpy

scene = bpy.context.scene
tree = bpy.data.node_groups.new("Grade", "CompositorNodeTree")
tree.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
group_in = tree.nodes.new("NodeGroupInput")
group_out = tree.nodes.new("NodeGroupOutput")

glare = tree.nodes.new("CompositorNodeGlare")
glare.inputs["Type"].default_value = "Bloom"
glare.inputs["Threshold"].default_value = 0.8

balance = tree.nodes.new("CompositorNodeColorBalance")
balance.inputs["Type"].default_value = "Lift/Gamma/Gain"
balance.inputs["Color Gain"].default_value = (1.05, 1.0, 0.95, 1.0)

tree.links.new(group_in.outputs["Image"], glare.inputs["Image"])
tree.links.new(glare.outputs["Image"], balance.inputs["Image"])
tree.links.new(balance.outputs["Image"], group_out.inputs["Image"])

effect = scene.compositor_effects.new("Grade")
effect.node_group = tree
print([e.name for e in scene.compositor_effects], effect.enable_for_render)
```

- `scene.compositor_effects.new(name)` takes only the name; assign `node_group` afterwards. `remove(effect)`, `clear()` and `active` manage the stack, and `enable_for_render` / `enable_for_preview` toggle an effect.
- The node group's first output must be a Color socket; that is the image passed on. There is no Composite node.
- `render.compositor_device` is `CPU` or `GPU`.

## Node options are input sockets

Most node settings are input sockets rather than node properties. Set them through `node.inputs[...]`:

- Menu sockets take the label shown in the UI: Glare `Type` is `Bloom`, `Fog Glow`, `Streaks`, `Ghosts`, `Simple Star`, `Sun Beams` or `Kernel`; Color Balance `Type` is `Lift/Gamma/Gain`, `Offset/Power/Slope (ASC-CDL)` or `White Point`; Alpha Over `Type` is `Over`. Assigning an unknown value raises `TypeError` whose message lists the valid labels, which is the quickest way to discover them.
- Several inputs share a display name (Color Balance has `Lift`, `Gamma`, `Gain` as both a factor and a color). Index those by identifier: `node.inputs["Color Gain"]`, `node.inputs["Base Gain"]`. List identifiers with `[(s.name, s.identifier) for s in node.inputs]`.
- Blur `Size` is a 2D pixel vector: `blur.inputs["Size"].default_value = (8, 8)`.

Utility nodes are shared with the shader editor. In a compositor tree use:

| Task | Node |
| --- | --- |
| Mix two images | `ShaderNodeMix` with `data_type = "RGBA"`; its sockets `A`, `B`, `Result` are reached as `inputs["A_Color"]`, `inputs["B_Color"]`, `outputs["Result_Color"]` |
| Math, map range, clamp | `ShaderNodeMath`, `ShaderNodeMapRange`, `ShaderNodeClamp` |
| Constant value or color | `ShaderNodeValue`, `CompositorNodeRGB` |
| Curves | `CompositorNodeCurveRGB` |
| Split and join channels | `CompositorNodeSeparateColor`, `CompositorNodeCombineColor` |
| Color ramp | `ShaderNodeValToRGB` |
| Vignette | the built-in Vignette node group asset (no node type) |

Other compositor node types: `CompositorNodeRLayers`, `CompositorNodeImage`, `CompositorNodeViewer`, `CompositorNodeBlur`, `CompositorNodeDefocus`, `CompositorNodeDenoise`, `CompositorNodeExposure`, `CompositorNodeBrightContrast`, `CompositorNodeHueSat`, `CompositorNodeAlphaOver`, `CompositorNodeSetAlpha`, `CompositorNodeInvert`, `CompositorNodeLensdist`, `CompositorNodeTonemap`, `CompositorNodeTransform`, `CompositorNodeScale`, `CompositorNodeCrop`, `CompositorNodeKeying`, `CompositorNodeCryptomatteV2`, `CompositorNodeIDMask`, `CompositorNodeNormalize`, `CompositorNodeOutputFile`.

## Render passes

The Group Input carries only the combined image. For passes, add a Render Layers node inside the effect after enabling the passes on the view layer:

```python
import bpy

scene = bpy.context.scene
view_layer = scene.view_layers[0]
view_layer.use_pass_z = True
view_layer.use_pass_mist = True
view_layer.use_pass_normal = True

tree = bpy.data.node_groups.new("Passes", "CompositorNodeTree")
tree.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
group_in = tree.nodes.new("NodeGroupInput")
group_out = tree.nodes.new("NodeGroupOutput")
layers = tree.nodes.new("CompositorNodeRLayers")
layers.scene = scene
layers.layer = view_layer.name
tree.links.new(group_in.outputs["Image"], group_out.inputs["Image"])

output = tree.nodes.new("CompositorNodeOutputFile")
output.directory = "/tmp/out/passes/"
output.file_name = "shot_"
output.format.media_type = "IMAGE"
output.format.file_format = "OPEN_EXR"
output.format.color_depth = "32"
output.file_output_items.clear()
output.file_output_items.new("FLOAT", "depth")
output.file_output_items.new("FLOAT", "mist")
tree.links.new(layers.outputs["Depth"], output.inputs["depth"])
tree.links.new(layers.outputs["Mist"], output.inputs["mist"])

scene.compositor_effects.new("Passes").node_group = tree
print([s.name for s in layers.outputs if s.enabled])
```

- Pass sockets are named `Image`, `Alpha`, `Depth`, `Mist`, `Normal`, `Vector`, `Object Index`, `Diffuse Color`, `Denoising Albedo`, `Denoising Normal` and so on. A socket is present but disabled until its pass is on; filter on `s.enabled`.
- Mist range is `scene.world.mist_settings.start` and `depth`.

## File Output node

- `directory` and `file_name` form the path; `file_name` defaults to `{blend_name}`, the `.blend` file name. Each item in `file_output_items` becomes an input socket named after it and a file or EXR layer.
- `file_output_items.new(socket_type, name)`: `socket_type` is `FLOAT`, `INT`, `VECTOR`, `RGBA` and others.
- `format` is an `ImageFormatSettings` and defaults to multilayer EXR (`media_type = "MULTI_LAYER_IMAGE"`), which writes all items as layers of one file. Set `media_type = "IMAGE"` for one file per item. An item can use its own format with `item.override_node_format = True` and `item.format`.
- A frame number is appended only during animation renders; a still render writes the bare name plus extension.
- The node writes when the compositor runs, which happens on `bpy.ops.render.render()`, `-f` or `-a`. Its files are written in addition to `render.filepath`.
