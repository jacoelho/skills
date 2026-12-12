# Godot 4 Physics

Queries, collision layers and body types for 3D. The 2D API mirrors it with `2D` class names (`PhysicsRayQueryParameters2D`, `get_world_2d()`, `Area2D`).

## Raycasts

The parameter class is `PhysicsRayQueryParameters3D`; there is no `PhysicsRayQuery3D`. The examples in this section exclude the caster with `get_rid()`, so their script must extend a `CollisionObject3D` such as `CharacterBody3D` or `Area3D`; from any other node, pass the caster's RID in.

```gdscript
func _physics_process(_delta: float) -> void:
	var space_state := get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(from, to)
	query.exclude = [get_rid()]
	query.collision_mask = 0b0011  # layers 1 and 2
	var result := space_state.intersect_ray(query)
	if result:
		var collider: Object = result.collider
		var point: Vector3 = result.position
		var normal: Vector3 = result.normal
```

- Run queries from `_physics_process()`, when the space state matches the physics step.
- `from` and `to` are global coordinates.
- `intersect_ray()` returns an empty dictionary on a miss; check it before reading `collider`.
- `exclude` is an `Array[RID]`. Pass `get_rid()` of the bodies to skip, usually the caster, whose shapes otherwise block rays that pass through them. A ray that starts inside a shape does not hit that shape unless `hit_from_inside = true`.
- `create()` defaults `collision_mask` to all layers. A mask of 0 hits nothing.
- Areas are skipped unless `collide_with_areas = true`.

Camera ray for first-person interaction:

```gdscript
var camera := get_viewport().get_camera_3d()
var from := camera.global_position
var to := from - camera.global_transform.basis.z * reach
```

Line of sight:

```gdscript
func has_line_of_sight(target: CollisionObject3D) -> bool:
	var query := PhysicsRayQueryParameters3D.create(global_position, target.global_position)
	query.exclude = [get_rid(), target.get_rid()]
	return get_world_3d().direct_space_state.intersect_ray(query).is_empty()
```

Cone of rays (field of view):

```gdscript
func detect_in_cone(angle_degrees: float, max_distance: float, rays: int = 5) -> Array[Object]:
	var space_state := get_world_3d().direct_space_state
	var forward := -global_transform.basis.z
	var detected: Array[Object] = []
	for i in rays:
		var t := float(i) / (rays - 1) if rays > 1 else 0.5
		var angle := lerpf(-angle_degrees / 2.0, angle_degrees / 2.0, t)
		var direction := forward.rotated(Vector3.UP, deg_to_rad(angle))
		var query := PhysicsRayQueryParameters3D.create(
			global_position, global_position + direction * max_distance
		)
		query.exclude = [get_rid()]
		var result := space_state.intersect_ray(query)
		if result:
			detected.append(result.collider)
	return detected
```

Avoid naming a parameter `range`: it shadows the built-in `range()` used in loops.

## Shape queries

```gdscript
var sphere := SphereShape3D.new()
sphere.radius = radius
var query := PhysicsShapeQueryParameters3D.new()
query.shape = sphere
query.transform = Transform3D(Basis(), global_position)
query.collide_with_areas = true
query.collide_with_bodies = false
query.collision_mask = 0b0100  # layer 3
for hit in get_world_3d().direct_space_state.intersect_shape(query):
	var hurtbox := hit.collider as Hurtbox
	if hurtbox:
		hurtbox.combatant.take_damage(damage)
```

`Hurtbox` and `Combatant` are the typed components from [project-and-scenes.md](project-and-scenes.md#components-as-child-nodes); the cast replaces a `has_method()` check.

`intersect_shape(query, max_results = 32)` returns at most `max_results` hits; raise it for large areas or the extra overlaps are silently dropped.

## Collision layers and masks

- `collision_layer`: the layers this object is on. `collision_mask`: the layers it detects or collides with.
- Layer N is bit N-1: layer 1 is `0b1`, layer 3 is `0b100`. `set_collision_layer_value(3, true)` and `set_collision_mask_value(3, true)` take the 1-based layer number and avoid bit arithmetic.
- Name layers in Project Settings (Layer Names > 3D Physics) so the Inspector shows names instead of numbers.

Typical setup, with layer 1 world, 2 player, 3 enemies, 4 projectiles, 5 interactables:

| Object | Layer | Mask |
| --- | --- | --- |
| Player | 2 | 1, 3 |
| Enemy projectile | 4 | 1, 2 |
| Interaction ray | none | 5 |
| Pickup area on the player | none | 5 |

Print bits while debugging: `print(String.num_int64(collision_mask, 2))`.

## Body types

- `StaticBody3D`: does not move by physics (walls, floors). For platforms moved from code or animation, use `AnimatableBody3D`, which pushes bodies standing on it.
- `CharacterBody3D`: moved by code through `velocity` and `move_and_slide()`; for players and NPCs.
- `RigidBody3D`: moved by the physics engine (gravity, forces, impulses); for crates and debris. Change its motion with forces or in `_integrate_forces()`, not by setting `position` every frame.
- `Area3D`: detects overlaps without blocking movement; for triggers, pickups and damage zones.

Damage zone that finds hurtboxes on layer 3:

```gdscript
extends Area3D

@export var damage_per_second: float = 10.0

var _hurtboxes: Array[Hurtbox] = []


func _ready() -> void:
	collision_mask = 0b0100
	area_entered.connect(_on_area_entered)
	area_exited.connect(_on_area_exited)


func _on_area_entered(area: Area3D) -> void:
	if area is Hurtbox:
		_hurtboxes.append(area)


func _on_area_exited(area: Area3D) -> void:
	if area is Hurtbox:
		_hurtboxes.erase(area)


func _physics_process(delta: float) -> void:
	for hurtbox in _hurtboxes:
		hurtbox.combatant.take_damage(damage_per_second * delta)
```

`body_entered` reports physics bodies; `area_entered` reports other areas. An area only reports objects whose `collision_layer` intersects its `collision_mask`, and `monitoring` must be on.

## Simulation ownership

Decide per system whether the physics engine or plain code owns the outcome. In a tower defence game, plain models own economy, waves, targeting and damage, and scenes adapt them to world objects. In a pinball game, physics owns the ball and flippers, and a scoring model turns contacts into events with a rule for repeated contacts. Keep one clock per simulation rather than timers duplicated in UI and gameplay.

Godot physics is not deterministic across platforms or engine versions. For reproducible non-physics rules, inject a seeded `RandomNumberGenerator` instead of the global `randf()`, advance by explicit ticks, iterate in a stable order, and record the seed and the ordered commands. Physical replays need recorded state.

## Debugging

Run with `godot --path . --debug-collisions`, or enable Debug > Visible Collision Shapes in the editor, to draw shapes and rays at runtime.
