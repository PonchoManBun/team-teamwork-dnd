class_name CombatManager
extends RefCounted

## Orchestrates D&D 5e combat. Manages initiative, turns, attack resolution.

signal combat_started()
signal combat_ended(player_won: bool)
signal turn_changed(entity: TacticalEntity)
signal message(text: String, level: int)  # level maps to CombatLog.Level

var entity_manager: EntityManager
var turn_manager: TurnManager
var tactical_controller: TacticalController
var combat_log: CombatLog
var initiative_panel: InitiativePanel
var action_hotbar: ActionHotbar

var combatants: Array[CombatState] = []
var active_index: int = 0
var in_combat: bool = false
var round_number: int = 0
var awaiting_attack_dir: bool = false

# Monster AI
var monster_ai: MonsterAI
var pathfinder: Pathfinding


func setup(em: EntityManager, tm: TurnManager, tc: TacticalController, wd: WorldData) -> void:
	entity_manager = em
	turn_manager = tm
	tactical_controller = tc
	monster_ai = MonsterAI.new()
	pathfinder = Pathfinding.new()
	pathfinder.setup(wd, em)
	monster_ai.setup(pathfinder, em)


func start_combat(enemies: Array[TacticalEntity]) -> void:
	combatants.clear()
	in_combat = true
	round_number = 0
	tactical_controller.in_combat = true

	# Add player
	var player := entity_manager.player_entity
	if player:
		var state := CombatState.new(player)
		state.initiative = RulesEngine.initiative_roll(player.character_data)
		combatants.append(state)

	# Add enemies
	for enemy in enemies:
		var state := CombatState.new(enemy)
		state.initiative = RulesEngine.initiative_roll(enemy.character_data)
		combatants.append(state)

	# Sort by initiative (highest first)
	combatants.sort_custom(func(a: CombatState, b: CombatState) -> bool:
		return a.initiative > b.initiative
	)

	_log("Combat begins! %d combatants." % combatants.size(), CombatLog.Level.NORMAL)
	for state in combatants:
		_log("  %s: Initiative %d" % [state.entity.get_display_name(), state.initiative], CombatLog.Level.NORMAL)

	combat_started.emit()
	_start_next_round()


func _start_next_round() -> void:
	round_number += 1
	_log("--- Round %d ---" % round_number, CombatLog.Level.GOOD)

	for state in combatants:
		state.reset_turn()

	active_index = 0
	_start_current_turn()


func _start_current_turn() -> void:
	if not in_combat:
		return

	# Clean up dead combatants
	_remove_dead()
	if _check_combat_end():
		return

	if active_index >= combatants.size():
		_start_next_round()
		return

	var state := combatants[active_index]
	var entity: TacticalEntity = state.entity

	_log("%s's turn." % entity.get_display_name(), CombatLog.Level.NORMAL)
	turn_changed.emit(entity)

	if initiative_panel:
		initiative_panel.update_initiative(combatants, active_index)

	if entity.is_player:
		# Player's turn — set up turn manager and wait for input
		turn_manager.movement_remaining = float(state.movement_remaining)
		if action_hotbar:
			action_hotbar.visible = true
	else:
		# Monster turn — run AI with delay
		_run_monster_turn(state)


func _run_monster_turn(state: CombatState) -> void:
	var entity: TacticalEntity = state.entity
	var player := entity_manager.player_entity
	if not player:
		_advance_turn()
		return

	# Simple AI loop: move then attack if possible
	var actions_taken := 0
	while not state.is_turn_exhausted() and actions_taken < 10:
		actions_taken += 1
		var action := monster_ai.decide_action(entity, player, state)

		match action.type:
			MonsterAI.ActionType.MOVE:
				if state.use_movement(1):
					entity_manager.move_entity(entity, action.target_pos)
					_log("%s moves to %s." % [entity.get_display_name(), action.target_pos], CombatLog.Level.NORMAL)
			MonsterAI.ActionType.ATTACK:
				if state.use_action():
					_resolve_melee_attack(entity, player)
			MonsterAI.ActionType.END_TURN:
				break

	state.has_taken_turn = true
	_advance_turn()


func _resolve_melee_attack(attacker: TacticalEntity, target: TacticalEntity) -> void:
	if not attacker.character_data or not target.character_data:
		return

	var advantage := RulesEngine.has_advantage_against(target.character_data)
	var disadvantage := RulesEngine.has_disadvantage_from_conditions(attacker.character_data)

	var result := RulesEngine.resolve_attack(
		attacker.character_data,
		target.character_data.base_ac,
		attacker.weapon_dice,
		attacker.weapon_sides,
		attacker.weapon_damage_type,
		attacker.weapon_ability,
		true,  # proficient
		advantage,
		disadvantage
	)

	_log("%s attacks %s: %s" % [
		attacker.get_display_name(), target.get_display_name(), result.attack_description],
		CombatLog.Level.NORMAL)

	if result.hit:
		target.take_damage(result.damage)
		_log("  Damage: %s (HP: %d/%d)" % [
			result.damage_description, target.character_data.current_hp, target.character_data.max_hp],
			CombatLog.Level.BAD if target.is_player else CombatLog.Level.GREAT)

		# Play hit animation
		var target_spr := entity_manager.get_sprite(target)
		if target_spr:
			target_spr.play_hit()

		# Check death
		if not target.is_alive():
			_log("%s is defeated!" % target.get_display_name(),
				CombatLog.Level.TERRIBLE if target.is_player else CombatLog.Level.GREAT)
			entity_manager.remove_entity(target)
	else:
		_log("  Miss!", CombatLog.Level.GOOD if target.is_player else CombatLog.Level.BAD)


