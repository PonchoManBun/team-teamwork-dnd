class_name TacticalController
extends RefCounted

## Master controller for tactical mode.
## Handles player movement, hex entry/exit, and routes to combat.

signal player_moved(tile_pos: Vector2i)
signal hazard_triggered(tile_pos: Vector2i, hazard: String)

var active: bool = false
var entity_manager: EntityManager
var turn_manager: TurnManager
var combat_manager  # Set externally when combat system is ready
var world_data: WorldData
var static_map: StaticMap  # For pre-built maps (town, dungeon)
var use_static_map: bool = false
var player_character: CharacterData
var current_hex: Vector2i = Vector2i(-1, -1)
var in_combat: bool = false


func setup(em: EntityManager, tm: TurnManager, wd: WorldData) -> void:
	entity_manager = em
	turn_manager = tm
	world_data = wd


func activate(hex_coord: Vector2i, char_data: CharacterData) -> void:
	active = true
	use_static_map = false
	current_hex = hex_coord
	player_character = char_data

	# Compute spawn tile from hex center pixel position
	var hex_pixel := HexUtils.hex_to_pixel(hex_coord.x, hex_coord.y)
	var tile_x := int(hex_pixel.x / WorldConstants.TILE_WIDTH)
	var tile_y := int(hex_pixel.y / WorldConstants.TILE_HEIGHT)
	var spawn_pos := Vector2i(tile_x, tile_y)

	# Find a traversable tile near the center
	spawn_pos = _find_traversable_near(spawn_pos)

	entity_manager.spawn_player(char_data, spawn_pos)
	turn_manager.start_turn(char_data)

	print("[Tactical] Player spawned at tile %s in hex %s" % [spawn_pos, hex_coord])


func activate_static(p_static_map: StaticMap, char_data: CharacterData, spawn_override: Vector2i = Vector2i(-1, -1)) -> void:
	active = true
	use_static_map = true
	static_map = p_static_map
	player_character = char_data

	var spawn_pos := spawn_override if spawn_override.x >= 0 else static_map.player_spawn

	# Compute world-space tile position from the static map's local tile + offset
	var map_offset := static_map.position
	var world_tile_x := int(map_offset.x / WorldConstants.TILE_WIDTH) + spawn_pos.x
	var world_tile_y := int(map_offset.y / WorldConstants.TILE_HEIGHT) + spawn_pos.y
	var world_spawn := Vector2i(world_tile_x, world_tile_y)

	entity_manager.spawn_player(char_data, world_spawn)
	turn_manager.start_turn(char_data)

	print("[Tactical] Player spawned at tile %s (local %s) on map '%s'" % [world_spawn, spawn_pos, static_map.map_name])


func deactivate() -> void:
	active = false
	in_combat = false
	use_static_map = false
	static_map = null
	entity_manager.clear_all()
	turn_manager.reset()
	current_hex = Vector2i(-1, -1)


func handle_input(event: InputEvent) -> void:
	if not active:
		return
	if not event is InputEventKey:
		return
	if not event.is_pressed() or event.is_echo():
		return

	# In combat, route to combat input
	if in_combat and combat_manager:
		_handle_combat_input(event)
		return

	# Exploration mode: WASD movement
	var dir := Vector2i.ZERO
	var key_event := event as InputEventKey
	match key_event.keycode:
		KEY_W: dir = Vector2i(0, -1)
		KEY_S: dir = Vector2i(0, 1)
		KEY_A: dir = Vector2i(-1, 0)
		KEY_D: dir = Vector2i(1, 0)

	if dir != Vector2i.ZERO:
		_try_move(dir)


func _try_move(dir: Vector2i) -> void:
	var player := entity_manager.player_entity
	if not player:
		return

	var target_pos := player.tile_pos + dir

	# Check traversability — static map or world data
	if use_static_map and static_map:
		var local_pos := _world_to_local(target_pos)
		if not static_map.is_walkable(local_pos):
			return
	else:
		var tile := world_data.get_tile(target_pos)
		if tile == null or not tile.is_traversable:
			return

	# Check if another entity occupies the tile
	var occupant := entity_manager.get_entity_at(target_pos)
	if occupant and occupant != player:
		return

	if not in_combat:
		entity_manager.move_entity(player, target_pos)
		player_moved.emit(target_pos)

		# Check stairs on static maps
		if use_static_map and static_map:
			var local_pos := _world_to_local(target_pos)
			static_map.check_stairs(local_pos)
		else:
			# Process hazards on procedural maps
			var tile := world_data.get_tile(target_pos)
			if tile:
				_process_tile_hazard(tile, target_pos)

		turn_manager.start_turn(player_character)
		return

	# Combat mode: spend movement
	var cost: float = 1.0
	if not use_static_map:
		var tile := world_data.get_tile(target_pos)
		if tile:
			cost = tile.movement_cost
	if not turn_manager.spend_movement(cost):
		return

	entity_manager.move_entity(player, target_pos)
	player_moved.emit(target_pos)


