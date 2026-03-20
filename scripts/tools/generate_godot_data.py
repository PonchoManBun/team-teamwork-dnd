#!/usr/bin/env python3
"""Step 4: Generate Godot-consumable data from extraction outputs.

Creates:
- assets/terrain_influence.png (1920x1240 RGB influence map, high-res)
  R = elevation influence (128=neutral, >128=raise, <128=lower)
  G = moisture influence (same encoding)
  B = temperature influence (same encoding)

- assets/terrain_influence_game.png (300x190 RGB influence map for tactical)

- assets/hex_terrain.json (50x34 dominant terrain per hex)

- assets/sword_coast_locations.json (location data for game use)
"""

import sys
import json
import shutil
import numpy as np
import cv2
from PIL import Image
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    OUTPUT_DIR, ASSETS_DIR, save_json, TileType, GRID_COLS, GRID_ROWS,
    load_terrain_grid, HEX_COLS, HEX_ROWS, HIRES_W, HIRES_H
)


# Mapping from TileType to (elevation, moisture, temperature) influence offsets.
# Values in range [-1.0, 1.0] where:
#   elevation: negative=lower (water), positive=higher (mountain)
#   moisture:  negative=drier, positive=wetter
#   temperature: negative=colder, positive=warmer
TILE_INFLUENCES = {
    TileType.DEEP_WATER:   (-1.0,  0.8, 0.0),
    TileType.WATER:        (-0.6,  0.6, 0.0),
    TileType.SWAMP_WATER:  (-0.3,  0.9, 0.1),
    TileType.ICE:          (-0.4,  0.3, -0.8),
    TileType.SAND:         (-0.1, -0.6,  0.4),
    TileType.MUD:          (-0.2,  0.5,  0.1),
    TileType.CLAY:         (-0.1,  0.2,  0.0),
    TileType.DIRT:         ( 0.0, -0.2,  0.0),
    TileType.FARMLAND:     ( 0.0,  0.1,  0.2),
    TileType.GRAVEL:       ( 0.2, -0.3,  0.0),
    TileType.GRASS:        ( 0.1,  0.1,  0.1),
    TileType.TALL_GRASS:   ( 0.1,  0.2,  0.1),
    TileType.UNDERGROWTH:  ( 0.1,  0.4,  0.0),
    TileType.FOREST_FLOOR: ( 0.15, 0.5,  0.0),
    TileType.DENSE_FOREST: ( 0.2,  0.7,  0.0),
    TileType.STONE:        ( 0.4, -0.2, -0.1),
    TileType.RUBBLE:       ( 0.3, -0.2,  0.0),
    TileType.MOUNTAIN:     ( 0.8, -0.1, -0.3),
    TileType.SNOW:         ( 0.5,  0.2, -0.7),
    TileType.LAVA:         ( 0.6, -0.4,  0.9),
}


def create_influence_map(terrain_grid):
    """Create RGB influence map from terrain classification.

    Each channel encodes an influence value:
      0 = maximum negative influence (-1.0)
      128 = neutral (0.0)
      255 = maximum positive influence (+1.0)
    """
    h, w = terrain_grid.shape
    influence = np.full((h, w, 3), 128, dtype=np.uint8)

    for tile_type, (elev, moist, temp) in TILE_INFLUENCES.items():
        mask = terrain_grid == tile_type
        if not np.any(mask):
            continue
        # Convert [-1, 1] to [0, 255]
        r = int(np.clip(elev * 127 + 128, 0, 255))
        g = int(np.clip(moist * 127 + 128, 0, 255))
        b = int(np.clip(temp * 127 + 128, 0, 255))
        influence[mask] = (r, g, b)

    return influence


