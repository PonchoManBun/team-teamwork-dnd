#!/usr/bin/env python3
"""Step 4: Region Extraction -- cluster terrain types and fit ellipses.

Groups terrain grid cells by type (forests, mountains, swamps, etc.), finds
connected clusters, fits ellipses, and matches to known D&D geographic regions.

Output:
- scripts/tools/output/region_data.json   (region ellipses with modifiers)
- scripts/tools/output/regions_debug.png   (visualization)
"""

import sys
import numpy as np
import cv2
from scipy import ndimage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    load_terrain_grid, load_locations, OUTPUT_DIR, save_json, save_debug_image,
    TileType, TILE_NAMES, TILE_COLORS, GRID_COLS, GRID_ROWS
)

# Terrain type groups for clustering
TERRAIN_GROUPS = {
    "forest": {
        "tiles": [TileType.DENSE_FOREST, TileType.FOREST_FLOOR, TileType.UNDERGROWTH],
        "modifiers": {"elevation": 0.15, "moisture": 0.6, "temperature": 0.0},
    },
    "mountain": {
        "tiles": [TileType.MOUNTAIN, TileType.STONE],
        "modifiers": {"elevation": 0.7, "moisture": -0.1, "temperature": -0.3},
    },
    "swamp": {
        "tiles": [TileType.SWAMP_WATER, TileType.MUD],
        "modifiers": {"elevation": -0.2, "moisture": 0.8, "temperature": 0.1},
    },
    "snow_ice": {
        "tiles": [TileType.SNOW, TileType.ICE],
        "modifiers": {"elevation": 0.4, "moisture": 0.2, "temperature": -0.8},
    },
    "grassland": {
        "tiles": [TileType.GRASS, TileType.TALL_GRASS, TileType.FARMLAND],
        "modifiers": {"elevation": 0.05, "moisture": 0.1, "temperature": 0.1},
    },
    "desert": {
        "tiles": [TileType.SAND],
        "modifiers": {"elevation": 0.0, "moisture": -0.7, "temperature": 0.5},
    },
}

MIN_CLUSTER_SIZE = 10  # minimum cells to form a region

# Known D&D regions with approximate positions for name matching
KNOWN_REGIONS = [
    # Forests
    {"name": "High Forest", "type": "forest", "lon": 0.51, "lat": 0.35, "radius": 0.10},
    {"name": "Neverwinter Wood", "type": "forest", "lon": 0.31, "lat": 0.26, "radius": 0.06},
    {"name": "Lurkwood", "type": "forest", "lon": 0.38, "lat": 0.18, "radius": 0.06},
    {"name": "Kryptgarden Forest", "type": "forest", "lon": 0.30, "lat": 0.35, "radius": 0.05},
    {"name": "Cloakwood", "type": "forest", "lon": 0.24, "lat": 0.64, "radius": 0.06},
    {"name": "Trollbark Forest", "type": "forest", "lon": 0.31, "lat": 0.53, "radius": 0.05},
    {"name": "Misty Forest", "type": "forest", "lon": 0.35, "lat": 0.48, "radius": 0.06},
    {"name": "Ardeep Forest", "type": "forest", "lon": 0.28, "lat": 0.40, "radius": 0.04},
    # Mountains
    {"name": "Spine of the World", "type": "mountain", "lon": 0.41, "lat": 0.11, "radius": 0.12},
    {"name": "Sword Mountains", "type": "mountain", "lon": 0.34, "lat": 0.33, "radius": 0.06},
    {"name": "Nether Mountains", "type": "mountain", "lon": 0.57, "lat": 0.18, "radius": 0.07},
    {"name": "Graypeak Mountains", "type": "mountain", "lon": 0.63, "lat": 0.30, "radius": 0.06},
    {"name": "Cloud Peaks", "type": "mountain", "lon": 0.30, "lat": 0.70, "radius": 0.07},
    {"name": "Star Mounts", "type": "mountain", "lon": 0.53, "lat": 0.33, "radius": 0.05},
    # Swamps
    {"name": "Mere of Dead Men", "type": "swamp", "lon": 0.26, "lat": 0.34, "radius": 0.05},
    {"name": "Evermoors", "type": "swamp", "lon": 0.47, "lat": 0.26, "radius": 0.06},
    {"name": "Trollclaws", "type": "swamp", "lon": 0.33, "lat": 0.59, "radius": 0.05},
    # Snow/Ice
    {"name": "Icewind Dale", "type": "snow_ice", "lon": 0.31, "lat": 0.06, "radius": 0.10},
    {"name": "Reghed Glacier", "type": "snow_ice", "lon": 0.45, "lat": 0.04, "radius": 0.08},
    # Grasslands
    {"name": "Dessarin Valley", "type": "grassland", "lon": 0.36, "lat": 0.35, "radius": 0.07},
    {"name": "Fields of the Dead", "type": "grassland", "lon": 0.29, "lat": 0.54, "radius": 0.06},
    {"name": "Trade Way Plains", "type": "grassland", "lon": 0.30, "lat": 0.47, "radius": 0.06},
    # Desert (eastern edge of map)
    {"name": "Anauroch", "type": "desert", "lon": 0.73, "lat": 0.19, "radius": 0.10},
    # Moors
    {"name": "High Moor", "type": "grassland", "lon": 0.39, "lat": 0.48, "radius": 0.06},
]


