"""Auto-detect asset type from image content using heuristics."""

import cv2
import numpy as np
from pathlib import Path

from .config import AssetType
from .bg_removal import detect_bg_color, remove_background
from .extract import extract_sprites


def classify_image(filepath: Path) -> str:
    """Classify an image into one of the asset types.

    Priority:
    1. Filename hints
    2. Bright background → scene_ref
    3. Title text + high content fill → terrain grid
    4. Sprite analysis:
       a. Many tiny sprites → debris
       b. High saturation + few sprites → effects
       c. Small bright sprites → effects (sparkles)
       d. Consistent-height tall sprites → character
       e. Default → props
    """
    name = filepath.stem.lower()

    # 1. Filename hints
    if any(kw in name for kw in ("example", "map-build", "map_build", "scene", "battle-map", "battle_map")):
        return AssetType.SCENE_REF
    if name.startswith("race-") or name.startswith("class-"):
        return AssetType.CHARACTER

    # 2. Load image
    img = cv2.imread(str(filepath), cv2.IMREAD_UNCHANGED)
    if img is None:
        return AssetType.SCENE_REF

    bgr = img[:, :, :3] if img.shape[2] == 4 else img
    h, w = bgr.shape[:2]

    # 3. Background analysis
    bg_color = detect_bg_color(bgr)
    bg_brightness = float(np.mean(bg_color))

    # For bright backgrounds: scene refs are caught by filename hints above;
    # all other bright-bg images are sprite sheets — fall through to analysis.

    # 4. Terrain grid: title text at top + high content fill (dark bg only —
    #    on bright backgrounds the dark-text check is too noisy, so we rely
    #    on _is_tile_grid after sprite extraction instead)
    if bg_brightness <= 100 and _is_terrain_grid(bgr, bg_color, bg_brightness):
        return AssetType.TERRAIN

    # 5. Extract and analyze sprites
    rgba = remove_background(bgr, threshold=35, bg_color=bg_color)
    sprites = extract_sprites(rgba, min_area=16)

    if not sprites:
        return AssetType.SCENE_REF

    max_area = max(s["area"] for s in sprites)

    # 5a. Debris: many small sprites, all tiny
    if len(sprites) >= 4 and max_area < 300:
        return AssetType.DEBRIS

    # Filter noise for remaining checks
    real = [s for s in sprites if s["height"] >= 15 and s["area"] >= 100]
    if not real:
        real = sprites

    heights = [s["height"] for s in real]
    h_cv = float(np.std(heights) / (np.mean(heights) + 1e-6))
    avg_sat = _avg_saturation(real, bgr)
    avg_val = _avg_value(real, bgr)
    max_h = max(heights) if heights else 0

    # 5b. Effects: saturated + bright + few sprites + inconsistent heights
    avg_h = float(np.mean(heights)) if heights else 0
    is_bright_saturated = (avg_sat > 100 and avg_val > 130) or (avg_sat > 80 and avg_val > 180)
    if is_bright_saturated and len(real) <= 12 and (h_cv > 0.20 or avg_h < 25):
        return AssetType.EFFECTS

    # 5c. Effects: small bright particles/sparkles
    if max_h < 20 and len(real) <= 6:
        return AssetType.EFFECTS

    # 5d. Terrain: many nearly-square sprites with very uniform size (tile grid)
    #     Checked before characters because terrain tiles (AR ~1.0) can fool the
    #     relaxed character check. Strict thresholds prevent character sheets from matching.
    if _is_tile_grid(real):
        return AssetType.TERRAIN

    # 5e. Characters: majority tall (ar > 1.1) + consistent heights (h_cv < 0.20)
    tall_count = sum(1 for s in real if s["aspect_ratio"] > 1.1)
    if tall_count >= max(1, len(real) * 0.5) and h_cv < 0.20:
        return AssetType.CHARACTER

    # 5f. Characters (relaxed): very consistent heights with ar >= 0.9
    humanoid_count = sum(1 for s in real if s["aspect_ratio"] >= 0.9)
    if humanoid_count >= max(1, len(real) * 0.5) and h_cv < 0.12:
        return AssetType.CHARACTER

    # 5g. Default: props
    return AssetType.PROPS


