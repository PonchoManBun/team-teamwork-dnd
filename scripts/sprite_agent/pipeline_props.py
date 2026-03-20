"""Props pipeline: screenshots -> categorized individual PNGs.

Input: Screenshots with prop objects on dark background
Output: Individual PNGs in assets/props/{category}/{name}.png

Categories:
  vegetation: trees, bushes (green + tall)
  containers: crates, barrels (brown + rectangular)
  natural: rocks, logs (gray/brown + irregular)
  architecture: walls, pillars, arches (gray + structured)
  debris: small items (< 16px)

D&D 5e cover mapping included in metadata.
"""

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .config import PROPS_DIR, REVIEW_DIR, TILE_SIZE
from .bg_removal import remove_background, detect_bg_color
from .extract import extract_sprites


# D&D 5e cover properties by category
COVER_PROPERTIES = {
    "vegetation": {
        "cover": "half",
        "ac_bonus": 2,
        "obscurement": "lightly_obscured",
        "blocks_movement": False,
        "destructible": True,
        "hp": 15,
    },
    "containers": {
        "cover": "half",
        "ac_bonus": 2,
        "obscurement": "none",
        "blocks_movement": True,
        "destructible": True,
        "hp": 20,
    },
    "natural": {
        "cover": "half",
        "ac_bonus": 2,
        "obscurement": "none",
        "blocks_movement": False,
        "destructible": False,
        "hp": 0,
    },
    "architecture": {
        "cover": "three_quarters",
        "ac_bonus": 5,
        "obscurement": "none",
        "blocks_movement": True,
        "destructible": False,
        "hp": 0,
    },
    "debris": {
        "cover": "none",
        "ac_bonus": 0,
        "obscurement": "none",
        "blocks_movement": False,
        "destructible": False,
        "hp": 0,
        "difficult_terrain": True,
    },
}


def process_props(input_data, from_manifest: bool = False) -> dict:
    """Process props into categorized individual PNGs.

    Args:
        input_data: Either list[Path] (v1) or list[dict] (v2 manifest crops).
        from_manifest: If True, input_data is crop dicts from crops_manifest.json.

    Returns manifest entries for props.
    """
    PROPS_DIR.mkdir(parents=True, exist_ok=True)

    if from_manifest:
        return _process_props_from_manifest(input_data)
    return _process_props_from_files(input_data)


def _process_props_from_manifest(crop_entries: list[dict]) -> dict:
    """Process prop crops using manifest labels."""
    manifest = {}
    debris_sprites = []

    for entry in crop_entries:
        name = entry.get("auto_name", "prop")
        category = entry.get("auto_category", "natural")

        # Load the crop image
        crop_path = entry["crop_path"]
        img = cv2.imread(crop_path, cv2.IMREAD_UNCHANGED)
        if img is None:
            print(f"    WARNING: Could not load {crop_path}")
            continue

        w, h = entry["size"]
        sprite = {
            "image": img,
            "bbox": tuple(entry["bbox"]),
            "width": w,
            "height": h,
            "area": w * h,
            "aspect_ratio": h / w if w > 0 else 1.0,
            "color_mean": [0, 0, 0],
            "color_std": [0, 0, 0],
            "source_file": entry["source_file"],
        }

        result = _save_prop(name, category, sprite)
        if result:
            manifest[name] = result

        if category == "debris":
            debris_sprites.append(sprite)

    if debris_sprites:
        _assemble_debris_atlas(debris_sprites)

    print(f"  Saved {len(manifest)} props")
    return manifest


def _process_props_from_files(filepaths: list) -> dict:
    """Original v1 file-based processing."""
    all_sprites = []

    for fp in filepaths:
        print(f"  Processing props: {fp.name}")
        sprites = _extract_prop_sprites(fp)
        print(f"    Extracted {len(sprites)} props")
        all_sprites.extend(sprites)

    manifest = {}
    category_counts: dict[str, int] = {}

    for sprite in all_sprites:
        category = _classify_prop(sprite)
        count = category_counts.get(category, 0)
        category_counts[category] = count + 1

        prop_name = f"{category}_{count + 1:02d}"
        result = _save_prop(prop_name, category, sprite)
        if result:
            manifest[prop_name] = result

    debris_sprites = [s for s in all_sprites if _classify_prop(s) == "debris"]
    if debris_sprites:
        _assemble_debris_atlas(debris_sprites)

    return manifest


