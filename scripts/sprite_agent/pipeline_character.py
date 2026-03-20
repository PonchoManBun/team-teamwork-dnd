"""Character pipeline: screenshots -> per-character spritesheets.

Input: Screenshots with character sprites on dark background
Output: Per-character directory with spritesheet.png + sprite_data.json

Size classes:
  small (24x32):  goblins
  medium (32x48): humans, tiefling, elf, dwarf
  large (48x64):  ogre
"""

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .config import SIZE_CLASSES, CHARACTER_DIR, REVIEW_DIR
from .bg_removal import remove_background, detect_and_strip_labels, detect_bg_color
from .extract import extract_sprites


def process_characters(input_data, from_manifest: bool = False) -> dict:
    """Process characters into spritesheets.

    Args:
        input_data: Either list[Path] (v1 file-based) or list[dict] (v2 manifest crops).
        from_manifest: If True, input_data is a list of crop dicts from crops_manifest.json.

    Returns manifest entries for characters.
    """
    CHARACTER_DIR.mkdir(parents=True, exist_ok=True)

    if from_manifest:
        return _process_from_manifest(input_data)
    return _process_from_files(input_data)


def _process_from_manifest(crop_entries: list[dict]) -> dict:
    """Process character crops using manifest labels."""
    # Group by auto_group
    groups: dict[str, list[dict]] = {}
    for entry in crop_entries:
        group = entry.get("auto_group", "unknown")
        groups.setdefault(group, []).append(entry)

    print(f"  {len(groups)} character groups from manifest")

    manifest = {}
    for group_name, entries in groups.items():
        print(f"  Assembling: {group_name} ({len(entries)} poses)")
        # Load crop images
        sprites = []
        for entry in entries:
            crop_path = entry["crop_path"]
            img = cv2.imread(crop_path, cv2.IMREAD_UNCHANGED)
            if img is None:
                print(f"    WARNING: Could not load {crop_path}")
                continue

            w, h = entry["size"]
            size_class = entry.get("size_class", _detect_size_class(w, h))

            sprites.append({
                "image": img,
                "bbox": tuple(entry["bbox"]),
                "width": w,
                "height": h,
                "area": w * h,
                "aspect_ratio": h / w if w > 0 else 1.0,
                "size_class": size_class,
                "source_file": entry["source_file"],
                "char_hint": group_name,
                "color_mean": [0, 0, 0],
                "color_std": [0, 0, 0],
                "center": (w / 2, h / 2),
            })

        if sprites:
            result = _assemble_spritesheet(group_name, sprites)
            if result:
                manifest[group_name] = result

    return manifest


def _process_from_files(filepaths: list) -> dict:
    """Original v1 file-based processing."""
    file_groups: list[tuple[str, list[dict]]] = []

    for fp in filepaths:
        print(f"  Processing characters: {fp.name}")
        sprites = _extract_character_sprites(fp)
        print(f"    Extracted {len(sprites)} character sprites")
        if sprites:
            file_groups.append((fp.name, sprites))

    named_groups = _merge_file_groups(file_groups)
    print(f"  Grouped into {len(named_groups)} character types")

    manifest = {}
    for char_name, sprites in named_groups.items():
        print(f"  Assembling spritesheet: {char_name} ({len(sprites)} poses)")
        result = _assemble_spritesheet(char_name, sprites)
        if result:
            manifest[char_name] = result

    return manifest


