class_name WorldConstants
extends RefCounted

# Chunk dimensions
const CHUNK_SIZE: int = 32  # 32x32 tiles per chunk = 1024 tiles

# Top-down tile dimensions (square)
const TILE_WIDTH: int = 16
const TILE_HEIGHT: int = 16

# Map scale — Stardew Valley sized tiles (2.5 ft per tile)
const FEET_PER_TILE: float = 2.5
const MILES_PER_TILE: float = FEET_PER_TILE / 5280.0

# Hex grid (strategic level) — pointy-top, odd-r offset
const HEX_SIZE: int = 70          # outer radius in pixels
const HEX_WIDTH: int = 121        # sqrt(3) * 70, rounded
const HEX_HEIGHT: int = 140       # 2 * 70
const MILES_PER_HEX: float = 60.0
const HEX_COLS: int = 50
const HEX_ROWS: int = 34

# Hex atlas layout (same tile order as square atlas)
const HEX_ATLAS_COLUMNS: int = 10
const HEX_ATLAS_ROWS: int = 2

# Rendering
const RENDER_DISTANCE: int = 3  # chunks in each direction from camera

# Atlas layout — 16 cols x 20 rows (4 variants + 12 transitions per terrain)
const ATLAS_COLUMNS: int = 16
const ATLAS_ROWS: int = 20
const VARIANT_COUNT: int = 4

# Tile types — mapped to D&D 5e SRD terrain via Open5e
enum TileType {
	# Row 0: Water & low elevation (0-9)
	DEEP_WATER = 0,     # Ocean depths — impassable without swim/magic
	WATER = 1,          # Shallow water — difficult terrain, underwater combat rules
	SWAMP_WATER = 2,    # Stagnant marsh — difficult terrain, disease risk (Sewer Plague)
	ICE = 3,            # Frozen water — difficult terrain, DC 10 Dex or fall prone
	SAND = 4,           # Beach/desert — difficult terrain in dunes
	MUD = 5,            # Wet lowland — difficult terrain
	CLAY = 6,           # Riverbank — normal terrain
	DIRT = 7,           # Dry path — normal terrain
	FARMLAND = 8,       # Tilled soil — normal terrain, near settlements
	GRAVEL = 9,         # Loose rock — normal terrain

	# Row 1: Mid/high elevation & vegetation (10-19)
	GRASS = 10,         # Plains/grassland — normal terrain
	TALL_GRASS = 11,    # Overgrown meadow — half cover, lightly obscured
	UNDERGROWTH = 12,   # Dense brush — difficult terrain, half cover, lightly obscured
	FOREST_FLOOR = 13,  # Light forest — half cover from trunks
	DENSE_FOREST = 14,  # Thick forest — difficult, 3/4 cover, heavily obscured
	STONE = 15,         # Rocky ground — normal terrain
	RUBBLE = 16,        # Ruins/debris — difficult terrain, half cover
	MOUNTAIN = 17,      # Mountain rock — difficult terrain, half cover, fall risk
	SNOW = 18,          # Arctic — difficult terrain, exhaustion risk (cold)
	LAVA = 19,          # Volcanic — impassable, fire damage on contact
}

# Transition directions — columns 4-15 in the atlas
enum TransDir {
	N = 0, E = 1, S = 2, W = 3,
	NW_OUTER = 4, NE_OUTER = 5, SE_OUTER = 6, SW_OUTER = 7,
	NW_INNER = 8, NE_INNER = 9, SE_INNER = 10, SW_INNER = 11,
}

# Terrain visual priority (low -> high). Higher-priority terrain overlays onto lower.
const TERRAIN_PRIORITY: Dictionary = {
	TileType.DEEP_WATER:   0,
	TileType.WATER:        1,
	TileType.SWAMP_WATER:  2,
	TileType.ICE:          3,
	TileType.SAND:         4,
	TileType.MUD:          5,
	TileType.CLAY:         6,
	TileType.DIRT:         7,
	TileType.FARMLAND:     8,
	TileType.GRAVEL:       9,
	TileType.GRASS:        10,
	TileType.TALL_GRASS:   11,
	TileType.UNDERGROWTH:  12,
	TileType.FOREST_FLOOR: 13,
	TileType.DENSE_FOREST: 14,
	TileType.STONE:        15,
	TileType.RUBBLE:       16,
	TileType.MOUNTAIN:     17,
	TileType.SNOW:         18,
	TileType.LAVA:         19,
}

# Atlas coordinate helpers — row = tile_type enum value, col depends on usage
static func get_base_atlas_coord(tile_type: int, variant: int) -> Vector2i:
	return Vector2i(variant % VARIANT_COUNT, tile_type)

static func get_transition_atlas_coord(tile_type: int, direction: int) -> Vector2i:
	return Vector2i(4 + direction, tile_type)

