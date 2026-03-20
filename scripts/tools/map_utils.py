"""Shared utilities for map extraction tools."""

import json
import os
from pathlib import Path
from PIL import Image
import numpy as np
import cv2

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
MAP_IMAGE_PATH = PROJECT_ROOT / "HighRes (with Saltmarsh).jpg"
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
DATA_DIR = Path(__file__).resolve().parent / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"

OUTPUT_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)

# Game world extents (from sword_coast_config.gd)
NORTH_EXTENT = -1520.0
SOUTH_EXTENT = 1520.0
WEST_EXTENT = -2400.0
EAST_EXTENT = 2400.0
WORLD_WIDTH = EAST_EXTENT - WEST_EXTENT   # 4800
WORLD_HEIGHT = SOUTH_EXTENT - NORTH_EXTENT  # 3040

# Game grid size (chunks) — ~8.6 mi/cell in both axes
GRID_COLS = 600
GRID_ROWS = 380

# Hex map grid (strategic level) — 60 mi/hex, Civ 5 style
HEX_COLS = 50
HEX_ROWS = 34

# High-resolution classified grid (matches WATER_MASK resolution)
HIRES_W = 3840
HIRES_H = 2480


def load_calibration():
    """Load calibration data from JSON."""
    cal_path = OUTPUT_DIR / "map_calibration.json"
    if not cal_path.exists():
        raise FileNotFoundError(
            f"Calibration file not found: {cal_path}\n"
            "Run map_calibration.py first."
        )
    with open(cal_path) as f:
        return json.load(f)


def load_map_cropped(cal=None):
    """Load the map image cropped to content bounds. Returns PIL Image.

    Uses PIL crop before numpy conversion to keep memory under ~250MB on Jetson.
    """
    if cal is None:
        cal = load_calibration()
    bounds = cal["content_bounds"]
    img = Image.open(MAP_IMAGE_PATH)
    img = img.crop((bounds["x1"], bounds["y1"], bounds["x2"], bounds["y2"]))
    return img


def pixel_to_normalized(px, py, cal=None):
    """Convert content-area pixel coords to normalized (0-1) coords."""
    if cal is None:
        cal = load_calibration()
    bounds = cal["content_bounds"]
    w = bounds["x2"] - bounds["x1"]
    h = bounds["y2"] - bounds["y1"]
    return px / w, py / h


def normalized_to_game(lon, lat):
    """Convert normalized coords (0-1) to game world coords."""
    game_x = lon * WORLD_WIDTH + WEST_EXTENT
    game_y = lat * WORLD_HEIGHT + NORTH_EXTENT
    return game_x, game_y


def pixel_to_game(px, py, cal=None):
    """Convert content-area pixel coords to game coords."""
    lon, lat = pixel_to_normalized(px, py, cal)
    return normalized_to_game(lon, lat)


def save_json(data, path):
    """Save data as formatted JSON."""
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
    print(f"  Saved: {path}")


# TileType enum mirroring WorldConstants.gd
class TileType:
    DEEP_WATER = 0
    WATER = 1
    SWAMP_WATER = 2
    ICE = 3
    SAND = 4
    MUD = 5
    CLAY = 6
    DIRT = 7
    FARMLAND = 8
    GRAVEL = 9
    GRASS = 10
    TALL_GRASS = 11
    UNDERGROWTH = 12
    FOREST_FLOOR = 13
    DENSE_FOREST = 14
    STONE = 15
    RUBBLE = 16
    MOUNTAIN = 17
    SNOW = 18
    LAVA = 19

TILE_NAMES = {
    0: "DEEP_WATER", 1: "WATER", 2: "SWAMP_WATER", 3: "ICE",
    4: "SAND", 5: "MUD", 6: "CLAY", 7: "DIRT",
    8: "FARMLAND", 9: "GRAVEL", 10: "GRASS", 11: "TALL_GRASS",
    12: "UNDERGROWTH", 13: "FOREST_FLOOR", 14: "DENSE_FOREST", 15: "STONE",
    16: "RUBBLE", 17: "MOUNTAIN", 18: "SNOW", 19: "LAVA",
}

