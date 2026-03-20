#!/usr/bin/env python3
"""Step 3: Location Extraction — convert curated location database to game coordinates.

Uses a hand-annotated seed database of ~85 known D&D locations with pixel positions
in the content area of the reference map. Converts to normalized and game coordinates.

Output:
- scripts/tools/output/sword_coast_locations.json   (location data with game coords)
- scripts/tools/output/locations_overlay.png         (debug overlay on map)
"""

import sys
import json
import numpy as np
import cv2
from PIL import Image
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    load_calibration, load_map_cropped, OUTPUT_DIR, DATA_DIR, save_json,
    pixel_to_normalized, normalized_to_game,
    WORLD_WIDTH, WORLD_HEIGHT, WEST_EXTENT, NORTH_EXTENT
)


def load_seed_locations():
    """Load the curated location seed database."""
    seed_path = DATA_DIR / "sword_coast_locations_seed.json"
    with open(seed_path) as f:
        data = json.load(f)
    return data["locations"]


def convert_locations(locations, cal):
    """Convert pixel coordinates to normalized and game coordinates."""
    bounds = cal["content_bounds"]
    content_w = bounds["x2"] - bounds["x1"]
    content_h = bounds["y2"] - bounds["y1"]

    results = []
    for loc in locations:
        px, py = loc["pixel_x"], loc["pixel_y"]
        lon = px / content_w  # 0.0=west, 1.0=east
        lat = py / content_h  # 0.0=north, 1.0=south
        game_x = lon * WORLD_WIDTH + WEST_EXTENT
        game_y = lat * WORLD_HEIGHT + NORTH_EXTENT

        results.append({
            "name": loc["name"],
            "type": loc["type"],
            "importance": loc["importance"],
            "pixel_x": px,
            "pixel_y": py,
            "normalized_lon": round(lon, 4),
            "normalized_lat": round(lat, 4),
            "game_x": round(game_x, 1),
            "game_y": round(game_y, 1),
        })

    return results


def create_overlay(locations, cal):
    """Create a debug overlay image showing location markers on the map."""
    # Load map at reduced resolution for the overlay
    pil_img = load_map_cropped(cal)
    # Scale down to reasonable size (max 2000px wide)
    w, h = pil_img.size
    scale = min(2000 / w, 2000 / h)
    new_w, new_h = int(w * scale), int(h * scale)
    pil_small = pil_img.resize((new_w, new_h), Image.LANCZOS)
    pil_img.close()

    img = np.array(pil_small)
    pil_small.close()
    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

    # Marker styles by importance
    MARKER_STYLES = {
        "major": {"radius": 8, "color": (0, 0, 255), "thickness": 2, "font_scale": 0.5},
        "medium": {"radius": 5, "color": (0, 165, 255), "thickness": 1, "font_scale": 0.4},
        "minor": {"radius": 3, "color": (0, 255, 255), "thickness": 1, "font_scale": 0.35},
    }

    bounds = cal["content_bounds"]
    content_w = bounds["x2"] - bounds["x1"]
    content_h = bounds["y2"] - bounds["y1"]

    for loc in locations:
        # Scale pixel coords to overlay resolution
        ox = int(loc["pixel_x"] / content_w * new_w)
        oy = int(loc["pixel_y"] / content_h * new_h)

        style = MARKER_STYLES.get(loc["importance"], MARKER_STYLES["minor"])

        # Draw marker
        cv2.circle(img, (ox, oy), style["radius"], style["color"], style["thickness"])
        cv2.circle(img, (ox, oy), 2, style["color"], -1)

        # Draw label (offset to avoid overlap with marker)
        label = loc["name"]
        cv2.putText(img, label, (ox + style["radius"] + 3, oy + 4),
                    cv2.FONT_HERSHEY_SIMPLEX, style["font_scale"],
                    (255, 255, 255), 2, cv2.LINE_AA)  # white outline
        cv2.putText(img, label, (ox + style["radius"] + 3, oy + 4),
                    cv2.FONT_HERSHEY_SIMPLEX, style["font_scale"],
                    style["color"], 1, cv2.LINE_AA)  # colored text

    return img


def main():
    print("=== Location Extraction ===")

    cal = load_calibration()
    seed_locations = load_seed_locations()
    print(f"  Loaded {len(seed_locations)} seed locations")

    # Convert coordinates
    print("Converting to game coordinates...")
    locations = convert_locations(seed_locations, cal)

    # Print summary by type
    types = {}
    for loc in locations:
        t = loc["type"]
        types[t] = types.get(t, 0) + 1
    for t, count in sorted(types.items()):
        print(f"  {t}: {count}")

    # Print some key locations for verification
    print("\nKey locations (game coords):")
    key_names = ["Waterdeep", "Baldur's Gate", "Neverwinter", "Luskan",
                 "Silverymoon", "Icewind Dale", "High Forest"]
    for loc in locations:
        if loc["name"] in key_names:
            print(f"  {loc['name']:20s}: lon={loc['normalized_lon']:.3f} lat={loc['normalized_lat']:.3f} "
                  f"game=({loc['game_x']:.0f}, {loc['game_y']:.0f})")

    # Save location data
    print("\nSaving outputs...")
    output_data = {
        "description": "Sword Coast locations with game coordinates",
        "coordinate_system": {
            "game_x": f"[{WEST_EXTENT}, {WEST_EXTENT + WORLD_WIDTH}] west to east",
            "game_y": f"[{NORTH_EXTENT}, {NORTH_EXTENT + WORLD_HEIGHT}] north to south",
        },
        "locations": locations,
    }
    save_json(output_data, OUTPUT_DIR / "sword_coast_locations.json")

    # Create debug overlay
    print("Creating debug overlay...")
    overlay = create_overlay(locations, cal)
    cv2.imwrite(str(OUTPUT_DIR / "locations_overlay.png"), overlay)
    print(f"  Saved: {OUTPUT_DIR / 'locations_overlay.png'}")

    print("Done.")


if __name__ == "__main__":
    main()
