"""Manifest builder — auto-label every crop with type, name, group, size_class.

Builds _review/crops_manifest.json from crop metadata. The manifest is
human-editable: fix labels before running assembly.
"""

import json
import re
from pathlib import Path

import cv2
import numpy as np

from .config import CROPS_MANIFEST_PATH, TERRAIN_COLORS, TERRAIN_NAMES


class _NumpyEncoder(json.JSONEncoder):
    """Handle numpy types in JSON serialization."""
    def default(self, obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


def build_manifest(crops: list[dict], batch_name: str = "") -> dict:
    """Build a crops manifest from crop metadata.

    Args:
        crops: List of crop dicts from crop_batch().
        batch_name: Name of the batch being processed.

    Returns:
        The manifest dict (also saved to CROPS_MANIFEST_PATH).
    """
    # Count source images
    source_files = set(c["source_file"] for c in crops)

    manifest_crops = []
    # Track name counters per group for unique suffixes
    group_counters: dict[str, int] = {}

    for crop in crops:
        source_type = crop["source_type"]

        if source_type == "character":
            auto_name, auto_group, auto_category, size_class = _label_character(crop)
        elif source_type in ("props", "debris"):
            auto_name, auto_group, auto_category, size_class = _label_prop(crop)
        elif source_type == "effects":
            auto_name, auto_group, auto_category, size_class = _label_effect(crop)
        elif source_type == "terrain":
            auto_name, auto_group, auto_category, size_class = _label_terrain(crop)
        else:
            auto_name = "unknown"
            auto_group = "unknown"
            auto_category = source_type
            size_class = "medium"

        # Make name unique within group
        counter_key = auto_group
        count = group_counters.get(counter_key, 0) + 1
        group_counters[counter_key] = count

        unique_name = f"{auto_name}_{count:02d}" if not auto_name.endswith(f"_{count:02d}") else auto_name

        manifest_crops.append({
            "id": crop["id"],
            "source_file": crop["source_file"],
            "source_type": source_type,
            "crop_path": crop["crop_path"],
            "bbox": crop["bbox"],
            "size": crop["size"],
            "auto_name": unique_name,
            "auto_group": auto_group,
            "auto_category": auto_category,
            "size_class": size_class,
            "confirmed": False,
        })

    manifest = {
        "batch": batch_name,
        "source_images": len(source_files),
        "total_crops": len(manifest_crops),
        "crops": manifest_crops,
    }

    # Save manifest
    CROPS_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CROPS_MANIFEST_PATH, "w") as f:
        json.dump(manifest, f, indent=2, cls=_NumpyEncoder)
    print(f"  Manifest saved: {CROPS_MANIFEST_PATH}")
    print(f"  {len(manifest_crops)} crops across {len(source_files)} source images")

    return manifest


def load_manifest() -> dict | None:
    """Load existing crops manifest."""
    if not CROPS_MANIFEST_PATH.exists():
        return None
    with open(CROPS_MANIFEST_PATH) as f:
        return json.load(f)


def _label_character(crop: dict) -> tuple[str, str, str, str]:
    """Auto-label a character crop.

    Returns: (auto_name, auto_group, auto_category, size_class)

    Strategy:
    1. Filename hints: Race-tiefling-warlock -> tiefling_warlock
    2. Group by source image — characters from the same screenshot stay together.
       Use source timestamp as group key with size class prefix.
    """
    source = crop["source_file"]
    w, h = crop["size"]

    # 1. Filename hints
    name_lower = Path(source).stem.lower()

    if name_lower.startswith("race-"):
        parts = name_lower[5:].replace("-", "_")
        return parts, parts, "character", _char_size_class(w, h)

    if name_lower.startswith("class-"):
        parts = name_lower[6:].replace("-", "_")
        return parts, parts, "character", _char_size_class(w, h)

    # 2. Group by source image
    size_class = _char_size_class(w, h)
    group = _group_from_timestamp(source)
    if group == "unknown":
        group = str(abs(hash(source)) % 10000)
    name = f"char_{group}"
    return name, name, "character", size_class


def _char_size_class(w: int, h: int) -> str:
    """Determine character size class."""
    if h > 55:
        return "large"
    if h <= 44 and w <= 40:
        return "small"
    return "medium"


