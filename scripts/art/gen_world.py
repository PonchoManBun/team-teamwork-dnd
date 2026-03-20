#!/usr/bin/env python3
"""
Extract DawnLike world tiles (Ground0, Floor, Wall, Decor0, Tile, Door0/1)
into a single atlas PNG + coordinate JSON.
"""

import os
import sys
import json
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TILE_SIZE = 16
OBJECTS_DIR = Path("art/DawnLike/Objects")
OUTPUT_DIR = Path("assets/generated")
TRANSPARENCY_THRESHOLD = 0.1

SPRITE_WIDTH = 16
SPRITE_HEIGHT = 16
WATERMARK = "DawnLike tiles by DawnBringer"


def find_project_root():
    current_dir = Path.cwd()
    for path in [current_dir] + list(current_dir.parents):
        if (path / "project.godot").exists():
            return path
    print("Warning: Could not find project.godot. Using current directory.")
    return current_dir


def is_tile_transparent(tile):
    if tile.mode != 'RGBA':
        tile = tile.convert('RGBA')
    pixels = list(tile.getdata())
    non_transparent = sum(1 for p in pixels if p[3] > 0)
    return (non_transparent / len(pixels)) < TRANSPARENCY_THRESHOLD


def get_pattern_map(tile_type):
    if tile_type == "wall":
        return {
            (0, 0): "se", (1, 0): "ew", (2, 0): "sw",
            (3, 0): "lone", (4, 0): "sew",
            (0, 1): "ns", (1, 1): "n",
            (3, 1): "nse", (4, 1): "nsew", (5, 1): "nsw",
            (0, 2): "ne", (2, 2): "nw", (4, 2): "new",
        }
    elif tile_type == "floor":
        return {
            (0, 0): "se", (1, 0): "sew", (2, 0): "sw",
            (3, 0): "s", (5, 0): "lone",
            (0, 1): "nse", (1, 1): "nsew", (2, 1): "nsw", (3, 1): "ns",
            (4, 1): "e", (5, 1): "ew", (6, 1): "w",
            (0, 2): "ne", (1, 2): "new", (2, 2): "nw", (3, 2): "n",
        }
    return {}


def process_ground(png_path, temp_dir):
    print(f"Processing ground tiles: {png_path}")
    image = Image.open(png_path)
    w, h = image.size
    cols, rows = w // TILE_SIZE, h // TILE_SIZE
    saved = 0
    idx = 0
    for row in range(rows):
        for col in range(cols):
            tile = image.crop((col * TILE_SIZE, row * TILE_SIZE,
                              (col + 1) * TILE_SIZE, (row + 1) * TILE_SIZE))
            if not is_tile_transparent(tile):
                tile.convert('RGBA').save(temp_dir / f"ground-{idx}.png")
                saved += 1
            idx += 1
    print(f"  Saved {saved}/{idx} ground tiles")


