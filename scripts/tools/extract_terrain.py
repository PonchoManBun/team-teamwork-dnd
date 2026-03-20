#!/usr/bin/env python3
"""Step 2: Terrain Color Classification — classify map pixels into TileTypes.

Pipeline:
1. Load image, crop to calibrated content bounds
2. Downsample to 1920x1240 (high-res, ~5x5 source pixels each)
3. Convert to HSV, classify pixels with priority-ordered HSV cascades
4. Region-aware post-classification to reduce fallback
5. Transition zones at terrain boundaries + river/coast overlays
6. Output dual resolution:
   - High-res classified grid (1920x1240) for tactical sub-tile seeding
   - Hex grid (50x34) with dominant terrain per hex via majority vote

Output:
- scripts/tools/output/terrain_classified.png       (debug visualization)
- scripts/tools/output/terrain_classified_work.png   (high-res debug)
- scripts/tools/output/terrain_grid.json             (300x190 TileType array)
- scripts/tools/output/terrain_hires.npy             (1920x1240 classified grid)
- scripts/tools/output/hex_terrain.json              (50x34 hex dominant terrain)
"""

import sys
import json
import numpy as np
import cv2
from PIL import Image
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    load_calibration, load_map_cropped, OUTPUT_DIR, save_json,
    TileType, TILE_NAMES, TILE_COLORS, GRID_COLS, GRID_ROWS,
    HEX_COLS, HEX_ROWS, HIRES_W, HIRES_H
)

# Working resolution — matches WATER_MASK for consistency
WORK_W = HIRES_W
WORK_H = HIRES_H

# Special value for unclassified pixels
UNKNOWN = 255


