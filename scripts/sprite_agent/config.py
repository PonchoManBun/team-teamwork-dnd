"""Constants, paths, and configuration for the sprite agent pipeline."""

from pathlib import Path

# Project root (team-teamwork-dnd/)
PROJECT_ROOT = Path(__file__).parent.parent.parent

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
ASSETS_DIR = PROJECT_ROOT / "assets"

# Input
INBOX_DIR = ASSETS_DIR / "tilesets" / "sprites" / "inbox"

# Review intermediates
REVIEW_DIR = Path(__file__).parent / "_review"
CROPS_DIR = REVIEW_DIR / "crops"
CROPS_MANIFEST_PATH = REVIEW_DIR / "crops_manifest.json"

# Output directories
TERRAIN_DIR = ASSETS_DIR / "tilesets" / "sprites"
CHARACTER_DIR = ASSETS_DIR / "characters"
PROPS_DIR = ASSETS_DIR / "props"
EFFECTS_DIR = ASSETS_DIR / "effects"
REFERENCE_DIR = ASSETS_DIR / "reference"
MANIFEST_PATH = ASSETS_DIR / "asset_manifest.json"

# Atlas constants (matching world_constants.gd)
TILE_SIZE = 16
ATLAS_COLS = 16
ATLAS_ROWS = 20
VARIANT_COUNT = 4
ATLAS_WIDTH = TILE_SIZE * ATLAS_COLS   # 256
ATLAS_HEIGHT = TILE_SIZE * ATLAS_ROWS  # 320

# Terrain type names (matching TileType enum order 0-19)
TERRAIN_NAMES = [
    "DEEP_WATER", "WATER", "SWAMP_WATER", "ICE", "SAND",
    "MUD", "CLAY", "DIRT", "FARMLAND", "GRAVEL",
    "GRASS", "TALL_GRASS", "UNDERGROWTH", "FOREST_FLOOR", "DENSE_FOREST",
    "STONE", "RUBBLE", "MOUNTAIN", "SNOW", "LAVA",
]

# Terrain canonical colors (from world_constants.gd TILE_COLORS, converted to 0-255 RGB)
TERRAIN_COLORS = {
    0:  (13, 20, 89),       # DEEP_WATER
    1:  (38, 89, 179),      # WATER
    2:  (51, 89, 64),       # SWAMP_WATER
    3:  (179, 217, 242),    # ICE
    4:  (217, 199, 115),    # SAND
    5:  (102, 77, 38),      # MUD
    6:  (184, 133, 89),     # CLAY
    7:  (140, 102, 56),     # DIRT
    8:  (115, 89, 38),      # FARMLAND
    9:  (153, 148, 140),    # GRAVEL
    10: (77, 158, 56),      # GRASS
    11: (89, 140, 46),      # TALL_GRASS
    12: (56, 107, 38),      # UNDERGROWTH
    13: (46, 115, 51),      # FOREST_FLOOR
    14: (20, 71, 26),       # DENSE_FOREST
    15: (128, 128, 128),    # STONE
    16: (140, 122, 107),    # RUBBLE
    17: (89, 84, 97),       # MOUNTAIN
    18: (235, 240, 245),    # SNOW
    19: (230, 64, 13),      # LAVA
}

# Character size classes (width, height) in pixels
SIZE_CLASSES = {
    "small":  (24, 32),
    "medium": (32, 48),
    "large":  (48, 64),
}

# Background removal
DEFAULT_BG_THRESHOLD = 35
EFFECTS_BG_THRESHOLD = 25

# Supported image extensions
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class AssetType:
    TERRAIN = "terrain"
    CHARACTER = "character"
    PROPS = "props"
    EFFECTS = "effects"
    DEBRIS = "debris"
    SCENE_REF = "scene_ref"

    ALL = [TERRAIN, CHARACTER, PROPS, EFFECTS, DEBRIS, SCENE_REF]
