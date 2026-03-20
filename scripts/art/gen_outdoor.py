#!/usr/bin/env python3
"""
Extract DawnLike outdoor tiles (Ground0, Tree0, Fence, Floor rows 0-2)
into a single atlas PNG + coordinate JSON.
"""

import os
import sys
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TILE_SIZE = 16
OBJECTS_DIR = Path("art/DawnLike/Objects")
OUTPUT_DIR = Path("assets/generated")
MAGENTA_THRESHOLD = 0.9
WATERMARK = "DawnLike outdoor tileset"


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


def extract_tiles(image_path, prefix, max_rows=None):
    print(f"Processing: {image_path}")
    image = Image.open(image_path)
    w, h = image.size
    cols = w // TILE_SIZE
    rows = min(h // TILE_SIZE, max_rows) if max_rows else h // TILE_SIZE
    print(f"  Grid: {cols}x{rows}")

    tiles = []
    skipped = 0
    idx = 0
    for row in range(rows):
        for col in range(cols):
            tile = image.crop((col * TILE_SIZE, row * TILE_SIZE,
                              (col + 1) * TILE_SIZE, (row + 1) * TILE_SIZE))
            if is_tile_empty(tile):
                skipped += 1
                idx += 1
                continue

            # Replace magenta with transparency
            tile_rgba = tile.convert('RGBA')
            pixels = list(tile_rgba.getdata())
            new_px = [(0, 0, 0, 0) if (r >= 250 and g <= 5 and b >= 250) else (r, g, b, a)
                      for r, g, b, a in pixels]
            tile_rgba.putdata(new_px)
            tiles.append((f"{prefix}-{idx}", tile_rgba))
            idx += 1

    print(f"  Extracted {len(tiles)} tiles (skipped {skipped})")
    return tiles


def create_atlas(all_tiles):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    all_tiles.append(("debug", Image.new('RGBA', (TILE_SIZE, TILE_SIZE), (255, 165, 0, 255))))

    spr = math.ceil(math.sqrt(len(all_tiles)))
    aw = max(1 << (spr * TILE_SIZE - 1).bit_length(), 128)
    ah = max(1 << (math.ceil(len(all_tiles) / spr) * TILE_SIZE - 1).bit_length(), 128)

    print(f"Creating outdoor atlas: {len(all_tiles)} sprites, {aw}x{ah}")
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

    atlas.save(OUTPUT_DIR / "outdoor_tiles.png")
    with open(OUTPUT_DIR / "outdoor_tiles.json", 'w') as f:
        json.dump({"tileSize": TILE_SIZE, "sprites": coords}, f, indent=2)
    print("Created outdoor_tiles.png + outdoor_tiles.json")


def main():
    print("DawnLike Outdoor Tile Processor")
    print("=" * 40)
    project_root = find_project_root()
    os.chdir(project_root)

    if not OBJECTS_DIR.exists():
        print(f"Error: {OBJECTS_DIR} not found. Run download_dawnlike.py first.")
        sys.exit(1)

    sources = {
        "ground0": OBJECTS_DIR / "Ground0.png",
        "tree0": OBJECTS_DIR / "Tree0.png",
        "fence": OBJECTS_DIR / "Fence.png",
        "floor": OBJECTS_DIR / "Floor.png",
    }

    for name, path in sources.items():
        if not path.exists():
            print(f"Error: {path} not found")
            sys.exit(1)

    all_tiles = []
    all_tiles.extend(extract_tiles(sources["ground0"], "ground0"))
    all_tiles.extend(extract_tiles(sources["tree0"], "tree0"))
    all_tiles.extend(extract_tiles(sources["fence"], "fence"))
    all_tiles.extend(extract_tiles(sources["floor"], "outdoor-floor", max_rows=3))

    print(f"\nTotal tiles: {len(all_tiles)}")
    if all_tiles:
        create_atlas(all_tiles)
    else:
        print("No tiles found!")
        sys.exit(1)

    print("Done!")


if __name__ == "__main__":
    main()
