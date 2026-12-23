---
name: godot
description: Godot 4.x game development - GDScript, scenes (.tscn), resources (.tres), scene and feature design, signals and state, UI and input, physics queries, assets, and headless checks with the godot CLI, gdfmt and godot-linter. Use when the workspace has a project.godot, or when asked to create, edit, debug, design or review Godot scripts, scenes or resources. Not for Godot 3.x projects, whose file format and APIs differ.
argument-hint: "[task | scene, resource or script path]"
---

# Godot

## Design rules

- Group by feature: `features/towers/` holds `tower.tscn`, `tower.gd`, its resources and tests, not global `scenes/` and `scripts/` folders.
- A scene's root script is its public API. Callers do not reach into another scene's child paths, `get_parent().get_parent()` or `/root/...`.
- Inject dependencies through typed `@export` node or resource references, or a typed `configure()` called before `add_child()`. Use `$Child` and `%UniqueName` only inside the scene that owns the node.
- Give contracts types. A typed parameter (`target: Combatant`) replaces `has_method("take_damage")` and `call("name")`; a typed `Array` or a `Resource` class replaces a public `Dictionary` of loose keys.
- Model a mode that excludes others (run phase, menu screen) as an `enum` with one owner and a guarded `transition()`, not a set of `is_running`/`is_building` flags. Keep independent dimensions (pause, status effects) separate.
- Polling `Input` ignores event consumption. Gate polled gameplay input yourself while a menu, pause or text field is open.
- Leave `.godot/` alone and keep `uid` values and `.uid` files when moving or editing resources.

## Communication

| Need | Default |
| --- | --- |
| Make a known receiver act | Typed method call that returns a result |
| Child or UI asks for something without knowing who handles it | Local `*_requested` signal; the parent or controller turns it into a call |
| Announce a change | Past-tense signal (`tower_built`, `wave_completed`) emitted after state is consistent |
| Read state | Query the owner; queries do not mutate |
| Coordinate siblings | Their common parent, or a coordinator injected into both |
| App-wide service (settings, saves, platform) | Autoload, only for state that outlives a game session |
| Event fan-out | Signals on the owner; no global signal bus by default |
| Data such as spells, towers, items | `Resource` definitions treated as immutable; runtime state in separate objects |
| Player, economy, enemies, current level | Session-scoped nodes freed with the session, not autoloads |
| UI action | UI emits intent; gameplay validates again even when the button was disabled |

Review questions for a Godot change: can the scene be instantiated alone with its dependencies injected? Does anything mutate a shared `.tres` at runtime? Does each signal handler survive its publisher or listener being freed? Can a UI path and an input path trigger the same command twice?

## Scene and resource files

`.tscn` and `.tres` are serialized Variant text, not GDScript. `preload()`, `var`, `const` and `func` in them are parse errors that stop the whole file from loading; use `ExtResource("id")` and `SubResource("id")`, declared before use. Godot 4.7 writes headers like `[gd_scene format=3]` and `unique_id=` on nodes, and no `load_steps`. Keep existing `uid` and `unique_id` values and do not invent new ones; a hand-written `ext_resource` without `uid` loads from its `path`.

Arrays are written in the form of the property's declared type: `Array[int]([1, 2])`, `Array[ExtResource("2_effect")]([...])` for an array of a script class, plain `[...]` for an untyped `Array`.

Read [file-formats.md](references/file-formats.md) before writing or editing `.tscn` or `.tres` by hand, especially for instanced scenes and their child overrides.

## Verify changes

After editing `.gd` files, format only the files the task changed, so `addons/` and untouched scripts stay as they are:

```bash
gdfmt -w features/player/player.gd features/enemies/base_enemy.gd
gdfmt -d features/player/player.gd features/enemies/base_enemy.gd
godot-linter -root /abs/path/to/project .
```

