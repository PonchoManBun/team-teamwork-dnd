#!/usr/bin/env python3
"""
Build terrain_atlas.png for the game's TileType enum from DawnLike Floor.png.

DawnLike Floor.png contains 7-column x 3-row autotile blocks starting from
row 3 (first 3 rows are color swatches). The image is 21 tiles wide (3 blocks
per row) and 39 tiles tall.

This script maps Floor.png blocks to our 20 TileType enum values and builds
a 16-col x 20-row atlas (256x320 at 16px per cell).

Atlas layout per row (one row per TileType):
  Cols 0-3:  4 base variants
  Cols 4-15: 12 transition tiles from the 7x3 autotile block

The mapping is a best-guess based on visual appearance and will need
refinement after visual inspection.
"""

import os
import sys
import json
from pathlib import Path
from PIL import Image

TILE_SIZE = 16
ATLAS_COLS = 16
ATLAS_ROWS = 20
ATLAS_WIDTH = TILE_SIZE * ATLAS_COLS    # 256
ATLAS_HEIGHT = TILE_SIZE * ATLAS_ROWS   # 320

FLOOR_PNG = Path("art/DawnLike/Objects/Floor.png")
GROUND_PNG = Path("art/DawnLike/Objects/Ground0.png")
OUTPUT_PNG = Path("assets/tilesets/sprites/terrain_atlas.png")
OUTPUT_JSON = Path("assets/tilesets/sprites/terrain_atlas.json")

TILETYPE_NAMES = [
    "DEEP_WATER", "WATER", "SWAMP_WATER", "ICE", "SAND",
    "MUD", "CLAY", "DIRT", "FARMLAND", "GRAVEL",
    "GRASS", "TALL_GRASS", "UNDERGROWTH", "FOREST_FLOOR", "DENSE_FOREST",
    "STONE", "RUBBLE", "MOUNTAIN", "SNOW", "LAVA",
]

# Floor.png block layout:
# - 21 tiles wide = 3 blocks of 7 tiles per row
# - First 3 rows are color swatches; blocks start at row 3
# - Each block is 7 cols x 3 rows
# - 3 blocks per row, (39-3)/3 = 12 rows of blocks = 36 blocks total
#
# Block index = row_of_blocks * 3 + col_of_blocks
# where row_of_blocks = 0..11, col_of_blocks = 0..2

# Map Floor.png block index to TileType enum value.
# Visual inspection mapping (best-guess, refine after viewing):
#   Block 0  (row0, col0): gray cobblestone    -> STONE (15)
#   Block 1  (row0, col1): light stone/ice      -> SNOW (18)
#   Block 2  (row0, col2): green grass pattern   -> GRASS (10)
#   Block 3  (row1, col0): orange/sand tiles     -> SAND (4)
#   Block 4  (row1, col1): brown cobble          -> DIRT (7)
#   Block 5  (row1, col2): white/empty           -> (skip)
#   Block 6  (row2, col0): dark blue stone       -> DEEP_WATER (0)
#   Block 7  (row2, col1): dark gray             -> MOUNTAIN (17)
#   Block 8  (row2, col2): brown earth           -> MUD (5)
#   Block 9  (row3, col0): pink/peach tiles      -> CLAY (6)
#   Block 10 (row3, col1): orange brick          -> FARMLAND (8)
#   Block 11 (row3, col2): light cyan/blue       -> WATER (1)
#   Block 12 (row4, col0): red-brown brick       -> RUBBLE (16)
#   Block 13 (row4, col1): tan/orange wood       -> GRAVEL (9)
#   Block 14 (row4, col2): dark brown            -> FOREST_FLOOR (13)
#   Block 15 (row5, col0): dark slate            -> ICE (3) - dark variant
#   Block 16 (row5, col1): yellow planks         -> TALL_GRASS (11) - wheat
#   Block 17 (row5, col2): brown planks          -> UNDERGROWTH (12)
#   Block 18 (row6, col0): (if exists)           -> SWAMP_WATER (2)
#   Block 19 (row6, col1): (if exists)           -> DENSE_FOREST (14)
#   Block 20 (row6, col2): (if exists)           -> LAVA (19)

