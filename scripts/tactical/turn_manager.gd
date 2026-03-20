class_name TurnManager
extends RefCounted

## Tracks turns and movement in tactical mode.

signal turn_started(turn_number: int)
signal turn_ended(turn_number: int)

var current_turn: int = 0
var movement_remaining: float = 0.0
var max_movement: float = 6.0  # 30ft / 5ft per tile


func start_turn(character_data: CharacterData = null) -> void:
	current_turn += 1
	if character_data:
		max_movement = float(character_data.get_movement_tiles())
		var speed := RulesEngine.apply_condition_speed_modifiers(
			character_data, character_data.speed_feet
		)
		@warning_ignore("integer_division")
		movement_remaining = float(speed / 5)
	else:
		movement_remaining = max_movement
	turn_started.emit(current_turn)


func spend_movement(cost: float) -> bool:
	if cost <= movement_remaining + 0.01:  # Small epsilon for float comparison
		movement_remaining -= cost
		if movement_remaining < 0:
			movement_remaining = 0
		return true
	return false


func has_movement() -> bool:
	return movement_remaining > 0.5  # At least half a tile


func end_player_turn() -> void:
	turn_ended.emit(current_turn)


func reset() -> void:
	current_turn = 0
	movement_remaining = 0.0
