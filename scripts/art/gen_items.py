#!/usr/bin/env python3
"""
Extract DawnLike item tiles into a sprite atlas.
Extracts all non-transparent 16x16 tiles from Items/*.png.
"""

import os
import sys
import json
import math
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TILE_SIZE = 16
ITEMS_DIR = Path("art/DawnLike/Items")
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


def process_item_png(png_path, temp_dir):
    print(f"Processing: {png_path.name}")
    image = Image.open(png_path)
    item_name = png_path.stem.lower()
    w, h = image.size
    cols, rows = w // TILE_SIZE, h // TILE_SIZE
    saved = 0
    idx = 0

    for row in range(rows):
        for col in range(cols):
            tile = image.crop((col * TILE_SIZE, row * TILE_SIZE,
                              (col + 1) * TILE_SIZE, (row + 1) * TILE_SIZE))
            if not is_tile_transparent(tile):
                tile.convert('RGBA').save(temp_dir / f"{item_name}-{idx}.png")
                saved += 1
            idx += 1

    print(f"  {item_name}: {saved} tiles")


def main():
    print("DawnLike Item Tile Processor")
    print("=" * 40)
    project_root = find_project_root()
    os.chdir(project_root)

    if not ITEMS_DIR.exists():
        print(f"Error: {ITEMS_DIR} not found. Run download_dawnlike.py first.")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    png_files = sorted(ITEMS_DIR.glob("*.png"))
    if not png_files:
        print("No PNG files found in Items directory")
        return

    print(f"Found {len(png_files)} PNG files")

    with tempfile.TemporaryDirectory() as td:
        temp_dir = Path(td)
        for png in png_files:
            process_item_png(png, temp_dir)

        sprites = sorted(temp_dir.glob("*.png"))
        if not sprites:
            print("No sprites found!")
            sys.exit(1)

        # Add debug tile
        debug = Image.new('RGBA', (SPRITE_WIDTH, SPRITE_HEIGHT), (255, 165, 0, 255))
        debug_path = OUTPUT_DIR / "debug_item.png"
        debug.save(debug_path)
        sprites.append(debug_path)

        spr = math.ceil(math.sqrt(len(sprites)))
        aw = max(1 << (spr * SPRITE_WIDTH - 1).bit_length(), 256)
        ah = max(1 << (math.ceil(len(sprites) / spr) * SPRITE_HEIGHT - 1).bit_length(), 256)

        print(f"\nCreating item atlas: {len(sprites)} sprites, {aw}x{ah}")
        atlas = Image.new('RGBA', (aw, ah), (0, 0, 0, 0))
        coords = {}

        for i, sf in enumerate(sprites):
            img = Image.open(sf).convert('RGBA')
            x = (i % spr) * SPRITE_WIDTH
            y = (i // spr) * SPRITE_HEIGHT
            atlas.paste(img, (x, y))
            coords[sf.stem] = [x, y]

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

        atlas.save(OUTPUT_DIR / "item_sprites.png")
        with open(OUTPUT_DIR / "item_sprites.json", 'w') as f:
            json.dump({"spriteSize": SPRITE_WIDTH, "sprites": coords}, f, indent=2)

        print("Created item_sprites.png + item_sprites.json")

    print("Done!")


if __name__ == "__main__":
    main()
