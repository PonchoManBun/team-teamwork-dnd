#!/usr/bin/env python3
"""Build comprehensive CSV of all 203 Sword Coast locations.

Combines:
- Legend text from the docx (names, descriptions)
- Blue marker positions detected from the v2 map image
- Location type classification
- Road connections (from D&D lore and map analysis)

Output: scripts/tools/output/sword_coast_locations_full.csv
"""

import sys
import json
import csv
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from map_utils import (
    OUTPUT_DIR, DATA_DIR,
    WORLD_WIDTH, WORLD_HEIGHT, WEST_EXTENT, NORTH_EXTENT
)

# Content bounds from calibration
CONTENT_X1 = 174
CONTENT_Y1 = 183
CONTENT_X2 = 10020
CONTENT_Y2 = 6435
CONTENT_W = CONTENT_X2 - CONTENT_X1  # 9846
CONTENT_H = CONTENT_Y2 - CONTENT_Y1  # 6252

# =====================================================================
# Detection-index → Legend-number mapping (read from enhanced crop images)
# =====================================================================
DETECTION_TO_LEGEND = [
    # Page 1: D1-D51
    9, 7, 3, 5, 1, 12, 10,
    15, 8, 14, 165, 11, 4, 2,
    13, 20, 6, 164, 19, 27, 24,
    21, 26, 22, 28, 16, 25, 39,
    23, 18, 17, 38, 34, 35, 31,
    166, 37, 30, 170, 33, 167, 52,
    32, 29, 36, 42, 173, 168, 48,
    171, 45,
    # Page 2: D52-D102
    40, 169, 49, 46, 172, 41, 43,
    50, 44, 47, 51, 54, 55, 57,
    53, 174, 58, 56, 59, 63, 60,
    64, 62, 61, 65, 176, 70, 66,
    69, 71, 175, 177, 67, 178, 81,
    79, 78, 179, 68, 75, 73, 76,
    80, 72, 77, 74, 91, 84, 180,
    82, 87,
    # Page 3: D103-D153
    86, 85, 90, 89, 83, 88, 92,
    184, 96, 181, 93, 185, 186, 183,
    95, 99, 94, 101, 98, 182, 100,
    113, 187, 111, 97, 190, 189, 188,
    108, 106, 123, 114, 192, 119, 201,
    116, 104, 110, 112, 124, 117, 191,
    109, 102, 103, 196, 122, 202, 194,
    107, 193,
    # Page 4: D154-D203
    115, 105, 197, 195, 118, 125, 130,
    199, 135, 121, 127, 198, 128, 120,
    132, 138, 136, 200, 129, 137, 126,
    131, 134, 140, 133, 141, 143, 145,
    146, 139, 144, 142, 203, 149, 159,
    157, 152, 147, 156, 153, 148, 150,
    154, 163, 151, 155, 158, 160, 162,
    161,
]

