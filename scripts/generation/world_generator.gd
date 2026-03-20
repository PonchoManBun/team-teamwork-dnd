class_name WorldGenerator
extends RefCounted

var noise_config: NoiseConfig
var world_data: WorldData
var world_seed: int
var terrain_influence: Image

# Geographic context for tactical view — maps local tile coords to Sword Coast geography
var geo_center: Vector2 = Vector2.ZERO    # SwordCoastConfig world coords of hex center
var tile_center: Vector2 = Vector2.ZERO   # Tile world coords of hex center (from pixel pos)
var tile_to_geo_scale: float = 1.0        # Converts tile offset to SwordCoastConfig units
var has_geo_context: bool = false

# Per-tile terrain from the strategic hex sub-tile map.
# Each tactical tile looks up which sub-tile it overlaps and uses that terrain as a bias.
# Maps Vector2i(sx, sy) → WorldConstants.TileType (shared from HexSubTileRenderer)
var sub_tile_terrain: Dictionary = {}
var sub_tile_size: int = 16
const DOMINANT_BLEND: float = 0.65  # How strongly tactical tiles match the sub-tile terrain

# Fallback: hex-level dominant terrain when sub-tile data isn't available
var dominant_terrain: WorldConstants.TileType = WorldConstants.TileType.GRASS
var has_dominant_terrain: bool = false

# Canonical elevation/moisture/temperature for each terrain type.
# These are the Whittaker "sweet spots" that reliably produce each terrain.
const TERRAIN_CANONICAL: Dictionary = {
	WorldConstants.TileType.DEEP_WATER:   [0.15, 0.50, 0.50],
	WorldConstants.TileType.WATER:        [0.30, 0.50, 0.50],
	WorldConstants.TileType.SWAMP_WATER:  [0.32, 0.80, 0.60],
	WorldConstants.TileType.ICE:          [0.30, 0.40, 0.10],
	WorldConstants.TileType.SAND:         [0.48, 0.15, 0.80],
	WorldConstants.TileType.MUD:          [0.40, 0.65, 0.50],
	WorldConstants.TileType.CLAY:         [0.40, 0.50, 0.50],
	WorldConstants.TileType.DIRT:         [0.50, 0.15, 0.50],
	WorldConstants.TileType.FARMLAND:     [0.50, 0.32, 0.50],
	WorldConstants.TileType.GRAVEL:       [0.65, 0.20, 0.50],
	WorldConstants.TileType.GRASS:        [0.50, 0.30, 0.50],
	WorldConstants.TileType.TALL_GRASS:   [0.50, 0.45, 0.50],
	WorldConstants.TileType.UNDERGROWTH:  [0.50, 0.65, 0.50],
	WorldConstants.TileType.FOREST_FLOOR: [0.50, 0.55, 0.50],
	WorldConstants.TileType.DENSE_FOREST: [0.50, 0.75, 0.50],
	WorldConstants.TileType.STONE:        [0.72, 0.20, 0.50],
	WorldConstants.TileType.RUBBLE:       [0.72, 0.30, 0.50],
	WorldConstants.TileType.MOUNTAIN:     [0.85, 0.30, 0.50],
	WorldConstants.TileType.SNOW:         [0.70, 0.30, 0.10],
	WorldConstants.TileType.LAVA:         [0.92, 0.30, 0.90],
}

func set_sub_tile_terrain(terrain_data: Dictionary, tile_size: int) -> void:
	sub_tile_terrain = terrain_data
	sub_tile_size = tile_size

func set_dominant_terrain(terrain: WorldConstants.TileType) -> void:
	dominant_terrain = terrain
	has_dominant_terrain = true

func clear_dominant_terrain() -> void:
	has_dominant_terrain = false

func _init(seed_value: int, data: WorldData) -> void:
	world_seed = seed_value
	world_data = data
	noise_config = NoiseConfig.new(seed_value)
	# Scale factor: how many SwordCoastConfig units per tactical tile
	# SwordCoastConfig extents are in "old tile units" where 1 unit = 0.54 miles
	tile_to_geo_scale = WorldConstants.FEET_PER_TILE / (0.54 * 5280.0)
	_load_terrain_influence()

func set_geographic_context(hex_col: int, hex_row: int, center_tile_pos: Vector2) -> void:
	var lat := SwordCoastConfig.hex_to_latitude(hex_row)
	var lon := SwordCoastConfig.hex_to_longitude(hex_col)
	geo_center.x = lon * (SwordCoastConfig.EAST_EXTENT - SwordCoastConfig.WEST_EXTENT) + SwordCoastConfig.WEST_EXTENT
	geo_center.y = lat * (SwordCoastConfig.SOUTH_EXTENT - SwordCoastConfig.NORTH_EXTENT) + SwordCoastConfig.NORTH_EXTENT
	tile_center = center_tile_pos
	has_geo_context = true

