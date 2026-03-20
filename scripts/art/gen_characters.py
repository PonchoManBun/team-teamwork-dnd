#!/usr/bin/env python3
"""
Extract DawnLike character tiles into a sprite atlas.
Each character PNG has 2 animation frames (frame 0 and frame 1).
Sprites are combined into 32x16 double-width tiles (2 frames side by side).
"""

import os
import sys
import json
import re
import math
import tempfile
from pathlib import Path
from collections import defaultdict
from PIL import Image, ImageDraw, ImageFont

TILE_SIZE = 16
CHARACTERS_DIR = Path("art/DawnLike/Characters")
OUTPUT_DIR = Path("assets/generated")
TRANSPARENCY_THRESHOLD = 0.1

SPRITE_WIDTH = 32   # 2 frames side by side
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


def extract_character_name(filepath):
    name = filepath.stem
    match = re.match(r'^(.+?)(\d+)$', name)
    if match:
        return match.group(1).lower(), int(match.group(2))
    return name.lower(), 0


def process_character_png(png_path, temp_dir):
    print(f"Processing: {png_path.name}")
    image = Image.open(png_path)
    char_name, frame = extract_character_name(png_path)
    w, h = image.size
    cols, rows = w // TILE_SIZE, h // TILE_SIZE
    saved = 0
    idx = 0

    for row in range(rows):
        for col in range(cols):
            tile = image.crop((col * TILE_SIZE, row * TILE_SIZE,
                              (col + 1) * TILE_SIZE, (row + 1) * TILE_SIZE))
            if not is_tile_transparent(tile):
                tile.convert('RGBA').save(temp_dir / f"{char_name}-{idx}-{frame}.png")
                saved += 1
            idx += 1

    print(f"  {char_name} frame {frame}: {saved} tiles")


def collect_sprite_pairs(temp_dir):
    groups = defaultdict(list)
    for f in temp_dir.glob("*.png"):
        parts = f.stem.split('-')
        if len(parts) >= 3:
            char_name, sprite_num, frame = parts[0], parts[1], parts[2]
            groups[f"{char_name}-{sprite_num}"].append((int(frame), f))
    return groups


def create_double_sprite(path_0, path_1):
    f0 = Image.open(path_0).convert('RGBA')
    f1 = Image.open(path_1).convert('RGBA')
    combined = Image.new('RGBA', (SPRITE_WIDTH, SPRITE_HEIGHT), (0, 0, 0, 0))
    combined.paste(f0, (0, 0))
    combined.paste(f1, (TILE_SIZE, 0))
    return combined


def main():
    print("DawnLike Character Tile Processor")
    print("=" * 40)
    project_root = find_project_root()
    os.chdir(project_root)

    if not CHARACTERS_DIR.exists():
        print(f"Error: {CHARACTERS_DIR} not found. Run download_dawnlike.py first.")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    png_files = sorted(CHARACTERS_DIR.glob("*.png"))
    if not png_files:
        print("No PNG files found in Characters directory")
        return

    print(f"Found {len(png_files)} PNG files")

    with tempfile.TemporaryDirectory() as td:
        temp_dir = Path(td)
        for png in png_files:
            process_character_png(png, temp_dir)

        groups = collect_sprite_pairs(temp_dir)
        atlas_sprites = []

        for name, frames in sorted(groups.items()):
            frames.sort(key=lambda x: x[0])
            if len(frames) == 2:
                sprite = create_double_sprite(frames[0][1], frames[1][1])
            elif len(frames) == 1:
                sprite = create_double_sprite(frames[0][1], frames[0][1])
            else:
                continue
            atlas_sprites.append((name, sprite))

        # Add debug tile
        atlas_sprites.append(("debug", Image.new('RGBA', (SPRITE_WIDTH, SPRITE_HEIGHT), (255, 165, 0, 255))))

        spr = math.ceil(math.sqrt(len(atlas_sprites)))
        aw = max(1 << (spr * SPRITE_WIDTH - 1).bit_length(), 256)
        ah = max(1 << (math.ceil(len(atlas_sprites) / spr) * SPRITE_HEIGHT - 1).bit_length(), 256)

        print(f"\nCreating character atlas: {len(atlas_sprites)} sprites, {aw}x{ah}")
        atlas = Image.new('RGBA', (aw, ah), (0, 0, 0, 0))
        coords = {}

        for i, (name, img) in enumerate(atlas_sprites):
            x = (i % spr) * SPRITE_WIDTH
            y = (i // spr) * SPRITE_HEIGHT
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

        atlas.save(OUTPUT_DIR / "character_tiles.png")
        with open(OUTPUT_DIR / "character_tiles.json", 'w') as f:
            json.dump({"tileWidth": SPRITE_WIDTH, "tileHeight": SPRITE_HEIGHT, "sprites": coords}, f, indent=2)

        print("Created character_tiles.png + character_tiles.json")

    print("Done!")


if __name__ == "__main__":
    main()