func _advance_turn() -> void:
	active_index += 1
	if active_index >= combatants.size():
		_start_next_round()
	else:
		_start_current_turn()


func _remove_dead() -> void:
	combatants = combatants.filter(func(state: CombatState) -> bool:
		return state.entity and state.entity.is_alive()
	)


func _check_combat_end() -> bool:
	var player_alive := false
	var enemies_alive := false
	for state in combatants:
		if state.entity.is_player and state.entity.is_alive():
			player_alive = true
		elif state.entity.faction == TacticalEntity.Faction.ENEMY and state.entity.is_alive():
			enemies_alive = true

	if not player_alive:
		_end_combat(false)
		return true
	if not enemies_alive:
		_end_combat(true)
		return true
	return false


func _end_combat(player_won: bool) -> void:
	in_combat = false
	tactical_controller.in_combat = false

	if player_won:
		# Award XP
		var total_xp := 0
		for slug: String in MonsterTemplates.TEMPLATES:
			total_xp += MonsterTemplates.get_xp(slug)
		# Simple: give flat XP per combat
		total_xp = 50 * round_number
		var player := entity_manager.player_entity
		if player and player.character_data:
			var leveled := player.character_data.add_xp(total_xp)
			_log("Combat won! +%d XP" % total_xp, CombatLog.Level.GREAT)
			if leveled:
				_log("LEVEL UP! Now level %d!" % player.character_data.level, CombatLog.Level.GREAT)
	else:
		_log("You have been defeated...", CombatLog.Level.TERRIBLE)

	if action_hotbar:
		action_hotbar.visible = false
	combatants.clear()
	combat_ended.emit(player_won)


# --- Player Combat Actions (called from TacticalController) ---

func player_attack_prompt() -> void:
	if not in_combat:
		return
	var state := _get_player_state()
	if not state or not state.can_act():
		_log("No action available!", CombatLog.Level.BAD)
		return

	# Find adjacent enemies
	var player := entity_manager.player_entity
	if not player:
		return

	var adjacent_enemies: Array[TacticalEntity] = []
	for entity in entity_manager.entities:
		if entity.faction == TacticalEntity.Faction.ENEMY and entity.is_alive() and player.is_adjacent_to(entity):
			adjacent_enemies.append(entity)

	if adjacent_enemies.size() == 0:
		_log("No enemies in melee range!", CombatLog.Level.BAD)
		return

	# Attack first adjacent enemy
	state.use_action()
	_resolve_melee_attack(player, adjacent_enemies[0])
	_check_combat_end()


func player_second_wind() -> void:
	var state := _get_player_state()
	if not state or not state.can_bonus_act():
		_log("No bonus action available!", CombatLog.Level.BAD)
		return
	var cd := state.character_data
	if not cd or not cd.has_feature("Second Wind"):
		_log("Second Wind not available!", CombatLog.Level.BAD)
		return

	state.use_bonus_action()
	var heal_amount := Dice.roll(1, 10) + cd.level
	var old_hp := cd.current_hp
	cd.current_hp = mini(cd.max_hp, cd.current_hp + heal_amount)
	var actual_heal := cd.current_hp - old_hp
	_log("Second Wind! Healed %d HP (%d/%d)" % [actual_heal, cd.current_hp, cd.max_hp], CombatLog.Level.GREAT)


func player_action_surge() -> void:
	var state := _get_player_state()
	if not state:
		return
	if RulesEngine.apply_action_surge(state):
		_log("Action Surge! Extra action granted.", CombatLog.Level.GREAT)
	else:
		_log("Action Surge not available!", CombatLog.Level.BAD)


func player_dash() -> void:
	var state := _get_player_state()
	if not state or not state.can_act():
		_log("No action available!", CombatLog.Level.BAD)
		return
	state.use_action()
	var extra := state.character_data.get_movement_tiles() if state.character_data else 6
	state.movement_remaining += extra
	turn_manager.movement_remaining += float(extra)
	_log("Dash! +%d tiles movement." % extra, CombatLog.Level.GOOD)


func player_dodge() -> void:
	var state := _get_player_state()
	if not state or not state.can_act():
		_log("No action available!", CombatLog.Level.BAD)
		return
	state.use_action()
	_log("Dodging! Attacks against you have disadvantage until your next turn.", CombatLog.Level.GOOD)


func end_player_turn() -> void:
	var state := _get_player_state()
	if state:
		state.has_taken_turn = true
	if action_hotbar:
		action_hotbar.visible = false
	_advance_turn()


func _get_player_state() -> CombatState:
	for state in combatants:
		if state.entity and state.entity.is_player:
			return state
	return null


func _log(text: String, level: CombatLog.Level = CombatLog.Level.NORMAL) -> void:
	print("[Combat] " + text)
	if combat_log:
		combat_log.add_message(text, level)
	message.emit(text, level)
