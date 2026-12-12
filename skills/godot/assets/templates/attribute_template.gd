class_name AttributeTemplate
extends Node

## Numeric attribute (health, mana, stamina) clamped to [0, value_max].
##
## Attach as a child of the character, set value_max and value_start in the
## Inspector, and connect to the signals from the parent. Signals report changes
## after _ready(), not the starting value: read value_current and value_max
## when connecting.

signal attribute_changed(
	attribute_name: String,
	value_current: float,
	value_max: float,
	value_increased: bool
)
signal attribute_reached_zero(attribute_name: String)
signal attribute_reached_max(attribute_name: String)

@export var attribute_name: String = "Attribute"
@export var value_max: float = 100.0:
	set(value):
		value_max = value
		_set_value(_value, true)
@export var value_start: float = 100.0

@export var auto_regenerate: bool = false:
	set(value):
		auto_regenerate = value
		set_process(value)
## Units restored per second.
@export var regen_rate: float = 1.0
## Seconds after the last subtract() before regeneration resumes.
@export var regen_delay: float = 3.0
## Off keeps a depleted attribute at zero, as health usually is; turn on for
## mana or stamina.
@export var regenerate_from_zero: bool = false

var value_current: float:
	get:
		return _value
	set(value):
		_set_value(value, false)
var _value: float = 0.0
var _started := false
var _regen_timer: float = 0.0


func _ready() -> void:
	set_process(auto_regenerate)
	_value = clampf(value_start, 0.0, value_max)
	_started = true


func _process(delta: float) -> void:
	if is_full() or (is_depleted() and not regenerate_from_zero):
		_regen_timer = 0.0
		return
	_regen_timer += delta
	if _regen_timer >= regen_delay:
		add(regen_rate * delta)


func _set_value(value: float, max_changed: bool) -> void:
	var old_value := _value
	_value = clampf(value, 0.0, value_max)
	if not _started or (_value == old_value and not max_changed):
		return
	attribute_changed.emit(attribute_name, _value, value_max, _value > old_value)
	if _value <= 0.0 and old_value > 0.0:
		attribute_reached_zero.emit(attribute_name)
	elif _value >= value_max and _value != old_value:
		attribute_reached_max.emit(attribute_name)


func add(amount: float) -> void:
	if amount > 0.0:
		value_current += amount


func subtract(amount: float) -> void:
	if amount > 0.0:
		value_current -= amount
		_regen_timer = 0.0


func get_percentage() -> float:
	return value_current / value_max if value_max > 0.0 else 0.0


func is_depleted() -> bool:
	return value_current <= 0.0


func is_full() -> bool:
	return value_current >= value_max