def _extract_prop_sprites(filepath: Path) -> list[dict]:
    """Extract individual prop sprites from a screenshot."""
    img = cv2.imread(str(filepath), cv2.IMREAD_UNCHANGED)
    if img is None:
        return []

    bgr = img[:, :, :3] if img.shape[2] == 4 else img
    bg_color = detect_bg_color(bgr)

    rgba = remove_background(bgr, threshold=35, bg_color=bg_color)

    # Save review
    review_path = REVIEW_DIR / "bg_removed" / f"props_{filepath.stem}.png"
    cv2.imwrite(str(review_path), rgba)

    sprites = extract_sprites(rgba, min_area=20)

    for s in sprites:
        s["source_file"] = filepath.name

    return sprites


def _classify_prop(sprite: dict) -> str:
    """Classify a prop sprite into a category using color + shape heuristics."""
    mean_bgr = np.array(sprite["color_mean"])
    b, g, r = mean_bgr[0], mean_bgr[1], mean_bgr[2]
    w, h = sprite["width"], sprite["height"]
    area = sprite["area"]
    ar = sprite["aspect_ratio"]

    # Debris: very small items
    if area < 150 and w < 20 and h < 20:
        return "debris"

    # Architecture: gray + structured (regular shapes, larger items)
    gray_level = abs(r - g) < 30 and abs(g - b) < 30 and abs(r - b) < 30
    if gray_level and np.mean(mean_bgr) > 60 and (w > 25 or h > 25):
        return "architecture"

    # Vegetation: green dominant, typically tall
    if g > r * 1.1 and g > b * 1.1:
        return "vegetation"

    # Containers: brown, rectangular (aspect ratio near 1)
    is_brown = r > 80 and g > 40 and b < g and r > g * 0.8
    if is_brown and 0.6 < ar < 1.8 and w > 10 and h > 10:
        return "containers"

    # Natural: brown/gray irregular (rocks, logs)
    if is_brown or (gray_level and np.mean(mean_bgr) > 40):
        return "natural"

    # Default to natural
    return "natural"


def _save_prop(name: str, category: str, sprite: dict) -> dict | None:
    """Save an individual prop PNG and return manifest entry."""
    cat_dir = PROPS_DIR / category
    cat_dir.mkdir(parents=True, exist_ok=True)

    img_bgra = sprite["image"]
    if img_bgra is None or img_bgra.size == 0:
        return None

    # Convert BGRA to RGBA for PIL
    img_rgba = cv2.cvtColor(img_bgra, cv2.COLOR_BGRA2RGBA)
    pil_img = Image.fromarray(img_rgba)

    out_path = cat_dir / f"{name}.png"
    pil_img.save(out_path)

    # Compute footprint in tiles
    w, h = sprite["width"], sprite["height"]
    footprint_w = max(1, round(w / TILE_SIZE))
    footprint_h = max(1, round(h / TILE_SIZE))

    cover_props = COVER_PROPERTIES.get(category, COVER_PROPERTIES["natural"])

    return {
        "texture": str(out_path),
        "category": category,
        "size": [w, h],
        "footprint": [footprint_w, footprint_h],
        **cover_props,
    }


def _assemble_debris_atlas(sprites: list[dict]):
    """Pack small debris items into a 16x16 cell atlas."""
    cell = 16
    cols = max(4, int(len(sprites) ** 0.5) + 1)
    rows = (len(sprites) + cols - 1) // cols

    atlas = Image.new("RGBA", (cols * cell, rows * cell), (0, 0, 0, 0))

    for i, s in enumerate(sprites):
        row = i // cols
        col = i % cols

        img_bgra = s["image"]
        if img_bgra is None:
            continue

        # Resize to fit cell
        h, w = img_bgra.shape[:2]
        scale = min(cell / w, cell / h, 1.0)
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))

        if scale < 1.0:
            resized = cv2.resize(img_bgra, (new_w, new_h), interpolation=cv2.INTER_AREA)
        else:
            resized = img_bgra

        # Center in cell
        canvas = np.zeros((cell, cell, 4), dtype=np.uint8)
        ox = (cell - new_w) // 2
        oy = (cell - new_h) // 2
        canvas[oy:oy + new_h, ox:ox + new_w] = resized

        rgba_canvas = cv2.cvtColor(canvas, cv2.COLOR_BGRA2RGBA)
        cell_pil = Image.fromarray(rgba_canvas)
        atlas.paste(cell_pil, (col * cell, row * cell), cell_pil)

    atlas_path = PROPS_DIR / "debris" / "debris_atlas.png"
    (PROPS_DIR / "debris").mkdir(parents=True, exist_ok=True)
    atlas.save(atlas_path)
    print(f"    Debris atlas saved: {atlas_path} ({cols}x{rows} cells)")
