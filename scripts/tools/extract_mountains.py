#!/usr/bin/env python3
"""Step 5: Mountain Extraction -- PCA on mountain clusters to find ridges.

Extracts MOUNTAIN and STONE cells from the terrain grid, finds connected
clusters, runs PCA to determine ridge orientation, and classifies as
NS/EW/cluster ridges.

Output:
- scripts/tools/output/mountain_data.json   (ridge parameters)
- scripts/tools/output/mountains_debug.png   (visualization)
"""

import sys
import numpy as np
import cv2
from scipy import ndimage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    load_terrain_grid, load_locations, OUTPUT_DIR, save_json, save_debug_image,
    TileType, TILE_COLORS, GRID_COLS, GRID_ROWS
)

MIN_CLUSTER_CELLS = 25  # minimum cells to count as a mountain range
MERGE_DISTANCE = 3  # cells — merge clusters within this distance

# Known mountain ranges for name matching
KNOWN_MOUNTAINS = [
    {"name": "Spine of the World", "lon": 0.41, "lat": 0.11, "radius": 0.15},
    {"name": "Sword Mountains", "lon": 0.34, "lat": 0.33, "radius": 0.07},
    {"name": "Cloud Peaks", "lon": 0.30, "lat": 0.70, "radius": 0.08},
    {"name": "Nether Mountains", "lon": 0.57, "lat": 0.18, "radius": 0.08},
    {"name": "Graypeak Mountains", "lon": 0.63, "lat": 0.30, "radius": 0.08},
    {"name": "Star Mounts", "lon": 0.53, "lat": 0.33, "radius": 0.06},
    {"name": "Rauvin Mountains", "lon": 0.54, "lat": 0.22, "radius": 0.06},
    {"name": "Ice Mountains", "lon": 0.30, "lat": 0.05, "radius": 0.08},
    {"name": "Trollclaws", "lon": 0.33, "lat": 0.59, "radius": 0.05},
    {"name": "Sunset Mountains", "lon": 0.75, "lat": 0.50, "radius": 0.10},
    {"name": "Storm Horns", "lon": 0.82, "lat": 0.52, "radius": 0.08},
    {"name": "Thunder Peaks", "lon": 0.90, "lat": 0.50, "radius": 0.08},
]


def extract_mountain_mask(terrain_grid):
    """Extract binary mask of mountain/stone cells."""
    mask = ((terrain_grid == TileType.MOUNTAIN) |
            (terrain_grid == TileType.STONE)).astype(np.uint8)
    return mask


def merge_nearby_clusters(labeled, num_clusters, merge_dist):
    """Merge clusters that are within merge_dist cells of each other."""
    if num_clusters <= 1:
        return labeled, num_clusters

    # Dilate each cluster and check overlaps
    kernel = np.ones((merge_dist * 2 + 1, merge_dist * 2 + 1), dtype=np.uint8)
    dilated = cv2.dilate(labeled.astype(np.uint8), kernel, iterations=1)

    # Build merge map
    merge_to = list(range(num_clusters + 1))  # identity mapping

    for i in range(1, num_clusters + 1):
        i_dilated = (dilated == i) if i < 256 else ((labeled == i))
        for j in range(i + 1, num_clusters + 1):
            j_mask = (labeled == j)
            if np.any(i_dilated & j_mask):
                # Merge j into i (follow chain)
                root_i = i
                while merge_to[root_i] != root_i:
                    root_i = merge_to[root_i]
                root_j = j
                while merge_to[root_j] != root_j:
                    root_j = merge_to[root_j]
                if root_i != root_j:
                    merge_to[root_j] = root_i

    # Flatten chains
    for k in range(1, num_clusters + 1):
        root = k
        while merge_to[root] != root:
            root = merge_to[root]
        merge_to[k] = root

    # Relabel
    new_labeled = np.zeros_like(labeled)
    unique_roots = sorted(set(merge_to[1:]))
    root_map = {r: idx + 1 for idx, r in enumerate(unique_roots)}

    for i in range(1, num_clusters + 1):
        root = merge_to[i]
        if root in root_map:
            new_labeled[labeled == i] = root_map[root]

    return new_labeled, len(unique_roots)