def _label_prop(crop: dict) -> tuple[str, str, str, str]:
    """Auto-label a prop crop.

    Returns: (auto_name, auto_group, auto_category, size_class)
    """
    w, h = crop["size"]
    color_mean = crop.get("color_mean", [0, 0, 0])
    b, g, r = color_mean[0], color_mean[1], color_mean[2]

    area = w * h

    # Debris: very small
    if area < 200 and w < 20 and h < 20:
        return "debris_item", "debris", "debris", "small"

    # Vegetation: green dominant
    if g > r * 1.1 and g > b * 1.1:
        if h > 40:
            return "tree", "tree", "vegetation", "large"
        elif h > 20:
            return "bush", "bush", "vegetation", "medium"
        else:
            return "plant", "plant", "vegetation", "small"

    # Architecture: gray or warm stone tones + structured + large
    gray_level = abs(r - g) < 30 and abs(g - b) < 30 and abs(r - b) < 30
    # Stone/brick: warm brown-gray with low saturation (r > g > b, but g close to r)
    stone_tone = r > 50 and g > 40 and abs(r - g) < 50 and b < g
    mean_brightness = (r + g + b) / 3
    is_architectural_size = (w > 25 or h > 25) and (w > 15 and h > 15)

    # Don't classify as architecture if green is dominant (it's a tree/bush)
    not_green = not (g > r * 1.05 and g > b * 1.05)
    if (gray_level or stone_tone) and not_green and mean_brightness > 50 and is_architectural_size:
        if h > w * 2:
            return "pillar", "architecture", "architecture", "large"
        elif w > h * 2:
            return "wall", "architecture", "architecture", "large"
        elif w > 35 or h > 35:
            return "arch", "architecture", "architecture", "large"

    # Containers: brown, compact, clearly box-shaped (small-medium, squarish)
    is_brown = r > 80 and g > 40 and b < g and r > g * 0.8
    ar = h / w if w > 0 else 1.0
    if is_brown and 0.6 < ar < 1.8 and 10 < w < 50 and 10 < h < 50:
        if ar > 1.2:
            return "barrel", "containers", "containers", "medium"
        else:
            return "crate", "containers", "containers", "medium"

    # Natural: brown/gray irregular
    if is_brown:
        if w > h * 1.5:
            return "log", "natural", "natural", "medium"
        elif h > w * 1.5:
            return "plank", "natural", "natural", "medium"
        else:
            return "rock", "natural", "natural", "medium"

    if gray_level:
        return "rock", "natural", "natural", "medium"

    return "prop", "misc", "props", "medium"


def _label_effect(crop: dict) -> tuple[str, str, str, str]:
    """Auto-label an effect crop.

    Returns: (auto_name, auto_group, auto_category, size_class)
    """
    w, h = crop["size"]
    color_mean = crop.get("color_mean", [0, 0, 0])

    # Determine dominant hue
    hue_name = _hue_from_bgr(color_mean)

    if w > 30 and h > 30:
        return f"{hue_name}_vortex", f"{hue_name}_vortex", "spell_area", "large"
    elif w < 15 and h < 15:
        return f"{hue_name}_sparkle", f"{hue_name}_sparkle", "particle", "small"
    else:
        return f"{hue_name}_effect", f"{hue_name}_effect", "ambient", "medium"


def _label_terrain(crop: dict) -> tuple[str, str, str, str]:
    """Auto-label a terrain tile crop by matching to canonical terrain colors."""
    color_mean = crop.get("color_mean", [0, 0, 0])
    # color_mean is BGR from OpenCV
    avg_rgb = (color_mean[2], color_mean[1], color_mean[0])

    best_idx = 0
    best_dist = float("inf")

    for idx, canonical_rgb in TERRAIN_COLORS.items():
        dist = sum((a - b) ** 2 for a, b in zip(avg_rgb, canonical_rgb)) ** 0.5
        if dist < best_dist:
            best_dist = dist
            best_idx = idx

    terrain_name = TERRAIN_NAMES[best_idx].lower()
    return f"{terrain_name}_tile", terrain_name, "terrain", "small"


def _hue_from_bgr(bgr: list) -> str:
    """Convert BGR color mean to a hue name."""
    b, g, r = bgr[0], bgr[1], bgr[2]

    # Convert to HSV manually for a single pixel
    pixel = np.array([[[int(b), int(g), int(r)]]], dtype=np.uint8)
    hsv = cv2.cvtColor(pixel, cv2.COLOR_BGR2HSV)[0][0]
    h_val, s_val = hsv[0], hsv[1]

    if s_val < 30:
        return "white"

    if h_val < 15 or h_val > 165:
        return "red"
    if h_val < 30:
        return "orange"
    if h_val < 45:
        return "yellow"
    if h_val < 75:
        return "green"
    if h_val < 105:
        return "cyan"
    if h_val < 135:
        return "blue"
    return "purple"


def _group_from_timestamp(source_filename: str) -> str:
    """Extract a group key from screenshot timestamp."""
    m = re.search(r"(\d{2})-(\d{2})-(\d{2})\.", source_filename)
    if m:
        return m.group(1) + m.group(2) + m.group(3)
    return "unknown"


