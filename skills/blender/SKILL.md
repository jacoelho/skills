---
name: blender
description: Write, run and review Blender Python (bpy) scripts and headless command-line jobs for Blender 5.x, covering asset design from a dimension sheet with automated geometry checks and contact-sheet renders, procedural modeling with mesh data, bmesh and geometry nodes, materials, Cycles and EEVEE rendering, the compositor effects stack, keyframe animation with slotted actions, glTF, FBX, OBJ and USD export for game engines such as Godot, and add-ons packaged as extensions. Use when a task writes or runs bpy code, inspects or edits .blend files, or drives the blender CLI. Not for interactive GUI work without scripting, other 3D tools, or Godot-side import code (use jacoelho:godot).
argument-hint: "[Blender task, script or .blend file]"
---

# Blender

Blender's Python API breaks between major versions, and most published examples target 2.8x to 4.x. API names in this skill were checked against Blender 5.3.0. Write for the installed version and check any name you have not seen work in it.

## Start

1. Run `blender --version`. For a version other than 5.3, check each name below with the introspection commands in Verify before using it; on 4.5 LTS many old names in the table below still work, and the compositor is a single node tree.
2. Decide whether the task reads a file, creates one, or edits one. Save edits to a new path unless the user asked to overwrite: a saved `.blend` cannot be diffed or reverted.
3. Write a script file and run it headless; keep the GUI out of the loop so the run is repeatable.

## Rules

- Create and change data through `bpy.data`; it needs no context and works the same in background mode. Use `bpy.ops` for importers, exporters, render, file open and save, and tools with no data equivalent. When an operator's poll fails, pass the context it needs with `bpy.context.temp_override(...)` rather than changing selection and modes ([scripting](references/scripting-and-data-api.md#operators-and-context)).
- `bpy.data.*.new(name)` returns `name.001` when the name is taken. Keep the returned reference instead of looking the data-block up by name.
- An object exists in the scene only once linked to a collection; an ID with zero users is not saved.
- Some enums are filled at runtime, and `bl_rna...enum_items` lists them empty or with a placeholder: render engine, Cycles denoiser and device type, view transform and look, and node menu sockets. Assign the value and catch `TypeError`; its message lists the valid values.
- Menu sockets on compositor and geometry nodes take the UI label as the value (`"Bloom"`, `"Fog Glow"`), not an upper-case identifier.
- Model an asset as parametric design: a dimension sheet derived from its contract (collision shape, game camera, triangle budget, real size), every position computed from it, assembled from z = 0 upward, checked and rendered as separate parts, then joined per rigid unit for export ([asset design](references/asset-design.md); `scripts/build_bollard.py` is a runnable template).
- Colors on sockets and `diffuse_color` are scene-linear RGBA. Convert sRGB hex values with `mathutils.Color.from_srgb_to_scene_linear()`.

Names from older examples and what to use in 5.3. Rows marked (deprecated) still run but warn and are slated for removal in 6.0; the others raise.

| Outdated | Use |
| --- | --- |
| `scene.node_tree`, `scene.use_nodes` (deprecated) | `scene.compositor_effects` ([compositing](references/compositing.md)) |
| `CompositorNodeComposite`, `CompositorNodeMixRGB`, `CompositorNodeMath` | `NodeGroupOutput`, `ShaderNodeMix`, `ShaderNodeMath` |
| `glare.glare_type`, `color_balance.correction_method` | `node.inputs["Type"].default_value` |
| Render pass socket `"Z"`, `"DiffCol"` | `"Depth"`, `"Diffuse Color"` |
| `material.use_nodes = True`, `world.use_nodes = True` (deprecated) | nothing: new materials and worlds already have a node tree |
| Principled inputs `"Emission"`, `"Subsurface"`, `"Specular"`, `"Transmission"` | `"Emission Color"`, `"Subsurface Weight"`, `"Specular IOR Level"`, `"Transmission Weight"` |
| `"BLENDER_EEVEE_NEXT"` | `"BLENDER_EEVEE"` |
| `image_settings.file_format = "FFMPEG"` alone | set `image_settings.media_type = "VIDEO"` first |
| `action.fcurves`, `action.groups` | the slot's channelbag ([animation](references/animation.md)) |
| `modifier["Socket_2"]` on a geometry nodes modifier | `modifier.properties.inputs.Socket_2.value` |
| `scene["cycles"]` and other dict access to add-on properties | `scene.cycles` |
| `import_scene.obj`, `export_scene.obj`, Collada operators | `wm.obj_import`, `wm.obj_export`; Collada is gone |
| `import_scene.fbx` (legacy Python importer, still present) | `wm.fbx_import` |
| Boolean solver `"FAST"` | `"FLOAT"`, `"EXACT"` or `"MANIFOLD"` |
| `sequence_editor.sequences`, `strip.frame_final_start` (deprecated) | `sequence_editor.strips`, `strip.left_handle` |
| `bgl`, `Image.bindcode` | `gpu`, `gpu.texture.from_image()` |