def analyze_ridge(rows, cols):
    """PCA analysis of cluster points to determine ridge orientation."""
    points = np.column_stack((cols, rows)).astype(np.float64)

    # PCA
    mean = np.mean(points, axis=0)
    centered = points - mean
    cov = np.cov(centered, rowvar=False)
    eigenvalues, eigenvectors = np.linalg.eigh(cov)

    # Sort by eigenvalue descending
    idx = np.argsort(eigenvalues)[::-1]
    eigenvalues = eigenvalues[idx]
    eigenvectors = eigenvectors[:, idx]

    # Ridge angle (1st principal component direction)
    angle = np.degrees(np.arctan2(eigenvectors[1, 0], eigenvectors[0, 0]))
    # Normalize to 0-180
    angle = angle % 180

    # Elongation ratio
    if eigenvalues[1] > 0:
        elongation = eigenvalues[0] / eigenvalues[1]
    else:
        elongation = float("inf")

    # Classify orientation (require elongation >= 2.5 for ridge)
    if elongation < 2.5:
        orientation = "cluster"
    elif 60 < angle < 120:
        orientation = "NS"
    elif angle < 30 or angle > 150:
        orientation = "EW"
    else:
        orientation = "diagonal"

    # Compute extent from eigenvalue spread (in normalized coords)
    extent_col = np.sqrt(eigenvalues[0]) * 2 / GRID_COLS
    extent_row = np.sqrt(eigenvalues[1]) * 2 / GRID_ROWS if eigenvalues[1] > 0 else 0.01

    # Cap max extent to prevent oversized ridges spanning half the map
    extent_col = min(extent_col, 0.15)
    extent_row = min(extent_row, 0.15)

    return {
        "angle_degrees": round(angle, 1),
        "elongation": round(elongation, 2),
        "orientation": orientation,
        "extent_lon": round(extent_col, 4),
        "extent_lat": round(extent_row, 4),
        "eigenvector": eigenvectors[:, 0].tolist(),
    }


def match_mountain_name(center_lon, center_lat, matched_names):
    """Match a mountain cluster to a known range by position."""
    best_name = None
    best_dist = float("inf")

    for known in KNOWN_MOUNTAINS:
        if known["name"] in matched_names:
            continue
        dist = ((center_lon - known["lon"]) ** 2 +
                (center_lat - known["lat"]) ** 2) ** 0.5
        if dist < known["radius"] and dist < best_dist:
            best_dist = dist
            best_name = known["name"]

    return best_name


def estimate_peak_elevation(area_cells):
    """Estimate peak elevation from cluster size."""
    if area_cells > 100:
        return 0.90
    elif area_cells > 50:
        return 0.80
    elif area_cells > 25:
        return 0.70
    else:
        return 0.60