# =====================================================================
# Location type classification
# =====================================================================
LOCATION_TYPES = {
    1: "sea", 2: "city", 3: "region", 4: "town", 5: "mountain",
    6: "geographic", 7: "geographic", 8: "mountain", 9: "sea",
    10: "region", 11: "town", 12: "forest", 13: "mountain",
    14: "castle", 15: "region", 16: "town", 17: "city", 18: "crossing",
    19: "city", 20: "geographic", 21: "forest", 22: "city", 23: "town",
    24: "geographic", 25: "city", 26: "city", 27: "city", 28: "geographic",
    29: "geographic", 30: "city", 31: "geographic", 32: "town",
    33: "geographic", 34: "city", 35: "city", 36: "geographic",
    37: "mountain", 38: "forest", 39: "ruin", 40: "city", 41: "town",
    42: "forest", 43: "town", 44: "town", 45: "geographic",
    46: "geographic", 47: "forest", 48: "ruin", 49: "forest",
    50: "geographic", 51: "mountain", 52: "forest", 53: "geographic",
    54: "mountain", 55: "mountain", 56: "geographic", 57: "ruin",
    58: "geographic", 59: "town", 60: "mountain", 61: "town",
    62: "mountain", 63: "geographic", 64: "mountain", 65: "forest",
    66: "city", 67: "town", 68: "forest", 69: "town", 70: "forest",
    71: "geographic", 72: "geographic", 73: "ruin", 74: "geographic",
    75: "geographic", 76: "geographic", 77: "city", 78: "geographic",
    79: "forest", 80: "ruin", 81: "geographic", 82: "island",
    83: "ruin", 84: "forest", 85: "ruin", 86: "region",
    87: "ruin", 88: "mountain", 89: "forest", 90: "ruin",
    91: "city", 92: "forest", 93: "geographic", 94: "crossing",
    95: "crossing", 96: "forest", 97: "geographic", 98: "geographic",
    99: "forest", 100: "town", 101: "region", 102: "city",
    103: "fort", 104: "city", 105: "region", 106: "town",
    107: "town", 108: "forest", 109: "geographic", 110: "castle",
    111: "mountain", 112: "mountain", 113: "geographic", 114: "city",
    115: "region", 116: "forest", 117: "mountain", 118: "town",
    119: "forest", 120: "city", 121: "city", 122: "region",
    123: "geographic", 124: "ruin", 125: "forest", 126: "town",
    127: "forest", 128: "town", 129: "city", 130: "mountain",
    131: "town", 132: "city", 133: "town", 134: "town",
    135: "city", 136: "geographic", 137: "city", 138: "sea",
    139: "mountain", 140: "town", 141: "geographic", 142: "forest",
    143: "mountain", 144: "geographic", 145: "mountain", 146: "forest",
    147: "mountain", 148: "city", 149: "region", 150: "geographic",
    151: "city", 152: "forest", 153: "mountain", 154: "geographic",
    155: "city", 156: "geographic", 157: "mountain", 158: "city",
    159: "region", 160: "forest", 161: "mountain", 162: "sea",
    163: "mountain", 164: "island", 165: "town", 166: "ruin",
    167: "island", 168: "town", 169: "town", 170: "island",
    171: "town", 172: "island", 173: "town", 174: "sea",
    175: "island", 176: "geographic", 177: "town", 178: "island",
    179: "island", 180: "island", 181: "island", 182: "island",
    183: "town", 184: "island", 185: "sea", 186: "mountain",
    187: "forest", 188: "island", 189: "island", 190: "ruin",
    191: "mountain", 192: "town", 193: "town", 194: "town",
    195: "island", 196: "island", 197: "geographic", 198: "ruin",
    199: "island", 200: "town", 201: "sea", 202: "island",
    203: "island",
}

