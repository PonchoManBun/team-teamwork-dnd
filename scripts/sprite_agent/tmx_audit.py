#!/usr/bin/env python3
"""Phase 1: Parse TMX maps and extract a catalog of all used tiles with reference crops.

Parses Town.tmx + Dungeon.tmx, extracts every unique GID, resolves each to its
source tileset/position, crops the 16x16 reference tile from the DawnLike PNG,
and auto-describes it based on tileset + position heuristics.

Output:
  assets/generated/tile_catalog.json
  assets/generated/references/{tileset}/{gid}.png
"""

import json
import os
import xml.etree.ElementTree as ET
from PIL import Image

BASE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(BASE, "..", "..")
ART = os.path.join(PROJECT, "art", "DawnLike")
OUT = os.path.join(PROJECT, "assets", "generated")

TILE_SIZE = 16
FLIP_H = 0x80000000
FLIP_V = 0x40000000
FLIP_D = 0x20000000
FLIP_MASK = FLIP_H | FLIP_V | FLIP_D

# --- Tileset description heuristics ---

WALL_DESCRIPTIONS = {
    # Rows in Wall.png (320px wide = 20 cols, 816px tall = 51 rows)
    # The wall sheet has multiple wall style groups in blocks of ~5 rows
    "default": "stone wall segment, top-down 16x16 pixel art",
}

FLOOR_DESCRIPTIONS = {
    "default": "dungeon floor tile, top-down 16x16 pixel art",
}


def _wall_desc(col, row):
    """Describe a Wall tile by position heuristics."""
    # Wall.png is organized in blocks: each block is roughly 5 rows
    # Columns encode edge/corner variants
    block = row // 5
    sub_row = row % 5
    materials = [
        "gray stone", "brown brick", "dark stone", "mossy stone",
        "sandstone", "marble", "iron-banded", "crystal",
        "bone", "obsidian", "ice",
    ]
    material = materials[block % len(materials)]

    # Edge classification based on typical autotile layout
    positions = {
        (0, 0): "top-left corner",
        (1, 0): "top edge",
        (2, 0): "top-right corner",
        (0, 1): "left edge",
        (1, 1): "center fill",
        (2, 1): "right edge",
        (0, 2): "bottom-left corner",
        (1, 2): "bottom edge",
        (2, 2): "bottom-right corner",
    }
    # Map to 3x3 blocks within columns
    bc = col % 3
    br = sub_row % 3
    pos = positions.get((bc, br), "wall segment")
    return f"{material} wall, {pos}, top-down 16x16 pixel art"


def _floor_desc(col, row):
    """Describe a Floor tile by position."""
    # Floor.png: 336px = 21 cols, 624px = 39 rows
    block = row // 3
    materials = [
        "cobblestone", "wood plank", "stone tile", "grass patch",
        "sand floor", "marble tile", "dirt floor", "carpet",
        "mosaic", "brick", "crystal floor", "water puddle",
        "ice floor",
    ]
    material = materials[block % len(materials)]
    sub = row % 3
    if sub == 0:
        variant = "top edge"
    elif sub == 1:
        variant = "center"
    else:
        variant = "bottom edge"
    return f"{material} floor, {variant}, top-down 16x16 pixel art"


def _pit_desc(col, row):
    """Describe a Pit0 tile."""
    if 1 <= row <= 6 and 1 <= col <= 6:
        return "dark pit interior, void, top-down 16x16 pixel art"
    return "pit edge, stone rim, top-down 16x16 pixel art"


def _door_desc(col, row):
    """Describe a Door0 tile."""
    states = ["closed", "open", "locked", "broken"]
    materials = ["wooden", "iron", "ornate"]
    state = states[col % len(states)]
    mat = materials[row % len(materials)]
    return f"{mat} door {state}, top-down 16x16 pixel art"


def _decor_desc(col, row):
    """Describe a Decor0 tile."""
    # Decor0 is 128x352 = 8 cols x 22 rows
    items = [
        "candelabra", "torch sconce", "barrel", "crate",
        "wooden table", "bench", "bookshelf", "fireplace",
        "fountain", "well", "signpost", "flag banner",
        "throne", "altar", "anvil", "cauldron",
        "bed", "chair", "rug", "curtain",
        "statue", "pillar",
    ]
    item = items[row % len(items)]
    variants = ["small", "large", "ornate", "simple", "old", "new", "broken", "pristine"]
    variant = variants[col % len(variants)]
    return f"{variant} {item}, decoration, top-down 16x16 pixel art"