def create_debug_image(terrain_grid, mountain_mask, ridges):
    """Create debug visualization: terrain with mountain highlights and PCA axes."""
    h, w = terrain_grid.shape
    # Create colored terrain image
    debug = np.zeros((h, w, 3), dtype=np.uint8)
    for tt, color in TILE_COLORS.items():
        mask = terrain_grid == tt
        debug[mask] = color

    # Highlight mountain cells
    debug[mountain_mask == 1] = (200, 100, 255)  # bright purple for mountains

    # Scale up
    scale = 4
    debug = cv2.resize(debug, (w * scale, h * scale), interpolation=cv2.INTER_NEAREST)
    debug = cv2.cvtColor(debug, cv2.COLOR_RGB2BGR)

    for ridge in ridges:
        cx = int(ridge["center_lon"] * w * scale)
        cy = int(ridge["center_lat"] * h * scale)

        # Draw ridge line using PCA direction
        if "eigenvector" in ridge:
            ev = ridge["eigenvector"]
            length = max(ridge["extent_lon"] * w * scale, 15)
            dx = int(ev[0] * length)
            dy = int(ev[1] * length)
            cv2.line(debug, (cx - dx, cy - dy), (cx + dx, cy + dy), (0, 0, 255), 2)

        # Draw center point
        cv2.circle(debug, (cx, cy), 4, (0, 255, 255), -1)

        # Label
        name = ridge["name"][:25]
        cv2.putText(debug, name, (cx + 6, cy - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)

    return debug


def main():
    print("=== Mountain Extraction ===")

    print("Loading terrain grid...")
    terrain_grid = load_terrain_grid()

    # Extract mountain mask
    mountain_mask = extract_mountain_mask(terrain_grid)
    mtn_count = np.sum(mountain_mask)
    print(f"  Mountain/Stone cells: {mtn_count} ({mtn_count / terrain_grid.size * 100:.1f}%)")

    # Connected component labeling
    labeled, num = ndimage.label(mountain_mask)
    print(f"  Raw clusters: {num}")

    # Merge nearby clusters
    labeled, num = merge_nearby_clusters(labeled, num, MERGE_DISTANCE)
    print(f"  After merging (dist={MERGE_DISTANCE}): {num}")

    # Analyze each cluster
    ridges = []
    matched_names = set()

    for i in range(1, num + 1):
        component = (labeled == i)
        area = np.sum(component)
        if area < MIN_CLUSTER_CELLS:
            continue

        rows, cols = np.where(component)
        center_lon = np.mean(cols) / GRID_COLS
        center_lat = np.mean(rows) / GRID_ROWS

        # PCA analysis
        pca = analyze_ridge(rows, cols)

        # Name matching
        name = match_mountain_name(center_lon, center_lat, matched_names)
        if name:
            matched_names.add(name)
        else:
            if center_lat < 0.33:
                pos = "Northern"
            elif center_lat < 0.66:
                pos = "Central"
            else:
                pos = "Southern"
            name = f"{pos} Range ({center_lon:.2f}, {center_lat:.2f})"

        ridge = {
            "name": name,
            "center_lon": round(center_lon, 4),
            "center_lat": round(center_lat, 4),
            "extent_lon": pca["extent_lon"],
            "extent_lat": pca["extent_lat"],
            "orientation": pca["orientation"],
            "angle_degrees": pca["angle_degrees"],
            "peak_elevation": estimate_peak_elevation(area),
            "area_cells": int(area),
            "source": "terrain_grid",
            "eigenvector": pca["eigenvector"],
        }
        ridges.append(ridge)

    # Sort by area descending
    ridges.sort(key=lambda r: r["area_cells"], reverse=True)

    # Add lore-based ridges not detected from terrain
    lore_ridges = [
        {
            "name": "Sunset Mountains",
            "center_lon": 0.75, "center_lat": 0.50,
            "extent_lon": 0.04, "extent_lat": 0.12,
            "orientation": "NS", "angle_degrees": 90.0,
            "peak_elevation": 0.75, "source": "lore",
        },
        {
            "name": "Storm Horns",
            "center_lon": 0.82, "center_lat": 0.52,
            "extent_lon": 0.06, "extent_lat": 0.04,
            "orientation": "EW", "angle_degrees": 15.0,
            "peak_elevation": 0.80, "source": "lore",
        },
        {
            "name": "Thunder Peaks",
            "center_lon": 0.90, "center_lat": 0.50,
            "extent_lon": 0.03, "extent_lat": 0.08,
            "orientation": "NS", "angle_degrees": 80.0,
            "peak_elevation": 0.70, "source": "lore",
        },
    ]

    for lr in lore_ridges:
        # Only add if not already detected
        if not any(r["name"] == lr["name"] for r in ridges):
            ridges.append(lr)

    print(f"\nTotal ridges: {len(ridges)}")
    for r in ridges:
        print(f"  {r['name']:30s}: center=({r['center_lon']:.3f}, {r['center_lat']:.3f}) "
              f"{r['orientation']:8s} angle={r['angle_degrees']:5.1f} "
              f"elev={r['peak_elevation']:.2f} "
              f"[{r['source']}]")

    # Save output (remove internal fields)
    output_ridges = []
    for r in ridges:
        out = {k: v for k, v in r.items() if k != "eigenvector"}
        out.pop("area_cells", None)
        output_ridges.append(out)

    output = {
        "description": "Mountain ridges with PCA-derived orientation and extent",
        "coordinate_system": "normalized (0-1), lon=west-east, lat=north-south",
        "num_ridges": len(output_ridges),
        "ridges": output_ridges,
    }
    save_json(output, OUTPUT_DIR / "mountain_data.json")

    # Debug image
    print("\nCreating debug image...")
    debug = create_debug_image(terrain_grid, mountain_mask, ridges)
    save_debug_image(debug, "mountains_debug.png")

    print(f"Done. {len(output_ridges)} mountain ridges extracted.")


if __name__ == "__main__":
    main()
