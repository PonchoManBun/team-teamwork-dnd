#!/usr/bin/env python3
"""Phase 3: Assemble generated tiles back into spritesheet PNGs.

Reads the tile catalog and pastes generated 16x16 tiles into spritesheets
matching the exact dimensions of the original DawnLike sheets. Unused tile
positions are left transparent (or copied from originals as fallback).

Output: assets/generated/sheets/{TilesetName}.png
"""

import json
import os
from PIL import Image

BASE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(BASE, "..", "..")
OUT = os.path.join(PROJECT, "assets", "generated")

TILE_SIZE = 16


def run_assembler(catalog_path=None, fallback_to_original=True):
    """Assemble generated tiles into full spritesheets.

    Args:
        catalog_path: path to tile_catalog.json
        fallback_to_original: if True, copy original DawnLike tiles for
                             positions that weren't generated
    """
    if catalog_path is None:
        catalog_path = os.path.join(OUT, "tile_catalog.json")

    with open(catalog_path) as f:
        catalog = json.load(f)

    tiles = catalog["tiles"]
    tileset_dims = catalog["tileset_dims"]
    tiles_dir = os.path.join(OUT, "tiles")
    sheets_dir = os.path.join(OUT, "sheets")
    os.makedirs(sheets_dir, exist_ok=True)

    # Group tiles by tileset
    by_tileset = {}
    for tile in tiles:
        ts = tile["tileset"]
        if ts not in by_tileset:
            by_tileset[ts] = []
        by_tileset[ts].append(tile)

    print(f"Assembling {len(by_tileset)} spritesheets...")

    for ts_name, ts_tiles in sorted(by_tileset.items()):
        if ts_name not in tileset_dims:
            print(f"  WARNING: No dimensions for tileset '{ts_name}', skipping")
            continue

        dims = tileset_dims[ts_name]
        img_w = dims["img_w"]
        img_h = dims["img_h"]
        source_path = os.path.join(PROJECT, dims["source_path"])

        print(f"  {ts_name}: {img_w}x{img_h} ({len(ts_tiles)} generated tiles)")

        # Start with either transparent or original as base
        if fallback_to_original and os.path.exists(source_path):
            sheet = Image.open(source_path).convert("RGBA")
            if sheet.size != (img_w, img_h):
                print(f"    WARNING: Size mismatch, expected {img_w}x{img_h}, got {sheet.size}")
                sheet = sheet.resize((img_w, img_h), Image.NEAREST)
        else:
            sheet = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))

        # Paste generated tiles into correct positions
        pasted = 0
        for tile in ts_tiles:
            gen_path = os.path.join(tiles_dir, ts_name, f"{tile['gid']}.png")
            if not os.path.exists(gen_path):
                continue

            gen_tile = Image.open(gen_path).convert("RGBA")
            x = tile["col"] * TILE_SIZE
            y = tile["row"] * TILE_SIZE

            # Validate position is within bounds
            if x + TILE_SIZE > img_w or y + TILE_SIZE > img_h:
                print(f"    WARNING: GID {tile['gid']} position ({x},{y}) out of bounds")
                continue

            sheet.paste(gen_tile, (x, y))
            pasted += 1

        sheet_path = os.path.join(sheets_dir, f"{ts_name}.png")
        sheet.save(sheet_path)
        print(f"    -> {sheet_path} ({pasted}/{len(ts_tiles)} tiles placed)")

    print(f"\nSheets saved to: {sheets_dir}")


if __name__ == "__main__":
    run_assembler()
