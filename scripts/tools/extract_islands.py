#!/usr/bin/env python3
"""Step 2: Island Extraction -- detect islands and fit ellipses.

Uses the ocean water mask inverted to get land, then finds connected components.
The largest component is the mainland; all others are island candidates.

Output:
- scripts/tools/output/island_data.json   (island ellipses with names)
- scripts/tools/output/islands_debug.png   (visualization)
"""

import sys
import numpy as np
import cv2
from scipy import ndimage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    generate_water_mask, load_locations, load_terrain_grid,
    OUTPUT_DIR, save_json, save_debug_image,
    WATER_MASK_W, WATER_MASK_H, GRID_COLS, GRID_ROWS, TileType
)

# Known island names with approximate normalized positions (lon, lat)
# Positions based on actual detected centroids from the water mask
KNOWN_ISLANDS = [
    {"name": "Moonshae Isles", "lon": 0.32, "lat": 0.59, "match_radius": 0.12},
    {"name": "Ruathym", "lon": 0.16, "lat": 0.28, "match_radius": 0.06},
    {"name": "Mintarn", "lon": 0.25, "lat": 0.37, "match_radius": 0.06},
    {"name": "Orlumbor", "lon": 0.25, "lat": 0.42, "match_radius": 0.06},
    {"name": "Purple Rocks", "lon": 0.26, "lat": 0.33, "match_radius": 0.05},
    {"name": "Gundarlun", "lon": 0.15, "lat": 0.18, "match_radius": 0.05},
    {"name": "Tuern", "lon": 0.14, "lat": 0.16, "match_radius": 0.06},
    {"name": "Northlander Isles", "lon": 0.09, "lat": 0.05, "match_radius": 0.08},
    {"name": "Nelanther Isles", "lon": 0.13, "lat": 0.73, "match_radius": 0.08},
    {"name": "Snowdown", "lon": 0.14, "lat": 0.65, "match_radius": 0.06},
    {"name": "Flamsterd", "lon": 0.15, "lat": 0.49, "match_radius": 0.05},
    {"name": "Korinn Archipelago", "lon": 0.17, "lat": 0.48, "match_radius": 0.06},
]

MIN_ISLAND_AREA = 400  # minimum pixels at 1920x1240 to count as an island


def estimate_elevation(center_lon, center_lat, terrain_grid):
    """Estimate peak elevation from terrain grid at the island center."""
    grid_h, grid_w = terrain_grid.shape
    col = int(center_lon * grid_w)
    row = int(center_lat * grid_h)
    col = max(0, min(col, grid_w - 1))
    row = max(0, min(row, grid_h - 1))

    # Sample a small area around the center
    r = 2
    patch = terrain_grid[max(0, row-r):row+r+1, max(0, col-r):col+r+1]

    if np.any(patch == TileType.MOUNTAIN):
        return 0.80
    elif np.any(patch == TileType.STONE):
        return 0.65
    elif np.any(patch == TileType.DENSE_FOREST):
        return 0.55
    elif np.any(patch == TileType.FOREST_FLOOR):
        return 0.50
    return 0.45


def match_island_name(center_lon, center_lat, matched_names):
    """Match an island centroid to a known island name."""
    best_name = None
    best_dist = float("inf")
    for known in KNOWN_ISLANDS:
        if known["name"] in matched_names:
            continue
        dist = ((center_lon - known["lon"]) ** 2 + (center_lat - known["lat"]) ** 2) ** 0.5
        if dist < known["match_radius"] and dist < best_dist:
            best_dist = dist
            best_name = known["name"]
    return best_name


def extract_islands(ocean_mask):
    """Find island land masses from inverted ocean mask."""
    h, w = ocean_mask.shape
    land_mask = (ocean_mask == 0).astype(np.uint8)

    # Remove land connected to image edges (mainland extends to edges)
    # Flood-fill from all edges to mark mainland-connected land
    edge_mask = np.zeros_like(land_mask)
    # Right edge has mainland
    for y in range(h):
        if land_mask[y, w - 1] == 1:
            cv2.floodFill(land_mask, None, (w - 1, y), 2)
    # Top edge may have mainland
    for x in range(w):
        if land_mask[0, x] == 1:
            cv2.floodFill(land_mask, None, (x, 0), 2)
    # Bottom edge may have mainland
    for x in range(w):
        if land_mask[h - 1, x] == 1:
            cv2.floodFill(land_mask, None, (x, h - 1), 2)

    # Anything still value=1 is island land (not connected to edges)
    island_mask = (land_mask == 1).astype(np.uint8)

    # Connected component labeling
    labeled, num_features = ndimage.label(island_mask)
    print(f"  Found {num_features} land components (potential islands)")

    islands = []
    for i in range(1, num_features + 1):
        component = (labeled == i).astype(np.uint8)
        area = np.sum(component)
        if area < MIN_ISLAND_AREA:
            continue

        # Compute centroid
        ys, xs = np.where(component)
        cx = np.mean(xs)
        cy = np.mean(ys)

        # Fit ellipse if enough points
        if len(xs) >= 5:
            pts = np.column_stack((xs, ys)).astype(np.int32)
            try:
                ((ex, ey), (ew, eh), angle) = cv2.fitEllipse(pts)
                radius_lon = (ew / 2) / w
                radius_lat = (eh / 2) / h
            except cv2.error:
                radius_lon = (np.max(xs) - np.min(xs)) / (2 * w)
                radius_lat = (np.max(ys) - np.min(ys)) / (2 * h)
        else:
            radius_lon = (np.max(xs) - np.min(xs)) / (2 * w)
            radius_lat = (np.max(ys) - np.min(ys)) / (2 * h)

        # Ensure minimum radius
        radius_lon = max(radius_lon, 0.005)
        radius_lat = max(radius_lat, 0.005)

        islands.append({
            "center_lon": cx / w,
            "center_lat": cy / h,
            "radius_lon": radius_lon,
            "radius_lat": radius_lat,
            "area_px": int(area),
            "component_id": i,
        })

    # Sort by area descending
    islands.sort(key=lambda x: x["area_px"], reverse=True)
    return islands, labeled


