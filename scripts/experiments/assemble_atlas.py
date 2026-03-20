#!/usr/bin/env python3
"""Assemble individual tile PNGs into atlas textures for Godot.

Creates two atlas types:
- Square atlas: 20x 32x32 tiles -> 320x64 (10 cols x 2 rows)
- Hex atlas: 20x 121x140 tiles -> 1210x280 (10 cols x 2 rows)

Both support optional Stardew palette quantization.
"""

import sys
import argparse
import numpy as np
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stardew_palette import quantize_to_palette

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SPRITES_DIR = PROJECT_ROOT / "assets" / "tilesets" / "sprites"

# Tile type order matching WorldConstants atlas layout
TILE_ORDER = [
    # Row 0
    "DEEP_WATER", "WATER", "SWAMP_WATER", "ICE", "SAND",
    "MUD", "CLAY", "DIRT", "FARMLAND", "GRAVEL",
    # Row 1
    "GRASS", "TALL_GRASS", "UNDERGROWTH", "FOREST_FLOOR", "DENSE_FOREST",
    "STONE", "RUBBLE", "MOUNTAIN", "SNOW", "LAVA",
]


def assemble_square_atlas(tile_dir, output_path, quantize=False):
    """Assemble 20x 32x32 PNGs into a 320x64 atlas.

    Args:
        tile_dir: directory containing {tilename}.png files (32x32)
        output_path: where to save the atlas
        quantize: whether to apply Stardew palette quantization
    """
    tile_w, tile_h = 32, 32
    cols, rows = 10, 2
    atlas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.uint8)

    for idx, name in enumerate(TILE_ORDER):
        row = idx // cols
        col = idx % cols

        tile_path = Path(tile_dir) / f"{name.lower()}.png"
        if tile_path.exists():
            img = Image.open(tile_path).convert("RGBA")
            img = img.resize((tile_w, tile_h), Image.NEAREST)
            tile = np.array(img)
        else:
            # Placeholder: transparent
            tile = np.zeros((tile_h, tile_w, 4), dtype=np.uint8)

        if quantize and tile[:, :, 3].any():
            rgb = tile[:, :, :3]
            rgb = quantize_to_palette(rgb)
            tile[:, :, :3] = rgb

        y0 = row * tile_h
        x0 = col * tile_w
        atlas[y0:y0 + tile_h, x0:x0 + tile_w] = tile

    Image.fromarray(atlas).save(str(output_path))
    print(f"  Square atlas saved: {output_path}")
    return atlas


def assemble_hex_atlas(tile_dir, output_path, quantize=False):
    """Assemble 20x 121x140 PNGs into a 1210x280 atlas.

    Args:
        tile_dir: directory containing {tilename}_hex.png files (121x140)
        output_path: where to save the atlas
        quantize: whether to apply Stardew palette quantization
    """
    tile_w, tile_h = 121, 140
    cols, rows = 10, 2
    atlas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.uint8)

    for idx, name in enumerate(TILE_ORDER):
        row = idx // cols
        col = idx % cols

        tile_path = Path(tile_dir) / f"{name.lower()}_hex.png"
        if tile_path.exists():
            img = Image.open(tile_path).convert("RGBA")
            img = img.resize((tile_w, tile_h), Image.NEAREST)
            tile = np.array(img)
        else:
            tile = np.zeros((tile_h, tile_w, 4), dtype=np.uint8)

        if quantize and tile[:, :, 3].any():
            rgb = tile[:, :, :3]
            rgb = quantize_to_palette(rgb)
            tile[:, :, :3] = rgb

        y0 = row * tile_h
        x0 = col * tile_w
        atlas[y0:y0 + tile_h, x0:x0 + tile_w] = tile

    Image.fromarray(atlas).save(str(output_path))
    print(f"  Hex atlas saved: {output_path}")
    return atlas


def main():
    parser = argparse.ArgumentParser(description="Assemble tile PNGs into atlas")
    parser.add_argument("tile_dir", help="Directory containing tile PNGs")
    parser.add_argument("--quantize", action="store_true", help="Apply Stardew palette quantization")
    parser.add_argument("--type", choices=["square", "hex", "both"], default="both")
    args = parser.parse_args()

    tile_dir = Path(args.tile_dir)
    if not tile_dir.exists():
        print(f"ERROR: {tile_dir} not found")
        return

    if args.type in ("square", "both"):
        out = tile_dir / "terrain_atlas.png"
        assemble_square_atlas(tile_dir, out, args.quantize)

    if args.type in ("hex", "both"):
        out = tile_dir / "hex_atlas.png"
        assemble_hex_atlas(tile_dir, out, args.quantize)


if __name__ == "__main__":
    main()
