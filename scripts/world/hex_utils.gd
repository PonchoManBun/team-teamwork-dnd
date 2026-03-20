class_name HexUtils
extends RefCounted

## Hex coordinate utilities for pointy-top offset (odd-r) hex grid.
##
## Coordinate systems:
## - Offset (col, row): storage coordinates, odd rows shifted right
## - Axial (q, r): hex math coordinates
## - Cube (q, r, s): q + r + s = 0, best for distance/neighbors
##
## Layout: pointy-top hexagons, odd-r offset (odd rows shifted +0.5 col)

# --- Offset <-> Axial <-> Cube conversions ---

static func offset_to_axial(col: int, row: int) -> Vector2i:
	var q := col - (row - (row & 1)) / 2
	var r := row
	return Vector2i(q, r)

static func axial_to_offset(q: int, r: int) -> Vector2i:
	var col := q + (r - (r & 1)) / 2
	var row := r
	return Vector2i(col, row)

static func axial_to_cube(q: int, r: int) -> Vector3i:
	return Vector3i(q, r, -q - r)

static func cube_to_axial(cube: Vector3i) -> Vector2i:
	return Vector2i(cube.x, cube.y)

static func offset_to_cube(col: int, row: int) -> Vector3i:
	var ax := offset_to_axial(col, row)
	return axial_to_cube(ax.x, ax.y)

static func cube_to_offset(cube: Vector3i) -> Vector2i:
	var ax := cube_to_axial(cube)
	return axial_to_offset(ax.x, ax.y)

# --- Distance ---

static func hex_distance(col1: int, row1: int, col2: int, row2: int) -> int:
	var a := offset_to_cube(col1, row1)
	var b := offset_to_cube(col2, row2)
	return (absi(a.x - b.x) + absi(a.y - b.y) + absi(a.z - b.z)) / 2

# --- Neighbors ---

# Odd-r offset neighbor directions
# Even rows and odd rows have different neighbor offsets
const EVEN_ROW_DIRS: Array[Vector2i] = [
	Vector2i(1, 0), Vector2i(0, -1), Vector2i(-1, -1),
	Vector2i(-1, 0), Vector2i(-1, 1), Vector2i(0, 1),
]
const ODD_ROW_DIRS: Array[Vector2i] = [
	Vector2i(1, 0), Vector2i(1, -1), Vector2i(0, -1),
	Vector2i(-1, 0), Vector2i(0, 1), Vector2i(1, 1),
]

static func get_neighbors(col: int, row: int) -> Array[Vector2i]:
	var dirs: Array[Vector2i]
	if row & 1 == 0:
		dirs = EVEN_ROW_DIRS
	else:
		dirs = ODD_ROW_DIRS

	var result: Array[Vector2i] = []
	for d in dirs:
		result.append(Vector2i(col + d.x, row + d.y))
	return result

# --- Pixel conversions (pointy-top) ---

## Convert hex offset coords to pixel position (center of hex).
## Uses WorldConstants hex size constants.
static func hex_to_pixel(col: int, row: int) -> Vector2:
	var hex_w := float(WorldConstants.HEX_WIDTH)
	var hex_h := float(WorldConstants.HEX_HEIGHT)

	var x := float(col) * hex_w
	if row & 1 == 1:
		x += hex_w * 0.5  # Odd rows shifted right

	var y := float(row) * hex_h * 0.75  # Rows overlap by 1/4

	return Vector2(x, y)

## Convert pixel position to nearest hex offset coords.
static func pixel_to_hex(pixel: Vector2) -> Vector2i:
	var hex_w := float(WorldConstants.HEX_WIDTH)
	var hex_h := float(WorldConstants.HEX_HEIGHT)
	var row_height := hex_h * 0.75

	# Approximate row
	var row := roundi(pixel.y / row_height)
	# Adjust x for odd row offset
	var adj_x := pixel.x
	if row & 1 == 1:
		adj_x -= hex_w * 0.5
	var col := roundi(adj_x / hex_w)

	# Check this hex and its neighbors to find closest center
	var best_coord := Vector2i(col, row)
	var best_dist := pixel.distance_squared_to(hex_to_pixel(col, row))

	for neighbor in get_neighbors(col, row):
		var center := hex_to_pixel(neighbor.x, neighbor.y)
		var dist := pixel.distance_squared_to(center)
		if dist < best_dist:
			best_dist = dist
			best_coord = neighbor

	return best_coord

## Check if hex coordinate is within the map bounds.
static func is_valid_hex(col: int, row: int) -> bool:
	return col >= 0 and col < WorldConstants.HEX_COLS \
		and row >= 0 and row < WorldConstants.HEX_ROWS