# Colors matching WorldConstants.gd TILE_COLORS (as 0-255 RGB)
TILE_COLORS = {
    0:  (13, 20, 89),      # DEEP_WATER
    1:  (38, 89, 179),     # WATER
    2:  (51, 89, 64),      # SWAMP_WATER
    3:  (179, 217, 242),   # ICE
    4:  (217, 199, 115),   # SAND
    5:  (102, 77, 38),     # MUD
    6:  (184, 133, 89),    # CLAY
    7:  (140, 102, 56),    # DIRT
    8:  (115, 89, 38),     # FARMLAND
    9:  (153, 148, 140),   # GRAVEL
    10: (77, 158, 56),     # GRASS
    11: (89, 140, 46),     # TALL_GRASS
    12: (56, 107, 38),     # UNDERGROWTH
    13: (46, 115, 51),     # FOREST_FLOOR
    14: (20, 71, 26),      # DENSE_FOREST
    15: (128, 128, 128),   # STONE
    16: (140, 122, 107),   # RUBBLE
    17: (89, 84, 97),      # MOUNTAIN
    18: (235, 240, 245),   # SNOW
    19: (230, 64, 13),     # LAVA
}

# Water resolution used by coastline/island extraction
# Higher resolution (2x) preserves coastal detail lost by downsampling
WATER_MASK_W = 3840
WATER_MASK_H = 2480


def load_terrain_grid():
    """Load the classified terrain grid as a numpy array."""
    grid_path = OUTPUT_DIR / "terrain_grid.json"
    if not grid_path.exists():
        raise FileNotFoundError(
            f"Terrain grid not found: {grid_path}\n"
            "Run extract_terrain.py first."
        )
    with open(grid_path) as f:
        data = json.load(f)
    return np.array(data["grid"], dtype=np.uint8)


def load_locations():
    """Load extracted locations list."""
    loc_path = OUTPUT_DIR / "sword_coast_locations.json"
    if not loc_path.exists():
        raise FileNotFoundError(
            f"Locations not found: {loc_path}\n"
            "Run extract_locations.py first."
        )
    with open(loc_path) as f:
        data = json.load(f)
    return data["locations"]


def generate_water_mask(resolution=None):
    """Generate a binary ocean mask from the high-res map image.

    Returns (ocean_mask, scale_x, scale_y) where:
      - ocean_mask: uint8 array (255=ocean, 0=land) at the given resolution
      - scale_x, scale_y: factors to convert mask coords back to content-pixel coords
    """
    if resolution is None:
        resolution = (WATER_MASK_W, WATER_MASK_H)
    w, h = resolution

    cal = load_calibration()
    pil_img = load_map_cropped(cal)
    content_w, content_h = pil_img.size
    scale_x = content_w / w
    scale_y = content_h / h

    pil_small = pil_img.resize((w, h), Image.LANCZOS)
    pil_img.close()

    rgb = np.array(pil_small)
    pil_small.close()
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

    # Water detection: blue hue with moderate+ saturation
    h_ch, s_ch = hsv[:, :, 0], hsv[:, :, 1]
    water = ((h_ch >= 83) & (h_ch <= 105) & (s_ch > 70)).astype(np.uint8) * 255

    # Light morphological cleanup — small kernel to preserve coastal detail
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    water = cv2.morphologyEx(water, cv2.MORPH_CLOSE, kernel, iterations=1)
    water = cv2.morphologyEx(water, cv2.MORPH_OPEN, kernel, iterations=1)

    # Flood-fill from left edge to isolate the ocean body
    flood_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
    for seed_y in range(5, h - 5, 10):
        if water[seed_y, 0] == 255:
            cv2.floodFill(water, flood_mask, (0, seed_y), 128)

    # Also seed from bottom-left quadrant (ocean wraps under continent)
    for seed_x in range(0, w // 3, 15):
        for seed_y in range(h * 2 // 3, h - 5, 15):
            if water[seed_y, seed_x] == 255:
                cv2.floodFill(water, flood_mask, (seed_x, seed_y), 128)

    # Extract flood-filled ocean (value 128) as the ocean mask
    result = ((water == 128)).astype(np.uint8) * 255

    return result, scale_x, scale_y


def save_debug_image(img, filename):
    """Save a debug image (numpy BGR array) to the output directory."""
    path = OUTPUT_DIR / filename
    cv2.imwrite(str(path), img)
    print(f"  Saved: {path}")
