class_name InteractionTemplate
extends Node

## Interaction component: attach as a child of the interactable object and
## override _perform_interaction() in a subclass.
##
## Example subclass:
##   class_name DoorInteraction
##   extends InteractionTemplate
##
##   @export var door: Door
##
##   func _perform_interaction(_player: Node) -> void:
##       door.open()

signal was_interacted_with(player: Node)
signal interaction_enabled
signal interaction_disabled

@export var interaction_text: String = "Interact"
@export var is_enabled: bool = true
@export var single_use: bool = false


func interact(player: Node) -> bool:
	if not can_interact(player):
		return false
	_perform_interaction(player)
	was_interacted_with.emit(player)
	if single_use:
		disable()
	return true


## Override to add requirements, such as a key in the player's inventory,
## and call super.can_interact(player) first.
func can_interact(_player: Node) -> bool:
	return is_enabled


func enable() -> void:
	is_enabled = true
	interaction_enabled.emit()


func disable() -> void:
	is_enabled = false
	interaction_disabled.emit()


func _perform_interaction(_player: Node) -> void:
	pass