def extract_clusters(terrain_grid, group_name, tile_types):
    """Find connected clusters of given terrain types."""
    mask = np.zeros(terrain_grid.shape, dtype=np.uint8)
    for tt in tile_types:
        mask |= (terrain_grid == tt).astype(np.uint8)

    # Dilate slightly to merge nearby clusters
    kernel = np.ones((3, 3), dtype=np.uint8)
    dilated = cv2.dilate(mask, kernel, iterations=1)

    labeled, num = ndimage.label(dilated)
    clusters = []

    for i in range(1, num + 1):
        component = (labeled == i)
        # Count only actual terrain cells (not dilated extras)
        actual_count = np.sum(mask[component])
        if actual_count < MIN_CLUSTER_SIZE:
            continue

        ys, xs = np.where(component)
        cx = np.mean(xs) / GRID_COLS
        cy = np.mean(ys) / GRID_ROWS

        # Fit ellipse from actual points
        rx = (np.max(xs) - np.min(xs)) / (2 * GRID_COLS)
        ry = (np.max(ys) - np.min(ys)) / (2 * GRID_ROWS)
        rx = max(rx, 0.01)
        ry = max(ry, 0.01)

        clusters.append({
            "center_lon": cx,
            "center_lat": cy,
            "radius_lon": rx,
            "radius_lat": ry,
            "area_cells": int(actual_count),
            "group": group_name,
        })

    return clusters


def match_region_name(cluster, matched_names):
    """Match a cluster to a known D&D region by position and type."""
    best_name = None
    best_dist = float("inf")

    for known in KNOWN_REGIONS:
        if known["name"] in matched_names:
            continue
        if known["type"] != cluster["group"]:
            continue
        dist = ((cluster["center_lon"] - known["lon"]) ** 2 +
                (cluster["center_lat"] - known["lat"]) ** 2) ** 0.5
        if dist < known["radius"] and dist < best_dist:
            best_dist = dist
            best_name = known["name"]

    return best_name


def add_lore_regions():
    """Add D&D regions that may not be detectable from terrain grid alone."""
    lore_regions = [
        {
            "name": "Anauroch Desert",
            "type": "desert",
            "center_lon": 0.73, "center_lat": 0.19,
            "radius_lon": 0.08, "radius_lat": 0.12,
            "modifiers": {"elevation": 0.1, "moisture": -0.9, "temperature": 0.6},
            "priority": 5, "source": "lore",
        },
        {
            "name": "Cormyr",
            "type": "grassland",
            "center_lon": 0.85, "center_lat": 0.55,
            "radius_lon": 0.08, "radius_lat": 0.06,
            "modifiers": {"elevation": 0.1, "moisture": 0.2, "temperature": 0.2},
            "priority": 3, "source": "lore",
        },
        {
            "name": "Sunset Mountains",
            "type": "mountain",
            "center_lon": 0.75, "center_lat": 0.50,
            "radius_lon": 0.04, "radius_lat": 0.10,
            "modifiers": {"elevation": 0.6, "moisture": -0.1, "temperature": -0.2},
            "priority": 4, "source": "lore",
        },
        {
            "name": "Storm Horns",
            "type": "mountain",
            "center_lon": 0.82, "center_lat": 0.52,
            "radius_lon": 0.05, "radius_lat": 0.04,
            "modifiers": {"elevation": 0.7, "moisture": 0.0, "temperature": -0.3},
            "priority": 4, "source": "lore",
        },
        {
            "name": "Serpent Hills",
            "type": "grassland",
            "center_lon": 0.45, "center_lat": 0.48,
            "radius_lon": 0.04, "radius_lat": 0.04,
            "modifiers": {"elevation": 0.3, "moisture": -0.2, "temperature": 0.0},
            "priority": 3, "source": "lore",
        },
        {
            "name": "Weathercote Wood",
            "type": "forest",
            "center_lon": 0.58, "center_lat": 0.42,
            "radius_lon": 0.03, "radius_lat": 0.03,
            "modifiers": {"elevation": 0.1, "moisture": 0.5, "temperature": 0.0},
            "priority": 2, "source": "lore",
        },
    ]
    return lore_regions


