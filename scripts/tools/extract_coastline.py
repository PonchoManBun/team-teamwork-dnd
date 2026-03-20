#!/usr/bin/env python3
"""Step 1: Coastline Extraction -- ordered control points tracing the mainland coast N->S.

Uses the ocean water mask to find the mainland coast contour, simplifies it to
~40-80 control points, and outputs normalized (0-1) coordinates.

Output:
- scripts/tools/output/coastline_data.json   (ordered [lat, lon] control points)
- scripts/tools/output/coastline_debug.png    (visualization)
"""

import sys
import numpy as np
import cv2
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    generate_water_mask, load_locations, load_map_cropped, load_calibration,
    OUTPUT_DIR, save_json, save_debug_image, WATER_MASK_W, WATER_MASK_H
)


def extract_coastline_points(ocean_mask, epsilon=4.0):
    """Extract and simplify the mainland coast contour from the ocean mask.

    Strategy: find the ocean contour, keep only the rightward-facing portion
    (the mainland's west coast), exclude image-edge segments.

    Returns:
        list of (col, row) points sorted north-to-south
    """
    h, w = ocean_mask.shape

    # Find contours of the ocean body
    contours, _ = cv2.findContours(ocean_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise RuntimeError("No ocean contour found")

    # Take the largest contour (the main ocean body)
    largest = max(contours, key=cv2.contourArea)
    all_pts = largest[:, 0]  # shape (N, 2)

    # Filter out image-edge points (within 5px of any edge)
    edge = 5
    coast_pts = []
    for pt in all_pts:
        x, y = int(pt[0]), int(pt[1])
        if x > edge and x < (w - edge) and y > edge and y < (h - edge):
            coast_pts.append((x, y))

    if len(coast_pts) < 20:
        raise RuntimeError(f"Too few coast points after filtering: {len(coast_pts)}")

    # The mainland coast is the rightmost part of the ocean boundary
    # (ocean is on the left/west, land on the right/east).
    # For each row band, find the rightmost contour point — that's the coast.
    # This gives us a clean coast trace even if the contour has inner loops.
    band_h = 3  # pixels per band
    coast_by_row = {}
    for x, y in coast_pts:
        band = y // band_h
        if band not in coast_by_row or x > coast_by_row[band][0]:
            coast_by_row[band] = (x, y)

    # Sort by band (north to south)
    sorted_bands = sorted(coast_by_row.keys())
    ordered = [coast_by_row[b] for b in sorted_bands]

    # Simplify with approxPolyDP
    coast_arr = np.array(ordered, dtype=np.int32).reshape(-1, 1, 2)
    simplified = cv2.approxPolyDP(coast_arr, epsilon, closed=False)
    points = simplified[:, 0].tolist()

    # Already sorted N->S by construction
    return points


def validate_coastline(points, locations, tolerance=0.15):
    """Check that key coastal cities are close to the extracted coastline.

    Note: city seed coordinates point to label positions on the artistic map,
    which often overlap the sea. A generous tolerance is used.
    """
    coastal_cities = ["Luskan", "Neverwinter", "Waterdeep", "Baldur's Gate"]
    city_locs = {loc["name"]: (loc["normalized_lon"], loc["normalized_lat"])
                 for loc in locations if loc["name"] in coastal_cities}

    results = {}
    for name, (city_lon, city_lat) in city_locs.items():
        min_dist = float("inf")
        for px, py in points:
            pt_lon = px / WATER_MASK_W
            pt_lat = py / WATER_MASK_H
            dist = ((pt_lon - city_lon) ** 2 + (pt_lat - city_lat) ** 2) ** 0.5
            min_dist = min(min_dist, dist)
        passed = min_dist < tolerance
        results[name] = {"distance": round(min_dist, 4), "passed": passed}
        status = "OK" if passed else "WARN"
        print(f"  {status}: {name} distance to coast = {min_dist:.4f}")

    return results


def create_debug_image(ocean_mask, points, locations):
    """Create debug visualization: water mask + coastline + city markers."""
    h, w = ocean_mask.shape
    # Create 3-channel image from ocean mask
    debug = np.zeros((h, w, 3), dtype=np.uint8)
    debug[ocean_mask == 255] = (180, 100, 30)   # ocean = dark blue (BGR)
    debug[ocean_mask == 0] = (200, 220, 200)     # land = light green (BGR)

    # Draw coastline polyline in red
    if len(points) > 1:
        pts_arr = np.array(points, dtype=np.int32).reshape(-1, 1, 2)
        cv2.polylines(debug, [pts_arr], isClosed=False, color=(0, 0, 255), thickness=2)

    # Draw control points as small circles
    for px, py in points:
        cv2.circle(debug, (px, py), 3, (0, 255, 255), -1)  # yellow dots

    # Draw coastal cities
    coastal_cities = ["Luskan", "Neverwinter", "Waterdeep", "Baldur's Gate"]
    for loc in locations:
        if loc["name"] in coastal_cities:
            cx = int(loc["normalized_lon"] * w)
            cy = int(loc["normalized_lat"] * h)
            cv2.circle(debug, (cx, cy), 6, (0, 255, 0), 2)  # green circle
            cv2.putText(debug, loc["name"], (cx + 8, cy + 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 1)

    return debug


def main():
    print("=== Coastline Extraction ===")

    # Generate ocean mask
    print("Generating ocean mask...")
    ocean_mask, scale_x, scale_y = generate_water_mask()
    ocean_pct = np.sum(ocean_mask == 255) / ocean_mask.size * 100
    print(f"  Ocean coverage: {ocean_pct:.1f}%")

    # Extract coastline points
    print("Extracting coastline...")
    points = extract_coastline_points(ocean_mask, epsilon=5.0)
    print(f"  Extracted {len(points)} control points")

    # Convert to normalized coordinates
    norm_points = []
    for px, py in points:
        norm_points.append({
            "lon": round(px / WATER_MASK_W, 4),
            "lat": round(py / WATER_MASK_H, 4),
        })

    # Validate against known coastal cities
    print("Validating against coastal cities...")
    locations = load_locations()
    validation = validate_coastline(points, locations)

    # Save output
    print("Saving outputs...")
    output = {
        "description": "Mainland coastline control points, ordered north to south",
        "coordinate_system": "normalized (0-1), lon=west-east, lat=north-south",
        "mask_resolution": [WATER_MASK_W, WATER_MASK_H],
        "num_points": len(norm_points),
        "points": norm_points,
        "validation": validation,
    }
    save_json(output, OUTPUT_DIR / "coastline_data.json")

    # Debug image
    print("Creating debug image...")
    debug = create_debug_image(ocean_mask, points, locations)
    save_debug_image(debug, "coastline_debug.png")

    print(f"Done. {len(norm_points)} coastline points extracted.")


if __name__ == "__main__":
    main()