BLOCK_TO_TILETYPE = {
    0: 15,   # gray cobblestone -> STONE
    1: 18,   # light stone      -> SNOW
    2: 10,   # green grass      -> GRASS
    3: 4,    # orange/sand      -> SAND
    4: 7,    # brown cobble     -> DIRT
    6: 0,    # dark blue        -> DEEP_WATER
    7: 17,   # dark gray        -> MOUNTAIN
    8: 5,    # brown earth      -> MUD
    9: 6,    # pink/peach       -> CLAY
    10: 8,   # orange brick     -> FARMLAND
    11: 1,   # light cyan       -> WATER
    12: 16,  # red-brown        -> RUBBLE
    13: 9,   # tan/orange       -> GRAVEL
    14: 13,  # dark brown       -> FOREST_FLOOR
    15: 3,   # dark slate       -> ICE
    16: 11,  # yellow planks    -> TALL_GRASS
    17: 12,  # brown planks     -> UNDERGROWTH
    18: 2,   # -> SWAMP_WATER
    19: 14,  # -> DENSE_FOREST
    20: 19,  # -> LAVA
}

# Within each 7x3 autotile block, map positions to atlas columns.
# DawnLike floor autotile layout (matching gen_world.py pattern):
#   (0,0)=se   (1,0)=sew  (2,0)=sw   (3,0)=s    (5,0)=lone
#   (0,1)=nse  (1,1)=nsew (2,1)=nsw  (3,1)=ns
#   (4,1)=e    (5,1)=ew   (6,1)=w
#   (0,2)=ne   (1,2)=new  (2,2)=nw   (3,2)=n

# Our atlas columns:
#   0-3:  base variants
#   4:    N transition
#   5:    E transition
#   6:    S transition
#   7:    W transition
#   8:    NW outer
#   9:    NE outer
#   10:   SE outer
#   11:   SW outer
#   12:   NW inner (= nsew variant)
#   13:   NE inner
#   14:   SE inner
#   15:   SW inner

AUTOTILE_MAP = {
    # position -> atlas column
    (1, 0): 6,   # sew -> S
    (0, 1): 5,   # nse -> E
    (2, 1): 7,   # nsw -> W
    (1, 2): 4,   # new -> N
    (0, 0): 10,  # se -> SE outer
    (2, 0): 11,  # sw -> SW outer
    (0, 2): 9,   # ne -> NE outer
    (2, 2): 8,   # nw -> NW outer
    (3, 0): 12,  # s -> NW inner (single edge tiles as inner corners)
    (3, 1): 13,  # ns -> NE inner
    (4, 1): 14,  # e -> SE inner
    (5, 1): 15,  # ew -> SW inner
}

# Base variant positions within a 7x3 block
BASE_POSITIONS = [
    (1, 1),  # center (nsew) - main base
    (5, 0),  # lone tile - variant 1
    (6, 0),  # col 6 row 0 - variant 2
    (6, 1),  # col 6 row 1 - variant 3
]


def find_project_root():
    current_dir = Path.cwd()
    for path in [current_dir] + list(current_dir.parents):
        if (path / "project.godot").exists():
            return path
    return current_dir


def get_floor_block_tile(image, block_idx, local_col, local_row):
    """Extract a tile from a Floor.png block.

    Floor.png: 21 cols, blocks start at tile row 3.
    3 blocks per row (at tile cols 0, 7, 14).
    """
    blocks_per_row = 3
    block_row = block_idx // blocks_per_row
    block_col = block_idx % blocks_per_row

    tile_col = block_col * 7 + local_col
    tile_row = 3 + block_row * 3 + local_row  # +3 to skip swatch rows

    px_x = tile_col * TILE_SIZE
    px_y = tile_row * TILE_SIZE

    w, h = image.size
    if px_x + TILE_SIZE > w or px_y + TILE_SIZE > h:
        return None

    return image.crop((px_x, px_y, px_x + TILE_SIZE, px_y + TILE_SIZE))