func clear_geographic_context() -> void:
	has_geo_context = false

func _load_terrain_influence() -> void:
	var img := Image.new()
	var err := img.load("res://assets/terrain_influence.png")
	if err == OK:
		terrain_influence = img
	else:
		push_warning("WorldGenerator: terrain_influence.png not found, influence nudges disabled")

func generate_chunk(chunk_coord: Vector2i) -> void:
	if world_data.has_chunk(chunk_coord):
		return

	var tiles: Dictionary = {}
	var chunk_origin := WorldData.chunk_to_world(chunk_coord)

	for x in range(WorldConstants.CHUNK_SIZE):
		for y in range(WorldConstants.CHUNK_SIZE):
			var world_x: float = float(chunk_origin.x + x)
			var world_y: float = float(chunk_origin.y + y)

			var tile_type := _resolve_tile_type(world_x, world_y)
			var tile := TileState.new(tile_type)
			tiles[Vector2i(x, y)] = tile

	world_data.store_chunk(chunk_coord, tiles)

# =====================================================================
#  Noise + Sword Coast geography blending
# =====================================================================

func _get_blended_values(world_x: float, world_y: float) -> Dictionary:
	# Compute geographic coordinates for SwordCoastConfig lookups
	# In tactical view, tile coords are local — we remap via geo context
	var geo_x: float
	var geo_y: float
	if has_geo_context:
		geo_x = geo_center.x + (world_x - tile_center.x) * tile_to_geo_scale
		geo_y = geo_center.y + (world_y - tile_center.y) * tile_to_geo_scale
	else:
		geo_x = world_x
		geo_y = world_y

	# Raw noise sampled at local tile coords (small numbers = good variation)
	var raw_elev := noise_config.get_elevation(world_x, world_y)
	var raw_moisture := noise_config.get_moisture(world_x, world_y)
	var raw_temp := noise_config.get_temperature(world_x, world_y)
	var detail := noise_config.get_detail(world_x, world_y)

	# Sword Coast geographic biases (sampled at geographic coords)
	var elev_bias := SwordCoastConfig.get_elevation_bias(geo_x, geo_y)
	var temp_bias := SwordCoastConfig.get_temperature_bias(geo_x, geo_y)
	var moisture_bias := SwordCoastConfig.get_moisture_bias(geo_x, geo_y)

	# Mountain ridges (additive features)
	var ridges := SwordCoastConfig.get_mountain_ridges(geo_x, geo_y)

	# Geographic lat/lon for influence map and regions
	var lat := SwordCoastConfig.get_latitude(geo_y)
	var lon := SwordCoastConfig.get_longitude(geo_x)

	# Blend: geography provides macro shape, noise provides micro variation
	var elevation := clampf(
		elev_bias * 0.60 + raw_elev * 0.40 + ridges + detail * 0.03, 0.0, 1.0)
	var moisture := clampf(
		moisture_bias * 0.55 + raw_moisture * 0.45, 0.0, 1.0)
	var temperature := clampf(
		temp_bias * 0.70 + raw_temp * 0.30, 0.0, 1.0)

	# Apply terrain influence from reference map extraction
	if terrain_influence != null:
		var ix := clampi(int(lon * (terrain_influence.get_width() - 1)), 0, terrain_influence.get_width() - 1)
		var iy := clampi(int(lat * (terrain_influence.get_height() - 1)), 0, terrain_influence.get_height() - 1)
		var influence := terrain_influence.get_pixel(ix, iy)
		elevation = clampf(elevation + (influence.r - 0.5) * 0.3, 0.0, 1.0)
		moisture = clampf(moisture + (influence.g - 0.5) * 0.3, 0.0, 1.0)
		temperature = clampf(temperature + (influence.b - 0.5) * 0.3, 0.0, 1.0)

	# Apply named region modifiers (Mere of Dead Men, Neverwinter Wood, etc.)
	var region := SwordCoastConfig.get_region(geo_x, geo_y)
	if region != SwordCoastConfig.Region.NONE:
		var mods := SwordCoastConfig.get_region_modifiers(region)
		var strength := _get_region_blend_strength(lat, lon, region)
		elevation = clampf(elevation + mods[0] * strength, 0.0, 1.0)
		moisture = clampf(moisture + mods[1] * strength, 0.0, 1.0)
		temperature = clampf(temperature + mods[2] * strength, 0.0, 1.0)

	# Look up which strategic sub-tile this tactical tile overlaps.
	# This links the two views: each tactical tile matches the terrain
	# shown at its position on the hex map.
	var tile_terrain: int = -1
	if not sub_tile_terrain.is_empty():
		var px := world_x * float(WorldConstants.TILE_WIDTH) + float(WorldConstants.TILE_WIDTH) / 2.0
		var py := world_y * float(WorldConstants.TILE_HEIGHT) + float(WorldConstants.TILE_HEIGHT) / 2.0
		var sx := Vector2i(int(floor(px / float(sub_tile_size))), int(floor(py / float(sub_tile_size))))
		if sub_tile_terrain.has(sx):
			tile_terrain = sub_tile_terrain[sx]

	# Fallback to hex-level dominant terrain if no sub-tile data at this position
	if tile_terrain < 0 and has_dominant_terrain:
		tile_terrain = dominant_terrain

	# Blend toward canonical values for the matched terrain
	if tile_terrain >= 0 and TERRAIN_CANONICAL.has(tile_terrain):
		var canonical: Array = TERRAIN_CANONICAL[tile_terrain]
		elevation = clampf(lerpf(elevation, canonical[0], DOMINANT_BLEND), 0.0, 1.0)
		moisture = clampf(lerpf(moisture, canonical[1], DOMINANT_BLEND), 0.0, 1.0)
		temperature = clampf(lerpf(temperature, canonical[2], DOMINANT_BLEND), 0.0, 1.0)

	return {
		"elevation": elevation,
		"moisture": moisture,
		"temperature": temperature,
		"detail": detail,
		"region": region,
	}

