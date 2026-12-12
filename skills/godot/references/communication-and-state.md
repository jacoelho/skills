# Communication and state

## Commands and results

Call a known receiver with a typed method that returns a result. Make the command an object only when it must be queued, recorded, replayed, sent over the network or produced by AI; do not allocate one per physics tick.

```gdscript
class_name BuildTowerCommand
extends RefCounted

var tower_id: StringName
var cell: Vector2i


func _init(id: StringName, target_cell: Vector2i) -> void:
	tower_id = id
	cell = target_cell
```

The handler checks every precondition before it mutates anything: for a build, phase, bounds, occupancy, unlock, funds and path. Debit and placement succeed together or neither happens. It returns the outcome to the caller and emits `tower_built` only after state is consistent; a signal is not a way to return a result.

```gdscript
enum BuildResult {
	SUCCESS,
	INVALID_PHASE,
	INVALID_POSITION,
	CELL_OCCUPIED,
	TOWER_LOCKED,
	INSUFFICIENT_FUNDS,
	PATH_BLOCKED,
}
```

Use `bool` when there is one way to fail and an enum or a result object when the caller needs the reason. Persisted commands carry stable IDs, not node references. Queries return values or copies, not the owner's mutable arrays.

## Signal names and wiring

- Intent: `build_requested(tower_id: StringName)`. A request, not proof of success.
- Committed event: `tower_built(tower_id: StringName, cell: Vector2i)`, `wave_completed(wave_number: int)`.
- State change: `currency_changed(balance: int)`; observers can query the owner for more.
- Avoid catch-all signals such as `update_everything` or `handle_action(data: Dictionary)`, and request/response over broadcast signals.
- Connect local signals in the scene file or `_ready()`; connections between features belong to the composition root or session controller. `connect()` on an existing connection fails with an error, so connect in one place.

`emit()` calls every handler before it returns, so finish the mutation before emitting and never rely on handler order. `CONNECT_DEFERRED` suits presentation that should run later, not making a mutation atomic. Freeing a publisher or listener removes its connections; removing it from the tree does not, and it keeps receiving signals while detached. Call down, signal up, coordinate across: a default, not a ban on an explicit typed dependency pointing elsewhere.

## State machines

Give a phase one owner and a guarded transition method; other code reads it and asks for transitions:

```gdscript
class_name RunPhase
extends RefCounted

signal phase_changed(previous: Phase, current: Phase)

enum Phase { PREPARING, BUILDING, RUNNING, REWARD, VICTORY, DEFEAT }

var _phase: Phase = Phase.PREPARING


func get_phase() -> Phase:
	return _phase


func transition(next: Phase) -> bool:
	var allowed := false
	match _phase:
		Phase.PREPARING:
			allowed = next == Phase.BUILDING
		Phase.BUILDING:
			allowed = next == Phase.RUNNING
		Phase.RUNNING:
			allowed = next in [Phase.REWARD, Phase.VICTORY, Phase.DEFEAT]
		Phase.REWARD:
			allowed = next in [Phase.BUILDING, Phase.VICTORY]
	if not allowed:
		return false
	var previous := _phase
	_phase = next
	phase_changed.emit(previous, _phase)
	return true
```

The table is an illustration; use the project's transitions. A refused transition returns `false` and emits nothing. Derive predicates such as `is_finished()` from the phase instead of storing flags. Keep pause outside the enum when it can coexist with any phase, and do not build an enum of every locomotion, attack and status combination.

Make each state a child node only when states have substantial per-state processing (each with its own `physics_update()`, animation and timers). The machine then forwards `_process` and `_physics_process` to the active state, switches on a signal from it, and still refuses transitions that are not allowed. An exported `State` reference survives renaming the node in the editor; a state named by a `StringName` does not.

## Definition resources

Put tunable data in a `Resource` subclass and save variants as `.tres`. Treat loaded definitions as immutable; health, cooldowns, upgrades and effective stats live in per-instance state.