## Verify

- Run scripts with `blender -b --factory-startup --python-exit-code 1 --python script.py -- <script args>`. Without `--python-exit-code`, Blender exits 0 after a Python exception. `--factory-startup` ignores the user's preferences and add-ons, so the run matches other machines; drop it only when the task depends on them.
- Check a name before using it: `blender -b --factory-startup --python-exit-code 1 --python-expr "import bpy; print(bpy.types.Material.bl_rna.properties.keys())"`. For operator arguments print `bpy.ops.wm.obj_export.get_rna_type().properties.keys()`; for sockets create the node in a throwaway tree and print `[s.name for s in node.inputs]`.
- Read stderr: `DeprecationWarning` lines name APIs scheduled for removal in 6.0.
- Summarise a `.blend` as JSON with `blender -b -q --factory-startup file.blend --python-exit-code 1 --python ${CLAUDE_SKILL_DIR}/scripts/inspect_scene.py -- --out report.json`. It lists objects with transforms, mesh and evaluated triangle counts (active scene only), modifiers, materials, shape keys, actions and slots, missing external files, render settings and compositor effects. Without `--out` it prints to stdout, mixed with Blender's own lines.
- Check a model's parts with `blender -b -q model.blend --python-exit-code 1 --python ${CLAUDE_SKILL_DIR}/scripts/check_model.py -- --spec spec.json` (exit 1 on failure), look at it with `.../scripts/render_views.py -- --out sheet.png --spec spec.json` and Read the PNG, then join and export with `.../scripts/ship_model.py` and verify the GLB with `python3 .../scripts/check_gltf.py`. Usage and spec keys: [asset design](references/asset-design.md#check). Never report a visual check that did not run.
- Prove a render or compositor change by rendering a 64 px frame with few samples, loading the saved file with `bpy.data.images.load()` and reading `pixels`; the Render Result image has no pixels in background mode.
- Prove an export by reading it back: parse the glTF JSON or re-import into an empty scene and count objects.

## References

- [Scripting and data API](references/scripting-and-data-api.md): CLI and arguments, operators and context, bulk data with `foreach_get` and attributes, evaluated data, libraries, file paths, saving.
- [Asset design](references/asset-design.md): dimension sheet, camera budget, frame and origin, assembly, symmetry, collision proxies, palette, check, inspect, ship, done checklist.
- [Modeling](references/modeling.md): mesh data, bmesh, curves, modifiers and applying them, normals, geometry nodes from Python, transform recipes.
- [Materials and shading](references/materials-and-shading.md): Principled BSDF sockets, textures and color spaces, worlds and HDRIs, transparency.
- [Rendering and CLI](references/rendering-and-cli.md): command-line rendering, engines, GPU devices, output formats and video, color management, cameras and lights.
- [Compositing](references/compositing.md): the effects stack, node names, menu sockets, render passes, File Output.
- [Animation](references/animation.md): keyframes, actions and slots, F-Curves, drivers, multiple clips for export.
- [Export and game engines](references/export-and-game-engines.md): glTF, FBX, OBJ, USD and collection exporters, Godot import conventions, checking an export.
- [Add-ons and extensions](references/addons-and-extensions.md): manifest, packaging, registration, `bpy.props` rules, isolated install tests.
- [Sources](references/sources.md): release notes and manuals behind these rules.