## Soft falloff for region modifiers — full strength at center, fading at edges
func _get_region_blend_strength(lat: float, lon: float, region: SwordCoastConfig.Region) -> float:
	# Get approximate region center and radius for blending
	var params := _get_region_ellipse(region)
	if params.is_empty():
		return 1.0
	var dist := SwordCoastConfig._ellipse_distance(
		lat, lon, params[0], params[1], params[2], params[3])
	# Full strength in inner 60%, smooth falloff to edge
	if dist < 0.6:
		return 1.0
	return clampf(1.0 - (dist - 0.6) / 0.4, 0.0, 1.0)

## Region ellipse parameters: [center_lat, center_lon, radius_lat, radius_lon]
func _get_region_ellipse(region: SwordCoastConfig.Region) -> Array:
	match region:
		SwordCoastConfig.Region.MOUNT_HOTENOW:
			return [0.295, 0.42, 0.012, 0.012]
		SwordCoastConfig.Region.MERE_OF_DEAD_MEN:
			return [0.33, 0.28, 0.045, 0.05]
		SwordCoastConfig.Region.NEVERWINTER_WOOD:
			return [0.30, 0.40, 0.04, 0.07]
		SwordCoastConfig.Region.KRYPTGARDEN_FOREST:
			return [0.40, 0.38, 0.02, 0.03]
		SwordCoastConfig.Region.LURKWOOD:
			return [0.20, 0.42, 0.035, 0.09]
		SwordCoastConfig.Region.EVERMOORS:
			return [0.37, 0.56, 0.035, 0.05]
		SwordCoastConfig.Region.HIGH_FOREST:
			return [0.40, 0.64, 0.09, 0.10]
		SwordCoastConfig.Region.HIGH_MOOR:
			return [0.50, 0.55, 0.04, 0.06]
		SwordCoastConfig.Region.TROLLBARK_FOREST:
			return [0.58, 0.38, 0.03, 0.05]
		SwordCoastConfig.Region.FIELDS_OF_THE_DEAD:
			return [0.54, 0.42, 0.045, 0.08]
		SwordCoastConfig.Region.CLOAKWOOD:
			return [0.65, 0.34, 0.025, 0.05]
		SwordCoastConfig.Region.CALIM_DESERT:
			return [0.93, 0.42, 0.055, 0.14]
		_:
			return []

# =====================================================================
#  Tile type resolution (Whittaker-style, same thresholds as before)
# =====================================================================

