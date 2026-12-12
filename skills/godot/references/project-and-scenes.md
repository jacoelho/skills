# Project and scene design

## Feature folders

A starting point, not a scaffold to create up front. Add a folder when something lives in it.

```text
res://
  project.godot
  app/              main.tscn and main.gd: composition root, navigation
  features/
    towers/         tower.tscn, tower.gd, tower_definition.gd, variants/, ui/, tests
    enemies/
    economy/
    waves/
  ui/               shared widgets and themes
  services/         settings, saves, platform
  tests/            cross-feature scenarios and fixtures
  addons/
```

`app/` wires features together; features do not depend on `app/`, and shared code does not depend on the features that use it. Add a `.gdignore` file to folders Godot should not import, such as `docs/`.

## Composition

A scene root is a facade over its children. Add behaviours as child components or plain objects rather than subclassing per combination: a tower gets targeting, attack and health components; an enemy gets a ground or flying movement component.

| Type | Use when |
| --- | --- |
| `Node` | Needs the tree: lifecycle callbacks, processing, timers |
| `Node2D`/`Node3D` | Needs a transform |
| `Control` | GUI layout, input or drawing |
| `RefCounted` | Rules, commands, models with no tree dependency |
| `Resource` | Data authored in the editor and saved as `.tres` |
| `PackedScene` | A reusable node assembly |

### Components as child nodes

Give an object a capability with a child node and a script, and pass it to the parent through a typed `@export`. [attribute_template.gd](../assets/templates/attribute_template.gd) is a health, mana or stamina component; [interaction_template.gd](../assets/templates/interaction_template.gd) is a base for pickups, doors and switches.

```gdscript
class_name BaseEnemy
extends CharacterBody3D

@export var health: AttributeTemplate


func _ready() -> void:
	health.attribute_reached_zero.connect(_on_health_reached_zero)


func _on_health_reached_zero(_attribute_name: String) -> void:
	queue_free()
```

```gdscript
class_name Combatant
extends Node

signal slowed(percent: float, duration: float)

@export var health: AttributeTemplate


func take_damage(amount: float) -> void:
	health.subtract(amount)


func heal(amount: float) -> void:
	health.add(amount)


func apply_slow(percent: float, duration: float) -> void:
	slowed.emit(percent, duration)
```

```gdscript
class_name Hurtbox
extends Area3D

@export var combatant: Combatant
```

`Combatant` is the typed receiver that spells and damage zones call ([communication-and-state.md](communication-and-state.md#definition-resources), [physics.md](physics.md#body-types)); `Hurtbox` lets physics queries find it. Scene wiring, where an exported node reference is stored as a `NodePath` listed in `node_paths`:

```
[gd_scene format=3]

[ext_resource type="Script" path="res://features/enemies/base_enemy.gd" id="1_enemy"]
[ext_resource type="Script" path="res://features/combat/attribute_template.gd" id="2_attr"]
[ext_resource type="Script" path="res://features/combat/combatant.gd" id="3_combatant"]
[ext_resource type="Script" path="res://features/combat/hurtbox.gd" id="4_hurtbox"]

[sub_resource type="SphereShape3D" id="SphereShape3D_hurtbox"]

[node name="Enemy" type="CharacterBody3D" node_paths=PackedStringArray("health")]
script = ExtResource("1_enemy")
health = NodePath("Health")

[node name="Health" type="Node" parent="."]
script = ExtResource("2_attr")
attribute_name = "Health"
value_max = 50.0
value_start = 50.0

[node name="Combatant" type="Node" parent="." node_paths=PackedStringArray("health")]
script = ExtResource("3_combatant")
health = NodePath("../Health")

[node name="Hurtbox" type="Area3D" parent="." node_paths=PackedStringArray("combatant")]
collision_layer = 4
collision_mask = 0
script = ExtResource("4_hurtbox")
combatant = NodePath("../Combatant")

[node name="CollisionShape3D" type="CollisionShape3D" parent="Hurtbox"]
shape = SubResource("SphereShape3D_hurtbox")
```

A connected method must accept the arguments the signal emits: connecting `attribute_reached_zero(attribute_name)` to a method with no parameters fails when the signal fires, not when it is connected.

### Plain models

Rules that need no tree callbacks fit a `RefCounted`, which tests can construct without a scene. A node can wrap the model to connect it to physics and visuals:

```gdscript
class_name HealthModel
extends RefCounted

signal health_changed(current: int, maximum: int)
signal depleted

var _maximum: int
var _current: int


func _init(maximum: int) -> void:
	_maximum = maxi(1, maximum)
	_current = _maximum


func get_health() -> int:
	return _current


func apply_damage(amount: int) -> void:
	if amount <= 0 or _current == 0:
		return
	_current = maxi(0, _current - amount)
	health_changed.emit(_current, _maximum)
	if _current == 0:
		depleted.emit()
```

Handlers run inside `apply_damage()`; a handler that calls back into the model sees the new value but runs before the method returns. Guard or queue re-entrant calls when an operation has several steps.

## Scene boundaries and injection

- The root script is the API. Other scenes call it and connect its signals, never `$Child/Grandchild` inside it.
- A scene configured from outside exports typed references (`@export var health: AttributeTemplate`) or offers `configure()`. For an instantiated scene whose `_ready()` needs a dependency, call `configure()` before `add_child()`.
- `%UniqueName` resolves only inside the scene that owns the node; from an instancing scene, `get_node_or_null("%Inner")` returns `null`.
- `Node.owner` is the scene a node is saved with, not its parent or its gameplay owner. Set it on nodes added in `@tool` code that must be saved.
- Groups suit categorising and bulk operations (`call_group`), not resolving a required dependency.

## Lifetimes and autoloads

The app root owns services that outlive a game; a game session owns the world, player, economy, enemies, session UI and their coordinators. Freeing the session node frees all of that and the signal connections to it. A long-lived service that stores a session object keeps it alive and points at freed nodes after a restart; pass session objects to it per call or clear them on session end.

Autoloads fit settings, saves, platform integration, scene navigation and persistent music. A scoped event hub owned by a session, with known publishers and subscribers, is acceptable; a global bus that every feature emits into is not the default.
