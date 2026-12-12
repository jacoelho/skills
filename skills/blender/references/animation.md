# Animation

Keyframes live in actions. An action holds one or more slots, one per animated data-block, and each slot's F-Curves sit in a channelbag on the action's layer strip. Code that reads `action.fcurves` or `action.groups` targets the older single-ID action model, which is gone.

## Keyframes

`keyframe_insert` creates the action, the slot, the channelbag and the F-Curves as needed:

```python
import bpy

obj = bpy.data.objects["Cube"]
obj.location = (0, 0, 0)
obj.keyframe_insert("location", frame=1)
obj.location = (0, 0, 2)
obj.keyframe_insert("location", frame=24)
obj.keyframe_insert("rotation_euler", index=2, frame=24)

anim = obj.animation_data
print(anim.action.name, anim.action_slot.identifier, anim.action.frame_range[:])
```

`index=-1` (default) keys every component of an array property; `frame=None` uses `scene.frame_current`. New keys use the interpolation from preferences (`BEZIER`); set `keyframe.interpolation` afterwards for `LINEAR` or `CONSTANT`.

## F-Curves through the channelbag

Write many keys without `keyframe_insert` by building the F-Curves directly:

```python
import bpy
from bpy_extras import anim_utils

obj = bpy.data.objects["Cube"]
action = bpy.data.actions.new("Bounce")
slot = action.slots.new(id_type="OBJECT", name="Cube")
anim = obj.animation_data_create()
anim.action = action
anim.action_slot = slot

channelbag = anim_utils.action_ensure_channelbag_for_slot(action, slot)
frames = [1, 12, 24]
heights = [0.0, 2.0, 0.0]
curve = channelbag.fcurves.new("location", index=2, group_name="Object Transforms")
curve.keyframe_points.add(len(frames))
curve.keyframe_points.foreach_set("co", [v for pair in zip(frames, heights) for v in pair])
for key in curve.keyframe_points:
    key.interpolation = "LINEAR"
curve.update()

for read in anim_utils.action_get_channelbag_for_slot(action, slot).fcurves:
    print(read.data_path, read.array_index, [tuple(k.co) for k in read.keyframe_points])
```

- `channelbag.fcurves.ensure(data_path, index=...)` returns the existing curve or creates one; `find` returns `None` when absent.
- `action.fcurve_ensure_for_datablock(obj, "location", index=0)` does the slot, channelbag and curve in one call for an ID that already uses the action.
- `slot.identifier` is the ID-type prefix plus the name (`OBCube`). `anim.action_suitable_slots` lists slots that fit the ID; `anim.last_slot_identifier` lets Blender pick the right slot again when an action is reassigned.
- One action can animate several objects, each through its own slot. Assigning an action selects the slot whose identifier matches the ID (or `last_slot_identifier`); when none matches, `action_slot` stays `None` and nothing animates, so assign the slot explicitly.
- Bone channels use data paths such as `pose.bones["Spine"].rotation_quaternion` in the armature object's slot.

## Drivers

```python
import bpy

obj = bpy.data.objects["Cube"]
curve = obj.driver_add("rotation_euler", 2)
driver = curve.driver
driver.type = "SCRIPTED"
var = driver.variables.new()
var.name = "height"
var.type = "TRANSFORMS"
var.targets[0].id = obj
var.targets[0].transform_type = "LOC_Z"
driver.expression = "height * 0.5"
print(driver.is_valid, driver.expression)
```

- Drivers live in `obj.animation_data.drivers`, not in an action.
- An F-Curve created by `driver_add` holds two keyframes that map input to output 1:1. Leave them, or replace them with `curve.keyframe_points.clear()` if you add your own mapping.
- Scripted expressions that call Python functions run only when the user allows auto-run scripts; simple expressions (arithmetic, variables, `sin`, `min`...) run without it. Background renders started without `-y` skip unsafe expressions.

## Baking and clips for export

Constraints, drivers and IK do not export to game engines. Let the glTF exporter sample them with `export_bake_animation=True`, or bake them into keys:

```python
import bpy
from bpy_extras import anim_utils

obj = bpy.data.objects["Cube"]
lock = obj.constraints.new("COPY_LOCATION")
lock.target = bpy.data.objects["Camera"]

options = anim_utils.BakeOptions(
    only_selected=False, do_pose=False, do_object=True, do_visual_keying=True,
    do_constraint_clear=True, do_parents_clear=False, do_clean=True,
    do_location=True, do_rotation=True, do_scale=True, do_bbone=False, do_custom_props=False,
)
(baked,) = anim_utils.bake_action_objects([(obj, None)], frames=range(1, 25), bake_options=options)
print(baked.name, len(obj.constraints), obj.animation_data.action == baked)
```

`BakeOptions` has no defaults; pass every field. `do_visual_keying` records the constrained result and `do_constraint_clear` removes the constraints afterwards. Passing `None` as the action creates a new one.

glTF exports one animation per action when `export_animation_mode="ACTIONS"`, but finds only the assigned action and actions in the object's NLA tracks. Give each clip its own action with a slot for the object and keep it in a muted NLA track (see [export](export-and-game-engines.md#gltf)). Name actions after the clip the engine should see.
