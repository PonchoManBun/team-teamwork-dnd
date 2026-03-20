"""Terrain pipeline: grid tiles -> terrain atlas with transitions.

Input: Grid-based terrain spritesheets (e.g., 4x4 grids of tiles)
Output: Updated terrain_atlas.png (512x640, 16 cols x 20 rows of 32x32 tiles)

Atlas layout (matching world_constants.gd):
  Row = TileType enum value (0-19)
  Cols 0-3:   Base variants
  Cols 4-7:   Cardinal transitions (N, E, S, W)
  Cols 8-11:  Outer corners (NW, NE, SE, SW)
  Cols 12-15: Inner corners (NW, NE, SE, SW)
"""

import math
import random
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .config import (
    TILE_SIZE, ATLAS_COLS, ATLAS_ROWS, VARIANT_COUNT,
    ATLAS_WIDTH, ATLAS_HEIGHT, TERRAIN_DIR, TERRAIN_COLORS,
    TERRAIN_NAMES, REVIEW_DIR,
)
from .bg_removal import detect_bg_color


def process_terrain(filepaths: list[Path]) -> dict:
    """Process terrain grid images into the terrain atlas.

    Returns manifest entry for terrain.
    """
    atlas_path = TERRAIN_DIR / "terrain_atlas.png"

    # Load existing atlas or create blank
    if atlas_path.exists():
        atlas = Image.open(atlas_path).convert("RGBA")
        if atlas.size != (ATLAS_WIDTH, ATLAS_HEIGHT):
            atlas = Image.new("RGBA", (ATLAS_WIDTH, ATLAS_HEIGHT), (0, 0, 0, 0))
    else:
        atlas = Image.new("RGBA", (ATLAS_WIDTH, ATLAS_HEIGHT), (0, 0, 0, 0))

    # Detect already-populated rows
    types_populated = set()
    atlas_arr = np.array(atlas)
    for row in range(ATLAS_ROWS):
        y = row * TILE_SIZE
        row_alpha = atlas_arr[y:y + TILE_SIZE, :TILE_SIZE * VARIANT_COUNT, 3]
        if row_alpha.max() > 0:
            types_populated.add(row)

    for fp in filepaths:
        print(f"  Processing terrain grid: {fp.name}")
        tiles = _extract_grid_tiles(fp)
        print(f"    Extracted {len(tiles)} tiles")

        for tile_img in tiles:
            # Classify tile to terrain type
            terrain_idx = _classify_tile(tile_img)
            terrain_name = TERRAIN_NAMES[terrain_idx]

            # Find next available variant slot
            variant = _find_next_variant(atlas, terrain_idx)
            if variant >= VARIANT_COUNT:
                print(f"    {terrain_name}: all variant slots full, skipping")
                continue

            # Resize tile to 32x32 and place in atlas
            tile_resized = cv2.resize(tile_img, (TILE_SIZE, TILE_SIZE), interpolation=cv2.INTER_AREA)
            _place_tile(atlas, terrain_idx, variant, tile_resized)
            types_populated.add(terrain_idx)
            print(f"    Placed {terrain_name} variant {variant}")

    # Generate transitions for all populated types
    print("  Generating transition masks...")
    for terrain_idx in types_populated:
        _generate_transitions(atlas, terrain_idx)

    # Save atlas
    atlas.save(atlas_path)
    print(f"  Saved atlas to {atlas_path}")

    # Save review copy
    review_path = REVIEW_DIR / "terrain_atlas_review.png"
    atlas.save(review_path)

    return {
        "types_populated": sorted(types_populated),
        "atlas_path": str(atlas_path),
    }


def _extract_grid_tiles(filepath: Path) -> list[np.ndarray]:
    """Extract individual tiles from a grid-based terrain spritesheet."""
    img = cv2.imread(str(filepath), cv2.IMREAD_UNCHANGED)
    if img is None:
        return []

    bgr = img[:, :, :3] if img.shape[2] == 4 else img
    h, w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    bg_color = detect_bg_color(bgr)
    bg_lum = int(np.mean(bg_color))

    # Find grid lines by looking for rows/cols close to bg luminance
    row_means = np.mean(gray, axis=1)
    col_means = np.mean(gray, axis=0)

    h_lines = _find_grid_lines(row_means, bg_lum, tolerance=20)
    v_lines = _find_grid_lines(col_means, bg_lum, tolerance=20)

    # If grid detection fails, try uniform subdivision
    if len(h_lines) < 2 or len(v_lines) < 2:
        return _uniform_grid_extract(bgr, bg_color)

    # Extract tiles from grid cells
    tiles = []
    for r in range(len(h_lines) - 1):
        for c in range(len(v_lines) - 1):
            y1, y2 = h_lines[r], h_lines[r + 1]
            x1, x2 = v_lines[c], v_lines[c + 1]

            # Skip very thin cells (likely grid lines or labels)
            cell_h, cell_w = y2 - y1, x2 - x1
            if cell_h < 10 or cell_w < 10:
                continue

            # Trim 1px border (grid line residue)
            cell = bgr[y1 + 1:y2 - 1, x1 + 1:x2 - 1]
            if cell.size == 0:
                continue

            # Check if cell has meaningful content (not all background)
            cell_diff = np.mean(np.abs(cell.astype(float) - bg_color.astype(float)))
            if cell_diff < 10:
                continue

            tiles.append(cell)

    return tiles