```gdscript
class_name TowerDefinition
extends Resource

@export var id: StringName
@export var display_name: String
@export_range(0, 100000) var cost: int = 100
@export var damage: float = 10.0
@export var attack_interval: float = 1.0
@export var projectile_scene: PackedScene
```

Editor hints such as `@export_range` do not validate at runtime; check IDs, ranges and required scenes when loading content.

A resource can hold other resources. The effect takes a typed target and an injected random number generator, so a seeded run is reproducible:

```gdscript
class_name SpellEffect
extends Resource

enum EffectType { DAMAGE, HEAL, SLOW }

@export var effect_type: EffectType = EffectType.DAMAGE
@export var magnitude_min: float = 10.0
@export var magnitude_max: float = 10.0
@export var duration: float = 0.0


func apply(target: Combatant, rng: RandomNumberGenerator) -> void:
	var magnitude := rng.randf_range(magnitude_min, magnitude_max)
	match effect_type:
		EffectType.DAMAGE:
			target.take_damage(magnitude)
		EffectType.HEAL:
			target.heal(magnitude)
		EffectType.SLOW:
			target.apply_slow(magnitude, duration)
```

```gdscript
class_name SpellResource
extends Resource

@export var spell_id: String = ""
@export var spell_name: String = "Spell"
@export var mana_cost: float = 10.0
@export var effects: Array[SpellEffect] = []
@export var projectile_speed: float = 20.0
@export var spell_color: Color = Color.WHITE


func apply_effects(target: Combatant, rng: RandomNumberGenerator) -> void:
	for effect in effects:
		effect.apply(target, rng)
```

```gdscript
class_name ItemResource
extends Resource

@export var item_id: String = ""
@export var item_name: String = "Item"
@export var description: String = ""
@export var icon: Texture2D
@export var stackable: bool = false
@export var max_stack: int = 99
```

Enums serialize as their integer value, so `effect_type = 2` is `SLOW`. Reordering enum members silently changes the meaning of saved files; append new members at the end.

```
[gd_resource type="Resource" script_class="SpellResource" format=3]

[ext_resource type="Script" path="res://features/spells/spell_resource.gd" id="1_spell"]
[ext_resource type="Script" path="res://features/spells/spell_effect.gd" id="2_effect"]

[sub_resource type="Resource" id="Effect_damage"]
script = ExtResource("2_effect")
magnitude_min = 15.0
magnitude_max = 25.0

[sub_resource type="Resource" id="Effect_slow"]
script = ExtResource("2_effect")
effect_type = 2
magnitude_min = 50.0
magnitude_max = 50.0
duration = 3.0

[resource]
script = ExtResource("1_spell")
spell_id = "ice_bolt"
spell_name = "Ice Bolt"
mana_cost = 20.0
effects = Array[ExtResource("2_effect")]([SubResource("Effect_damage"), SubResource("Effect_slow")])
projectile_speed = 15.0
spell_color = Color(0.5, 0.7, 1, 1)
```

Properties left at their default are omitted from the file; `Effect_damage` has `effect_type` 0 by default. Starting points: [spell_resource.tres](../assets/templates/spell_resource.tres) and [item_resource.tres](../assets/templates/item_resource.tres).

`load()` returns one cached instance per path, so a definition mutated at runtime changes for every user. `resource_local_to_scene` gives each scene instance its own copy of that resource only; a nested sub-resource stays shared unless it is also local to scene. `duplicate()` shares sub-resources and arrays, and `duplicate(true)` still shares sub-resources saved in their own files. See [runtime-pitfalls.md](runtime-pitfalls.md#shared-resources).

## Saved data

Save versioned data with stable IDs, separate from definitions and derived caches, with explicit migrations between versions. Loading a `.tres` can run a script embedded in it, and `ConfigFile` text can construct objects, so read saves that players can share or edit with `JSON` and validate each field.