def _extract_character_sprites(filepath: Path) -> list[dict]:
    """Extract individual character sprites from a screenshot."""
    img = cv2.imread(str(filepath), cv2.IMREAD_UNCHANGED)
    if img is None:
        return []

    bgr = img[:, :, :3] if img.shape[2] == 4 else img
    bg_color = detect_bg_color(bgr)

    # Remove background
    rgba = remove_background(bgr, threshold=35, bg_color=bg_color)

    # Strip labels
    mask = rgba[:, :, 3]
    cleaned_mask, labels_found = detect_and_strip_labels(bgr, mask)
    rgba[:, :, 3] = cleaned_mask

    # Save review image
    review_path = REVIEW_DIR / "bg_removed" / f"char_{filepath.stem}.png"
    cv2.imwrite(str(review_path), rgba)

    # Extract sprites WITHOUT merge — filter artifacts instead
    sprites = extract_sprites(rgba, min_area=50)

    # Filter out thin artifacts (horizontal/vertical strips, noise)
    sprites = [
        s for s in sprites
        if s["aspect_ratio"] > 0.3          # not a thin horizontal strip
        and s["aspect_ratio"] < 5.0          # not a thin vertical strip
        and s["height"] >= 20                # meaningful height
        and s["width"] >= 10                 # meaningful width
    ]

    # Determine character name from filename
    char_hint = _name_hint_from_filename(filepath)

    for s in sprites:
        s["source_file"] = filepath.name
        s["char_hint"] = char_hint
        s["size_class"] = _detect_size_class(s["width"], s["height"])

    return sprites


def _name_hint_from_filename(filepath: Path) -> str:
    """Extract character name hint from filename."""
    name = filepath.stem.lower()
    if name.startswith("race-"):
        return name[5:].replace("-", "_")
    if name.startswith("class-"):
        return name[6:].replace("-", "_")
    return ""


def _detect_size_class(w: int, h: int) -> str:
    """Determine character size class from sprite dimensions."""
    # Large: ogre-sized (very tall)
    if h > 55:
        return "large"
    # Small: goblin-sized (short, compact)
    if h <= 44 and w <= 40:
        return "small"
    # Medium: humans, dwarves, elves, tieflings
    return "medium"


def _merge_file_groups(file_groups: list[tuple[str, list[dict]]]) -> dict[str, list[dict]]:
    """Merge file-based groups into character groups by similarity.

    Groups with the same char_hint merge. Otherwise, groups merge if they
    share the same size_class AND similar average heights (within 20%).
    """
    result: dict[str, list[dict]] = {}
    name_counter: dict[str, int] = {}

    # First pass: assign names per file group
    named: list[tuple[str, list[dict]]] = []
    for filename, sprites in file_groups:
        hint = sprites[0].get("char_hint", "")
        if hint:
            named.append((hint, sprites))
        else:
            name = _auto_name_group(sprites)
            named.append((name, sprites))

    # Merge groups with same name
    for name, sprites in named:
        if name in result:
            result[name].extend(sprites)
        else:
            result[name] = list(sprites)

    return result


def _auto_name_group(sprites: list[dict]) -> str:
    """Generate a unique name for a group using source filename as key.

    At this pixel art scale, all characters are similar height (~40px),
    so we use source filename to ensure unique groups.
    """
    if not sprites:
        return "unknown"

    # Extract timestamp from source filename for unique suffix
    source = sprites[0].get("source_file", "")
    # "Screenshot from 2026-03-20 00-28-03.png" → "002803"
    import re
    m = re.search(r"(\d{2})-(\d{2})-(\d{2})\.", source)
    if m:
        suffix = m.group(1) + m.group(2) + m.group(3)
    else:
        suffix = str(abs(hash(source)) % 10000)

    # Size class prefix
    size_counts: dict[str, int] = {}
    for s in sprites:
        sc = s["size_class"]
        size_counts[sc] = size_counts.get(sc, 0) + 1
    majority_sc = max(size_counts, key=size_counts.get)

    avg_h = float(np.mean([s["height"] for s in sprites]))

    if majority_sc == "large" or avg_h > 55:
        return f"large_char_{suffix}"
    if majority_sc == "small":
        return f"small_char_{suffix}"
    return f"medium_char_{suffix}"