# =====================================================================
# Road connections — from D&D lore and the red dashed lines on the map
# Each entry: (from_legend_num, to_legend_num, road_name)
# =====================================================================
ROAD_CONNECTIONS = [
    # The High Road (coastal road)
    (17, 18, "High Road"),        # Luskan → Blackford Crossing
    (18, 19, "High Road"),        # Blackford Crossing → Mirabar (branch)
    (17, 40, "High Road"),        # Luskan → Neverwinter
    (40, 41, "High Road"),        # Neverwinter → Helm's Hold
    (40, 59, "High Road"),        # Neverwinter → Thornhold
    (59, 53, "High Road"),        # Thornhold → Mere of Dead Men (road skirts)
    (53, 61, "High Road"),        # past Mere → Amphail
    (61, 66, "High Road"),        # Amphail → Waterdeep
    (66, 67, "Trade Way"),        # Waterdeep → Daggerford
    (67, 85, "Trade Way"),        # Daggerford → Dragonspear Castle
    (85, 95, "Trade Way"),        # Dragonspear Castle → Boareskyr Bridge
    (95, 102, "Trade Way"),       # Boareskyr Bridge → Baldur's Gate (via coast)
    (102, 104, "Trade Way"),      # Baldur's Gate → Elturel
    (104, 106, "Trade Way"),      # Elturel → Triel
    (106, 107, "Trade Way"),      # Triel → Scornubel
    (107, 128, "Trade Way"),      # Scornubel → Berdusk
    (128, 129, "Trade Way"),      # Berdusk → Iriaebor

    # The Long Road
    (19, 32, "Long Road"),        # Mirabar → Longsaddle
    (32, 43, "Long Road"),        # Longsaddle → Triboar
    (43, 66, "Long Road"),        # Triboar → Waterdeep (via Red Larch area)

    # Evermoor Way
    (43, 44, "Evermoor Way"),     # Triboar → Yartar
    (44, 33, "Evermoor Way"),     # Yartar → Evermoors
    (33, 34, "Evermoor Way"),     # Evermoors → Silverymoon

    # Silverymoon to eastern cities
    (34, 35, "road"),             # Silverymoon → Sundabar
    (35, 27, "road"),             # Sundabar → Citadel Adbar
    (35, 26, "road"),             # Sundabar → Citadel Felbarr
    (34, 26, "road"),             # Silverymoon → Citadel Felbarr

    # Northern routes
    (17, 19, "road"),             # Luskan → Mirabar (inland route)
    (19, 22, "road"),             # Mirabar → Mithral Hall
    (22, 23, "road"),             # Mithral Hall → Settlestone
    (23, 10, "road"),             # Settlestone → Kingdom of Many Arrows
    (17, 16, "road"),             # Luskan → Fireshear

    # Icewind Dale
    (4, 3, "road"),               # Ten Towns ↔ Icewind Dale
    (4, 5, "road"),               # Ten Towns → Kelvin's Cairn

    # Waterdeep connections
    (66, 82, "sea route"),        # Waterdeep → Orlumbor
    (61, 69, "road"),             # Amphail → Secomber (via Daggerford road)
    (67, 69, "road"),             # Daggerford → Secomber

    # Central connections
    (43, 61, "road"),             # Triboar → Amphail (cross road)
    (69, 72, "road"),             # Secomber → High Moor area
    (66, 43, "Long Road"),        # Waterdeep → Triboar

    # Neverwinter area
    (40, 29, "road"),             # Neverwinter → Mount Hotenow (vicinity)
    (40, 30, "road"),             # Neverwinter → Gauntlgrym (vicinity)

    # Baldur's Gate south
    (102, 126, "road"),           # Baldur's Gate → Candlekeep
    (102, 125, "road"),           # Baldur's Gate → Cloakwood (vicinity)

    # Elturgard roads
    (104, 103, "road"),           # Elturel → Fort Morninglord
    (107, 129, "road"),           # Scornubel → Iriaebor
    (129, 110, "road"),           # Iriaebor → Darkhold (vicinity)

    # Southern routes
    (95, 93, "road"),             # Boareskyr Bridge → Trollclaws
    (93, 94, "road"),             # Trollclaws → Trollclaw Ford

    # Eastern routes
    (44, 11, "road"),             # Yartar → Beorunna's Well (trail)
    (34, 47, "road"),             # Silverymoon → High Forest (trail)
    (129, 114, "road"),           # Iriaebor → Arabel (east road)
    (114, 132, "road"),           # Arabel → Proskur
    (132, 134, "road"),           # Proskur → Elversult

    # Cormyr roads
    (114, 135, "road"),           # Arabel → Marsember
    (135, 133, "road"),           # Marsember → Priapurl

    # Sembia roads
    (121, 120, "road"),           # Selgaunt → Saerloon
    (121, 123, "road"),           # Selgaunt → Ordulin
    (123, 124, "road"),           # Ordulin → Yhaunn

    # Amn
    (139, 148, "road"),           # Cloud Peaks → Murann
    (148, 149, "road"),           # Murann → Amn

    # Sea routes
    (102, 181, "sea route"),      # Baldur's Gate → Mintarn (sea)
    (66, 181, "sea route"),       # Waterdeep → Mintarn (sea)
    (17, 175, "sea route"),       # Luskan → Ruathym (sea)
]


def parse_legend():
    """Parse the legend docx into numbered entries."""
    docx_path = Path("/home/jetson/team-teamwork-dnd/Sword Coast Map Legend.docx")
    with zipfile.ZipFile(docx_path) as z:
        tree = ET.parse(z.open('word/document.xml'))
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    lines = []
    for p in tree.findall('.//w:p', ns):
        text = ''.join(r.text or '' for r in p.findall('.//w:t', ns)).strip()
        if text:
            lines.append(text)

    entries = {}
    i = 0
    num = 1
    while i < len(lines) - 1:
        name = lines[i]
        desc = lines[i + 1]
        entries[num] = {"name": name, "description": desc}
        num += 1
        i += 2
    return entries


def load_marker_positions():
    """Load detected marker positions."""
    with open(OUTPUT_DIR / "blue_markers_final.json") as f:
        return json.load(f)


