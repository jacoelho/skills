# Sources

Blender 5.3 documentation and release notes behind the rules, as of December 2026. Blender 5.3.0 (November 2026) is the current release; 5.4 is in alpha and 5.2 and 4.5 are the supported LTS releases. Every name, enum value, operator argument and snippet in this skill was run or introspected in Blender 5.3.0 headless.

Release notes:

- Release index and support status: https://developer.blender.org/docs/release_notes/
- 5.0 Python API (removed `scene.node_tree` and `action.fcurves`, add-on property storage, engine rename): https://developer.blender.org/docs/release_notes/5.0/python_api/
- 5.0 Compositor (node options as sockets, removed nodes, File Output changes): https://developer.blender.org/docs/release_notes/5.0/compositor/
- 5.0 Pipeline and I/O (Collada removed, C++ FBX importer): https://developer.blender.org/docs/release_notes/5.0/pipeline_io/
- 5.1 Python API and Sequencer (strip time property names): https://developer.blender.org/docs/release_notes/5.1/python_api/, https://developer.blender.org/docs/release_notes/5.1/sequencer/
- 5.2 Python API (geometry nodes modifier `properties`, `gpu.init`, `file_path_foreach` flags): https://developer.blender.org/docs/release_notes/5.2/python_api/
- 5.3 Compositor (effects stack; the `scene.compositor_effects` API itself is documented only by introspection): https://developer.blender.org/docs/release_notes/5.3/compositor/
- 5.3 Python API (`colorspace_settings.interop_id`): https://developer.blender.org/docs/release_notes/5.3/python_api/
- 5.4 Python API and I/O (in development): https://developer.blender.org/docs/release_notes/5.4/python_api/, https://developer.blender.org/docs/release_notes/5.4/pipeline_io/

Manual and API reference:

- Python API reference: https://docs.blender.org/api/5.3/
- Command line arguments: https://docs.blender.org/manual/en/5.3/advanced/command_line/arguments.html
- Creating extensions: https://docs.blender.org/manual/en/5.3/advanced/extensions/getting_started.html
- Add-on extensions (`__package__`, relative imports, user directories): https://docs.blender.org/manual/en/5.3/advanced/extensions/addons.html
- Extension CLI: https://docs.blender.org/manual/en/5.3/advanced/command_line/extension_arguments.html
- glTF exporter: https://docs.blender.org/manual/en/5.3/addons/import_export/scene_gltf2.html

Godot import (Godot stable documentation):

- Available 3D formats and `.blend` import: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/available_formats.html
- Node type suffixes: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/node_type_customization.html
- Model export considerations: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/model_export_considerations.html
- Suffix matching that drops trailing digits and underscores (`_teststr`): https://github.com/godotengine/godot/blob/master/editor/import/3d/resource_importer_scene.cpp