def _find_grid_lines(profile: np.ndarray, bg_lum: int, tolerance: int = 20) -> list[int]:
    """Find grid line positions from a row/col intensity profile."""
    is_bg = np.abs(profile.astype(float) - bg_lum) < tolerance

    # Find transitions between content and background
    lines = []
    in_bg = True
    bg_start = 0

    for i, bg in enumerate(is_bg):
        if bg and not in_bg:
            in_bg = True
            bg_start = i
        elif not bg and in_bg:
            in_bg = False
            lines.append((bg_start + i) // 2)

    # Add final edge
    if in_bg:
        lines.append((bg_start + len(profile)) // 2)

    # Also add image edges if not already close
    if not lines or lines[0] > 5:
        lines.insert(0, 0)
    if lines[-1] < len(profile) - 5:
        lines.append(len(profile))

    return lines


def _uniform_grid_extract(bgr: np.ndarray, bg_color: np.ndarray) -> list[np.ndarray]:
    """Fallback: split image into uniform grid assuming 4x4 layout."""
    h, w = bgr.shape[:2]

    # Try to detect label row at top (skip it)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    row_means = np.mean(gray, axis=1)
    bg_lum = int(np.mean(bg_color))

    # Find first row that differs significantly from background
    start_y = 0
    for i in range(h):
        if abs(row_means[i] - bg_lum) > 15:
            start_y = max(0, i - 1)
            break

    content_h = h - start_y
    cell_h = content_h // 4
    cell_w = w // 4

    tiles = []
    for r in range(4):
        for c in range(4):
            y1 = start_y + r * cell_h
            y2 = y1 + cell_h
            x1 = c * cell_w
            x2 = x1 + cell_w

            if y2 > h or x2 > w:
                continue

            cell = bgr[y1:y2, x1:x2]
            # Check content
            cell_diff = np.mean(np.abs(cell.astype(float) - bg_color.astype(float)))
            if cell_diff > 10:
                tiles.append(cell)

    return tiles


def _classify_tile(tile_bgr: np.ndarray) -> int:
    """Classify a tile to a terrain type by average color matching."""
    # Compute average RGB (convert from BGR)
    avg_bgr = np.mean(tile_bgr.reshape(-1, 3), axis=0)
    avg_rgb = (avg_bgr[2], avg_bgr[1], avg_bgr[0])

    best_idx = 0
    best_dist = float("inf")

    for idx, canonical_rgb in TERRAIN_COLORS.items():
        dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(avg_rgb, canonical_rgb)))
        if dist < best_dist:
            best_dist = dist
            best_idx = idx

    return best_idx


def _find_next_variant(atlas: Image.Image, terrain_idx: int) -> int:
    """Find the next empty variant slot for a terrain type."""
    for v in range(VARIANT_COUNT):
        x = v * TILE_SIZE
        y = terrain_idx * TILE_SIZE
        region = atlas.crop((x, y, x + TILE_SIZE, y + TILE_SIZE))
        arr = np.array(region)
        if arr[:, :, 3].max() == 0:  # All transparent = empty
            return v
    return VARIANT_COUNT  # All slots full


def _place_tile(atlas: Image.Image, terrain_idx: int, col: int, tile_bgr: np.ndarray):
    """Place a BGR tile into the atlas at the specified position."""
    # Convert BGR to RGBA
    if tile_bgr.shape[2] == 3:
        rgba = cv2.cvtColor(tile_bgr, cv2.COLOR_BGR2RGBA)
    else:
        rgba = tile_bgr
    rgba[:, :, 3] = 255  # Fully opaque for base tiles

    tile_pil = Image.fromarray(cv2.cvtColor(rgba, cv2.COLOR_BGRA2RGBA))
    x = col * TILE_SIZE
    y = terrain_idx * TILE_SIZE
    atlas.paste(tile_pil, (x, y))


