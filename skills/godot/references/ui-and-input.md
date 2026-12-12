# UI and input

## Intent in, state out

Input, UI and AI produce intent; a controller turns it into a command; the owning model validates and commits; committed events update presentation.

UI does not own economy, score, inventory, placement or phase. It owns focus, hover, animation and the selected tab. A selection that affects rules has a gameplay owner.

```gdscript
class_name BuildTowerButton
extends Button

signal build_requested(tower_id: StringName)

@export var tower_id: StringName


func _ready() -> void:
	pressed.connect(_on_pressed)


func _on_pressed() -> void:
	build_requested.emit(tower_id)
```

The session controller connects `build_requested`, enters placement mode or submits the command, and shows the rejection reason the handler returns. Model events update the HUD, audio and effects. A disabled button is a convenience, not validation, and keyboard shortcuts and AI call the same gameplay method.

## Rendering state

Give a HUD the model, connect its signals, and render the current state immediately instead of waiting for the next event. When rebinding to another model, disconnect the old one first. When a control changes both from the player and from code, set it from code with `set_value_no_signal()` (`Range`) or `set_pressed_no_signal()` (`BaseButton`) so a refresh does not emit a new intent.

For screens with lists or derived values, a feature-scoped presenter turns model data into display values. It keeps no mutable gameplay state of its own, selects by stable ID, and formats and localises text.

## Controls and layout

- Lay out with `Container` nodes and size flags rather than positioning every child; set minimum sizes and anchors deliberately.
- Share a `Theme` and its type variations instead of per-widget overrides.
- Put overlays that ignore the world camera under a `CanvasLayer`. For markers over 3D objects, convert with `Camera3D.unproject_position()`.
- Set an initial focus with `grab_focus()` and focus neighbours for keyboard and gamepad. Do not carry meaning by colour alone.
- Set `mouse_filter` to `MOUSE_FILTER_IGNORE` on decorative controls so they do not block clicks under them.

## Input routing

Use InputMap actions, not hardcoded keys. Handle discrete gameplay actions in `_unhandled_input(event)` so GUI controls see the event first and can consume it; custom controls use `_gui_input()`. Poll `Input.is_action_pressed()` in `_physics_process()` only for continuous input such as movement. Polling ignores consumption: an action stays pressed for `Input` even after a control called `set_input_as_handled()`, so check for an open modal, pause or focused text field before acting on it. Do not bind the same command to both a button and a global shortcut handler that fire together.

Pause and menu policy belongs to the session or navigation controller. `get_tree().paused = true` stops nodes with the default `process_mode`; give the pause menu `PROCESS_MODE_WHEN_PAUSED` or `PROCESS_MODE_ALWAYS` so it keeps processing and receiving input. Restore focus when an overlay closes.

## Review questions

- Can the action be invoked without building the UI scene?
- Does the screen render correctly when opened mid-run or reopened?
- Does a rejected action show feedback without success effects?
- Is the model unchanged by opening, rendering or closing the screen?