def _ground_desc(col, row):
    """Describe a Ground0 tile."""
    types = [
        "dirt path", "gravel road", "flower bed", "mud patch",
        "leaf litter", "stone path", "moss patch",
    ]
    return f"{types[row % len(types)]}, outdoor ground, top-down 16x16 pixel art"


def _tree_desc(col, row):
    """Describe a Tree0 tile."""
    # Tree0: 128x528 = 8 cols x 33 rows
    # Trees are typically 2x2 or 3x3 blocks
    tree_types = [
        "oak", "pine", "birch", "willow", "palm",
        "dead", "cherry blossom", "jungle",
    ]
    tree_type = tree_types[(row // 4) % len(tree_types)]
    # Position within tree sprite
    if row % 4 < 2:
        part = "canopy top"
    else:
        part = "trunk base"
    if col % 2 == 0:
        side = "left"
    else:
        side = "right"
    return f"{tree_type} tree {part} {side}, top-down 16x16 pixel art"


def _character_desc(tileset_name, col, row):
    """Describe a character tile."""
    # Characters are 8 cols wide, organized as animation frames
    # col 0-3 = frame variants, row blocks = different characters
    directions = ["south", "west", "east", "north"]
    frame = col % 4
    facing = directions[frame] if frame < 4 else "south"
    char_idx = row // 4
    return f"{tileset_name} character #{char_idx}, facing {facing}, 16x16 pixel art sprite"


def _item_desc(tileset_name, col, row):
    """Describe an item tile."""
    return f"{tileset_name} item variant (row {row}, col {col}), 16x16 pixel art"


def describe_tile(tileset_name, col, row):
    """Auto-describe a tile based on tileset name and grid position."""
    name_lower = tileset_name.lower()
    if name_lower == "wall":
        return _wall_desc(col, row)
    elif name_lower == "floor":
        return _floor_desc(col, row)
    elif name_lower.startswith("pit"):
        return _pit_desc(col, row)
    elif name_lower.startswith("door"):
        return _door_desc(col, row)
    elif name_lower.startswith("decor"):
        return _decor_desc(col, row)
    elif name_lower.startswith("ground"):
        return _ground_desc(col, row)
    elif name_lower.startswith("tree"):
        return _tree_desc(col, row)
    elif name_lower in ("player0", "humanoid0", "cat0", "quadraped0",
                         "pest0", "rodent0", "undead0"):
        return _character_desc(tileset_name, col, row)
    elif name_lower in ("money", "chest0", "container0"):
        return _item_desc(tileset_name, col, row)
    else:
        return f"{tileset_name} tile (row {row}, col {col}), top-down 16x16 pixel art"


def parse_tmx_tilesets(tmx_path):
    """Parse TMX and return tileset metadata + all GIDs from layers."""
    tree = ET.parse(tmx_path)
    root = tree.getroot()
    base_dir = os.path.dirname(tmx_path)

    tilesets = []
    for ts in root.findall("tileset"):
        firstgid = int(ts.get("firstgid"))
        name = ts.get("name", "")
        img_el = ts.find("image")
        source = img_el.get("source")
        img_w = int(img_el.get("width"))
        img_h = int(img_el.get("height"))
        cols = img_w // TILE_SIZE
        rows = img_h // TILE_SIZE

        # Resolve image path
        full_path = os.path.normpath(os.path.join(base_dir, source))

        tilesets.append({
            "firstgid": firstgid,
            "name": name,
            "source": source,
            "image_path": full_path,
            "img_w": img_w,
            "img_h": img_h,
            "cols": cols,
            "rows": rows,
            "count": cols * rows,
        })
    tilesets.sort(key=lambda t: t["firstgid"], reverse=True)

    # Extract all GIDs from all layers
    all_gids = set()
    for layer in root.findall("layer"):
        data_el = layer.find("data")
        encoding = data_el.get("encoding", "")
        if encoding == "csv":
            raw = data_el.text.strip()
            for x in raw.split(","):
                x = x.strip()
                if x:
                    gid = int(x)
                    clean = gid & ~FLIP_MASK
                    if clean != 0:
                        all_gids.add(clean)

    return tilesets, all_gids


def resolve_gid(gid, tilesets):
    """Resolve a clean GID to (tileset_name, local_id, col, row, image_path)."""
    for ts in tilesets:
        if gid >= ts["firstgid"]:
            local_id = gid - ts["firstgid"]
            if local_id < ts["count"]:
                col = local_id % ts["cols"]
                row = local_id // ts["cols"]
                return {
                    "tileset": ts["name"],
                    "local_id": local_id,
                    "col": col,
                    "row": row,
                    "image_path": ts["image_path"],
                    "sheet_cols": ts["cols"],
                    "sheet_rows": ts["rows"],
                    "img_w": ts["img_w"],
                    "img_h": ts["img_h"],
                }
            break
    return None


def crop_tile(image_path, col, row):
    """Crop a 16x16 tile from a tileset image."""
    img = Image.open(image_path).convert("RGBA")
    x = col * TILE_SIZE
    y = row * TILE_SIZE
    return img.crop((x, y, x + TILE_SIZE, y + TILE_SIZE))


def run_audit():
    """Run the full TMX audit and produce tile_catalog.json + reference crops."""
    examples_dir = os.path.join(ART, "Examples")
    maps = {
        "town": os.path.join(examples_dir, "Town.tmx"),
        "dungeon": os.path.join(examples_dir, "Dungeon.tmx"),
    }

    # Collect all GIDs across both maps, with tileset info
    all_tilesets = {}  # name -> tileset info (from first occurrence)
    gid_map_usage = {}  # gid -> set of map names
    gid_tileset_map = {}  # gid -> resolved tileset info

    # We need merged tileset info per map (firstgids differ per map)
    for map_name, tmx_path in maps.items():
        if not os.path.exists(tmx_path):
            print(f"  WARNING: {tmx_path} not found, skipping")
            continue

        tilesets, gids = parse_tmx_tilesets(tmx_path)

        for gid in gids:
            info = resolve_gid(gid, tilesets)
            if info is None:
                continue

            if gid not in gid_map_usage:
                gid_map_usage[gid] = set()
            gid_map_usage[gid].add(map_name)

            if gid not in gid_tileset_map:
                gid_tileset_map[gid] = info

            ts_name = info["tileset"]
            if ts_name not in all_tilesets:
                all_tilesets[ts_name] = {
                    "image_path": info["image_path"],
                    "img_w": info["img_w"],
                    "img_h": info["img_h"],
                    "cols": info["sheet_cols"],
                    "rows": info["sheet_rows"],
                }

    # Create output directories
    refs_dir = os.path.join(OUT, "references")
    os.makedirs(refs_dir, exist_ok=True)

    # Build catalog
    tiles = []
    summary = {}
    for gid in sorted(gid_tileset_map.keys()):
        info = gid_tileset_map[gid]
        ts_name = info["tileset"]

        # Crop reference tile
        ts_ref_dir = os.path.join(refs_dir, ts_name)
        os.makedirs(ts_ref_dir, exist_ok=True)
        ref_path = os.path.join(ts_ref_dir, f"{gid}.png")

        try:
            tile_img = crop_tile(info["image_path"], info["col"], info["row"])
            tile_img.save(ref_path)
        except Exception as e:
            print(f"  WARNING: Could not crop GID {gid} from {info['image_path']}: {e}")
            ref_path = None

        # Generate description
        description = describe_tile(ts_name, info["col"], info["row"])

        # Relative path for catalog
        rel_ref = os.path.relpath(ref_path, PROJECT) if ref_path else None

        tiles.append({
            "gid": gid,
            "tileset": ts_name,
            "local_id": info["local_id"],
            "col": info["col"],
            "row": info["row"],
            "description": description,
            "reference_path": rel_ref,
            "maps_used_in": sorted(gid_map_usage.get(gid, set())),
        })

        summary[ts_name] = summary.get(ts_name, 0) + 1

    # Add tileset dimensions to catalog for sheet assembly
    tileset_dims = {}
    for ts_name, ts_info in all_tilesets.items():
        tileset_dims[ts_name] = {
            "img_w": ts_info["img_w"],
            "img_h": ts_info["img_h"],
            "cols": ts_info["cols"],
            "rows": ts_info["rows"],
            "source_path": os.path.relpath(ts_info["image_path"], PROJECT),
        }

    catalog = {
        "tiles": tiles,
        "summary": summary,
        "tileset_dims": tileset_dims,
        "total_tiles": len(tiles),
    }

    catalog_path = os.path.join(OUT, "tile_catalog.json")
    with open(catalog_path, "w") as f:
        json.dump(catalog, f, indent=2)

    print(f"Tile catalog saved: {catalog_path}")
    print(f"Total unique tiles: {len(tiles)}")
    print(f"Breakdown by tileset:")
    for ts_name, count in sorted(summary.items()):
        print(f"  {ts_name}: {count}")
    print(f"Reference crops saved to: {refs_dir}")

    return catalog


if __name__ == "__main__":
    run_audit()
