#!/usr/bin/env python3
"""Step 3: River Extraction -- refine hand-annotated river waypoints.

Rivers on this artistic map share the same blue HSV as ocean and are only a few
pixels wide, so they cannot be reliably separated from ocean by color alone.
This script starts from hand-annotated seed waypoints, attempts to refine their
positions using local blue-channel analysis, and estimates width at each point.

Output:
- scripts/tools/output/river_data.json   (river waypoint chains with width)
- scripts/tools/output/rivers_debug.png   (visualization)
"""

import sys
import json
import numpy as np
import cv2
from PIL import Image
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    load_calibration, load_map_cropped,
    OUTPUT_DIR, DATA_DIR, save_json, save_debug_image,
    pixel_to_normalized, WATER_MASK_W, WATER_MASK_H
)


def load_river_seeds():
    """Load hand-annotated river seed waypoints."""
    seed_path = DATA_DIR / "river_seeds.json"
    if not seed_path.exists():
        raise FileNotFoundError(f"River seeds not found: {seed_path}")
    with open(seed_path) as f:
        data = json.load(f)
    return data["rivers"]


def refine_waypoint(hsv_img, px, py, search_radius=50):
    """Try to nudge a waypoint to the nearest blue channel center.

    Looks in a search_radius box around (px, py) for blue pixels,
    returns the centroid of the blue cluster if found.
    """
    h, w = hsv_img.shape[:2]
    x1 = max(0, px - search_radius)
    y1 = max(0, py - search_radius)
    x2 = min(w, px + search_radius)
    y2 = min(h, py + search_radius)

    patch = hsv_img[y1:y2, x1:x2]
    h_ch, s_ch = patch[:, :, 0], patch[:, :, 1]

    # Look for blue pixels (river blue)
    blue_mask = ((h_ch >= 83) & (h_ch <= 105) & (s_ch > 70))

    if np.sum(blue_mask) < 3:
        return px, py  # no refinement possible

    # Compute centroid of blue region
    ys, xs = np.where(blue_mask)
    cx = int(np.mean(xs)) + x1
    cy = int(np.mean(ys)) + y1

    # Only accept if within search radius
    dist = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
    if dist < search_radius:
        return cx, cy
    return px, py


def estimate_width_at_point(hsv_img, px, py, prev_pt=None, next_pt=None):
    """Estimate river width by counting blue pixels perpendicular to flow direction."""
    h, w = hsv_img.shape[:2]

    # Determine flow direction from adjacent points
    if prev_pt and next_pt:
        dx = next_pt[0] - prev_pt[0]
        dy = next_pt[1] - prev_pt[1]
    elif prev_pt:
        dx = px - prev_pt[0]
        dy = py - prev_pt[1]
    elif next_pt:
        dx = next_pt[0] - px
        dy = next_pt[1] - py
    else:
        dx, dy = 0, 1  # default: north-south

    # Perpendicular direction
    length = max((dx ** 2 + dy ** 2) ** 0.5, 1)
    perp_x = -dy / length
    perp_y = dx / length

    # Scan perpendicular to river, counting blue pixels
    blue_count = 0
    scan_range = 40  # pixels in each direction
    for i in range(-scan_range, scan_range + 1):
        sx = int(px + perp_x * i)
        sy = int(py + perp_y * i)
        if 0 <= sx < w and 0 <= sy < h:
            hue = hsv_img[sy, sx, 0]
            sat = hsv_img[sy, sx, 1]
            if 83 <= hue <= 105 and sat > 70:
                blue_count += 1

    # Normalize: 1-5 blue pixels = width 1.0 (source), 30+ = width 5.0 (estuary)
    if blue_count <= 5:
        return 1.0
    elif blue_count >= 30:
        return 5.0
    else:
        return 1.0 + (blue_count - 5) / 25.0 * 4.0


