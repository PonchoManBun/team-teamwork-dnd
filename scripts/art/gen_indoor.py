#!/usr/bin/env python3
"""
Extract IndoorRPG tiles into an indoor atlas PNG + coordinate JSON.
Skips if art/IndoorRPG/ is not present (optional tileset).
"""

import os
import sys
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TILE_SIZE = 16
INDOOR_DIR = Path("art/IndoorRPG")
OUTPUT_DIR = Path("assets/generated")
MAGENTA_THRESHOLD = 0.9
WATERMARK = "IndoorRPG tileset"


def find_project_root():
    current_dir = Path.cwd()
    for path in [current_dir] + list(current_dir.parents):
        if (path / "project.godot").exists():
            return path
    print("Warning: Could not find project.godot. Using current directory.")
    return current_dir


def is_tile_empty(tile):
    tile_rgba = tile.convert('RGBA')
    pixels = list(tile_rgba.getdata())
    total = len(pixels)
    empty = 0
    for r, g, b, a in pixels:
        if a == 0 or (r >= 250 and g <= 5 and b >= 250):
            empty += 1
    return (empty / total) >= MAGENTA_THRESHOLD


def extract_tiles(image_path, prefix):
    print(f"Processing: {image_path}")
    image = Image.open(image_path)
    w, h = image.size
    cols, rows = w // TILE_SIZE, h // TILE_SIZE
    print(f"  Grid: {cols}x{rows}")

    tiles = []
    idx = 0
    for row in range(rows):
        for col in range(cols):
            tile = image.crop((col * TILE_SIZE, row * TILE_SIZE,
                              (col + 1) * TILE_SIZE, (row + 1) * TILE_SIZE))
            if is_tile_empty(tile):
                idx += 1
                continue

            tile_rgba = tile.convert('RGBA')
            pixels = list(tile_rgba.getdata())
            new_px = [(0, 0, 0, 0) if (r >= 250 and g <= 5 and b >= 250) else (r, g, b, a)
                      for r, g, b, a in pixels]
            tile_rgba.putdata(new_px)
            tiles.append((f"{prefix}-{idx}", tile_rgba))
            idx += 1

    print(f"  Extracted {len(tiles)} tiles")
    return tiles


def main():
    print("IndoorRPG Tile Processor")
    print("=" * 40)
    project_root = find_project_root()
    os.chdir(project_root)

    if not INDOOR_DIR.exists():
        print(f"IndoorRPG directory not found at {INDOOR_DIR}. Skipping (optional).")
        return

    main_tileset = INDOOR_DIR / "tilesetformattedupdate1.png"
    extra_tileset = INDOOR_DIR / "16x16extratiles.png"

    for f in [main_tileset, extra_tileset]:
        if not f.exists():
            print(f"Error: {f} not found")
            sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    all_tiles = []
    all_tiles.extend(extract_tiles(main_tileset, "indoor"))
    all_tiles.extend(extract_tiles(extra_tileset, "indoor-extra"))

    if not all_tiles:
        print("No tiles found!")
        sys.exit(1)

    all_tiles.append(("debug", Image.new('RGBA', (TILE_SIZE, TILE_SIZE), (255, 165, 0, 255))))

    spr = math.ceil(math.sqrt(len(all_tiles)))
    aw = max(1 << (spr * TILE_SIZE - 1).bit_length(), 128)
    ah = max(1 << (math.ceil(len(all_tiles) / spr) * TILE_SIZE - 1).bit_length(), 128)

    print(f"\nCreating indoor atlas: {len(all_tiles)} sprites, {aw}x{ah}")
    atlas = Image.new('RGBA', (aw, ah), (0, 0, 0, 0))
    coords = {}

    for i, (name, img) in enumerate(all_tiles):
        x = (i % spr) * TILE_SIZE
        y = (i // spr) * TILE_SIZE
        atlas.paste(img, (x, y))
        coords[name] = [x, y]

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

    atlas.save(OUTPUT_DIR / "indoor_tiles.png")
    with open(OUTPUT_DIR / "indoor_tiles.json", 'w') as f:
        json.dump({"tileSize": TILE_SIZE, "sprites": coords}, f, indent=2)
    print("Created indoor_tiles.png + indoor_tiles.json")
    print("Done!")


if __name__ == "__main__":
    main()
