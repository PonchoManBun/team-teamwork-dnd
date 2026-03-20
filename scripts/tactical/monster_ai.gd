class_name MonsterAI
extends RefCounted

## Simple monster AI: chase and attack.

enum ActionType { MOVE, ATTACK, END_TURN }

class AIAction:
	var type: ActionType
	var target_pos: Vector2i

	func _init(p_type: ActionType, p_pos: Vector2i = Vector2i.ZERO) -> void:
		type = p_type
		target_pos = p_pos

var pathfinder: Pathfinding
var entity_manager: EntityManager


func setup(pf: Pathfinding, em: EntityManager) -> void:
	pathfinder = pf
	entity_manager = em


func decide_action(entity: TacticalEntity, player: TacticalEntity, state: CombatState) -> AIAction:
	# If adjacent to player and can attack -> attack
	if entity.is_adjacent_to(player) and state.can_act():
		return AIAction.new(ActionType.ATTACK)

	# If can move, move toward player
	if state.can_move():
		var next_step := pathfinder.get_next_step(entity.tile_pos, player.tile_pos)
		if next_step != entity.tile_pos:
			return AIAction.new(ActionType.MOVE, next_step)

	return AIAction.new(ActionType.END_TURN)