def _assemble_spritesheet(name: str, sprites: list[dict]) -> dict | None:
    """Assemble sprites into a spritesheet with animation rows."""
    if not sprites:
        return None

    # Determine size class from majority
    size_counts: dict[str, int] = {}
    for s in sprites:
        sc = s["size_class"]
        size_counts[sc] = size_counts.get(sc, 0) + 1
    size_class = max(size_counts, key=size_counts.get)
    cell_w, cell_h = SIZE_CLASSES[size_class]

    # Classify poses
    poses = _classify_poses(sprites)

    # Build spritesheet
    animations = {}
    row = 0
    max_cols = 0

    for anim_name, anim_sprites in poses.items():
        if anim_sprites:
            animations[anim_name] = {
                "row": row,
                "frames": len(anim_sprites),
                "fps": 4,
            }
            max_cols = max(max_cols, len(anim_sprites))
            row += 1

    if row == 0:
        return None

    max_cols = max(max_cols, 2)

    sheet_w = max_cols * cell_w
    sheet_h = row * cell_h
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))

    for anim_name, anim_sprites in poses.items():
        if anim_name not in animations:
            continue
        anim_row = animations[anim_name]["row"]
        for col, sprite in enumerate(anim_sprites):
            normalized = _normalize_sprite(sprite["image"], cell_w, cell_h)
            sprite_pil = Image.fromarray(cv2.cvtColor(normalized, cv2.COLOR_BGRA2RGBA))
            x = col * cell_w
            y = anim_row * cell_h
            sheet.paste(sprite_pil, (x, y), sprite_pil)

    # Save spritesheet
    char_dir = CHARACTER_DIR / name
    char_dir.mkdir(parents=True, exist_ok=True)
    sheet_path = char_dir / "spritesheet.png"
    sheet.save(sheet_path)

    # Save sprite_data.json
    data = {
        "name": name,
        "size_class": size_class,
        "cell_size": [cell_w, cell_h],
        "sheet_size": [sheet_w, sheet_h],
        "animations": animations,
    }
    data_path = char_dir / "sprite_data.json"
    with open(data_path, "w") as f:
        json.dump(data, f, indent=2)

    print(f"    Saved: {sheet_path} ({sheet_w}x{sheet_h})")

    # Save review
    review_path = REVIEW_DIR / "normalized" / f"char_{name}.png"
    sheet.save(review_path)

    return {
        "spritesheet": str(sheet_path),
        "cell_size": [cell_w, cell_h],
        "size_class": size_class,
        "animations": animations,
    }


def _classify_poses(sprites: list[dict]) -> dict[str, list[dict]]:
    """Classify sprite poses into animation groups."""
    idle = []
    attack = []

    for s in sprites:
        w, h = s["width"], s["height"]
        ar = w / h if h > 0 else 1.0

        # Wider relative stance = attack pose
        if ar > 0.85:
            attack.append(s)
        else:
            idle.append(s)

    # Ensure at least 2 idle frames
    if len(idle) == 0 and len(attack) >= 2:
        idle = [attack.pop(0), attack.pop(0)]
    elif len(idle) == 0 and attack:
        idle = [attack.pop(0)]
    if len(idle) == 1:
        idle.append(idle[0])

    result = {"idle": idle}
    if attack:
        result["attack"] = attack
    return result


def _normalize_sprite(sprite_bgra: np.ndarray, cell_w: int, cell_h: int) -> np.ndarray:
    """Resize and center a sprite within a standard cell size."""
    h, w = sprite_bgra.shape[:2]

    scale = min(cell_w / w, cell_h / h, 1.0)
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))

    if scale < 1.0:
        resized = cv2.resize(sprite_bgra, (new_w, new_h), interpolation=cv2.INTER_AREA)
    else:
        resized = sprite_bgra

    # Center horizontally, bottom-align vertically (feet on ground)
    canvas = np.zeros((cell_h, cell_w, 4), dtype=np.uint8)
    ox = (cell_w - new_w) // 2
    oy = cell_h - new_h
    canvas[oy:oy + new_h, ox:ox + new_w] = resized

    return canvas