After editing `.tscn` or `.tres`, run `godot-linter` the same way. `gdfmt -d` shows differences without writing and exits 1 when files would change. `gdfmt -l` lists those files but exits 0, and `gdfmt` without a flag prints the result and leaves the file unchanged. `gdfmt` exits 2 on a file it cannot read, format or write. If it is missing, `go install github.com/jacoelho/gdfmt@latest` installs it. `godot-linter` exits 1 on error diagnostics, 2 when it cannot run, and `-json` gives machine-readable output. Some of its warnings are noise on valid files: `node ... has neither type nor instance` on instance override sections (but only once `load_check.gd` passes, since it fails when the overridden node does not exist in the instanced scene), `uses untyped array` on properties declared as plain `Array`, and `missing uid in scene header` on files saved outside the editor.

The linter does not load anything, so finish with Godot itself. Check `godot --version` against the project's `config/features` first. [load_check.gd](scripts/load_check.gd) loads each path, instantiates scenes, and fails when Godot reports any error while doing so: scripts that do not compile, including built-in scripts and scripts in sub-resources or instanced scenes, and missing files. It does not add scenes to the tree, so errors in `_ready()` or later need a run. It exits 1 on any failure and 2 when given no paths:

```bash
godot --headless --path . --import
godot --headless --path . --script ${CLAUDE_SKILL_DIR}/scripts/load_check.gd -- res://features/levels/forest.tscn res://features/spells/ice_bolt.tres res://features/player/player.gd
```

Run `--import` first when scripts added or renamed a `class_name` or assets changed: headless runs read the global class cache, and other scripts fail with `Could not find type` until it is refreshed. `--editor --import` does the same thing; `--import` already starts the editor.

Then run the project's own test runner, if it has one, with its documented arguments. A clean import or load check is not test coverage.

## Godot CLI

Run from the project root. These forms terminate:

| Purpose | Command |
| --- | --- |
| Import assets and refresh the class cache | `godot --headless --path . --import` |
| Parse one script | `godot --headless --path . --check-only --script res://features/player/player.gd` |
| Run the main scene for N frames | `godot --headless --path . --quit-after 120` |
| Run one scene for N frames | `godot --headless --path . --quit-after 120 res://features/levels/forest.tscn` |
| Run a `SceneTree` script | `godot --headless --path . --script res://tools/task.gd` |

`godot --headless --path .` without `--quit` or `--quit-after` runs the main scene until killed. Godot exits 0 even after script errors, including `--check-only` parse errors, so read the output for `SCRIPT ERROR` and `ERROR:` lines; `load_check.gd` is the check with a meaningful exit status. `--debug-collisions` and `--debug-navigation` draw shapes and navigation meshes in a windowed run.

## References

Read the one the task needs:

- [project-and-scenes.md](references/project-and-scenes.md): feature folders, components as child nodes, plain `RefCounted` models, injection, autoloads and session lifetime. Read when adding a feature, a component or a dependency between scenes.
- [communication-and-state.md](references/communication-and-state.md): commands with typed results, signal naming, enum state machines, definition resources and their `.tres` form. Read when adding a game system, a state machine or data files.
- [ui-and-input.md](references/ui-and-input.md): intent signals from UI, rendering from the model, containers, focus and input routing. Read for HUDs, menus and input bugs.
- [runtime-pitfalls.md](references/runtime-pitfalls.md): lifecycle and `_ready` order, `queue_free` and `await`, node references, signals, shared resources, spawning, `CharacterBody` movement, transforms, tweens, performance. Read when debugging nulls, wrong positions, double-fired signals, state leaking between instances or frame time.
- [physics.md](references/physics.md): raycasts, shape queries, collision layers and masks, body types, areas, which code owns simulation and determinism. Read for collision, detection or movement bugs.
- [assets.md](references/assets.md): imported models, collision geometry, markers and visual review. Read when integrating art or building modular scenes.
- [style-and-testing.md](references/style-and-testing.md): GDScript style, version control, test levels and runners. Read when writing tests or setting up a repository.
- [sources.md](references/sources.md): Godot 4.7 documentation pages behind these rules.

Templates in `assets/templates/`: `attribute_template.gd` (health, mana), `interaction_template.gd` (pickups, doors), `spell_resource.tres` and `item_resource.tres` (resource data; their scripts are in communication-and-state.md).