def create_debug_image(terrain_grid, regions):
    """Create debug visualization: terrain with region ellipses."""
    h, w = terrain_grid.shape
    # Create colored terrain image
    debug = np.zeros((h, w, 3), dtype=np.uint8)
    for tt, color in TILE_COLORS.items():
        mask = terrain_grid == tt
        debug[mask] = color

    # Scale up for visibility
    scale = 4
    debug = cv2.resize(debug, (w * scale, h * scale), interpolation=cv2.INTER_NEAREST)
    debug = cv2.cvtColor(debug, cv2.COLOR_RGB2BGR)

    # Draw region ellipses
    group_colors = {
        "forest": (0, 200, 0),
        "mountain": (128, 128, 200),
        "swamp": (0, 128, 128),
        "snow_ice": (255, 200, 200),
        "grassland": (0, 200, 200),
        "desert": (0, 180, 255),
    }

    for region in regions:
        cx = int(region["center_lon"] * w * scale)
        cy = int(region["center_lat"] * h * scale)
        rx = max(int(region["radius_lon"] * w * scale), 2)
        ry = max(int(region["radius_lat"] * h * scale), 2)

        color = group_colors.get(region["type"], (200, 200, 200))
        cv2.ellipse(debug, (cx, cy), (rx, ry), 0, 0, 360, color, 1)

        # Name label
        name = region["name"][:25]
        cv2.putText(debug, name, (cx - 30, cy - ry - 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)

    return debug


def main():
    print("=== Region Extraction ===")

    print("Loading terrain grid...")
    terrain_grid = load_terrain_grid()
    print(f"  Grid: {terrain_grid.shape[1]} x {terrain_grid.shape[0]}")

    print("Loading locations...")
    locations = load_locations()

    # Extract clusters for each terrain group
    all_clusters = []
    for group_name, group_info in TERRAIN_GROUPS.items():
        clusters = extract_clusters(terrain_grid, group_name, group_info["tiles"])
        print(f"  {group_name}: {len(clusters)} clusters")
        all_clusters.extend(clusters)

    print(f"  Total terrain clusters: {len(all_clusters)}")

    # Match clusters to known region names
    matched_names = set()
    for cluster in all_clusters:
        name = match_region_name(cluster, matched_names)
        if name:
            cluster["name"] = name
            matched_names.add(name)
        else:
            # Auto-name by group and position
            if cluster["center_lat"] < 0.33:
                pos = "Northern"
            elif cluster["center_lat"] < 0.66:
                pos = "Central"
            else:
                pos = "Southern"
            cluster["name"] = f"{pos} {cluster['group'].title()} ({cluster['center_lon']:.2f}, {cluster['center_lat']:.2f})"

    # Add lore-based regions
    lore_regions = add_lore_regions()
    print(f"  Adding {len(lore_regions)} lore-based regions")

    # Build output
    regions_output = []
    priority_counter = 1

    for cluster in all_clusters:
        group_info = TERRAIN_GROUPS[cluster["group"]]
        regions_output.append({
            "name": cluster["name"],
            "type": cluster["group"],
            "center_lon": round(cluster["center_lon"], 4),
            "center_lat": round(cluster["center_lat"], 4),
            "radius_lon": round(cluster["radius_lon"], 4),
            "radius_lat": round(cluster["radius_lat"], 4),
            "modifiers": group_info["modifiers"],
            "priority": priority_counter,
            "source": "terrain_grid",
        })
        priority_counter += 1

    for lr in lore_regions:
        regions_output.append(lr)

    # Sort: named regions first (by area descending), then unnamed
    regions_output.sort(key=lambda r: (
        0 if r["source"] == "terrain_grid" else 1,
        -r.get("radius_lon", 0) * r.get("radius_lat", 0)
    ))

    # Re-assign priorities
    for i, r in enumerate(regions_output):
        r["priority"] = i + 1

    print(f"\nTotal regions: {len(regions_output)}")
    named_count = sum(1 for r in regions_output
                      if not r["name"].startswith(("Northern ", "Central ", "Southern ")))
    print(f"  Named (D&D): {named_count}")
    print(f"  Auto-named: {len(regions_output) - named_count}")

    # Save output
    print("\nSaving outputs...")
    output = {
        "description": "Sword Coast geographic regions with terrain modifiers",
        "coordinate_system": "normalized (0-1), lon=west-east, lat=north-south",
        "num_regions": len(regions_output),
        "regions": regions_output,
    }
    save_json(output, OUTPUT_DIR / "region_data.json")

    # Debug image
    print("Creating debug image...")
    debug = create_debug_image(terrain_grid, regions_output)
    save_debug_image(debug, "regions_debug.png")

    print(f"Done. {len(regions_output)} regions extracted.")


if __name__ == "__main__":
    main()