def main():
    print("=== Generate Godot Data ===")

    # Try to load high-res terrain grid first, fall back to game grid
    hires_path = OUTPUT_DIR / "terrain_hires.npy"
    if hires_path.exists():
        print("Loading high-res terrain grid...")
        hires_grid = np.load(str(hires_path))
        print(f"  High-res grid size: {hires_grid.shape[1]} x {hires_grid.shape[0]}")

        # Create high-res influence map (1920x1240)
        print("Creating high-res terrain influence map...")
        influence_hires = create_influence_map(hires_grid)
        influence_hires = cv2.GaussianBlur(influence_hires, (9, 9), 1.0)

        # Save high-res influence map
        influence_path = ASSETS_DIR / "terrain_influence.png"
        Image.fromarray(influence_hires).save(str(influence_path))
        print(f"  Saved: {influence_path}")

        # Also save debug scaled version
        debug_scale = max(1, 2400 // hires_grid.shape[1])
        debug_large = cv2.resize(influence_hires,
                                 (hires_grid.shape[1] * debug_scale,
                                  hires_grid.shape[0] * debug_scale),
                                 interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(str(OUTPUT_DIR / "terrain_influence_debug.png"),
                    cv2.cvtColor(debug_large, cv2.COLOR_RGB2BGR))
        print(f"  Saved debug: {OUTPUT_DIR / 'terrain_influence_debug.png'}")

        # Export visual terrain grid (no region reclass) as grayscale PNG for Godot UI
        print("Exporting visual terrain map PNG for Godot...")
        visual_path = OUTPUT_DIR / "terrain_hires_visual.npy"
        if visual_path.exists():
            visual_grid = np.load(str(visual_path))
            print(f"  Visual grid size: {visual_grid.shape[1]} x {visual_grid.shape[0]}")
        else:
            print("  WARNING: visual grid not found, using full grid for UI")
            visual_grid = hires_grid
        classified_png_path = ASSETS_DIR / "terrain_classified_map.png"
        classified_img = Image.fromarray(visual_grid, mode='L')
        classified_img.save(str(classified_png_path), optimize=False)
        print(f"  Saved: {classified_png_path} ({visual_grid.shape[1]}x{visual_grid.shape[0]})")
    else:
        # Fallback to game grid
        print("Loading terrain grid (game resolution)...")
        terrain_grid = load_terrain_grid()
        print(f"  Grid size: {terrain_grid.shape[1]} x {terrain_grid.shape[0]}")

        print("Creating terrain influence map...")
        influence = create_influence_map(terrain_grid)
        influence = cv2.GaussianBlur(influence, (5, 5), 1.0)

        influence_path = ASSETS_DIR / "terrain_influence.png"
        Image.fromarray(influence).save(str(influence_path))
        print(f"  Saved: {influence_path}")

        debug_large = cv2.resize(influence, (GRID_COLS * 4, GRID_ROWS * 4),
                                 interpolation=cv2.INTER_NEAREST)
        cv2.imwrite(str(OUTPUT_DIR / "terrain_influence_debug.png"),
                    cv2.cvtColor(debug_large, cv2.COLOR_RGB2BGR))
        print(f"  Saved debug: {OUTPUT_DIR / 'terrain_influence_debug.png'}")

    # Copy hex terrain data to assets
    print("Copying hex terrain data to assets...")
    hex_src = OUTPUT_DIR / "hex_terrain.json"
    hex_dst = ASSETS_DIR / "hex_terrain.json"
    if hex_src.exists():
        shutil.copy2(hex_src, hex_dst)
        print(f"  Copied: {hex_dst}")
    else:
        print(f"  WARNING: {hex_src} not found. Run extract_terrain.py first.")

    # Copy location data to assets
    print("Copying location data to assets...")
    loc_src = OUTPUT_DIR / "sword_coast_locations.json"
    loc_dst = ASSETS_DIR / "sword_coast_locations.json"
    if loc_src.exists():
        shutil.copy2(loc_src, loc_dst)
        print(f"  Copied: {loc_dst}")
    else:
        print(f"  WARNING: {loc_src} not found. Run extract_locations.py first.")

    print("Done.")


if __name__ == "__main__":
    main()