def classify_terrain(hsv):
    """Classify HSV image into TileType values using priority-ordered cascades.

    Args:
        hsv: numpy array of shape (H, W, 3) in OpenCV HSV (H: 0-179, S: 0-255, V: 0-255)

    Returns:
        numpy array of shape (H, W) with TileType values
    """
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    result = np.full(hsv.shape[:2], UNKNOWN, dtype=np.uint8)

    # Better text/ink mask: very dark OR dark + desaturated (ink outlines)
    ink_mask = (v < 60) | ((v < 100) & (s < 20))
    result[ink_mask] = UNKNOWN

    not_ink = ~ink_mask

    # Priority-ordered classification — first match wins
    # HSV ranges tuned for the 2015 WotC map's artistic style

    # 1. Deep water — saturated blue, darker values
    mask = (not_ink
            & (h >= 85) & (h <= 105)
            & (s > 130)
            & (v < 175))
    result[mask & (result == UNKNOWN)] = TileType.DEEP_WATER

    # 2. Water — blue hue, moderate+ saturation
    mask = (not_ink
            & (h >= 83) & (h <= 105)
            & (s > 80))
    result[mask & (result == UNKNOWN)] = TileType.WATER

    # 3. Snow — very low saturation, very high value, cool hues only
    mask = (not_ink
            & (s < 35)
            & (v > 210)
            & (h >= 85) & (h <= 130))
    result[mask & (result == UNKNOWN)] = TileType.SNOW

    # 4. Ice — pale blue-white, slightly more saturated than snow
    mask = (not_ink
            & (h >= 90) & (h <= 115)
            & (s >= 20) & (s < 60)
            & (v > 190))
    result[mask & (result == UNKNOWN)] = TileType.ICE

    # 5. Dense forest — strong green hue, high saturation, lower value
    mask = (not_ink
            & (h >= 33) & (h <= 82)
            & (s > 75)
            & (v < 170))
    result[mask & (result == UNKNOWN)] = TileType.DENSE_FOREST

    # 6. Swamp — green-yellow hue, moderate saturation, mid value
    mask = (not_ink
            & (h >= 33) & (h <= 55)
            & (s >= 55) & (s <= 125)
            & (v >= 115) & (v <= 175))
    result[mask & (result == UNKNOWN)] = TileType.SWAMP_WATER

    # 7. Lava — very high saturation red-orange, bright
    mask = (not_ink
            & ((h <= 8) | (h >= 170))
            & (s > 150)
            & (v > 150))
    result[mask & (result == UNKNOWN)] = TileType.LAVA

    # 8. Mountains — warm hue (orange-brown), wider saturation range
    mask = (not_ink
            & (h >= 8) & (h <= 28)
            & (s >= 40) & (s <= 100)
            & (v >= 140) & (v <= 210))
    result[mask & (result == UNKNOWN)] = TileType.MOUNTAIN

    # 9. Sand/Desert — yellow-warm hue, moderate saturation, bright
    mask = (not_ink
            & (h >= 22) & (h <= 42)
            & (s >= 45) & (s <= 110)
            & (v > 165))
    result[mask & (result == UNKNOWN)] = TileType.SAND

    # 10. Forest — green hue, moderate saturation, mid-high value
    mask = (not_ink
            & (h >= 38) & (h <= 68)
            & (s >= 35) & (s <= 95)
            & (v >= 135) & (v <= 205))
    result[mask & (result == UNKNOWN)] = TileType.FOREST_FLOOR

    # 11. Undergrowth — darker green, moderate sat, below forest brightness
    mask = (not_ink
            & (h >= 35) & (h <= 65)
            & (s >= 40) & (s <= 90)
            & (v >= 90) & (v <= 145))
    result[mask & (result == UNKNOWN)] = TileType.UNDERGROWTH

    # 12. Farmland — light warm green/brown (agricultural areas)
    mask = (not_ink
            & (h >= 25) & (h <= 45)
            & (s >= 22) & (s <= 58)
            & (v >= 155) & (v <= 215))
    result[mask & (result == UNKNOWN)] = TileType.FARMLAND

    # 13. Grass — green hue, lower saturation, brighter value (wide range)
    mask = (not_ink
            & (h >= 35) & (h <= 65)
            & (s >= 20) & (s <= 85)
            & (v > 165))
    result[mask & (result == UNKNOWN)] = TileType.GRASS

    # 14. Mud — warm brown, darker, higher moisture feel
    mask = (not_ink
            & (h >= 8) & (h <= 25)
            & (s >= 50)
            & (v >= 70) & (v <= 130))
    result[mask & (result == UNKNOWN)] = TileType.MUD

    # 15. Clay — warm brown-orange, mid-range
    mask = (not_ink
            & (h >= 10) & (h <= 25)
            & (s >= 40) & (s <= 80)
            & (v >= 130) & (v <= 180))
    result[mask & (result == UNKNOWN)] = TileType.CLAY

    # 16. Stone — low saturation gray tones, exclude warm hues
    mask = (not_ink
            & (s < 30)
            & (v >= 120) & (v <= 200)
            & ~((h >= 25) & (h <= 55)))
    result[mask & (result == UNKNOWN)] = TileType.STONE

    # 17. Dirt — warm brown tones not caught by mountains/sand
    mask = (not_ink
            & (h >= 8) & (h <= 28)
            & (s >= 35)
            & (v >= 100) & (v <= 185))
    result[mask & (result == UNKNOWN)] = TileType.DIRT

    # 18. Rubble — desaturated warm-gray tones (ruins)
    mask = (not_ink
            & (h >= 8) & (h <= 30)
            & (s >= 15) & (s < 40)
            & (v >= 100) & (v <= 170))
    result[mask & (result == UNKNOWN)] = TileType.RUBBLE

    # 19. Gravel — desaturated warm tones
    mask = (not_ink
            & (h >= 8) & (h <= 35)
            & (s >= 15) & (s < 45)
            & (v >= 135) & (v <= 215))
    result[mask & (result == UNKNOWN)] = TileType.GRAVEL

    # Fallback: anything still UNKNOWN gets TALL_GRASS
    result[result == UNKNOWN] = TileType.TALL_GRASS

    return result


def fill_unknown_vectorized(grid, window_size=5):
    """Fill UNKNOWN gaps with the most common neighbor value using vectorized bincount.

    Replaces the slow scipy generic_filter approach.
    """
    unknown_mask = grid == UNKNOWN
    if not np.any(unknown_mask):
        return grid

    result = grid.copy()
    pad = window_size // 2
    padded = np.pad(grid, pad, mode='edge')

    # Get coordinates of unknown pixels
    unk_ys, unk_xs = np.where(unknown_mask)

    for i in range(len(unk_ys)):
        y, x = unk_ys[i], unk_xs[i]
        window = padded[y:y + window_size, x:x + window_size].flatten()
        valid = window[window != UNKNOWN]
        if len(valid) > 0:
            counts = np.bincount(valid.astype(int), minlength=20)
            result[y, x] = np.argmax(counts)

    return result


