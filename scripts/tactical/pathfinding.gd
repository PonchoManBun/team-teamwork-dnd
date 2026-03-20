class_name Pathfinding
extends RefCounted

## BFS pathfinder on the tactical tile grid.

var world_data: WorldData
var entity_manager: EntityManager


func setup(wd: WorldData, em: EntityManager) -> void:
	world_data = wd
	entity_manager = em


func get_next_step(start: Vector2i, target: Vector2i) -> Vector2i:
	if start == target:
		return start

	# BFS from start to target
	var visited: Dictionary = {}
	var came_from: Dictionary = {}
	var queue: Array[Vector2i] = [start]
	visited[start] = true
	var dirs: Array[Vector2i] = [Vector2i(0, -1), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(1, 0)]

	var max_search := 200  # Limit search area
	var searched := 0

	while queue.size() > 0 and searched < max_search:
		var current: Vector2i = queue.pop_front()
		searched += 1

		if current == target:
			# Trace back to find the first step
			var step := current
			while came_from.has(step) and came_from[step] != start:
				step = came_from[step]
			return step

		for d: Vector2i in dirs:
			var next: Vector2i = current + d
			if visited.has(next):
				continue

			# Check traversability
			var tile := world_data.get_tile(next)
			if not tile or not tile.is_traversable:
				continue

			# Check if occupied (except by target)
			if next != target:
				var occupant := entity_manager.get_entity_at(next)
				if occupant:
					continue

			visited[next] = true
			came_from[next] = current
			queue.append(next)

	# No path found — stay put
	return start