def create_debug_image(cal, rivers_output):
    """Create debug visualization: map with river polylines overlaid."""
    pil_img = load_map_cropped(cal)
    # Scale to debug resolution
    target_w, target_h = WATER_MASK_W, WATER_MASK_H
    pil_small = pil_img.resize((target_w, target_h), Image.LANCZOS)
    pil_img.close()

    rgb = np.array(pil_small)
    pil_small.close()
    debug = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    colors = [
        (255, 255, 0),   # cyan
        (0, 255, 255),   # yellow
        (0, 255, 0),     # green
        (255, 0, 255),   # magenta
        (128, 255, 255), # light yellow
        (255, 128, 0),   # light blue
    ]

    for idx, river in enumerate(rivers_output):
        color = colors[idx % len(colors)]
        pts = []
        for wp in river["waypoints"]:
            x = int(wp["lon"] * target_w)
            y = int(wp["lat"] * target_h)
            pts.append((x, y))

            # Draw waypoint circle, size proportional to width
            radius = max(3, int(wp["width"] * 2))
            cv2.circle(debug, (x, y), radius, color, -1)

            # Label
            if wp.get("label"):
                cv2.putText(debug, wp["label"][:20], (x + radius + 2, y + 3),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.25, (255, 255, 255), 1)

        # Draw river polyline
        if len(pts) > 1:
            for i in range(len(pts) - 1):
                thickness = max(1, int(river["waypoints"][i]["width"]))
                cv2.line(debug, pts[i], pts[i + 1], color, thickness)

        # River name near first waypoint
        if pts:
            cv2.putText(debug, river["name"], (pts[0][0] + 5, pts[0][1] - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

    return debug


def main():
    print("=== River Extraction ===")

    cal = load_calibration()
    bounds = cal["content_bounds"]
    content_w = bounds["x2"] - bounds["x1"]
    content_h = bounds["y2"] - bounds["y1"]

    # Load seed waypoints
    rivers = load_river_seeds()
    print(f"  Loaded {len(rivers)} rivers from seeds")

    # Load high-res image for refinement (at a workable resolution)
    print("Loading map for waypoint refinement...")
    pil_img = load_map_cropped(cal)
    # Use 2x WATER_MASK resolution for refinement detail
    ref_w, ref_h = 2400, 1560
    pil_ref = pil_img.resize((ref_w, ref_h), Image.LANCZOS)
    pil_img.close()

    rgb = np.array(pil_ref)
    pil_ref.close()
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

    # Process each river
    rivers_output = []
    for river in rivers:
        print(f"  Processing {river['name']}...")
        waypoints_out = []

        seed_wps = river["waypoints"]
        for i, wp in enumerate(seed_wps):
            # Scale seed pixel coords to reference resolution
            ref_x = int(wp["pixel_x"] / content_w * ref_w)
            ref_y = int(wp["pixel_y"] / content_h * ref_h)

            # Refine position
            rx, ry = refine_waypoint(hsv, ref_x, ref_y, search_radius=30)

            # Get adjacent points for width estimation
            prev_pt = None
            next_pt = None
            if i > 0:
                prev_wp = seed_wps[i - 1]
                prev_pt = (int(prev_wp["pixel_x"] / content_w * ref_w),
                           int(prev_wp["pixel_y"] / content_h * ref_h))
            if i < len(seed_wps) - 1:
                next_wp = seed_wps[i + 1]
                next_pt = (int(next_wp["pixel_x"] / content_w * ref_w),
                           int(next_wp["pixel_y"] / content_h * ref_h))

            width = estimate_width_at_point(hsv, rx, ry, prev_pt, next_pt)

            # Convert to normalized coordinates
            norm_lon = rx / ref_w
            norm_lat = ry / ref_h

            wp_out = {
                "lon": round(norm_lon, 4),
                "lat": round(norm_lat, 4),
                "width": round(width, 2),
                "label": wp.get("label", ""),
            }
            if wp.get("is_mouth"):
                wp_out["is_mouth"] = True

            waypoints_out.append(wp_out)

        rivers_output.append({
            "name": river["name"],
            "importance": river["importance"],
            "waypoints": waypoints_out,
        })

        # Print summary
        widths = [w["width"] for w in waypoints_out]
        print(f"    {len(waypoints_out)} waypoints, width range: {min(widths):.1f}-{max(widths):.1f}")

    # Save output
    print("Saving outputs...")
    output = {
        "description": "Major Sword Coast rivers with waypoint chains",
        "coordinate_system": "normalized (0-1), lon=west-east, lat=north-south",
        "num_rivers": len(rivers_output),
        "rivers": rivers_output,
    }
    save_json(output, OUTPUT_DIR / "river_data.json")

    # Debug image
    print("Creating debug image...")
    debug = create_debug_image(cal, rivers_output)
    save_debug_image(debug, "rivers_debug.png")

    print(f"Done. {len(rivers_output)} rivers extracted.")


if __name__ == "__main__":
    main()