def region_aware_reclassify(grid, region_data_path):
    """Reclassify remaining TALL_GRASS pixels using known region data.

    Only touches pixels that fell through to the fallback.
    """
    if not region_data_path.exists():
        print("  Region data not found, skipping region-aware reclassification")
        return grid

    with open(region_data_path) as f:
        region_data = json.load(f)

    result = grid.copy()
    h, w = grid.shape
    fallback_mask = grid == TileType.TALL_GRASS

    # Region type -> preferred terrain mapping
    region_terrain = {
        'ocean': TileType.DEEP_WATER,
        'water': TileType.WATER,
        'forest': TileType.FOREST_FLOOR,
        'dense_forest': TileType.DENSE_FOREST,
        'grassland': TileType.GRASS,
        'desert': TileType.SAND,
        'mountain': TileType.MOUNTAIN,
        'swamp': TileType.SWAMP_WATER,
        'tundra': TileType.SNOW,
        'hills': TileType.STONE,
        'farmland': TileType.FARMLAND,
        'coast': TileType.SAND,
        'plains': TileType.GRASS,
        'scrubland': TileType.DIRT,
        'bog': TileType.MUD,
        'volcanic': TileType.LAVA,
    }

    for region in region_data.get('regions', []):
        rtype = region.get('type', '')
        target_terrain = region_terrain.get(rtype)
        if target_terrain is None:
            continue

        cx = region['center_lon']
        cy = region['center_lat']
        rx = region['radius_lon']
        ry = region['radius_lat']

        # Create pixel-space ellipse mask
        ys = np.arange(h) / float(h)
        xs = np.arange(w) / float(w)
        xx, yy = np.meshgrid(xs, ys)

        dx = (xx - cx) / max(rx, 1e-6)
        dy = (yy - cy) / max(ry, 1e-6)
        in_region = (dx * dx + dy * dy) <= 1.0

        # Only reclassify fallback pixels within this region
        reclassify = fallback_mask & in_region
        result[reclassify] = target_terrain

    return result


def add_transition_zones(grid):
    """Inject transition terrain types at boundaries between major biomes."""
    result = grid.copy()
    h, w = grid.shape

    # Detect boundaries using dilation
    forest_types = {TileType.FOREST_FLOOR, TileType.DENSE_FOREST}
    grass_types = {TileType.GRASS, TileType.TALL_GRASS}
    snow_types = {TileType.SNOW, TileType.ICE}
    rock_types = {TileType.STONE, TileType.MOUNTAIN}

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))

    # Forest/Grass boundary -> TALL_GRASS
    forest_mask = np.isin(grid, list(forest_types)).astype(np.uint8)
    grass_mask = np.isin(grid, list(grass_types)).astype(np.uint8)
    forest_dilated = cv2.dilate(forest_mask, kernel, iterations=1)
    transition = (forest_dilated & grass_mask).astype(bool)
    result[transition] = TileType.TALL_GRASS

    # Snow/Rock boundary -> ICE
    snow_mask = np.isin(grid, list(snow_types)).astype(np.uint8)
    rock_mask = np.isin(grid, list(rock_types)).astype(np.uint8)
    snow_dilated = cv2.dilate(snow_mask, kernel, iterations=1)
    transition = (snow_dilated & rock_mask).astype(bool)
    result[transition] = TileType.ICE

    # Water/Land boundary -> MUD/SAND coastal band (thin, 1 iteration)
    water_types = {TileType.WATER, TileType.DEEP_WATER}
    water_mask = np.isin(grid, list(water_types)).astype(np.uint8)
    land_mask = (~np.isin(grid, list(water_types | {TileType.SWAMP_WATER}))).astype(np.uint8)
    small_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    water_dilated = cv2.dilate(water_mask, small_kernel, iterations=1)
    coastal = (water_dilated & land_mask).astype(bool)
    result[coastal] = TileType.SAND

    return result


