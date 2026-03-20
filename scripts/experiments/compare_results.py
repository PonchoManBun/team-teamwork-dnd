#!/usr/bin/env python3
"""Compare tile art from different experiment approaches side by side.

Generates a comparison grid PNG showing all tile types across all
available experiment directories (hf_api, local_sd, manual).
"""

import sys
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SPRITES_DIR = PROJECT_ROOT / "assets" / "tilesets" / "sprites"

TILE_ORDER = [
    "DEEP_WATER", "WATER", "SWAMP_WATER", "ICE", "SAND",
    "MUD", "CLAY", "DIRT", "FARMLAND", "GRAVEL",
    "GRASS", "TALL_GRASS", "UNDERGROWTH", "FOREST_FLOOR", "DENSE_FOREST",
    "STONE", "RUBBLE", "MOUNTAIN", "SNOW", "LAVA",
]

EXPERIMENT_DIRS = [
    ("HF API", "experiment_hf_api"),
    ("Local SD", "experiment_local_sd"),
    ("Manual", "experiment_manual"),
]


def make_comparison_grid(tile_type="square"):
    """Create a comparison grid for either square or hex tiles.

    Args:
        tile_type: "square" (32x32) or "hex" (121x140)
    """
    if tile_type == "square":
        tw, th = 32, 32
        suffix = ""
        scale = 4  # Scale up for visibility
    else:
        tw, th = 121, 140
        suffix = "_hex"
        scale = 1

    # Find which experiment dirs have tiles
    available = []
    for label, dirname in EXPERIMENT_DIRS:
        d = SPRITES_DIR / dirname
        if d.exists() and any(d.glob("*.png")):
            available.append((label, d))

    if not available:
        print(f"No experiment tiles found for {tile_type} comparison")
        return

    n_approaches = len(available)
    n_tiles = len(TILE_ORDER)

    # Layout: columns = tile types, rows = approaches
    cell_w = tw * scale
    cell_h = th * scale
    header_h = 20
    label_w = 80

    grid_w = label_w + n_tiles * cell_w
    grid_h = header_h + n_approaches * cell_h

    img = Image.new("RGB", (grid_w, grid_h), (40, 40, 40))
    draw = ImageDraw.Draw(img)

    # Column headers (tile names)
    for i, name in enumerate(TILE_ORDER):
        x = label_w + i * cell_w
        short = name[:6]
        draw.text((x + 2, 2), short, fill=(200, 200, 200))

    # Row labels and tiles
    for row_idx, (label, tile_dir) in enumerate(available):
        y = header_h + row_idx * cell_h
        draw.text((2, y + cell_h // 2 - 6), label, fill=(200, 200, 200))

        for col_idx, name in enumerate(TILE_ORDER):
            x = label_w + col_idx * cell_w
            tile_path = tile_dir / f"{name.lower()}{suffix}.png"

            if tile_path.exists():
                tile = Image.open(tile_path).convert("RGB")
                tile = tile.resize((cell_w, cell_h), Image.NEAREST)
                img.paste(tile, (x, y))
            else:
                # Draw empty cell with border
                draw.rectangle([x, y, x + cell_w - 1, y + cell_h - 1],
                              outline=(80, 80, 80))

    output = SPRITES_DIR / f"comparison_{tile_type}.png"
    img.save(str(output))
    print(f"  Comparison grid saved: {output}")


def main():
    print("=== Generating Comparison Grids ===")
    make_comparison_grid("square")
    make_comparison_grid("hex")
    print("Done.")


if __name__ == "__main__":
    main()
