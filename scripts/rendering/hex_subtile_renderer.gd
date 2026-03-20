class_name HexSubTileRenderer
extends Node2D

## Renders the strategic hex map as a grid of small square sub-tiles.
## Each hex is composed of sub-tiles that form the hex shape.
## Terrain visuals are sampled from the Sword Coast reference image.

var hex_data: HexMapData
var tile_map_layer: TileMapLayer
var sampler: TerrainGridSampler

# Terrain data queryable by other systems (tactical generator uses this)
# Maps Vector2i(sx, sy) sub-tile coord → WorldConstants.TileType
var sub_tile_terrain: Dictionary = {}

const SUB_TILE_SIZE: int = 16
const SOURCE_ID: int = 0

func setup(data: HexMapData) -> void:
	hex_data = data

	# Load pre-classified terrain grid
	sampler = TerrainGridSampler.new()
	if not sampler.load_image():
		push_warning("HexSubTileRenderer: Failed to load terrain grid, using hex_data terrain")

	# Create tileset with small square tiles
	var tileset := _create_subtile_tileset()

	# Create tile map layer
	tile_map_layer = TileMapLayer.new()
	tile_map_layer.tile_set = tileset
	tile_map_layer.name = "HexSubTileLayer"
	add_child(tile_map_layer)

	# Generate all sub-tiles
	_generate_subtiles()

	# Request draw for hex outlines
	queue_redraw()

# =====================================================================
#  Tileset creation
# =====================================================================

func _create_subtile_tileset() -> TileSet:
	var tileset := TileSet.new()
	tileset.tile_shape = TileSet.TILE_SHAPE_SQUARE
	tileset.tile_size = Vector2i(SUB_TILE_SIZE, SUB_TILE_SIZE)

	var atlas_img := _generate_atlas_image()
	var texture := ImageTexture.create_from_image(atlas_img)

	var source := TileSetAtlasSource.new()
	source.texture = texture
	source.texture_region_size = Vector2i(SUB_TILE_SIZE, SUB_TILE_SIZE)

	for row in range(WorldConstants.ATLAS_ROWS):
		for col in range(WorldConstants.ATLAS_COLUMNS):
			source.create_tile(Vector2i(col, row))

	tileset.add_source(source, 0)
	return tileset

func _generate_atlas_image() -> Image:
	var cols := WorldConstants.ATLAS_COLUMNS
	var rows := WorldConstants.ATLAS_ROWS
	var img := Image.create(
		cols * SUB_TILE_SIZE, rows * SUB_TILE_SIZE,
		false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))

	for type: int in WorldConstants.TILE_COLORS:
		var atlas_coord: Vector2i = WorldConstants.get_base_atlas_coord(type, 0)
		var color: Color = WorldConstants.TILE_COLORS[type]
		var ox := atlas_coord.x * SUB_TILE_SIZE
		var oy := atlas_coord.y * SUB_TILE_SIZE
		for y in range(SUB_TILE_SIZE):
			for x in range(SUB_TILE_SIZE):
				var c := color
				# Subtle edge darkening for visible tile grid
				if x == 0 or y == 0:
					c = c.darkened(0.06)
				img.set_pixel(ox + x, oy + y, c)

	return img

# =====================================================================
#  Sub-tile generation
# =====================================================================

func _generate_subtiles() -> void:
	# Compute sub-tile grid bounds covering the entire hex map area
	var start_sx := int(floor(-60.5 / SUB_TILE_SIZE)) - 1
	var end_sx := int(ceil(6050.0 / SUB_TILE_SIZE)) + 1
	var start_sy := int(floor(-70.0 / SUB_TILE_SIZE)) - 1
	var end_sy := int(ceil(3535.0 / SUB_TILE_SIZE)) + 1

	var count := 0
	var t_start := Time.get_ticks_msec()

	for sx in range(start_sx, end_sx + 1):
		for sy in range(start_sy, end_sy + 1):
			# Sub-tile center in hex grid pixel space
			var px := float(sx) * SUB_TILE_SIZE + SUB_TILE_SIZE / 2.0
			var py := float(sy) * SUB_TILE_SIZE + SUB_TILE_SIZE / 2.0

			# Find nearest hex — skip if outside hex grid entirely
			var hex := HexUtils.pixel_to_hex(Vector2(px, py))
			if not HexUtils.is_valid_hex(hex.x, hex.y):
				continue

			if hex_data.get_hex_v(hex) == null:
				continue

			# Determine terrain type — continuous surface, no hex boundary check
			var terrain: WorldConstants.TileType
			if sampler.loaded:
				terrain = sampler.get_terrain_at_pixel(px, py)
			else:
				terrain = hex_data.get_hex_v(hex).terrain

			# Store terrain for tactical view lookup
			var coord := Vector2i(sx, sy)
			sub_tile_terrain[coord] = terrain

			var atlas_coord: Vector2i = WorldConstants.get_base_atlas_coord(terrain, 0)
			tile_map_layer.set_cell(coord, SOURCE_ID, atlas_coord)
			count += 1

	var elapsed := Time.get_ticks_msec() - t_start
	print("HexSubTileRenderer: Generated %d sub-tiles in %d ms" % [count, elapsed])

## Get the hex coordinate at a pixel position.
func get_hex_at_pixel(pixel_pos: Vector2) -> Vector2i:
	return HexUtils.pixel_to_hex(pixel_pos)

# =====================================================================
#  Hex grid outline drawing
# =====================================================================

func _draw() -> void:
	var outline_color := Color(0.12, 0.10, 0.08, 0.5)
	var line_width := 2.0

	for col in range(WorldConstants.HEX_COLS):
		for row in range(WorldConstants.HEX_ROWS):
			if hex_data.get_hex(col, row) == null:
				continue
			_draw_hex_outline(col, row, outline_color, line_width)

func _draw_hex_outline(col: int, row: int, color: Color, width: float) -> void:
	var center := HexUtils.hex_to_pixel(col, row)
	var half_w := float(WorldConstants.HEX_WIDTH) / 2.0 - 0.5
	var half_h := float(WorldConstants.HEX_HEIGHT) / 2.0 - 0.5

	# Pointy-top hex vertices (6 sides + closing vertex)
	var verts := PackedVector2Array()
	for i in range(7):
		var angle := PI / 6.0 + float(i % 6) * PI / 3.0
		verts.append(Vector2(
			center.x + half_w * cos(angle),
			center.y + half_h * sin(angle)
		))

	draw_polyline(verts, color, width, true)
