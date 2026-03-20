#!/usr/bin/env python3
"""Step 1: Map Calibration — find content bounds and pixel-to-mile scale.

Scans the HighRes Sword Coast map to detect:
- The dark frame line bounding the actual map content
- The scale bar in the bottom-left to compute pixels-per-mile

Output: scripts/tools/output/map_calibration.json
"""

import sys
import numpy as np
import cv2
from PIL import Image
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import MAP_IMAGE_PATH, OUTPUT_DIR, save_json


def find_content_bounds(img_array):
    """Find the dark frame line that bounds the map content.

    Strategy: scan inward from each edge looking for a column/row where
    a significant fraction of pixels are dark (the frame line).
    """
    gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape

    # Dark pixel threshold — the frame line is very dark
    DARK_THRESH = 80
    # Fraction of pixels in a row/column that must be dark to count as the frame
    FRAC_THRESH = 0.3

    # Scan from left
    x1 = 0
    for x in range(0, w // 4):
        col = gray[:, x]
        if np.mean(col < DARK_THRESH) > FRAC_THRESH:
            x1 = x
            break

    # Scan from right
    x2 = w - 1
    for x in range(w - 1, 3 * w // 4, -1):
        col = gray[:, x]
        if np.mean(col < DARK_THRESH) > FRAC_THRESH:
            x2 = x
            break

    # Scan from top
    y1 = 0
    for y in range(0, h // 4):
        row = gray[y, :]
        if np.mean(row < DARK_THRESH) > FRAC_THRESH:
            y1 = y
            break

    # Scan from bottom
    y2 = h - 1
    for y in range(h - 1, 3 * h // 4, -1):
        row = gray[y, :]
        if np.mean(row < DARK_THRESH) > FRAC_THRESH:
            y2 = y
            break

    # Move inward past the frame line itself (typically ~4-8 px wide)
    # Look for where the dark region ends
    for x in range(x1, x1 + 50):
        col = gray[h // 4 : 3 * h // 4, x]
        if np.mean(col < DARK_THRESH) < 0.2:
            x1 = x
            break

    for x in range(x2, x2 - 50, -1):
        col = gray[h // 4 : 3 * h // 4, x]
        if np.mean(col < DARK_THRESH) < 0.2:
            x2 = x
            break

    for y in range(y1, y1 + 50):
        row = gray[y, w // 4 : 3 * w // 4]
        if np.mean(row < DARK_THRESH) < 0.2:
            y1 = y
            break

    for y in range(y2, y2 - 50, -1):
        row = gray[y, w // 4 : 3 * w // 4]
        if np.mean(row < DARK_THRESH) < 0.2:
            y2 = y
            break

    return x1, y1, x2, y2


def find_scale_bar(img_array, x1, y1, x2, y2):
    """Find the scale bar in the bottom-left of the map.

    The scale bar is a horizontal dark line with tick marks, located near
    the compass rose in the bottom-left quadrant.

    Returns pixels_per_100_miles estimate.
    """
    # Crop to bottom-left quadrant of content area (where scale bar lives)
    # The scale bar is typically in the bottom ~15% and left ~35% of the map
    crop_y_start = y1 + int((y2 - y1) * 0.80)
    crop_y_end = y2
    crop_x_start = x1
    crop_x_end = x1 + int((x2 - x1) * 0.35)

    crop = img_array[crop_y_start:crop_y_end, crop_x_start:crop_x_end]
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY)
    ch, cw = gray.shape

    # Look for horizontal dark lines (the scale bar)
    # Use edge detection to find strong horizontal features
    edges = cv2.Canny(gray, 50, 150)

    # Look for horizontal line segments using HoughLinesP
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=50,
                            minLineLength=100, maxLineGap=10)

    if lines is None:
        print("  WARNING: No lines detected in scale bar region")
        return None

    # Find the longest roughly-horizontal line (angle < 5 degrees)
    best_line = None
    best_length = 0
    for line in lines:
        lx1, ly1, lx2, ly2 = line[0]
        angle = abs(np.arctan2(ly2 - ly1, lx2 - lx1)) * 180 / np.pi
        length = np.sqrt((lx2 - lx1) ** 2 + (ly2 - ly1) ** 2)
        if angle < 5 and length > best_length:
            best_length = length
            best_line = line[0]

    if best_line is None:
        print("  WARNING: No horizontal lines found in scale bar region")
        return None

    lx1, ly1, lx2, ly2 = best_line
    print(f"  Scale bar line: ({lx1},{ly1})-({lx2},{ly2}), length={best_length:.0f}px")

    # The scale bar spans 0-500 miles
    # So pixels_per_100_miles = best_length / 5
    pixels_per_100_miles = best_length / 5.0
    return pixels_per_100_miles


def estimate_scale_from_known_distances(x1, y1, x2, y2):
    """Fallback: estimate scale from the known map coverage.

    The 2015 WotC Sword Coast map covers roughly:
    - ~2700 miles west-east
    - ~1700 miles north-south
    Based on known D&D geography (Icewind Dale to Calimshan is ~1600 miles,
    Sea of Swords to Anauroch is ~800+ miles of land).
    """
    content_w = x2 - x1
    content_h = y2 - y1
    # The map's east-west extent is ~2700 miles
    px_per_mile_ew = content_w / 2700.0
    # North-south extent is ~1700 miles
    px_per_mile_ns = content_h / 1700.0
    # Average the two
    px_per_mile = (px_per_mile_ew + px_per_mile_ns) / 2.0
    return px_per_mile


def main():
    print("=== Map Calibration ===")
    print(f"Loading: {MAP_IMAGE_PATH}")

    # Load image - use PIL first then convert to numpy to manage memory
    pil_img = Image.open(MAP_IMAGE_PATH)
    width, height = pil_img.size
    print(f"  Image size: {width} x {height}")

    # Convert to numpy RGB
    img = np.array(pil_img)
    pil_img.close()

    # Step 1: Find content bounds
    print("Finding content bounds...")
    x1, y1, x2, y2 = find_content_bounds(img)
    content_w = x2 - x1
    content_h = y2 - y1
    print(f"  Content area: ({x1},{y1}) to ({x2},{y2}) = {content_w} x {content_h} px")

    # Step 2: Find scale bar
    print("Detecting scale bar...")
    px_per_100 = find_scale_bar(img, x1, y1, x2, y2)

    if px_per_100 is not None and px_per_100 > 50:
        pixels_per_mile = px_per_100 / 100.0
        print(f"  Scale bar detected: {px_per_100:.1f} px per 100 miles")
    else:
        print("  Scale bar detection inconclusive, using geographic estimate...")
        pixels_per_mile = estimate_scale_from_known_distances(x1, y1, x2, y2)

    miles_per_pixel = 1.0 / pixels_per_mile
    map_width_miles = content_w * miles_per_pixel
    map_height_miles = content_h * miles_per_pixel

    print(f"  Pixels per mile: {pixels_per_mile:.2f}")
    print(f"  Miles per pixel: {miles_per_pixel:.4f}")
    print(f"  Map coverage: {map_width_miles:.0f} x {map_height_miles:.0f} miles")

    # Save calibration
    calibration = {
        "image_size": {"width": width, "height": height},
        "content_bounds": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
        "content_size": {"width": content_w, "height": content_h},
        "pixels_per_mile": round(pixels_per_mile, 4),
        "miles_per_pixel": round(miles_per_pixel, 4),
        "map_extent_miles": {
            "width": round(map_width_miles, 0),
            "height": round(map_height_miles, 0)
        },
    }

    save_json(calibration, OUTPUT_DIR / "map_calibration.json")
    print("Done.")


if __name__ == "__main__":
    main()
