@tool
extends EditorScript

# Run this in the Godot editor via Script > Run to generate the placeholder tile atlas.
# Creates a top-down square sprite atlas at res://assets/tilesets/sprites/terrain_atlas.png
# Layout: 10 columns x 2 rows = 20 tile types

const TILE_W: int = 32
const TILE_H: int = 32
const ATLAS_COLS: int = 10
const ATLAS_ROWS: int = 2

# Colors matching WorldConstants.TILE_COLORS, ordered by atlas position
# Row 0: DEEP_WATER, WATER, SWAMP_WATER, ICE, SAND, MUD, CLAY, DIRT, FARMLAND, GRAVEL
# Row 1: GRASS, TALL_GRASS, UNDERGROWTH, FOREST_FLOOR, DENSE_FOREST, STONE, RUBBLE, MOUNTAIN, SNOW, LAVA
var tile_colors: Array[Array] = [
	# Row 0
	[
		Color(0.05, 0.08, 0.35),   # DEEP_WATER
		Color(0.15, 0.35, 0.70),   # WATER
		Color(0.20, 0.35, 0.25),   # SWAMP_WATER
		Color(0.70, 0.85, 0.95),   # ICE
		Color(0.85, 0.78, 0.45),   # SAND
		Color(0.40, 0.30, 0.15),   # MUD
		Color(0.72, 0.52, 0.35),   # CLAY
		Color(0.55, 0.40, 0.22),   # DIRT
		Color(0.45, 0.35, 0.15),   # FARMLAND
		Color(0.60, 0.58, 0.55),   # GRAVEL
	],
	# Row 1
	[
		Color(0.30, 0.62, 0.22),   # GRASS
		Color(0.35, 0.55, 0.18),   # TALL_GRASS
		Color(0.22, 0.42, 0.15),   # UNDERGROWTH
		Color(0.18, 0.45, 0.20),   # FOREST_FLOOR
		Color(0.08, 0.28, 0.10),   # DENSE_FOREST
		Color(0.50, 0.50, 0.50),   # STONE
		Color(0.55, 0.48, 0.42),   # RUBBLE
		Color(0.35, 0.33, 0.38),   # MOUNTAIN
		Color(0.92, 0.94, 0.96),   # SNOW
		Color(0.90, 0.25, 0.05),   # LAVA
	],
]

func _run() -> void:
	var atlas_width: int = ATLAS_COLS * TILE_W
	var atlas_height: int = ATLAS_ROWS * TILE_H

	var img := Image.create(atlas_width, atlas_height, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))

	for row in range(ATLAS_ROWS):
		for col in range(ATLAS_COLS):
			var color: Color = tile_colors[row][col]
			_draw_square_tile(img, col * TILE_W, row * TILE_H, color)

	var dir := DirAccess.open("res://")
	if not dir.dir_exists("res://assets/tilesets/sprites"):
		dir.make_dir_recursive("res://assets/tilesets/sprites")

	var err := img.save_png("res://assets/tilesets/sprites/terrain_atlas.png")
	if err == OK:
		print("Atlas generated: 10x2 grid, 20 tile types at res://assets/tilesets/sprites/terrain_atlas.png")
	else:
		push_error("Failed to save atlas: " + str(err))

func _draw_square_tile(img: Image, offset_x: int, offset_y: int, color: Color) -> void:
	var border_color := color.darkened(0.3)
	var highlight_color := color.lightened(0.15)

	for y in range(TILE_H):
		for x in range(TILE_W):
			var px: int = offset_x + x
			var py: int = offset_y + y
			if x == 0 or x == TILE_W - 1 or y == 0 or y == TILE_H - 1:
				img.set_pixel(px, py, border_color)
			elif y < TILE_H / 2:
				img.set_pixel(px, py, highlight_color)
			else:
				img.set_pixel(px, py, color)