func _process_tile_hazard(tile: TileState, pos: Vector2i) -> void:
	if not tile.has_hazard():
		return

	var player := entity_manager.player_entity
	if not player or not player.character_data:
		return

	match tile.hazard:
		"fire":
			# Lava: 2d10 fire damage
			var dmg := Dice.roll(2, 10)
			player.take_damage(dmg)
			hazard_triggered.emit(pos, "fire")
			print("[Hazard] Fire! %d damage. HP: %d/%d" % [
				dmg, player.character_data.current_hp, player.character_data.max_hp])
		"disease":
			# Swamp: DC 11 CON save or poisoned
			var result := RulesEngine.saving_throw(
				player.character_data, CharacterData.Ability.CONSTITUTION, 11)
			if not result.success:
				player.character_data.add_condition(CharacterData.Condition.POISONED)
				hazard_triggered.emit(pos, "disease")
				print("[Hazard] Failed disease save! Poisoned.")
		"prone":
			# Ice: DC 10 DEX save or fall prone
			var result := RulesEngine.saving_throw(
				player.character_data, CharacterData.Ability.DEXTERITY, 10)
			if not result.success:
				player.character_data.add_condition(CharacterData.Condition.PRONE)
				hazard_triggered.emit(pos, "prone")
				print("[Hazard] Slipped on ice! Prone.")
		"cold":
			# Snow: 1d4 cold damage
			var dmg := Dice.roll(1, 4)
			player.take_damage(dmg)
			hazard_triggered.emit(pos, "cold")
		"falling":
			# Mountain: DC 12 DEX save or 1d6 bludgeoning
			var result := RulesEngine.saving_throw(
				player.character_data, CharacterData.Ability.DEXTERITY, 12)
			if not result.success:
				var dmg := Dice.roll(1, 6)
				player.take_damage(dmg)
				hazard_triggered.emit(pos, "falling")


func _handle_combat_input(event: InputEvent) -> void:
	if not combat_manager:
		return

	var key_event := event as InputEventKey

	# Movement during combat
	var dir := Vector2i.ZERO
	match key_event.keycode:
		KEY_W: dir = Vector2i(0, -1)
		KEY_S: dir = Vector2i(0, 1)
		KEY_A: dir = Vector2i(-1, 0)
		KEY_D: dir = Vector2i(1, 0)

	if dir != Vector2i.ZERO:
		_try_move(dir)
		return

	# Combat actions via number keys
	match key_event.keycode:
		KEY_1:  # Attack
			combat_manager.player_attack_prompt()
		KEY_2:  # Second Wind
			combat_manager.player_second_wind()
		KEY_3:  # Action Surge
			combat_manager.player_action_surge()
		KEY_4:  # Dash
			combat_manager.player_dash()
		KEY_5:  # Dodge
			combat_manager.player_dodge()
		KEY_6:  # End Turn
			combat_manager.end_player_turn()


func _world_to_local(world_tile: Vector2i) -> Vector2i:
	if not static_map:
		return world_tile
	var ox := int(static_map.position.x / WorldConstants.TILE_WIDTH)
	var oy := int(static_map.position.y / WorldConstants.TILE_HEIGHT)
	return Vector2i(world_tile.x - ox, world_tile.y - oy)


func _find_traversable_near(center: Vector2i) -> Vector2i:
	# BFS to find nearest traversable tile
	var tile := world_data.get_tile(center)
	if tile and tile.is_traversable:
		return center

	var visited: Dictionary = {}
	var queue: Array[Vector2i] = [center]
	visited[center] = true
	var dirs: Array[Vector2i] = [Vector2i(0, -1), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(1, 0)]

	while queue.size() > 0:
		var pos: Vector2i = queue.pop_front()
		for d: Vector2i in dirs:
			var next: Vector2i = pos + d
			if visited.has(next):
				continue
			visited[next] = true
			var t := world_data.get_tile(next)
			if t and t.is_traversable:
				return next
			queue.append(next)

	return center  # Fallback
