@tool
extends EditorScript

## Run this in the Godot editor via Script > Run to generate the placeholder hex tile atlas.
## Creates a hex sprite atlas at res://assets/tilesets/sprites/hex_atlas.png
## Layout: 10 columns x 2 rows = 20 tile types at 121x140 per cell
## Each cell contains a filled hexagon with transparent corners.

const HEX_W: int = 121
const HEX_H: int = 140
const ATLAS_COLS: int = 10
const ATLAS_ROWS: int = 2

# Colors matching WorldConstants.TILE_COLORS, ordered by atlas position
# Row 0: DEEP_WATER, WATER, SWAMP_WATER, ICE, SAND, MUD, CLAY, DIRT, FARMLAND, GRAVEL
# Row 1: GRASS, TALL_GRASS, UNDERGROWTH, FOREST_FLOOR, DENSE_FOREST, STONE, RUBBLE, MOUNTAIN, SNOW, LAVA
var tile_colors: Array[Array] = [
	[
		Color(0.05, 0.08, 0.35),
		Color(0.15, 0.35, 0.70),
		Color(0.20, 0.35, 0.25),
		Color(0.70, 0.85, 0.95),
		Color(0.85, 0.78, 0.45),
		Color(0.40, 0.30, 0.15),
		Color(0.72, 0.52, 0.35),
		Color(0.55, 0.40, 0.22),
		Color(0.45, 0.35, 0.15),
		Color(0.60, 0.58, 0.55),
	],
	[
		Color(0.30, 0.62, 0.22),
		Color(0.35, 0.55, 0.18),
		Color(0.22, 0.42, 0.15),
		Color(0.18, 0.45, 0.20),
		Color(0.08, 0.28, 0.10),
		Color(0.50, 0.50, 0.50),
		Color(0.55, 0.48, 0.42),
		Color(0.35, 0.33, 0.38),
		Color(0.92, 0.94, 0.96),
		Color(0.90, 0.25, 0.05),
	],
]

func _run() -> void:
	var atlas_width: int = ATLAS_COLS * HEX_W
	var atlas_height: int = ATLAS_ROWS * HEX_H

	var img := Image.create(atlas_width, atlas_height, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))

	for row in range(ATLAS_ROWS):
		for col in range(ATLAS_COLS):
			var color: Color = tile_colors[row][col]
			_draw_hex_tile(img, col * HEX_W, row * HEX_H, color)

	var dir := DirAccess.open("res://")
	if not dir.dir_exists("res://assets/tilesets/sprites"):
		dir.make_dir_recursive("res://assets/tilesets/sprites")

	var err := img.save_png("res://assets/tilesets/sprites/hex_atlas.png")
	if err == OK:
		print("Hex atlas generated: 10x2 grid, 20 hex tiles at res://assets/tilesets/sprites/hex_atlas.png")
	else:
		push_error("Failed to save hex atlas: " + str(err))

func _draw_hex_tile(img: Image, offset_x: int, offset_y: int, color: Color) -> void:
	var cx := HEX_W / 2.0
	var cy := HEX_H / 2.0
	var border_color := color.darkened(0.3)
	var highlight_color := color.lightened(0.15)

	# Pointy-top hex vertices
	var vertices: Array[Vector2] = []
	for i in range(6):
		var angle := PI / 6.0 + float(i) * PI / 3.0
		vertices.append(Vector2(
			cx + (HEX_W / 2.0 - 1.0) * cos(angle),
			cy + (HEX_H / 2.0 - 1.0) * sin(angle)
		))

	for y in range(HEX_H):
		for x in range(HEX_W):
			if _point_in_hex(float(x), float(y), vertices):
				var px: int = offset_x + x
				var py: int = offset_y + y
				# Border: 1px inside hex edge
				if _near_hex_edge(float(x), float(y), vertices, 1.5):
					img.set_pixel(px, py, border_color)
				elif float(y) < cy:
					img.set_pixel(px, py, highlight_color)
				else:
					img.set_pixel(px, py, color)

func _point_in_hex(px: float, py: float, vertices: Array[Vector2]) -> bool:
	# Ray casting algorithm
	var inside := false
	var n := vertices.size()
	var j := n - 1
	for i in range(n):
		var vi := vertices[i]
		var vj := vertices[j]
		if ((vi.y > py) != (vj.y > py)) and \
			(px < (vj.x - vi.x) * (py - vi.y) / (vj.y - vi.y) + vi.x):
			inside = not inside
		j = i
	return inside

func _near_hex_edge(px: float, py: float, vertices: Array[Vector2], threshold: float) -> bool:
	var n := vertices.size()
	for i in range(n):
		var a := vertices[i]
		var b := vertices[(i + 1) % n]
		var dist := _point_line_distance(px, py, a.x, a.y, b.x, b.y)
		if dist < threshold:
			return true
	return false

func _point_line_distance(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
	var dx := bx - ax
	var dy := by - ay
	var len_sq := dx * dx + dy * dy
	if len_sq < 0.001:
		return sqrt((px - ax) * (px - ax) + (py - ay) * (py - ay))
	var t := clampf(((px - ax) * dx + (py - ay) * dy) / len_sq, 0.0, 1.0)
	var proj_x := ax + t * dx
	var proj_y := ay + t * dy
	return sqrt((px - proj_x) * (px - proj_x) + (py - proj_y) * (py - proj_y))