def process_floor_wall(png_path, temp_dir, tile_type):
    print(f"Processing {tile_type} tiles: {png_path}")
    image = Image.open(png_path)
    w, h = image.size
    cols, rows = w // TILE_SIZE, h // TILE_SIZE
    start_row = 3
    blocks_per_row = cols // 7
    available_rows = rows - start_row
    total_blocks = (available_rows // 3) * blocks_per_row
    pattern_map = get_pattern_map(tile_type)
    saved = 0

    for block_idx in range(total_blocks):
        block_row = (block_idx // blocks_per_row) * 3 + start_row
        block_col = (block_idx % blocks_per_row) * 7
        block_name = f"{tile_type}-{block_idx + 1}"

        for lr in range(3):
            for lc in range(7):
                ar, ac = block_row + lr, block_col + lc
                if ar >= rows or ac >= cols:
                    continue
                tile = image.crop((ac * TILE_SIZE, ar * TILE_SIZE,
                                  (ac + 1) * TILE_SIZE, (ar + 1) * TILE_SIZE))
                if is_tile_transparent(tile):
                    continue
                pattern = pattern_map.get((lc, lr))
                if not pattern:
                    continue
                tile.convert('RGBA').save(temp_dir / f"{block_name}-{pattern}.png")
                saved += 1

    print(f"  Saved {saved} {tile_type} tiles from {total_blocks} blocks")


def process_simple(png_path, temp_dir, prefix, start_row=0):
    print(f"Processing {prefix} tiles: {png_path}")
    image = Image.open(png_path)
    w, h = image.size
    cols, rows = w // TILE_SIZE, h // TILE_SIZE
    saved = 0
    idx = 0
    for row in range(start_row, rows):
        for col in range(cols):
            tile = image.crop((col * TILE_SIZE, row * TILE_SIZE,
                              (col + 1) * TILE_SIZE, (row + 1) * TILE_SIZE))
            if not is_tile_transparent(tile):
                tile.convert('RGBA').save(temp_dir / f"{prefix}-{idx}.png")
                saved += 1
            idx += 1
    print(f"  Saved {saved}/{idx} {prefix} tiles")


def calculate_atlas_size(n):
    import math
    spr = math.ceil(math.sqrt(n))
    aw = 1 << (spr * SPRITE_WIDTH - 1).bit_length()
    ah = 1 << (math.ceil(n / spr) * SPRITE_HEIGHT - 1).bit_length()
    return max(aw, 128), max(ah, 128), spr


def create_atlas(sprite_files):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    debug = Image.new('RGBA', (SPRITE_WIDTH, SPRITE_HEIGHT), (255, 165, 0, 255))
    debug_path = OUTPUT_DIR / "debug.png"
    debug.save(debug_path)
    sprite_files.append(debug_path)

    aw, ah, spr = calculate_atlas_size(len(sprite_files))
    print(f"Creating world atlas: {len(sprite_files)} sprites, {aw}x{ah}")

    atlas = Image.new('RGBA', (aw, ah), (0, 0, 0, 0))
    coords = {}
    for i, sf in enumerate(sprite_files):
        img = Image.open(sf).convert('RGBA')
        x = (i % spr) * SPRITE_WIDTH
        y = (i // spr) * SPRITE_HEIGHT
        atlas.paste(img, (x, y))
        coords[sf.stem] = [x, y]

    # Watermark
    draw = ImageDraw.Draw(atlas)
    font = ImageFont.load_default()
    try:
        bbox = draw.textbbox((0, 0), WATERMARK, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    except (AttributeError, ValueError):
        tw, th = len(WATERMARK) * 6, 10
    m = 4
    for dx in [-1, 0, 1]:
        for dy in [-1, 0, 1]:
            if dx or dy:
                draw.text((aw - tw - m + dx, ah - th - m + dy), WATERMARK, font=font, fill=(0, 0, 0, 255))
    draw.text((aw - tw - m, ah - th - m), WATERMARK, font=font, fill=(255, 255, 255, 255))

    atlas.save(OUTPUT_DIR / "world_tiles.png")
    with open(OUTPUT_DIR / "world_tiles.json", 'w') as f:
        json.dump({"tileSize": SPRITE_WIDTH, "sprites": coords}, f, indent=2)
    print(f"Created world_tiles.png + world_tiles.json")


def main():
    print("DawnLike World Tile Processor")
    print("=" * 40)
    project_root = find_project_root()
    os.chdir(project_root)

    if not OBJECTS_DIR.exists():
        print(f"Error: {OBJECTS_DIR} not found. Run download_dawnlike.py first.")
        sys.exit(1)

    world_files = [
        ("Ground0.png", "ground"), ("Floor.png", "floor"), ("Wall.png", "wall"),
        ("Decor0.png", "decor"), ("Tile.png", "tile"),
        ("Door0.png", "doors0"), ("Door1.png", "doors1"),
    ]

    missing = [f for f, _ in world_files if not (OBJECTS_DIR / f).exists()]
    if missing:
        print(f"Error: Missing files: {missing}")
        sys.exit(1)

    with tempfile.TemporaryDirectory() as td:
        temp_dir = Path(td)
        for filename, tile_type in world_files:
            path = OBJECTS_DIR / filename
            if tile_type == "ground":
                process_ground(path, temp_dir)
            elif tile_type in ("floor", "wall"):
                process_floor_wall(path, temp_dir, tile_type)
            elif tile_type == "decor":
                process_simple(path, temp_dir, "decor", start_row=4)
            else:
                process_simple(path, temp_dir, tile_type)

        sprites = sorted(temp_dir.glob("*.png"))
        if sprites:
            create_atlas(sprites)
        else:
            print("No sprites found!")
            sys.exit(1)

    print("Done!")


if __name__ == "__main__":
    main()