func _resolve_tile_type(world_x: float, world_y: float) -> WorldConstants.TileType:
	var v := _get_blended_values(world_x, world_y)
	var elevation: float = v["elevation"]
	var moisture: float = v["moisture"]
	var temperature: float = v["temperature"]
	var detail: float = v["detail"]
	var region: SwordCoastConfig.Region = v["region"]

	# ===== DEEP WATER (ocean depths) =====
	if elevation < 0.25:
		return WorldConstants.TileType.DEEP_WATER

	# ===== WATER / ICE (shallow water zone) =====
	if elevation < 0.35:
		if temperature < 0.20:
			return WorldConstants.TileType.ICE
		if moisture > 0.70 and temperature > 0.40:
			return WorldConstants.TileType.SWAMP_WATER
		return WorldConstants.TileType.WATER

	# ===== SHORELINE (sand, mud, clay) =====
	if elevation < 0.42:
		if temperature < 0.20:
			return WorldConstants.TileType.ICE
		if moisture > 0.72 and temperature > 0.40:
			return WorldConstants.TileType.SWAMP_WATER
		if moisture > 0.60:
			return WorldConstants.TileType.MUD
		if moisture > 0.45:
			return WorldConstants.TileType.CLAY
		return WorldConstants.TileType.SAND

	# ===== LOWLANDS (elevation 0.42-0.55) =====
	if elevation < 0.55:
		# Arctic tundra
		if temperature < 0.20:
			return WorldConstants.TileType.SNOW
		# Hot desert
		if temperature > 0.75 and moisture < 0.30:
			return WorldConstants.TileType.SAND
		# Dense forest
		if moisture > 0.70:
			return WorldConstants.TileType.DENSE_FOREST
		# Undergrowth / forest
		if moisture > 0.60:
			if detail > 0.55:
				return WorldConstants.TileType.UNDERGROWTH
			return WorldConstants.TileType.FOREST_FLOOR
		# Forest / tall grass
		if moisture > 0.48:
			if detail > 0.60:
				return WorldConstants.TileType.TALL_GRASS
			return WorldConstants.TileType.FOREST_FLOOR
		# Tall grass / grass
		if moisture > 0.38:
			if detail > 0.55:
				return WorldConstants.TileType.TALL_GRASS
			return WorldConstants.TileType.GRASS
		# Farmland in temperate flat areas
		if moisture > 0.28 and temperature > 0.35 and temperature < 0.65:
			if detail < 0.35:
				return WorldConstants.TileType.FARMLAND
		# Rubble in Fields of the Dead (ancient battlefields)
		if region == SwordCoastConfig.Region.FIELDS_OF_THE_DEAD:
			if detail > 0.75:
				return WorldConstants.TileType.RUBBLE
		# Dry grassland
		if moisture > 0.20:
			return WorldConstants.TileType.GRASS
		return WorldConstants.TileType.DIRT

	# ===== MIDLANDS (rolling hills, elevation 0.55-0.68) =====
	if elevation < 0.68:
		if temperature < 0.22:
			return WorldConstants.TileType.SNOW
		# Evermoors special: boggy highlands
		if region == SwordCoastConfig.Region.EVERMOORS:
			if moisture > 0.55:
				if detail > 0.50:
					return WorldConstants.TileType.SWAMP_WATER
				return WorldConstants.TileType.MUD
			return WorldConstants.TileType.TALL_GRASS
		# High Moor: windswept scrubland
		if region == SwordCoastConfig.Region.HIGH_MOOR:
			if detail > 0.55:
				return WorldConstants.TileType.TALL_GRASS
			if moisture < 0.30:
				return WorldConstants.TileType.DIRT
			return WorldConstants.TileType.GRASS
		# Forested hills
		if moisture > 0.60:
			return WorldConstants.TileType.DENSE_FOREST
		if moisture > 0.45:
			return WorldConstants.TileType.FOREST_FLOOR
		# Rocky/dry
		if moisture < 0.25:
			if detail > 0.50:
				return WorldConstants.TileType.GRAVEL
			return WorldConstants.TileType.STONE
		# Grassy hills
		if detail > 0.55:
			return WorldConstants.TileType.TALL_GRASS
		return WorldConstants.TileType.GRASS

	# ===== HIGHLANDS (rocky, elevation 0.68-0.80) =====
	if elevation < 0.80:
		if temperature < 0.20:
			return WorldConstants.TileType.SNOW
		# Ancient ruins scattered in highlands
		if detail > 0.80 and moisture < 0.40:
			return WorldConstants.TileType.RUBBLE
		if detail > 0.55:
			return WorldConstants.TileType.GRAVEL
		return WorldConstants.TileType.STONE

	# ===== MOUNTAIN PEAKS (elevation 0.80-0.90) =====
	if elevation < 0.90:
		# Mount Hotenow / volcanic peaks
		if region == SwordCoastConfig.Region.MOUNT_HOTENOW:
			return WorldConstants.TileType.LAVA
		if temperature > 0.80 and detail > 0.65:
			return WorldConstants.TileType.LAVA
		if temperature < 0.30:
			return WorldConstants.TileType.SNOW
		return WorldConstants.TileType.MOUNTAIN

	# ===== EXTREME PEAKS (elevation > 0.90) =====
	if region == SwordCoastConfig.Region.MOUNT_HOTENOW:
		return WorldConstants.TileType.LAVA
	if temperature > 0.80:
		return WorldConstants.TileType.LAVA
	return WorldConstants.TileType.SNOW
