"""Effects pipeline: screenshots -> transparent effect PNGs.

Input: Screenshots with effects (spell areas, particles) on dark background
Output: Individual transparent PNGs preserving glow gradients

Uses luminance-based alpha to preserve semi-transparency in glow effects.
"""

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .config import EFFECTS_DIR, REVIEW_DIR, EFFECTS_BG_THRESHOLD
from .bg_removal import remove_background_luminance, detect_bg_color
from .extract import extract_sprites


# Effect type classification
EFFECT_TYPES = {
    "spell_area": {"description": "Area-of-effect spell indicators (circles, vortexes)"},
    "projectile": {"description": "Moving projectile effects"},
    "particle": {"description": "Small particle/sparkle effects"},
    "ambient": {"description": "Environmental ambient effects"},
}


def process_effects(input_data, from_manifest: bool = False) -> dict:
    """Process effects into transparent PNGs.

    Args:
        input_data: Either list[Path] (v1) or list[dict] (v2 manifest crops).
        from_manifest: If True, input_data is crop dicts from crops_manifest.json.

    Returns manifest entries for effects.
    """
    EFFECTS_DIR.mkdir(parents=True, exist_ok=True)

    if from_manifest:
        return _process_effects_from_manifest(input_data)
    return _process_effects_from_files(input_data)


def _process_effects_from_manifest(crop_entries: list[dict]) -> dict:
    """Process effect crops using manifest labels."""
    manifest = {}

    for entry in crop_entries:
        name = entry.get("auto_name", "effect")
        effect_type = entry.get("auto_category", "ambient")

        crop_path = entry["crop_path"]
        img = cv2.imread(crop_path, cv2.IMREAD_UNCHANGED)
        if img is None:
            print(f"    WARNING: Could not load {crop_path}")
            continue

        w, h = entry["size"]
        sprite = {
            "image": img,
            "width": w,
            "height": h,
            "source_file": entry["source_file"],
            "dominant_hue": name.split("_")[0] if "_" in name else "magic",
        }

        result = _save_effect(name, effect_type, sprite)
        if result:
            manifest[name] = result

    print(f"  Saved {len(manifest)} effects")
    return manifest


def _process_effects_from_files(filepaths: list) -> dict:
    """Original v1 file-based processing."""
    manifest = {}
    effect_count = 0

    for fp in filepaths:
        print(f"  Processing effects: {fp.name}")
        sprites = _extract_effect_sprites(fp)
        print(f"    Extracted {len(sprites)} effects")

        for sprite in sprites:
            effect_count += 1
            name = _name_effect(sprite, effect_count)
            effect_type = _classify_effect(sprite)
            result = _save_effect(name, effect_type, sprite)
            if result:
                manifest[name] = result

    return manifest


def _extract_effect_sprites(filepath: Path) -> list[dict]:
    """Extract individual effects using luminance-based alpha."""
    img = cv2.imread(str(filepath), cv2.IMREAD_UNCHANGED)
    if img is None:
        return []

    bgr = img[:, :, :3] if img.shape[2] == 4 else img
    bg_color = detect_bg_color(bgr)

    # Use luminance-based removal for effects
    rgba = remove_background_luminance(bgr, threshold=EFFECTS_BG_THRESHOLD, bg_color=bg_color)

    # Save review
    review_path = REVIEW_DIR / "bg_removed" / f"fx_{filepath.stem}.png"
    cv2.imwrite(str(review_path), rgba)

    sprites = extract_sprites(rgba, min_area=20)

    # Annotate with color analysis
    for s in sprites:
        s["source_file"] = filepath.name
        s["dominant_hue"] = _dominant_hue(s["image"])

    return sprites


def _dominant_hue(img_bgra: np.ndarray) -> str:
    """Determine dominant hue of an effect sprite."""
    bgr = img_bgra[:, :, :3]
    alpha = img_bgra[:, :, 3]

    # Only look at visible pixels
    fg = bgr[alpha > 50]
    if len(fg) == 0:
        return "neutral"

    hsv_pixels = cv2.cvtColor(fg.reshape(-1, 1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    mean_h = np.mean(hsv_pixels[:, 0])
    mean_s = np.mean(hsv_pixels[:, 1])

    if mean_s < 30:
        return "white"

    # Hue ranges (OpenCV uses 0-180)
    if mean_h < 15 or mean_h > 165:
        return "red"
    if mean_h < 30:
        return "orange"
    if mean_h < 45:
        return "yellow"
    if mean_h < 75:
        return "green"
    if mean_h < 105:
        return "cyan"
    if mean_h < 135:
        return "blue"
    return "purple"


def _name_effect(sprite: dict, index: int) -> str:
    """Generate a descriptive name for an effect."""
    hue = sprite.get("dominant_hue", "magic")
    w, h = sprite["width"], sprite["height"]

    # Large circular = vortex/circle
    if w > 30 and h > 30:
        return f"{hue}_vortex_{index:02d}"
    # Small = particle/sparkle
    if w < 15 and h < 15:
        return f"{hue}_sparkle_{index:02d}"
    return f"{hue}_effect_{index:02d}"


def _classify_effect(sprite: dict) -> str:
    """Classify effect type based on shape and color."""
    w, h = sprite["width"], sprite["height"]
    ar = sprite["aspect_ratio"]

    # Large and roughly circular = spell area
    if w > 25 and h > 25 and 0.5 < ar < 2.0:
        return "spell_area"

    # Small bright = particle
    if w < 15 and h < 15:
        return "particle"

    # Elongated = projectile
    if ar > 2.0 or ar < 0.5:
        return "projectile"

    return "ambient"


def _save_effect(name: str, effect_type: str, sprite: dict) -> dict | None:
    """Save an effect PNG and return manifest entry."""
    img_bgra = sprite["image"]
    if img_bgra is None or img_bgra.size == 0:
        return None

    img_rgba = cv2.cvtColor(img_bgra, cv2.COLOR_BGRA2RGBA)
    pil_img = Image.fromarray(img_rgba)

    out_path = EFFECTS_DIR / f"{name}.png"
    pil_img.save(out_path)

    # Save review
    review_path = REVIEW_DIR / "extracted" / f"fx_{name}.png"
    pil_img.save(review_path)

    return {
        "texture": str(out_path),
        "type": effect_type,
        "dominant_hue": sprite.get("dominant_hue", "unknown"),
        "size": [sprite["width"], sprite["height"]],
    }
