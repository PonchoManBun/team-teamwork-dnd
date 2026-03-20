"""Scene reference pipeline: full scenes -> style guide JSON.

Input: Complete scene images (like Example-map-build.jpg)
Output: assets/reference/style_guide.json with palette, density, spacing info.

Used for quality comparison, not direct sprite extraction.
"""

import json
from pathlib import Path
from collections import Counter

import cv2
import numpy as np

from .config import REFERENCE_DIR


def process_scene_ref(filepaths: list[Path]):
    """Extract style guide from scene reference images."""
    REFERENCE_DIR.mkdir(parents=True, exist_ok=True)

    all_colors = []
    scene_stats = []

    for fp in filepaths:
        print(f"  Analyzing scene reference: {fp.name}")
        stats = _analyze_scene(fp)
        if stats:
            scene_stats.append(stats)
            all_colors.extend(stats["palette"])

    # Merge palettes across all scenes
    merged_palette = _merge_palettes(all_colors, max_colors=24)

    style_guide = {
        "palette": [list(c) for c in merged_palette],
        "scenes_analyzed": len(scene_stats),
        "scene_details": scene_stats,
    }

    out_path = REFERENCE_DIR / "style_guide.json"
    with open(out_path, "w") as f:
        json.dump(style_guide, f, indent=2)

    print(f"  Style guide saved to {out_path}")
    print(f"  Palette: {len(merged_palette)} colors")


def _analyze_scene(filepath: Path) -> dict | None:
    """Analyze a single scene reference image."""
    img = cv2.imread(str(filepath))
    if img is None:
        return None

    h, w = img.shape[:2]
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    # Extract dominant palette via k-means
    palette = _extract_palette(rgb, n_colors=16)

    # Compute density metrics
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)
    edge_density = float(np.sum(edges > 0) / (h * w))

    # Color variety
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    hue_std = float(np.std(hsv[:, :, 0]))
    sat_mean = float(np.mean(hsv[:, :, 1]))

    return {
        "filename": filepath.name,
        "dimensions": [w, h],
        "palette": [list(c) for c in palette],
        "edge_density": round(edge_density, 4),
        "hue_variety": round(hue_std, 2),
        "saturation_mean": round(sat_mean, 2),
    }


def _extract_palette(rgb: np.ndarray, n_colors: int = 16) -> list[tuple]:
    """Extract dominant colors using k-means clustering."""
    pixels = rgb.reshape(-1, 3).astype(np.float32)

    # Subsample for speed
    if len(pixels) > 10000:
        indices = np.random.RandomState(42).choice(len(pixels), 10000, replace=False)
        pixels = pixels[indices]

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(pixels, n_colors, None, criteria, 3, cv2.KMEANS_PP_CENTERS)

    # Sort by frequency (most common first)
    label_counts = Counter(labels.flatten())
    sorted_centers = sorted(
        range(n_colors),
        key=lambda i: label_counts.get(i, 0),
        reverse=True,
    )

    palette = [tuple(int(c) for c in centers[i]) for i in sorted_centers]
    return palette


def _merge_palettes(all_colors: list, max_colors: int = 24) -> list[tuple]:
    """Merge multiple palettes, deduplicating similar colors."""
    if not all_colors:
        return []

    colors = [tuple(c) for c in all_colors]

    # Remove duplicates within threshold
    unique = [colors[0]]
    for c in colors[1:]:
        is_dup = False
        for u in unique:
            dist = sum((a - b) ** 2 for a, b in zip(c, u)) ** 0.5
            if dist < 25:
                is_dup = True
                break
        if not is_dup:
            unique.append(c)

    return unique[:max_colors]