def _generate_transitions(atlas: Image.Image, terrain_idx: int):
    """Generate 12 transition overlay tiles for a terrain type.

    Cols 4-7: Cardinal (N, E, S, W)
    Cols 8-11: Outer corners (NW, NE, SE, SW)
    Cols 12-15: Inner corners (NW, NE, SE, SW)
    """
    # Get the base tile (variant 0) to use as source
    base_x = 0
    base_y = terrain_idx * TILE_SIZE
    base_region = atlas.crop((base_x, base_y, base_x + TILE_SIZE, base_y + TILE_SIZE))
    base_arr = np.array(base_region)

    if base_arr[:, :, 3].max() == 0:
        return  # No base tile, skip

    for direction in range(12):
        mask = _generate_transition_mask(direction, TILE_SIZE)
        col = 4 + direction
        x = col * TILE_SIZE
        y = terrain_idx * TILE_SIZE

        # Create transition tile: base tile colors with mask-driven alpha
        trans = base_arr.copy()
        for py in range(TILE_SIZE):
            for px in range(TILE_SIZE):
                trans[py, px, 3] = int(mask[py][px] * 255)

        tile_pil = Image.fromarray(trans)
        atlas.paste(tile_pil, (x, y))


def _generate_transition_mask(direction: int, tile_size: int = 32) -> list[list[float]]:
    """Generate an alpha mask for a transition tile.

    Ported from generate_terrain_atlas_v2.py:603-692 with 1D noise enhancement.

    direction: 0-3 = cardinal N,E,S,W
               4-7 = outer corner NW,NE,SE,SW
               8-11 = inner corner NW,NE,SE,SW
    """
    mask = [[0.0] * tile_size for _ in range(tile_size)]
    half = tile_size // 2
    rng = random.Random(direction * 777)

    # Pre-compute 1D noise for organic edges (enhancement over original scatter)
    noise = [rng.uniform(-0.15, 0.15) for _ in range(tile_size)]

    if direction == 0:  # N edge: terrain on top half
        for y in range(tile_size):
            for x in range(tile_size):
                if y < half - 3:
                    mask[y][x] = 1.0
                elif y < half + 3:
                    t = (y - (half - 3)) / 6.0
                    mask[y][x] = max(0.0, min(1.0, 1.0 - t + noise[x]))
    elif direction == 1:  # E edge: terrain on right half
        for y in range(tile_size):
            for x in range(tile_size):
                if x > half + 2:
                    mask[y][x] = 1.0
                elif x > half - 4:
                    t = ((half + 2) - x) / 6.0
                    mask[y][x] = max(0.0, min(1.0, 1.0 - t + noise[y]))
    elif direction == 2:  # S edge: terrain on bottom half
        for y in range(tile_size):
            for x in range(tile_size):
                if y > half + 2:
                    mask[y][x] = 1.0
                elif y > half - 4:
                    t = ((half + 2) - y) / 6.0
                    mask[y][x] = max(0.0, min(1.0, 1.0 - t + noise[x]))
    elif direction == 3:  # W edge: terrain on left half
        for y in range(tile_size):
            for x in range(tile_size):
                if x < half - 3:
                    mask[y][x] = 1.0
                elif x < half + 3:
                    t = (x - (half - 3)) / 6.0
                    mask[y][x] = max(0.0, min(1.0, 1.0 - t + noise[y]))
    elif 4 <= direction <= 7:
        # Outer corners: terrain in one quadrant
        # 4=NW, 5=NE, 6=SE, 7=SW
        corner_x = 0 if direction in (4, 7) else tile_size
        corner_y = 0 if direction in (4, 5) else tile_size
        radius = half + 2
        for y in range(tile_size):
            for x in range(tile_size):
                dist = math.sqrt((x - corner_x) ** 2 + (y - corner_y) ** 2)
                if dist < radius - 3:
                    mask[y][x] = 1.0
                elif dist < radius + 3:
                    t = (dist - (radius - 3)) / 6.0
                    n = noise[x % tile_size] * 0.75
                    mask[y][x] = max(0.0, min(1.0, 1.0 - t + n))
    elif 8 <= direction <= 11:
        # Inner corners: terrain in three quadrants (concave cutout)
        cut_x = 0 if direction in (8, 11) else tile_size
        cut_y = 0 if direction in (8, 9) else tile_size
        radius = half - 2
        for y in range(tile_size):
            for x in range(tile_size):
                dist = math.sqrt((x - cut_x) ** 2 + (y - cut_y) ** 2)
                if dist > radius + 3:
                    mask[y][x] = 1.0
                elif dist > radius - 3:
                    t = ((radius + 3) - dist) / 6.0
                    n = noise[x % tile_size] * 0.75
                    mask[y][x] = max(0.0, min(1.0, 1.0 - t + n))

    # Organic scatter along boundary (from original algorithm)
    for y in range(tile_size):
        for x in range(tile_size):
            if 0.1 < mask[y][x] < 0.9:
                if rng.random() > 0.6:
                    mask[y][x] = 1.0 if rng.random() > 0.5 else 0.0

    return mask
