#!/usr/bin/env python3
"""Stardew Valley-inspired warm pixel art palette and tile description mappings.

Provides:
- 40-color Stardew Valley warm palette
- TileType -> descriptive keywords for AI generation
- Palette quantization function (snap RGB to nearest palette color)
"""

import numpy as np

# 40-color Stardew Valley warm palette (RGB tuples)
# Organized by category: water, earth, vegetation, stone, special
STARDEW_PALETTE = [
    # Water (6)
    (20, 30, 80),      # Deep ocean
    (40, 70, 140),     # Ocean
    (55, 100, 170),    # Water
    (80, 140, 195),    # Shallow water
    (120, 175, 210),   # Light water
    (170, 210, 230),   # Ice/pale water

    # Sand/Earth (8)
    (180, 155, 90),    # Light sand
    (155, 130, 70),    # Sand
    (120, 95, 50),     # Dirt
    (90, 70, 35),      # Dark dirt
    (100, 75, 40),     # Mud
    (160, 115, 75),    # Clay
    (140, 100, 55),    # Brown earth
    (80, 55, 25),      # Dark mud

    # Vegetation (10)
    (50, 120, 35),     # Bright grass
    (70, 145, 45),     # Light grass
    (45, 100, 30),     # Medium grass
    (60, 130, 40),     # Tall grass
    (35, 85, 25),      # Dark grass
    (25, 70, 20),      # Forest green
    (15, 50, 15),      # Dense forest
    (40, 95, 30),      # Undergrowth
    (90, 120, 35),     # Yellow-green
    (110, 85, 30),     # Farmland brown-green

    # Stone/Mountain (6)
    (130, 130, 130),   # Light gray
    (100, 100, 105),   # Medium gray
    (75, 75, 80),      # Dark gray
    (60, 58, 65),      # Mountain dark
    (120, 110, 100),   # Warm gray (rubble)
    (140, 135, 125),   # Gravel

    # Snow/Ice (4)
    (230, 235, 240),   # Pure snow
    (200, 215, 225),   # Light snow
    (160, 185, 200),   # Ice blue
    (140, 165, 185),   # Dark ice

    # Special (6)
    (200, 60, 20),     # Lava bright
    (160, 40, 10),     # Lava dark
    (100, 130, 60),    # Swamp green
    (70, 100, 50),     # Dark swamp
    (175, 145, 80),    # Warm highlight
    (55, 45, 35),      # Dark shadow
]

PALETTE_ARRAY = np.array(STARDEW_PALETTE, dtype=np.uint8)  # (40, 3)

# TileType name -> descriptive keywords for AI image generation
TILE_DESCRIPTIONS = {
    "DEEP_WATER":   "deep ocean water, dark blue waves, seafloor visible, bubbles",
    "WATER":        "calm shallow water, blue ripples, gentle waves, lake surface",
    "SWAMP_WATER":  "murky swamp water, green brown, lily pads, reeds, fog",
    "ICE":          "frozen ice sheet, cracked surface, blue white, frost crystals",
    "SAND":         "sandy beach, golden sand, small shells, footprints, dunes",
    "MUD":          "wet mud, dark brown puddles, squelching earth, footprints",
    "CLAY":         "orange clay earth, terracotta ground, cracked dry patches",
    "DIRT":         "packed dirt path, brown earth, small pebbles, worn trail",
    "FARMLAND":     "tilled farmland, crop rows, rich dark soil, small sprouts",
    "GRAVEL":       "loose gravel path, small stones, gray pebbles, rocky ground",
    "GRASS":        "green grass field, wildflowers, clover patches, sunshine",
    "TALL_GRASS":   "tall waving grass, meadow, seed heads, butterflies",
    "UNDERGROWTH":  "dense undergrowth, ferns, fallen leaves, mushrooms, shade",
    "FOREST_FLOOR": "forest floor, tree roots, dappled light, moss, fallen leaves",
    "DENSE_FOREST": "thick dark forest, tangled trees, canopy shadow, ancient wood",
    "STONE":        "flat stone ground, gray rock surface, lichen, cracks",
    "RUBBLE":       "scattered rubble, broken stone, ruins, crumbled walls",
    "MOUNTAIN":     "rocky mountain terrain, steep cliff, boulders, altitude",
    "SNOW":         "fresh white snow, snowdrifts, frozen ground, winter landscape",
    "LAVA":         "flowing lava, molten rock, orange glow, volcanic cracks, heat",
}


def quantize_to_palette(image, palette=None):
    """Snap every pixel in an RGB image to the nearest Stardew palette color.

    Args:
        image: numpy array (H, W, 3) uint8 RGB
        palette: optional (N, 3) uint8 array, defaults to STARDEW_PALETTE

    Returns:
        numpy array (H, W, 3) uint8 RGB quantized to palette
    """
    if palette is None:
        palette = PALETTE_ARRAY

    h, w = image.shape[:2]
    pixels = image.reshape(-1, 3).astype(np.float32)  # (H*W, 3)
    pal = palette.astype(np.float32)  # (N, 3)

    # Compute squared distances to each palette color
    # Using broadcasting: (H*W, 1, 3) - (1, N, 3) -> (H*W, N, 3)
    diff = pixels[:, np.newaxis, :] - pal[np.newaxis, :, :]
    dist_sq = np.sum(diff * diff, axis=2)  # (H*W, N)
    nearest = np.argmin(dist_sq, axis=1)   # (H*W,)

    result = palette[nearest].reshape(h, w, 3)
    return result