def main():
    print("DawnLike Terrain Atlas Builder")
    print("=" * 40)

    project_root = find_project_root()
    os.chdir(project_root)

    if not FLOOR_PNG.exists():
        print(f"Error: {FLOOR_PNG} not found. Run download_dawnlike.py first.")
        sys.exit(1)

    floor_img = Image.open(FLOOR_PNG).convert('RGBA')
    fw, fh = floor_img.size
    print(f"Floor.png: {fw}x{fh} ({fw // TILE_SIZE}x{fh // TILE_SIZE} tiles)")

    # Calculate available blocks
    tile_cols = fw // TILE_SIZE  # 21
    tile_rows = fh // TILE_SIZE  # 39
    blocks_per_row = tile_cols // 7  # 3
    block_rows = (tile_rows - 3) // 3  # 12
    total_blocks = block_rows * blocks_per_row  # 36
    print(f"Available: {total_blocks} blocks ({blocks_per_row}/row, {block_rows} rows)")

    # Fallback colors for unmapped types
    FALLBACK_COLORS = {
        0:  (13, 20, 89),    1:  (38, 89, 179),   2:  (51, 89, 64),
        3:  (179, 217, 242), 4:  (217, 199, 115),  5:  (102, 77, 38),
        6:  (184, 133, 89),  7:  (140, 102, 56),   8:  (115, 89, 38),
        9:  (153, 148, 140), 10: (77, 158, 56),    11: (89, 140, 46),
        12: (56, 107, 38),   13: (46, 115, 51),    14: (20, 71, 26),
        15: (128, 128, 128), 16: (140, 122, 107),  17: (89, 84, 97),
        18: (235, 240, 245), 19: (230, 64, 13),
    }

    atlas = Image.new('RGBA', (ATLAS_WIDTH, ATLAS_HEIGHT), (0, 0, 0, 0))
    mapping = {}
    mapped_types = set()

    for block_idx, tiletype_idx in BLOCK_TO_TILETYPE.items():
        if block_idx >= total_blocks:
            print(f"  Block {block_idx} out of range, using fallback for {TILETYPE_NAMES[tiletype_idx]}")
            color = FALLBACK_COLORS[tiletype_idx]
            fb = Image.new('RGBA', (TILE_SIZE, TILE_SIZE), (*color, 255))
            for col in range(ATLAS_COLS):
                atlas.paste(fb, (col * TILE_SIZE, tiletype_idx * TILE_SIZE))
            mapped_types.add(tiletype_idx)
            continue

        row_y = tiletype_idx * TILE_SIZE

        # Base variants (cols 0-3)
        for var_idx, (lc, lr) in enumerate(BASE_POSITIONS):
            tile = get_floor_block_tile(floor_img, block_idx, lc, lr)
            if tile is None:
                # Fallback to center tile
                tile = get_floor_block_tile(floor_img, block_idx, 1, 1)
            if tile:
                atlas.paste(tile, (var_idx * TILE_SIZE, row_y))

        # Transition tiles (cols 4-15)
        for (lc, lr), atlas_col in AUTOTILE_MAP.items():
            tile = get_floor_block_tile(floor_img, block_idx, lc, lr)
            if tile:
                atlas.paste(tile, (atlas_col * TILE_SIZE, row_y))

        mapped_types.add(tiletype_idx)
        mapping[TILETYPE_NAMES[tiletype_idx]] = {
            "block_index": block_idx,
            "tiletype_index": tiletype_idx,
        }

    # Fill unmapped rows with fallback colors
    for tt_idx in range(ATLAS_ROWS):
        if tt_idx not in mapped_types:
            color = FALLBACK_COLORS.get(tt_idx, (128, 128, 128))
            fb = Image.new('RGBA', (TILE_SIZE, TILE_SIZE), (*color, 255))
            for col in range(ATLAS_COLS):
                atlas.paste(fb, (col * TILE_SIZE, tt_idx * TILE_SIZE))
            print(f"  Fallback for {TILETYPE_NAMES[tt_idx]} (no block mapped)")

    OUTPUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(OUTPUT_PNG)
    with open(OUTPUT_JSON, 'w') as f:
        json.dump({
            "tileSize": TILE_SIZE,
            "atlasSize": [ATLAS_WIDTH, ATLAS_HEIGHT],
            "cols": ATLAS_COLS,
            "rows": ATLAS_ROWS,
            "mapping": mapping,
        }, f, indent=2)

    print(f"\nCreated terrain atlas: {ATLAS_WIDTH}x{ATLAS_HEIGHT}")
    print(f"  {len(mapping)} TileTypes mapped from Floor.png blocks")
    print(f"  {ATLAS_ROWS - len(mapping)} TileTypes using fallback colors")
    print(f"  Output: {OUTPUT_PNG}")
    print("Done!")


if __name__ == "__main__":
    main()
