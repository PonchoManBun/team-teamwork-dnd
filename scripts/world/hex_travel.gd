class_name HexTravel
extends RefCounted

## D&D 5e overland travel system for the hex map.
##
## Travel paces (PHB p.182):
##   Fast:   30 mi/day (disadvantage on Perception)
##   Normal: 24 mi/day
##   Slow:   18 mi/day (can use Stealth)
##
## Each hex = 60 miles. Travel days = 60 / (pace * terrain_modifier)

enum Pace { FAST, NORMAL, SLOW }

const PACE_MILES: Dictionary = {
	Pace.FAST: 30.0,
	Pace.NORMAL: 24.0,
	Pace.SLOW: 18.0,
}

# Days to cross one 60-mile hex by terrain type at Normal pace
# -1 = impassable without special means
const HEX_TRAVEL_DAYS: Dictionary = {
	WorldConstants.TileType.DEEP_WATER:   -1.0,    # Need ship
	WorldConstants.TileType.WATER:        -1.0,    # Need boat
	WorldConstants.TileType.SWAMP_WATER:   5.0,    # Very difficult
	WorldConstants.TileType.ICE:           4.0,    # Difficult + cold
	WorldConstants.TileType.SAND:          3.5,    # Difficult in dunes
	WorldConstants.TileType.MUD:           4.0,    # Difficult
	WorldConstants.TileType.CLAY:          2.5,    # Normal
	WorldConstants.TileType.DIRT:          2.5,    # Normal (road-like)
	WorldConstants.TileType.FARMLAND:      2.5,    # Normal (settled)
	WorldConstants.TileType.GRAVEL:        2.5,    # Normal
	WorldConstants.TileType.GRASS:         2.5,    # Normal (60/24)
	WorldConstants.TileType.TALL_GRASS:    3.0,    # Slightly slow
	WorldConstants.TileType.UNDERGROWTH:   3.5,    # Difficult
	WorldConstants.TileType.FOREST_FLOOR:  3.0,    # Slightly slow
	WorldConstants.TileType.DENSE_FOREST:  4.0,    # Difficult
	WorldConstants.TileType.STONE:         2.5,    # Normal
	WorldConstants.TileType.RUBBLE:        3.5,    # Difficult
	WorldConstants.TileType.MOUNTAIN:      5.0,    # Very difficult
	WorldConstants.TileType.SNOW:          4.0,    # Difficult + cold
	WorldConstants.TileType.LAVA:         -1.0,    # Impassable
}

var hex_data: HexMapData

func _init(data: HexMapData) -> void:
	hex_data = data

## Calculate days to cross a hex at given pace.
## Roads halve travel time. Returns -1 for impassable.
func days_to_cross(terrain: WorldConstants.TileType, pace: Pace = Pace.NORMAL, has_road: bool = false) -> float:
	var base_days: float = HEX_TRAVEL_DAYS.get(terrain, 3.0)
	if base_days < 0:
		return -1.0  # Impassable

	# Adjust for pace
	var normal_pace: float = PACE_MILES[Pace.NORMAL]
	var current_pace: float = PACE_MILES[pace]
	var pace_factor: float = normal_pace / current_pace
	var days: float = base_days * pace_factor

	# Roads halve travel time
	if has_road:
		days *= 0.5

	return days

## A* pathfinding across the hex grid. Cost = travel days.
## Returns array of hex coordinates from start to end (inclusive).
func find_path(from_hex: Vector2i, to_hex: Vector2i, pace: Pace = Pace.NORMAL) -> Array[Vector2i]:
	if from_hex == to_hex:
		return [from_hex]

	# A* with travel days as cost
	var open_set: Dictionary = {}  # coord -> true
	var came_from: Dictionary = {}  # coord -> coord
	var g_score: Dictionary = {}    # coord -> float (actual cost)
	var f_score: Dictionary = {}    # coord -> float (estimated total)

	g_score[from_hex] = 0.0
	f_score[from_hex] = float(HexUtils.hex_distance(
		from_hex.x, from_hex.y, to_hex.x, to_hex.y)) * 2.5
	open_set[from_hex] = true

	while not open_set.is_empty():
		# Find node in open_set with lowest f_score
		var current: Vector2i
		var best_f := INF
		for coord: Vector2i in open_set:
			var f: float = f_score.get(coord, INF)
			if f < best_f:
				best_f = f
				current = coord

		if current == to_hex:
			return _reconstruct_path(came_from, current)

		open_set.erase(current)

		for neighbor in HexUtils.get_neighbors(current.x, current.y):
			if not HexUtils.is_valid_hex(neighbor.x, neighbor.y):
				continue

			var state := hex_data.get_hex_v(neighbor)
			if state == null:
				continue

			var cost := days_to_cross(state.terrain, pace, state.has_road)
			if cost < 0:
				continue  # Impassable

			var tentative_g: float = g_score.get(current, INF) + cost
			if tentative_g < g_score.get(neighbor, INF):
				came_from[neighbor] = current
				g_score[neighbor] = tentative_g
				var h := float(HexUtils.hex_distance(
					neighbor.x, neighbor.y, to_hex.x, to_hex.y)) * 2.5
				f_score[neighbor] = tentative_g + h
				if not open_set.has(neighbor):
					open_set[neighbor] = true

	return []  # No path found

func _reconstruct_path(came_from: Dictionary, current: Vector2i) -> Array[Vector2i]:
	var path: Array[Vector2i] = [current]
	while came_from.has(current):
		current = came_from[current]
		path.push_front(current)
	return path

## Calculate total travel time for a path.
func path_travel_days(path: Array[Vector2i], pace: Pace = Pace.NORMAL) -> float:
	var total := 0.0
	for i in range(1, path.size()):
		var state := hex_data.get_hex_v(path[i])
		if state == null:
			continue
		var days := days_to_cross(state.terrain, pace, state.has_road)
		if days < 0:
			return -1.0
		total += days
	return total

## Get random encounter check for crossing a hex.
## Returns true if an encounter should occur.
## Chance increases with terrain danger and slow pace.
static func check_random_encounter(terrain: WorldConstants.TileType, pace: Pace = Pace.NORMAL) -> bool:
	var base_chance := 0.15  # 15% base per hex

	# Dangerous terrain has higher encounter chance
	match terrain:
		WorldConstants.TileType.DENSE_FOREST:
			base_chance = 0.25
		WorldConstants.TileType.SWAMP_WATER:
			base_chance = 0.30
		WorldConstants.TileType.MOUNTAIN:
			base_chance = 0.20
		WorldConstants.TileType.UNDERGROWTH:
			base_chance = 0.20
		WorldConstants.TileType.GRASS, WorldConstants.TileType.FARMLAND:
			base_chance = 0.10
		WorldConstants.TileType.DIRT, WorldConstants.TileType.STONE:
			base_chance = 0.08  # Roads/paths = safer

	# Fast pace increases encounters (less cautious)
	if pace == Pace.FAST:
		base_chance *= 1.3
	# Slow pace with stealth reduces encounters
	elif pace == Pace.SLOW:
		base_chance *= 0.7

	return randf() < base_chance