def build_road_lookup(connections):
    """Build a lookup: legend_num → list of connected legend_nums with road names."""
    lookup = {}
    for from_num, to_num, road_name in connections:
        lookup.setdefault(from_num, []).append((to_num, road_name))
        lookup.setdefault(to_num, []).append((from_num, road_name))
    return lookup


def main():
    print("=== Building Locations CSV ===")

    legend = parse_legend()
    print(f"  Legend entries: {len(legend)}")

    markers = load_marker_positions()
    print(f"  Detected markers: {len(markers)}")

    road_lookup = build_road_lookup(ROAD_CONNECTIONS)

    # Build legend_num → marker position mapping
    legend_to_pos = {}
    for det_idx, legend_num in enumerate(DETECTION_TO_LEGEND):
        m = markers[det_idx]
        # Convert full-image pixel coords to content-area coords
        content_px = m["cx"] - CONTENT_X1
        content_py = m["cy"] - CONTENT_Y1
        # Normalized coords
        norm_lon = content_px / CONTENT_W
        norm_lat = content_py / CONTENT_H
        # Game coords
        game_x = norm_lon * WORLD_WIDTH + WEST_EXTENT
        game_y = norm_lat * WORLD_HEIGHT + NORTH_EXTENT
        legend_to_pos[legend_num] = {
            "pixel_x": round(content_px, 1),
            "pixel_y": round(content_py, 1),
            "full_img_x": round(m["cx"], 1),
            "full_img_y": round(m["cy"], 1),
            "norm_lon": round(norm_lon, 4),
            "norm_lat": round(norm_lat, 4),
            "game_x": round(game_x, 1),
            "game_y": round(game_y, 1),
        }

    # Write CSV
    csv_path = OUTPUT_DIR / "sword_coast_locations_full.csv"
    with open(csv_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            "number", "name", "type", "pixel_x", "pixel_y",
            "norm_lon", "norm_lat", "game_x", "game_y",
            "connected_to", "road_names", "description"
        ])

        for num in range(1, 204):
            entry = legend.get(num, {"name": f"Unknown_{num}", "description": ""})
            pos = legend_to_pos.get(num, {})
            loc_type = LOCATION_TYPES.get(num, "unknown")

            # Road connections
            connections = road_lookup.get(num, [])
            connected_nums = ";".join(str(c[0]) for c in connections)
            road_names = ";".join(c[1] for c in connections)

            # Truncate description for CSV (keep first 200 chars)
            desc = entry["description"]

            writer.writerow([
                num,
                entry["name"],
                loc_type,
                pos.get("pixel_x", ""),
                pos.get("pixel_y", ""),
                pos.get("norm_lon", ""),
                pos.get("norm_lat", ""),
                pos.get("game_x", ""),
                pos.get("game_y", ""),
                connected_nums,
                road_names,
                desc,
            ])

    print(f"  Saved: {csv_path}")

    # Print some key locations for verification
    print("\nKey location verification:")
    key = [1, 17, 34, 40, 66, 102, 149]
    for num in key:
        e = legend[num]
        p = legend_to_pos[num]
        print(f"  #{num:3d} {e['name']:25s} lon={p['norm_lon']:.3f} lat={p['norm_lat']:.3f} "
              f"game=({p['game_x']:7.0f}, {p['game_y']:7.0f})")

    # Also save as JSON for the game
    json_path = OUTPUT_DIR / "sword_coast_locations_full.json"
    locations_json = []
    for num in range(1, 204):
        entry = legend.get(num, {"name": f"Unknown_{num}", "description": ""})
        pos = legend_to_pos.get(num, {})
        connections = road_lookup.get(num, [])
        locations_json.append({
            "number": num,
            "name": entry["name"],
            "type": LOCATION_TYPES.get(num, "unknown"),
            "pixel_x": pos.get("pixel_x"),
            "pixel_y": pos.get("pixel_y"),
            "norm_lon": pos.get("norm_lon"),
            "norm_lat": pos.get("norm_lat"),
            "game_x": pos.get("game_x"),
            "game_y": pos.get("game_y"),
            "connected_to": [{"number": c[0], "road": c[1]} for c in connections],
            "description": entry["description"],
        })
    with open(json_path, 'w') as f:
        json.dump({"locations": locations_json}, f, indent=2)
    print(f"  Saved: {json_path}")

    print("Done.")


if __name__ == "__main__":
    main()
