class_name EncounterManager
extends RefCounted

## Generates random encounters based on terrain and hex.

const ENCOUNTER_CHANCE: float = 0.6  # 60% chance per hex entry

var world_data: WorldData
var entity_manager: EntityManager


func setup(wd: WorldData, em: EntityManager) -> void:
	world_data = wd
	entity_manager = em


func check_encounter(hex_coord: Vector2i, _terrain_name: String) -> bool:
	# Seed based on hex coord for determinism (same hex = same roll)
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(hex_coord)
	return rng.randf() < ENCOUNTER_CHANCE


func generate_encounter(_hex_coord: Vector2i, terrain_name: String, player_pos: Vector2i) -> Array[TacticalEntity]:
	var table := MonsterTemplates.get_encounter_table(terrain_name)
	if table.size() == 0:
		return []

	# Determine number of monsters (1-3)
	var count := Dice.roll(1, 3)

	# Pick monsters from weighted table
	var slugs: Array[String] = []
	var weights: Array[int] = []
	for entry in table:
		slugs.append(entry[0])
		weights.append(entry[1])

	var monsters: Array[TacticalEntity] = []
	var spawn_positions := _get_spawn_positions(player_pos, count)

	for i in count:
		var slug: String = Dice.weighted_choice(slugs, weights)
		var entity := MonsterTemplates.create_entity(slug)
		if entity and i < spawn_positions.size():
			entity.tile_pos = spawn_positions[i]
			entity_manager.spawn_monster(entity)
			monsters.append(entity)

	return monsters


func _get_spawn_positions(player_pos: Vector2i, count: int) -> Array[Vector2i]:
	var positions: Array[Vector2i] = []
	var min_dist := 3  # At least 3 tiles from player
	var max_dist := 8  # At most 8 tiles from player

	var dirs: Array[Vector2i] = [Vector2i(0, -1), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(1, 0)]

	# BFS outward from player, collecting valid spawn positions
	var candidates: Array[Vector2i] = []
	var visited: Dictionary = {}
	var queue: Array[Vector2i] = [player_pos]
	visited[player_pos] = 0

	while queue.size() > 0 and candidates.size() < count * 4:
		var pos: Vector2i = queue.pop_front()
		var dist: int = visited[pos]

		if dist >= min_dist and dist <= max_dist:
			var tile := world_data.get_tile(pos)
			if tile and tile.is_traversable:
				var occupied := entity_manager.get_entity_at(pos)
				if not occupied:
					candidates.append(pos)

		if dist < max_dist:
			for d: Vector2i in dirs:
				var next: Vector2i = pos + d
				if not visited.has(next):
					visited[next] = dist + 1
					queue.append(next)

	# Shuffle and pick
	candidates.shuffle()
	for i in mini(count, candidates.size()):
		positions.append(candidates[i])

	return positions
