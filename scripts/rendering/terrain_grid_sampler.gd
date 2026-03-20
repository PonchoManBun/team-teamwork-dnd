class_name TerrainGridSampler
extends RefCounted

## Loads the pre-classified terrain grid PNG and provides direct TileType lookup.
## Each pixel's R channel value IS the TileType ID (0-19).
## No color classification needed — eliminates JPEG artifacts and parchment tint issues.

var terrain_image: Image
var image_width: int = 0
var image_height: int = 0
var loaded: bool = false

# Hex grid pixel bounds (same as SwordCoastSampler — matches hex layout)
const GRID_MIN_X: float = -60.5
const GRID_MAX_X: float = 6050.0
const GRID_MIN_Y: float = -70.0
const GRID_MAX_Y: float = 3535.0
const GRID_WIDTH: float = GRID_MAX_X - GRID_MIN_X
const GRID_HEIGHT: float = GRID_MAX_Y - GRID_MIN_Y

const CLASSIFIED_MAP_PATH := "res://assets/terrain_classified_map.png"

func load_image(_path: String = "") -> bool:
	terrain_image = Image.new()
	var err := terrain_image.load(CLASSIFIED_MAP_PATH)
	if err != OK:
		var abs_path := ProjectSettings.globalize_path(CLASSIFIED_MAP_PATH)
		err = terrain_image.load(abs_path)
		if err != OK:
			push_warning("TerrainGridSampler: Failed to load " + CLASSIFIED_MAP_PATH)
			return false
	image_width = terrain_image.get_width()
	image_height = terrain_image.get_height()
	loaded = true
	print("TerrainGridSampler: Loaded %dx%d" % [image_width, image_height])
	return true

func get_terrain_at_pixel(pixel_x: float, pixel_y: float) -> WorldConstants.TileType:
	if not loaded:
		return WorldConstants.TileType.GRASS

	# Map hex grid pixel coords to image coords
	var norm_x := (pixel_x - GRID_MIN_X) / GRID_WIDTH
	var norm_y := (pixel_y - GRID_MIN_Y) / GRID_HEIGHT

	var img_x := clampi(int(norm_x * float(image_width)), 0, image_width - 1)
	var img_y := clampi(int(norm_y * float(image_height)), 0, image_height - 1)

	# R channel value IS the TileType ID directly
	var tile_id := int(terrain_image.get_pixel(img_x, img_y).r * 255.0 + 0.5)
	if tile_id < 0 or tile_id > 19:
		return WorldConstants.TileType.GRASS
	return tile_id as WorldConstants.TileType