def _is_terrain_grid(bgr: np.ndarray, bg_color: np.ndarray, bg_brightness: float = 0) -> bool:
    """Detect terrain grids by looking for title text + high content fill."""
    h, w = bgr.shape[:2]
    if h < 60 or w < 60:
        return False

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    bg_lum = int(np.mean(bg_color))

    # Title text in top 15% of image
    top_h = max(8, int(h * 0.15))
    top_region = gray[:top_h]

    if bg_brightness > 100:
        # Bright bg: look for dark text
        text_ratio = float(np.sum(top_region < bg_lum - 80)) / top_region.size
    else:
        # Dark bg: look for bright text
        text_ratio = float(np.sum(top_region > bg_lum + 80)) / top_region.size

    if text_ratio < 0.08:
        return False

    # Content fills most of the image
    if bg_brightness > 100:
        content_ratio = float(np.sum(gray < bg_lum - 15)) / gray.size
    else:
        content_ratio = float(np.sum(gray > bg_lum + 15)) / gray.size

    if content_ratio < 0.3:
        return False

    # Wide or square (tile grids can be wide with labeled sections)
    aspect = w / h
    if aspect < 0.5 or aspect > 5.0:
        return False

    return True


def _is_tile_grid(sprites: list[dict]) -> bool:
    """Detect terrain tile grids: many nearly-square sprites with very uniform size.

    Strict thresholds ensure character sheets (AR ~1.2-1.5) don't match.
    """
    if len(sprites) < 8:
        return False

    # Most sprites should be close to square
    square_count = sum(1 for s in sprites if 0.7 <= s["aspect_ratio"] <= 1.25)
    if square_count < len(sprites) * 0.6:
        return False

    # Average AR must be very close to 1.0 (terrain tiles are square;
    # characters at ~1.15+ are excluded)
    avg_ar = float(np.mean([s["aspect_ratio"] for s in sprites]))
    if avg_ar > 1.10:
        return False

    # Very uniform size (stricter than general props)
    areas = [s["area"] for s in sprites]
    area_cv = float(np.std(areas) / (np.mean(areas) + 1e-6))
    if area_cv > 0.3:
        return False

    return True


def _avg_value(sprites: list[dict], bgr: np.ndarray) -> float:
    """Compute average value (brightness) of sprite foreground pixels in HSV."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    total_val = 0.0
    total_pixels = 0

    for s in sprites:
        x, y, w, h = s["bbox"]
        region_hsv = hsv[y:y + h, x:x + w]
        alpha = s["image"][:, :, 3]
        fg = region_hsv[alpha > 128]
        if len(fg) > 0:
            total_val += np.sum(fg[:, 2].astype(float))
            total_pixels += len(fg)

    return total_val / total_pixels if total_pixels > 0 else 0.0


def _avg_saturation(sprites: list[dict], bgr: np.ndarray) -> float:
    """Compute average saturation of sprite foreground pixels."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    total_sat = 0.0
    total_pixels = 0

    for s in sprites:
        x, y, w, h = s["bbox"]
        region_hsv = hsv[y:y + h, x:x + w]
        alpha = s["image"][:, :, 3]
        fg = region_hsv[alpha > 128]
        if len(fg) > 0:
            total_sat += np.sum(fg[:, 1].astype(float))
            total_pixels += len(fg)

    return total_sat / total_pixels if total_pixels > 0 else 0.0


def classify_batch(filepaths: list[Path]) -> dict[str, list[Path]]:
    """Classify a list of images, returning them grouped by asset type."""
    groups: dict[str, list[Path]] = {t: [] for t in AssetType.ALL}

    for fp in filepaths:
        asset_type = classify_image(fp)
        groups[asset_type].append(fp)

    return groups
