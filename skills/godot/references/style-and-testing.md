# Style and testing

## GDScript style

Follow the [GDScript style guide](https://docs.godotengine.org/en/4.7/tutorials/scripting/gdscript/gdscript_styleguide.html): tabs, `snake_case` files, functions and variables, `PascalCase` classes and nodes, `UPPER_SNAKE_CASE` constants and enum members, a leading underscore for private members, `_on_subject_event` for handlers. Commands are present-tense verbs, events past tense, intents `*_requested`.

Type public parameters, returns, signal arguments and collections, and use `:=` where the type is obvious. Every `class_name` is a global name across the project, so add one only for types other scripts refer to. Use `StringName` (`&"id"`) for identifiers compared often.

`assert()` runs only in debug builds and editor runs, not in release exports, so use it for programmer errors only, never for gameplay validation or with side effects. Return a result for expected rejections. Fix new warnings rather than disabling them project-wide.

## Version control

Commit `project.godot`, scripts, scenes, resources, `.uid` files, source assets with their `.import` files, and `export_presets.cfg` once it holds no secrets. Ignore `.godot/` and export output. Consider Git LFS for large binaries. Move and rename files in the FileSystem dock so references and `.uid` files follow, then run the load check. Pin the engine and addon versions used by developers, CI and exports.

## Test levels

| Level | Example |
| --- | --- |
| Unit | Damage, economy, seeded generators, phase transitions |
| Command | Accepted and rejected placement; no partial debit |
| Component | Health depletes once; invalid damage ignored |
| Scene | Instantiate a tower with injected dependencies; check wiring |
| UI | Intent payload, initial render, rejection feedback, focus |
| Scenario | Wave completion, defeat, restart and teardown |
| Physics | Contacts at speed, joint limits, layer setup |
| Visual | Real camera renders at target resolutions |
| Performance | Representative entity counts against a frame-time baseline |

Most tests should be fast checks of plain models, with fewer scene and full-game tests. Each test builds its own state, seeds randomness and frees the nodes it creates. Wait for a signal or a counted number of physics frames, not a fixed sleep.

Use the project's runner. [GUT](https://github.com/bitwes/Gut) and [GdUnit4](https://github.com/godot-gdunit-labs/gdUnit4) each list in their README which release supports which Godot version (GUT keeps a release line per minor version); check the project's engine version against that list before adding or upgrading one. Without a runner, a `SceneTree` script run with `godot --headless --path . --script` works: nodes added in its `_initialize()` get `_ready()` only after `_initialize()` returns, before the first `_process()`. Run checks that need ready nodes from `_process()` on a frame counter, and `quit(1)` on failure, since Godot's exit status ignores script errors.
