#!/usr/bin/env python3
"""Parse DawnLike TMX example maps and composite them into PNGs + walkability JSON.

Supports --generated flag to load spritesheets from assets/generated/sheets/
instead of the original DawnLike art, enabling visual comparison of generated tiles.
"""
import argparse
import xml.etree.ElementTree as ET
from PIL import Image
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(BASE, "..", "..")
ART = os.path.join(PROJECT, "art", "DawnLike")
GENERATED_SHEETS = os.path.join(PROJECT, "assets", "generated", "sheets")
OUT = os.path.join(PROJECT, "assets", "maps")
os.makedirs(OUT, exist_ok=True)

USE_GENERATED = False  # Set via --generated flag

TILE_SIZE = 16
FLIP_H = 0x80000000
FLIP_V = 0x40000000
FLIP_D = 0x20000000
FLIP_MASK = FLIP_H | FLIP_V | FLIP_D


def load_tileset_image(source_path, base_dir, tileset_name=None):
    """Load tileset image, resolve relative path.

    If USE_GENERATED is True and a generated sheet exists for this tileset,
    load from assets/generated/sheets/ instead.
    """
    if USE_GENERATED and tileset_name:
        gen_path = os.path.join(GENERATED_SHEETS, f"{tileset_name}.png")
        if os.path.exists(gen_path):
            print(f"  Using generated sheet: {tileset_name}.png")
            return Image.open(gen_path).convert("RGBA")

    full = os.path.normpath(os.path.join(base_dir, source_path))
    if not os.path.exists(full):
        print(f"  WARNING: Missing tileset image: {full}")
        return None
    return Image.open(full).convert("RGBA")


def parse_tmx(tmx_path):
    """Parse a TMX file and return map data."""
    tree = ET.parse(tmx_path)
    root = tree.getroot()
    width = int(root.get("width"))
    height = int(root.get("height"))
    base_dir = os.path.dirname(tmx_path)

    # Parse tilesets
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
        image = load_tileset_image(source, base_dir, tileset_name=name)
        tilesets.append({
            "firstgid": firstgid,
            "name": name,
            "image": image,
            "cols": cols,
            "rows": rows,
            "count": cols * rows,
        })
    # Sort by firstgid descending for lookup
    tilesets.sort(key=lambda t: t["firstgid"], reverse=True)

    # Parse layers
    layers = []
    for layer in root.findall("layer"):
        lname = layer.get("name")
        data_el = layer.find("data")
        encoding = data_el.get("encoding", "")
        if encoding == "csv":
            raw = data_el.text.strip()
            gids = [int(x.strip()) for x in raw.split(",") if x.strip()]
        else:
            gids = []
        layers.append({"name": lname, "data": gids})

    return width, height, tilesets, layers


def get_tile_region(gid, tilesets):
    """Get (image, src_rect, flip_h, flip_v) for a raw GID."""
    flip_h = bool(gid & FLIP_H)
    flip_v = bool(gid & FLIP_V)
    flip_d = bool(gid & FLIP_D)
    clean_gid = gid & ~FLIP_MASK

    if clean_gid == 0:
        return None

    for ts in tilesets:
        if clean_gid >= ts["firstgid"]:
            local_id = clean_gid - ts["firstgid"]
            if local_id < ts["count"] and ts["image"]:
                col = local_id % ts["cols"]
                row = local_id // ts["cols"]
                x = col * TILE_SIZE
                y = row * TILE_SIZE
                region = ts["image"].crop((x, y, x + TILE_SIZE, y + TILE_SIZE))
                if flip_d:
                    region = region.transpose(Image.TRANSPOSE)
                if flip_h:
                    region = region.transpose(Image.FLIP_LEFT_RIGHT)
                if flip_v:
                    region = region.transpose(Image.FLIP_TOP_BOTTOM)
                return region, ts["name"]
            break
    return None


def get_tileset_name(gid, tilesets):
    """Get the tileset name for a GID."""
    clean_gid = gid & ~FLIP_MASK
    if clean_gid == 0:
        return "empty"
    for ts in tilesets:
        if clean_gid >= ts["firstgid"]:
            local_id = clean_gid - ts["firstgid"]
            if local_id < ts["count"]:
                return ts["name"]
            break
    return "unknown"


