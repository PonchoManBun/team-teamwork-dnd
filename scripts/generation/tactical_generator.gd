class_name TacticalGenerator
extends RefCounted

## Generates detailed sub-tile maps when the player enters a hex.
##
## Uses the existing WorldGenerator noise + Whittaker classification,
## seeded by hex coordinate for determinism (same hex = same detail).
## Terrain distribution is weighted by the high-res classified grid
## (1920x1240) zoomed to the hex region.

var world_generator: WorldGenerator
var world_data: WorldData
var hex_data: HexMapData

func _init(generator: WorldGenerator, data: WorldData, hex: HexMapData) -> void:
	world_generator = generator
	world_data = data
	hex_data = hex

## Prepare tactical generation for a hex.
## Sets geographic context and noise seed so ChunkManager can lazily generate
## correct terrain as the camera moves. At 2.5 ft/tile, a hex is ~126,720 tiles
## across — pre-generation is impossible, so we let ChunkManager handle it.
func generate_hex_detail(hex_coord: Vector2i) -> void:
	var hex_state := hex_data.get_hex_v(hex_coord)
	if hex_state == null:
		return

	# Clear previous hex's chunk data
	world_data.clear_all_chunks()

	# Seed noise from hex coordinate for determinism
	var hex_seed := hex_coord.x * 10000 + hex_coord.y
	world_generator.noise_config = NoiseConfig.new(hex_seed)

	# Set geographic context so tiles map to correct Sword Coast location
	var hex_center_pixel := HexUtils.hex_to_pixel(hex_coord.x, hex_coord.y)
	var center_tile := Vector2(
		hex_center_pixel.x / float(WorldConstants.TILE_WIDTH),
		hex_center_pixel.y / float(WorldConstants.TILE_HEIGHT)
	)
	world_generator.set_geographic_context(hex_coord.x, hex_coord.y, center_tile)

	# Bias tactical terrain to match what the strategic hex shows
	world_generator.set_dominant_terrain(hex_state.terrain)

	var lat := SwordCoastConfig.hex_to_latitude(hex_coord.y)
	var lon := SwordCoastConfig.hex_to_longitude(hex_coord.x)
	print("Entered hex (%d, %d) | Lat: %.2f Lon: %.2f | Geo center: (%.1f, %.1f) | Tile center: (%.1f, %.1f)" % [
		hex_coord.x, hex_coord.y, lat, lon,
		world_generator.geo_center.x, world_generator.geo_center.y,
		center_tile.x, center_tile.y])

## Get the center tile coordinate for a hex (for camera positioning).
func get_hex_center_tile(hex_coord: Vector2i) -> Vector2i:
	var hex_center := HexUtils.hex_to_pixel(hex_coord.x, hex_coord.y)
	return Vector2i(
		roundi(hex_center.x / float(WorldConstants.TILE_WIDTH)),
		roundi(hex_center.y / float(WorldConstants.TILE_HEIGHT))
	)
