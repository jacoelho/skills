# Runtime Pitfalls

Godot 4 behaviours that cause null references, wrong positions and silent failures, with the fix for each.

## Lifecycle

| Callback | Use for |
| --- | --- |
| `_init()` | Plain field setup; exported properties still hold their script defaults and there are no children yet |
| `_enter_tree()` | Registration that must happen on every tree entry |
| `_ready()` | Resolving children and wiring signals; runs once per node |
| `_process(delta)` | Per-frame presentation |
| `_physics_process(delta)` | Movement and physics queries at the fixed physics rate |
| `_unhandled_input(event)` | Discrete gameplay input that GUI did not consume |
| `_exit_tree()` | Undoing `_enter_tree()` registrations |

Removing a node and adding it again runs `_enter_tree()` again but not `_ready()`, unless `request_ready()` was called before re-adding it. Turn off callbacks a node does not need with `set_process(false)` and `set_physics_process(false)`, and use a `Timer` or a signal for infrequent work instead of polling every frame.

## Ready order and @onready

When a branch enters the tree, `_ready()` runs bottom-up: every child's `_ready()` finishes before its parent's starts. A node's `@onready` initialisers run immediately before its own `_ready()`.

Consequences:

- A parent can use its children in `_ready()`; they are initialised. It does not need to wait a frame.
- A child cannot use its parent's `@onready` variables or anything the parent sets up in `_ready()`: they are still unset when the child's `@onready` and `_ready()` run.

Let the parent configure children from its own `_ready()`, or have the child wait for the parent. Check `is_node_ready()` first: a child added to a parent that is already ready would wait for a `ready` that never comes.

```gdscript
func _ready() -> void:
	if not get_parent().is_node_ready():
		await get_parent().ready
	camera = get_parent().camera
```

Do not call `ready.emit()` yourself. The engine emits `ready` after `_ready()` returns, so listeners run twice.

## Node references

`$"../../UI/HealthBar"` breaks when either scene is rearranged. In order of preference:

- Signals for events that flow up the tree; the UI connects to `health_changed` instead of the player finding the bar.
- An `@export var health_bar: ProgressBar` set in the Inspector. It is stored as a `NodePath` and survives renames done in the editor.
- `%HealthBar` for a node inside the same scene marked as a unique name (`unique_name_in_owner`).
- A reference passed in by the scene that instantiates both, through `configure()` or a setter, for a node in another scene. Avoid looking it up with `get_first_node_in_group()` or an absolute path: the dependency is hidden and the lookup returns `null` when the other scene is absent.

`get_node()` and `$` print an error and return `null` for a missing path; `get_node_or_null()` returns `null` silently. `node as Player` returns `null` when the node is not a `Player`.

## Signals

- A connection is active as soon as `connect()` returns; emitting right after connecting reaches the handler.
- A handler must accept the arguments the signal emits. A mismatch is reported when the signal fires (`Method expected 0 argument(s), but called with 1`), not when it is connected.
- Connections to a method of an object are removed when that object is freed, so a freed listener needs no manual `disconnect()`.
- `CONNECT_ONE_SHOT` disconnects after the first emission; use it for one-time events, not as cleanup.

## Freeing and await

`queue_free()` frees the node at the end of the frame. Until then `is_instance_valid(node)` is `true` and the node is still in the tree; check `is_queued_for_deletion()` to skip it. `free()` is immediate.

Anything can happen while a function waits on `await`. If the node running the function is freed, the function never resumes, but other objects it holds may have been freed or replaced:

```gdscript
func _show_reward(hud: Control) -> void:
	await get_tree().create_timer(1.0).timeout
	if not is_instance_valid(hud):
		return
	hud.show()
```

When a screen or session can be replaced during the wait, compare a generation counter saved before the `await` with the current one after it, so a stale continuation does nothing.

## Shared resources

`load()` and `preload()` return the cached instance, so every node that loads the same `.tres` gets the same object, and a change through one is seen by all of them for the rest of the session. Copy before changing per-instance state:

```gdscript
@export var stats: EnemyStats

func _ready() -> void:
	stats = stats.duplicate()
```

`duplicate()` is shallow: sub-resources and even `Array` and `Dictionary` properties stay shared with the original. `duplicate(true)` copies those and embedded sub-resources, but a sub-resource loaded from its own file stays shared; `duplicate_deep(Resource.DEEP_DUPLICATE_ALL)` copies those too. For a resource embedded in a scene, enabling `resource_local_to_scene` gives each instance of the scene its own copy of that resource; a sub-resource nested inside it is still shared unless it is also local to scene.

## Spawning scenes

Set the spawn transform before `add_child()`, in the parent's local space. `_enter_tree()`, `_ready()` and the physics server then see the right position from the first frame:

```gdscript
var enemy := enemy_scene.instantiate() as Node3D
enemy.position = spawn_parent.to_local(spawn_world_position)
spawn_parent.add_child(enemy)
```

Setting `global_position` before `add_child()` prints `Condition "!is_inside_tree()" is true` and the value is applied as a local position. Setting it after `add_child()` works but leaves the node at the wrong place during its `_ready()`. An instantiated scene that is never added to the tree does nothing and leaks unless freed.

## CharacterBody movement

`velocity` is a property of `CharacterBody2D`/`CharacterBody3D`; `move_and_slide()` reads it and updates it after collisions. Declaring `var velocity` inside `_physics_process()` shadows the property and the body does not move as expected.

```gdscript
func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity += get_gravity() * delta
	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity
	var input := Input.get_vector("left", "right", "forward", "back")
	var direction := (transform.basis * Vector3(input.x, 0, input.y)).normalized()
	velocity.x = direction.x * speed
	velocity.z = direction.z * speed
	move_and_slide()
```

Read movement input in `_physics_process()`; handle discrete actions such as opening a menu in `_unhandled_input()` so UI controls can consume the event first.

## Directions and transforms

- Forward is `-basis.z` (`Vector3.FORWARD` is `(0, 0, -1)`). `basis.x` is right and `basis.y` is up.
- `position += Vector3.FORWARD * speed` moves along the parent's axes, not the node's facing. Use `-transform.basis.z` for the node's own forward, or `global_transform.basis` for its world-space axes.

## Tweens

`create_tween()` on a node binds the tween to that node. Starting a new tween while one is running leaves both fighting over the property; keep a reference and kill the old one:

```gdscript
var _move_tween: Tween

func move_to(target: Vector3) -> void:
	if _move_tween:
		_move_tween.kill()
	_move_tween = create_tween()
	_move_tween.tween_property(self, "position", target, 0.3)
```

A killed tween runs no further `tween_callback()` steps and never emits `finished`, so code that does `await tween.finished` on it never resumes. Put cleanup that must happen in the code that kills the tween.

## Performance

Measure before adding pooling, threads or caching: the Debugger's Profiler and Monitors tabs in the editor, or `Performance.get_monitor(Performance.TIME_PROCESS)` in code. At 60 FPS a frame has 16.67 ms; look at spikes, not only the average.

| Symptom | First response |
| --- | --- |
| Many idle nodes in `_process` | Disable processing; drive them from a timer or event |
| Every tower scans every enemy | An `Area3D` per tower or a spatial grid |
| Many identical meshes | `MultiMeshInstance3D` |
| Repeated `load()` in gameplay | `preload()` or hold the resource |
| Frequent spawning | Pool only if profiling shows instantiation cost; reset state, timers and connections on reuse |
| Expensive generation | Compute plain data on a `WorkerThreadPool` task; build nodes on the main thread |

The active scene tree is not thread-safe: add, remove and change nodes in it only from the main thread, or with `call_deferred()`.

## Debugging

- `godot --path . --debug-collisions` shows collision shapes; `--debug-navigation` shows navigation meshes.
- While the game runs from the editor, the Remote tab of the Scene dock shows the live tree and property values.
- Godot's exit status does not reflect script errors. Read stderr for `SCRIPT ERROR` and `ERROR:` lines.