def create_debug_image(ocean_mask, islands, labeled):
    """Create debug visualization with islands colored and labeled."""
    h, w = ocean_mask.shape
    debug = np.zeros((h, w, 3), dtype=np.uint8)
    debug[ocean_mask == 255] = (180, 100, 30)  # ocean BGR
    debug[ocean_mask == 0] = (200, 220, 200)    # land BGR

    # Color each island differently
    colors = [
        (0, 255, 0), (255, 0, 0), (0, 255, 255), (255, 255, 0),
        (255, 0, 255), (128, 255, 0), (0, 128, 255), (255, 128, 0),
        (128, 0, 255), (0, 255, 128), (255, 128, 128), (128, 255, 128),
        (128, 128, 255), (200, 200, 0), (0, 200, 200), (200, 0, 200),
    ]

    for idx, island in enumerate(islands):
        cid = island["component_id"]
        color = colors[idx % len(colors)]
        debug[labeled == cid] = color

        # Draw ellipse
        cx = int(island["center_lon"] * w)
        cy = int(island["center_lat"] * h)
        rx = max(int(island["radius_lon"] * w), 3)
        ry = max(int(island["radius_lat"] * h), 3)
        cv2.ellipse(debug, (cx, cy), (rx, ry), 0, 0, 360, (255, 255, 255), 1)

        # Draw name
        name = island.get("name", f"Island_{idx}")
        cv2.putText(debug, name, (cx + rx + 3, cy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)

    return debug


def main():
    print("=== Island Extraction ===")

    print("Generating ocean mask...")
    ocean_mask, scale_x, scale_y = generate_water_mask()

    print("Loading terrain grid...")
    terrain_grid = load_terrain_grid()

    print("Extracting islands...")
    islands, labeled = extract_islands(ocean_mask)
    print(f"  {len(islands)} islands above minimum area")

    # Match to known island names
    matched_names = set()
    for island in islands:
        name = match_island_name(island["center_lon"], island["center_lat"], matched_names)
        if name:
            island["name"] = name
            matched_names.add(name)
        else:
            # Name by quadrant
            if island["center_lat"] < 0.33:
                region = "Northern"
            elif island["center_lat"] < 0.66:
                region = "Central"
            else:
                region = "Southern"
            island["name"] = f"{region} Isle ({island['center_lon']:.2f}, {island['center_lat']:.2f})"

    # Estimate elevation
    for island in islands:
        island["peak_elevation"] = estimate_elevation(
            island["center_lon"], island["center_lat"], terrain_grid
        )

    # Print summary
    for island in islands:
        print(f"  {island['name']:30s}: center=({island['center_lon']:.3f}, {island['center_lat']:.3f}) "
              f"radii=({island['radius_lon']:.3f}, {island['radius_lat']:.3f}) "
              f"area={island['area_px']}px")

    # Build output (remove internal fields)
    output_islands = []
    for island in islands:
        output_islands.append({
            "name": island["name"],
            "center_lon": round(island["center_lon"], 4),
            "center_lat": round(island["center_lat"], 4),
            "radius_lon": round(island["radius_lon"], 4),
            "radius_lat": round(island["radius_lat"], 4),
            "peak_elevation": island["peak_elevation"],
        })

    output = {
        "description": "Islands detected from water mask with fitted ellipses",
        "coordinate_system": "normalized (0-1), lon=west-east, lat=north-south",
        "num_islands": len(output_islands),
        "islands": output_islands,
    }
    save_json(output, OUTPUT_DIR / "island_data.json")

    # Debug image
    print("Creating debug image...")
    debug = create_debug_image(ocean_mask, islands, labeled)
    save_debug_image(debug, "islands_debug.png")

    print(f"Done. {len(output_islands)} islands extracted.")


if __name__ == "__main__":
    main()
