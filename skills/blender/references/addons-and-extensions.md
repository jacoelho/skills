# Add-ons and extensions

Add-ons are distributed as extensions: a zip with a `blender_manifest.toml`, built and validated with Blender's own CLI and installed into a repository. A legacy add-on (a module with a `bl_info` dictionary in `scripts/addons`) still loads, but the manifest replaces `bl_info` and only extensions can be published on extensions.blender.org.

## Layout

```text
scatter_tools/
  blender_manifest.toml
  __init__.py
  operators.py
```

`blender_manifest.toml`:

```toml
schema_version = "1.0.0"

id = "scatter_tools"
version = "1.0.0"
name = "Scatter Tools"
tagline = "Scatter objects over a surface"
maintainer = "Example Studio <tools@example.com>"
type = "add-on"
blender_version_min = "4.2.0"
license = ["SPDX:GPL-3.0-or-later"]
tags = ["Object"]

[permissions]
files = "Read scatter presets from disk"

[build]
paths_exclude_pattern = ["__pycache__/", "/.git/", "*.zip"]
```

- Required keys: `schema_version`, `id`, `version`, `name`, `tagline`, `maintainer`, `type` (`add-on`, `theme` or `asset-library`), `blender_version_min` (`4.2.0` or later), `license` (SPDX identifiers prefixed with `SPDX:`).
- `tagline` is at most 64 characters, and it and each `[permissions]` reason must not end with punctuation; `validate` rejects them otherwise.
- `[permissions]` declares `files`, `network`, `clipboard`, `camera` or `microphone` access with a short reason each. Code that uses the network also checks `bpy.app.online_access`, which is `False` unless the user allowed online access (and in `--offline-mode`).
- Optional keys include `website`, `tags`, `blender_version_max`, `copyright`, `platforms` and `wheels` (paths to bundled `.whl` files; extensions cannot install packages with pip at runtime).

`__init__.py`:

```python
import bpy

from . import operators


class ScatterPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    density: bpy.props.FloatProperty(name="Density", default=1.0, min=0.0)

    def draw(self, context):
        self.layout.prop(self, "density")


classes = (ScatterPreferences, operators.OBJECT_OT_scatter_report)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Object.scatter_weight = bpy.props.FloatProperty(name="Scatter Weight", default=1.0)


def unregister():
    del bpy.types.Object.scatter_weight
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
```

`operators.py`:

```python
import bpy


class OBJECT_OT_scatter_report(bpy.types.Operator):
    bl_idname = "object.scatter_report"
    bl_label = "Scatter Report"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        obj = context.active_object
        self.report({"INFO"}, f"{obj.name}: density={prefs.density} weight={obj.scatter_weight}")
        return {"FINISHED"}
```

- The installed module is `bl_ext.<repository>.<id>` (here `bl_ext.user_default.scatter_tools`), so never hard-code the package name. Use `__package__` for `AddonPreferences.bl_idname` and for `context.preferences.addons[...]`; inside a sub-package, `from .. import __package__ as base_package`.
- Import your own modules relatively (`from . import operators`). Absolute imports of the add-on's own name fail once installed.
- Class names follow `CATEGORY_OT_name` for operators, `CATEGORY_PT_name` for panels, `CATEGORY_MT_name` for menus; `bl_idname` for operators is `category.name` in lower case.
- Declare properties with annotations (`density: bpy.props.FloatProperty(...)`), not assignment.
- `unregister` reverses `register` exactly: delete added properties and unregister classes in reverse order, so disabling and re-enabling works without restarting.
- Write user data under `bpy.utils.extension_path_user(__package__, path="presets", create=True)`, never inside the extension directory, which an update replaces.
- An operator does work in `execute`, reports to the user with `self.report`, and returns `{"FINISHED"}` or `{"CANCELLED"}`. Put the logic in plain functions that take data-blocks as arguments so scripts and tests can call them without the operator.

## Build, validate, install

```bash
blender -c extension validate ./scatter_tools
blender -c extension build --source-dir ./scatter_tools --output-dir ./dist
BLENDER_USER_RESOURCES=/tmp/blender-test blender -c extension install-file -r user_default -e ./dist/scatter_tools-1.0.0.zip
BLENDER_USER_RESOURCES=/tmp/blender-test blender -b --python-exit-code 1 --python test_scatter.py
```

- `build` writes `<id>-<version>.zip` and applies `[build] paths_exclude_pattern`; `--split-platforms` writes one zip per platform when wheels are platform-specific.
- `BLENDER_USER_RESOURCES` points Blender at a throwaway configuration directory, so installing and enabling (`-e`) does not touch the user's own Blender.
- Test the installed extension without `--factory-startup`: factory settings disable every add-on, and `--addons` registers the module without adding it to `preferences.addons`, so preferences lookups fail.
- `blender -c extension list` shows installed packages per repository.