def detect_rivers(grid, hsv):
    """Detect rivers from the map image using dark ink lines with tan banks.

    Rivers on the WotC map are drawn as dark ink center lines bordered by
    tan/beige bank coloring. This detects them directly from pixel data
    rather than relying on pre-defined waypoints.
    """
    result = grid.copy()
    h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    # Step 1: Find dark pixels (potential river lines + text/ink)
    dark = (v_ch < 60).astype(np.uint8) * 255

    # Step 2: Isolate thin dark features (rivers) from thick ones (text)
    # Rivers are ~2-6 px wide; text blocks are wider
    erode_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    eroded = cv2.erode(dark, erode_kernel, iterations=1)
    thin_dark = dark - eroded  # only thin features remain

    # Step 3: Find tan/beige bank-colored pixels
    # River banks have warm hue, moderate saturation, medium-high brightness
    bank_color = (
        (h_ch >= 12) & (h_ch <= 35) &
        (s_ch >= 25) & (s_ch <= 90) &
        (v_ch >= 140) & (v_ch <= 230)
    ).astype(np.uint8) * 255

    # Step 4: Dark thin pixels adjacent to bank colors = river centers
    bank_dilated = cv2.dilate(bank_color, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    river_center = (thin_dark > 0) & (bank_dilated > 0)

    # Step 5: Clean up — connect nearby river fragments and remove tiny specks
    river_uint8 = river_center.astype(np.uint8) * 255
    # Close small gaps in river lines
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    river_uint8 = cv2.morphologyEx(river_uint8, cv2.MORPH_CLOSE, close_kernel)
    # Remove small isolated specks (< 50 px area) that aren't real rivers
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(river_uint8, connectivity=8)
    for i in range(1, num_labels):
        if stats[i, cv2.CC_STAT_AREA] < 50:
            river_uint8[labels == i] = 0

    river_mask = river_uint8 > 0
    river_count = river_mask.sum()
    print(f"  Detected {river_count} river pixels from image")

    # Step 6: Classify — river centers as WATER
    result[river_mask] = TileType.WATER

    # Step 7: Bank pixels directly adjacent to detected rivers as MUD
    river_dilated = cv2.dilate(river_uint8, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    bank_near_river = (river_dilated > 0) & ~river_mask & (bank_color > 0)
    water_types = {TileType.WATER, TileType.DEEP_WATER, TileType.SWAMP_WATER}
    non_water = ~np.isin(result, list(water_types))
    result[bank_near_river & non_water] = TileType.MUD
    print(f"  Detected {bank_near_river.sum()} bank pixels")

    return result


def majority_vote_downsample(grid, target_w, target_h):
    """Downsample classified grid using majority vote per block.

    More accurate than nearest-neighbor for categorical data.
    """
    src_h, src_w = grid.shape
    result = np.zeros((target_h, target_w), dtype=np.uint8)

    block_h = src_h / target_h
    block_w = src_w / target_w

    for ty in range(target_h):
        y0 = int(ty * block_h)
        y1 = int((ty + 1) * block_h)
        for tx in range(target_w):
            x0 = int(tx * block_w)
            x1 = int((tx + 1) * block_w)
            block = grid[y0:y1, x0:x1].flatten()
            if len(block) == 0:
                result[ty, tx] = TileType.GRASS
                continue
            counts = np.bincount(block.astype(int), minlength=20)
            result[ty, tx] = np.argmax(counts)

    return result


def create_debug_image(grid):
    """Create RGB visualization using game's TILE_COLORS."""
    h, w = grid.shape
    img = np.zeros((h, w, 3), dtype=np.uint8)
    for tile_type, color in TILE_COLORS.items():
        mask = grid == tile_type
        img[mask] = color
    return img


def print_stats(grid, label=""):
    """Print distribution of tile types."""
    total = grid.size
    fallback_count = np.sum(grid == TileType.TALL_GRASS)
    fallback_pct = fallback_count / total * 100
    print(f"  Terrain distribution{' (' + label + ')' if label else ''}: "
          f"[TALL_GRASS fallback: {fallback_pct:.1f}%]")
    types_present = 0
    for tt in sorted(TILE_COLORS.keys()):
        count = np.sum(grid == tt)
        if count > 0:
            pct = count / total * 100
            types_present += 1
            print(f"    {TILE_NAMES[tt]:15s}: {count:7d} ({pct:5.1f}%)")
    print(f"  Types present: {types_present}/20")


def main():
    print("=== Terrain Extraction (High-Resolution) ===")

    # Load calibration and cropped map
    cal = load_calibration()
    print("Loading and cropping map...")
    pil_img = load_map_cropped(cal)
    content_w, content_h = pil_img.size
    print(f"  Content area: {content_w} x {content_h}")

    # Downsample to working resolution (1920x1240)
    print(f"Downsampling to {WORK_W} x {WORK_H}...")
    pil_small = pil_img.resize((WORK_W, WORK_H), Image.LANCZOS)
    pil_img.close()

    # Convert to numpy and HSV
    rgb = np.array(pil_small)
    pil_small.close()
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

    # Classify terrain
    print("Classifying terrain (HSV cascades)...")
    terrain = classify_terrain(hsv)
    print_stats(terrain, "raw classification")

    # Add transition zones at terrain boundaries
    print("Adding transition zones...")
    terrain = add_transition_zones(terrain)

    # Detect rivers from image
    print("Detecting rivers...")
    terrain = detect_rivers(terrain, hsv)
    print_stats(terrain, "after transitions + rivers")

    # Light median filter to smooth noise (small kernel for high-res)
    print("Applying median filter...")
    terrain_visual = cv2.medianBlur(terrain, 5)

    # === Save visual grid (no region reclassification) for UI rendering ===
    print(f"Saving visual grid ({WORK_W}x{WORK_H})...")
    np.save(str(OUTPUT_DIR / "terrain_hires_visual.npy"), terrain_visual)
    print(f"  Saved: {OUTPUT_DIR / 'terrain_hires_visual.npy'}")

    # Region-aware reclassification for game logic (fills TALL_GRASS fallback)
    print("Region-aware reclassification (game logic only)...")
    region_path = OUTPUT_DIR / "region_data.json"
    terrain_full = region_aware_reclassify(terrain, region_path)
    terrain_full = cv2.medianBlur(terrain_full, 5)
    print_stats(terrain_full, "after region reclassification")

    # === Save full grid (with region reclass) for game logic ===
    print(f"Saving full game grid ({WORK_W}x{WORK_H})...")
    np.save(str(OUTPUT_DIR / "terrain_hires.npy"), terrain_full)
    print(f"  Saved: {OUTPUT_DIR / 'terrain_hires.npy'}")

    # === Output 2: Game grid (600x380) via majority vote (full, with regions) ===
    print(f"Downsampling to {GRID_COLS}x{GRID_ROWS} game grid (majority vote)...")
    game_grid = majority_vote_downsample(terrain_full, GRID_COLS, GRID_ROWS)
    print_stats(game_grid, "game grid")

    # === Output 3: Hex grid (50x34) via majority vote (full, with regions) ===
    print(f"Downsampling to {HEX_COLS}x{HEX_ROWS} hex grid (majority vote)...")
    hex_grid = majority_vote_downsample(terrain_full, HEX_COLS, HEX_ROWS)
    print_stats(hex_grid, "hex grid")

    # Save debug visualizations
    print("Saving outputs...")

    # Game grid debug image
    debug_img = create_debug_image(game_grid)
    debug_large = cv2.resize(debug_img, (GRID_COLS * 4, GRID_ROWS * 4),
                             interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(str(OUTPUT_DIR / "terrain_classified.png"),
                cv2.cvtColor(debug_large, cv2.COLOR_RGB2BGR))
    print(f"  Saved: {OUTPUT_DIR / 'terrain_classified.png'}")

    # High-res debug image (visual version, no region reclass)
    work_debug = create_debug_image(terrain_visual)
    cv2.imwrite(str(OUTPUT_DIR / "terrain_classified_work.png"),
                cv2.cvtColor(work_debug, cv2.COLOR_RGB2BGR))
    print(f"  Saved: {OUTPUT_DIR / 'terrain_classified_work.png'}")

    # Hex grid debug image
    hex_debug = create_debug_image(hex_grid)
    hex_debug_large = cv2.resize(hex_debug, (HEX_COLS * 16, HEX_ROWS * 16),
                                 interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(str(OUTPUT_DIR / "terrain_hex_debug.png"),
                cv2.cvtColor(hex_debug_large, cv2.COLOR_RGB2BGR))
    print(f"  Saved: {OUTPUT_DIR / 'terrain_hex_debug.png'}")

    # Save terrain grid as JSON (game grid)
    grid_list = game_grid.tolist()
    save_json({"width": GRID_COLS, "height": GRID_ROWS, "grid": grid_list},
              OUTPUT_DIR / "terrain_grid.json")

    # Save hex terrain as JSON
    hex_terrain = {}
    for row in range(HEX_ROWS):
        for col in range(HEX_COLS):
            hex_terrain[f"{col},{row}"] = int(hex_grid[row, col])

    save_json({
        "hex_cols": HEX_COLS,
        "hex_rows": HEX_ROWS,
        "miles_per_hex": 60.0,
        "terrain": hex_terrain
    }, OUTPUT_DIR / "hex_terrain.json")

    print("Done.")


if __name__ == "__main__":
    main()