def composite_map(width, height, tilesets, layers):
    """Render all layers into a single RGBA image."""
    img = Image.new("RGBA", (width * TILE_SIZE, height * TILE_SIZE), (0, 0, 0, 255))

    for layer in layers:
        for i, gid in enumerate(layer["data"]):
            if gid == 0:
                continue
            result = get_tile_region(gid, tilesets)
            if result is None:
                continue
            region, _ = result
            tx = (i % width) * TILE_SIZE
            ty = (i // width) * TILE_SIZE
            img.paste(region, (tx, ty), region)

    return img


def build_walkability(width, height, tilesets, layers):
    """Build walkability grid from Tiles layer. 1=walkable, 0=blocked."""
    tiles_layer = None
    for layer in layers:
        if layer["name"] == "Tiles":
            tiles_layer = layer
            break
    if not tiles_layer:
        return [[1] * width for _ in range(height)]

    grid = []
    for y in range(height):
        grid_row = []
        for x in range(width):
            idx = y * width + x
            gid = tiles_layer["data"][idx] & ~FLIP_MASK
            ts_name = get_tileset_name(gid, tilesets)

            if gid == 0:
                walkable = 0
            elif ts_name == "Wall":
                walkable = 0
            elif ts_name == "Floor":
                local_id = gid - 1021
                tc = local_id % 21
                tr = local_id // 21
                if tr == 0 and tc <= 10:
                    walkable = 0
                else:
                    walkable = 1
            elif ts_name == "Pit0":
                local_id = gid - 1840
                tc = local_id % 8
                tr = local_id // 8
                if 1 <= tr <= 6 and 1 <= tc <= 6:
                    walkable = 1
                else:
                    walkable = 0
            else:
                walkable = 1

            grid_row.append(walkable)
        grid.append(grid_row)

    # Also check Sprites layer — walls drawn as sprites should block
    # But characters/items should not block base walkability
    return grid


def process_map(name, tmx_path, stairs_pos=None, stairs_target=None, player_spawn=None):
    """Process a single TMX map."""
    print(f"Processing {name}...")
    width, height, tilesets, layers = parse_tmx(tmx_path)
    print(f"  Size: {width}x{height}, Tilesets: {len(tilesets)}, Layers: {len(layers)}")

    # Composite image
    img = composite_map(width, height, tilesets, layers)
    png_path = os.path.join(OUT, f"{name}.png")
    img.save(png_path)
    print(f"  Saved: {png_path}")

    # Walkability
    grid = build_walkability(width, height, tilesets, layers)

    # If stairs position given, mark it walkable
    if stairs_pos:
        sx, sy = stairs_pos
        if 0 <= sy < height and 0 <= sx < width:
            grid[sy][sx] = 1

    # Build JSON
    map_data = {
        "name": name,
        "width": width,
        "height": height,
        "tile_size": TILE_SIZE,
        "walkability": grid,
        "player_spawn": list(player_spawn) if player_spawn else [width // 2, height // 2],
    }
    if stairs_pos and stairs_target:
        map_data["stairs"] = {
            "pos": list(stairs_pos),
            "target_map": stairs_target,
        }

    json_path = os.path.join(OUT, f"{name}.json")
    with open(json_path, "w") as f:
        json.dump(map_data, f, indent=2)
    print(f"  Saved: {json_path}")

    # Print walkability preview
    print("  Walkability:")
    for y, row in enumerate(grid):
        line = "  "
        for x, val in enumerate(row):
            if stairs_pos and (x, y) == tuple(stairs_pos):
                line += "S"
            elif player_spawn and (x, y) == tuple(player_spawn):
                line += "P"
            elif val:
                line += "."
            else:
                line += "#"
        print(line)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Render TMX maps to PNG")
    parser.add_argument("--generated", action="store_true",
                        help="Use generated spritesheets from assets/generated/sheets/")
    args = parser.parse_args()

    if args.generated:
        USE_GENERATED = True
        print("=== Using GENERATED spritesheets ===\n")

    examples = os.path.join(ART, "Examples")
    suffix = "_generated" if USE_GENERATED else ""

    # Town: player spawns in the center square, stairs at bottom road
    process_map(
        f"town{suffix}",
        os.path.join(examples, "Town.tmx"),
        stairs_pos=(7, 13),
        stairs_target="dungeon",
        player_spawn=(8, 10),
    )

    # Dungeon: player spawns near the entrance, stairs back to town
    process_map(
        f"dungeon{suffix}",
        os.path.join(examples, "Dungeon.tmx"),
        stairs_pos=(5, 13),
        stairs_target="town",
        player_spawn=(5, 1),
    )

    print("\nDone!")