# D&D 5e combat properties per tile (from Open5e SRD)
# [max_hp, hardness, movement_cost, cover_bonus, obscurement, is_traversable, is_aquatic, hazard]
# movement_cost: 1.0 = normal, 2.0 = difficult terrain
# cover_bonus: 0 = none, 2 = half (+2 AC/Dex), 5 = three-quarters (+5 AC/Dex)
# obscurement: 0 = none, 1 = light (disadv Perception), 2 = heavy (blinded)
# hazard: "none", "drowning", "disease", "prone", "fire", "cold", "falling"
const TILE_PROPERTIES: Dictionary = {
	#                        HP  Hard  Move  Cover  Obsc  Trav   Aqua   Hazard
	TileType.DEEP_WATER:   [  0,  0,  2.0,    0,    0,  false,  true, "drowning"],
	TileType.WATER:        [  0,  0,  2.0,    0,    0,   true,  true, "drowning"],
	TileType.SWAMP_WATER:  [  0,  0,  2.0,    0,    1,   true,  true, "disease"],
	TileType.ICE:          [  0,  0,  2.0,    0,    0,   true, false, "prone"],
	TileType.SAND:         [ 20,  1,  2.0,    0,    0,   true, false, "none"],
	TileType.MUD:          [ 15,  1,  2.0,    0,    0,   true, false, "none"],
	TileType.CLAY:         [ 25,  1,  1.0,    0,    0,   true, false, "none"],
	TileType.DIRT:         [ 30,  1,  1.0,    0,    0,   true, false, "none"],
	TileType.FARMLAND:     [ 20,  1,  1.0,    0,    0,   true, false, "none"],
	TileType.GRAVEL:       [ 40,  2,  1.0,    0,    0,   true, false, "none"],
	TileType.GRASS:        [ 30,  1,  1.0,    0,    0,   true, false, "none"],
	TileType.TALL_GRASS:   [ 15,  1,  1.0,    2,    1,   true, false, "none"],
	TileType.UNDERGROWTH:  [ 25,  1,  2.0,    2,    1,   true, false, "none"],
	TileType.FOREST_FLOOR: [ 50,  2,  1.0,    2,    0,   true, false, "none"],
	TileType.DENSE_FOREST: [ 80,  3,  2.0,    5,    2,   true, false, "none"],
	TileType.STONE:        [ 80,  3,  1.0,    0,    0,   true, false, "none"],
	TileType.RUBBLE:       [ 60,  2,  2.0,    2,    0,   true, false, "none"],
	TileType.MOUNTAIN:     [150,  5,  2.0,    2,    0,   true, false, "falling"],
	TileType.SNOW:         [ 15,  1,  2.0,    0,    0,   true, false, "cold"],
	TileType.LAVA:         [  0,  0,  1.0,    0,    0,  false, false, "fire"],
}

# Property array indices
const PROP_MAX_HP: int = 0
const PROP_HARDNESS: int = 1
const PROP_MOVEMENT_COST: int = 2
const PROP_COVER_BONUS: int = 3
const PROP_OBSCUREMENT: int = 4
const PROP_TRAVERSABLE: int = 5
const PROP_AQUATIC: int = 6
const PROP_HAZARD: int = 7

# Colors for placeholder atlas generation — each visually distinct
const TILE_COLORS: Dictionary = {
	TileType.DEEP_WATER:   Color(0.05, 0.08, 0.35),   # Very dark blue
	TileType.WATER:        Color(0.15, 0.35, 0.70),   # Medium blue
	TileType.SWAMP_WATER:  Color(0.20, 0.35, 0.25),   # Murky green-brown
	TileType.ICE:          Color(0.70, 0.85, 0.95),   # Pale ice blue
	TileType.SAND:         Color(0.85, 0.78, 0.45),   # Warm sandy yellow
	TileType.MUD:          Color(0.40, 0.30, 0.15),   # Dark brown
	TileType.CLAY:         Color(0.72, 0.52, 0.35),   # Terracotta/orange-brown
	TileType.DIRT:         Color(0.55, 0.40, 0.22),   # Medium brown
	TileType.FARMLAND:     Color(0.45, 0.35, 0.15),   # Rich dark soil
	TileType.GRAVEL:       Color(0.60, 0.58, 0.55),   # Light gray-brown
	TileType.GRASS:        Color(0.30, 0.62, 0.22),   # Bright green
	TileType.TALL_GRASS:   Color(0.35, 0.55, 0.18),   # Yellow-green
	TileType.UNDERGROWTH:  Color(0.22, 0.42, 0.15),   # Dark olive green
	TileType.FOREST_FLOOR: Color(0.18, 0.45, 0.20),   # Forest green
	TileType.DENSE_FOREST: Color(0.08, 0.28, 0.10),   # Very dark green
	TileType.STONE:        Color(0.50, 0.50, 0.50),   # Medium gray
	TileType.RUBBLE:       Color(0.55, 0.48, 0.42),   # Warm gray-brown
	TileType.MOUNTAIN:     Color(0.35, 0.33, 0.38),   # Dark blue-gray
	TileType.SNOW:         Color(0.92, 0.94, 0.96),   # Near-white
	TileType.LAVA:         Color(0.90, 0.25, 0.05),   # Bright orange-red
}

# Tile display names for UI/debug
const TILE_NAMES: Dictionary = {
	TileType.DEEP_WATER:   "Deep Water",
	TileType.WATER:        "Water",
	TileType.SWAMP_WATER:  "Swamp",
	TileType.ICE:          "Ice",
	TileType.SAND:         "Sand",
	TileType.MUD:          "Mud",
	TileType.CLAY:         "Clay",
	TileType.DIRT:         "Dirt",
	TileType.FARMLAND:     "Farmland",
	TileType.GRAVEL:       "Gravel",
	TileType.GRASS:        "Grass",
	TileType.TALL_GRASS:   "Tall Grass",
	TileType.UNDERGROWTH:  "Undergrowth",
	TileType.FOREST_FLOOR: "Forest",
	TileType.DENSE_FOREST: "Dense Forest",
	TileType.STONE:        "Stone",
	TileType.RUBBLE:       "Rubble",
	TileType.MOUNTAIN:     "Mountain",
	TileType.SNOW:         "Snow",
	TileType.LAVA:         "Lava",
}
