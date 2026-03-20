"""Individual sprite cropper — extracts every sprite as a separate PNG.

Takes a classified image, removes background, extracts individual sprites,
and saves each as a separate PNG file in _review/crops/{source_stem}/.

KEY DESIGN: Before merging blobs, we analyze the page layout to understand
where each sprite is spatially. This prevents cross-sprite merging (e.g.,
merging two adjacent trees into one blob) while still merging vertically
connected parts of the same sprite (e.g., tree trunk + canopy).
"""

from pathlib import Path

import cv2
import numpy as np

from .config import AssetType, CROPS_DIR, EFFECTS_BG_THRESHOLD
from .bg_removal import (
    remove_background,
    remove_background_luminance,
    detect_and_strip_labels,
    detect_bg_color,
)
from .extract import extract_sprites, merge_nearby_sprites


def crop_image(filepath: Path, asset_type: str) -> list[dict]:
    """Extract individual sprites from a classified image and save as PNGs.

    Args:
        filepath: Path to source image.
        asset_type: One of AssetType constants (character, props, effects, etc.)

    Returns:
        List of crop metadata dicts.
    """
    img = cv2.imread(str(filepath), cv2.IMREAD_UNCHANGED)
    if img is None:
        return []

    bgr = img[:, :, :3] if img.shape[2] == 4 else img
    bg_color = detect_bg_color(bgr)

    if asset_type == AssetType.EFFECTS:
        return _crop_effects(filepath, bgr, bg_color)
    elif asset_type in (AssetType.PROPS, AssetType.DEBRIS):
        return _crop_props(filepath, bgr, bg_color)
    elif asset_type == AssetType.CHARACTER:
        return _crop_characters(filepath, bgr, bg_color)
    elif asset_type == AssetType.TERRAIN:
        return _crop_terrain(filepath, bgr, bg_color)
    return []


# ---------------------------------------------------------------------------
# Page layout analysis
# ---------------------------------------------------------------------------

def _find_spatial_clusters(sprites: list[dict], img_w: int, img_h: int) -> list[list[int]]:
    """Group sprite indices into spatial clusters based on page layout.

    Two blobs belong to the same cluster (= same real-world object) only if
    they are nearly touching AND horizontally overlapping. This merges a
    tree trunk with its canopy (gap 0-2px) but keeps two separate items
    in the same column apart (gap 5+ px).

    Returns list of clusters, each cluster is a list of sprite indices.
    """
    n = len(sprites)
    if n == 0:
        return []

    # Two blobs are "same object" if:
    #   - Horizontal overlap >= 40% of the smaller width (vertically aligned)
    #   - Gap between edges <= 3px (nearly touching — like trunk under canopy)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    for i in range(n):
        x1, y1, w1, h1 = sprites[i]["bbox"]
        for j in range(i + 1, n):
            x2, y2, w2, h2 = sprites[j]["bbox"]

            # Horizontal overlap check
            overlap_l = max(x1, x2)
            overlap_r = min(x1 + w1, x2 + w2)
            h_overlap = max(0, overlap_r - overlap_l)
            min_w = min(w1, w2)

            if h_overlap < min_w * 0.40:
                continue  # not enough horizontal overlap

            # Gap between edges (in any direction)
            gap_x = max(0, max(x1, x2) - min(x1 + w1, x2 + w2))
            gap_y = max(0, max(y1, y2) - min(y1 + h1, y2 + h2))
            gap = max(gap_x, gap_y)

            if gap <= 3:
                union(i, j)

    clusters: dict[int, list[int]] = {}
    for i in range(n):
        root = find(i)
        clusters.setdefault(root, []).append(i)

    return list(clusters.values())


def _absorb_fragments(sprites: list[dict], clusters: list[list[int]],
                      max_dist: int = 12, min_area: int = 80) -> list[list[int]]:
    """Absorb tiny singleton blobs into nearby larger clusters.

    Small blobs (area < min_area) that aren't already part of a multi-blob
    cluster get absorbed into the nearest large cluster within max_dist pixels.
    This handles tree leaf fragments, debris near larger props, etc.
    """
    # Identify singleton tiny blobs and larger clusters
    tiny_singletons = []
    big_clusters = []

    for ci, cluster in enumerate(clusters):
        total_area = sum(sprites[i]["area"] for i in cluster)
        if len(cluster) == 1 and sprites[cluster[0]]["area"] < min_area:
            tiny_singletons.append(ci)
        elif total_area >= min_area:
            big_clusters.append(ci)

    if not tiny_singletons or not big_clusters:
        return clusters

    # For each tiny singleton, find the nearest big cluster
    result = [list(c) for c in clusters]
    absorbed = set()

    for ti in tiny_singletons:
        si = clusters[ti][0]
        sx, sy, sw, sh = sprites[si]["bbox"]
        scx, scy = sx + sw / 2, sy + sh / 2

        best_ci = -1
        best_dist = float("inf")

        for bi in big_clusters:
            # Distance from tiny blob center to nearest edge of the big cluster's bbox
            for idx in clusters[bi]:
                bx, by, bw, bh = sprites[idx]["bbox"]
                # Clamp to nearest point on bbox
                nx = max(bx, min(scx, bx + bw))
                ny = max(by, min(scy, by + bh))
                dist = ((scx - nx) ** 2 + (scy - ny) ** 2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best_ci = bi

        if best_ci >= 0 and best_dist <= max_dist:
            result[best_ci].append(si)
            absorbed.add(ti)

    # Remove absorbed singletons
    return [c for i, c in enumerate(result) if i not in absorbed]


def _merge_clusters(sprites: list[dict], clusters: list[list[int]],
                    source_rgba: np.ndarray) -> list[dict]:
    """For each cluster, if it has >1 blob, merge them; otherwise keep as-is.

    Returns one sprite dict per cluster.
    """
    result = []
    for cluster in clusters:
        if len(cluster) == 1:
            result.append(sprites[cluster[0]])
        else:
            # Merge the blobs in this cluster
            group = [sprites[i] for i in cluster]
            merged = merge_nearby_sprites(group, max_gap=10, source_rgba=source_rgba)
            result.extend(merged)
    return result


# ---------------------------------------------------------------------------
# Type-specific croppers
# ---------------------------------------------------------------------------

def _crop_characters(filepath: Path, bgr: np.ndarray, bg_color: np.ndarray) -> list[dict]:
    """Extract character sprites with label stripping."""
    rgba = remove_background(bgr, threshold=35, bg_color=bg_color)

    mask = rgba[:, :, 3]
    cleaned_mask, labels_found = detect_and_strip_labels(bgr, mask)
    rgba[:, :, 3] = cleaned_mask

    sprites = extract_sprites(rgba, min_area=30)

    # Filter artifacts
    sprites = [
        s for s in sprites
        if 0.3 < s["aspect_ratio"] < 5.0
        and s["height"] >= 15
        and s["width"] >= 8
    ]

    return _save_crops(filepath, "character", sprites)


def _crop_props(filepath: Path, bgr: np.ndarray, bg_color: np.ndarray) -> list[dict]:
    """Extract prop sprites with layout-aware spatial clustering.

    Step 1: Extract all raw blobs
    Step 2: Filter obvious artifacts (background residue, thin strips)
    Step 3: Analyze page layout — find spatial clusters (which blobs are
            part of the same object, like tree trunk + canopy)
    Step 4: Merge blobs within each cluster, keep clusters separate
    """
    rgba = remove_background(bgr, threshold=35, bg_color=bg_color)
    img_h, img_w = bgr.shape[:2]

    # Step 1: raw extraction
    raw = extract_sprites(rgba, min_area=20)

    # Step 2: filter artifacts
    clean = []
    for s in raw:
        bbox_area = s["width"] * s["height"]
        fill = s["area"] / bbox_area if bbox_area > 0 else 0
        # Background residue: huge bbox, almost no pixels
        if fill < 0.05:
            continue
        # Image-spanning blobs (not a real prop)
        if s["width"] > img_w * 0.6 and s["height"] > img_h * 0.6:
            continue
        # Full-width horizontal strips
        if s["aspect_ratio"] < 0.08:
            continue
        # Extreme vertical lines (ar > 20)
        if s["aspect_ratio"] > 20:
            continue
        clean.append(s)

    if not clean:
        return _save_crops(filepath, "props", [])

    # Step 3: spatial clustering — which blobs belong to the same object?
    clusters = _find_spatial_clusters(clean, img_w, img_h)

    # Step 3b: absorb tiny fragments into nearby large sprites
    clusters = _absorb_fragments(clean, clusters, max_dist=12, min_area=80)

    # Step 4: merge within clusters
    sprites = _merge_clusters(clean, clusters, rgba)

    return _save_crops(filepath, "props", sprites)


def _crop_effects(filepath: Path, bgr: np.ndarray, bg_color: np.ndarray) -> list[dict]:
    """Extract effect sprites with luminance-based alpha and lower thresholds."""
    rgba = remove_background_luminance(bgr, threshold=EFFECTS_BG_THRESHOLD, bg_color=bg_color)

    sprites = extract_sprites(rgba, min_area=10)

    # Keep small effects (min height/width 8 instead of 20)
    sprites = [
        s for s in sprites
        if s["height"] >= 8 and s["width"] >= 8
    ]

    return _save_crops(filepath, "effects", sprites)


def _crop_terrain(filepath: Path, bgr: np.ndarray, bg_color: np.ndarray) -> list[dict]:
    """Extract terrain tiles from grid images."""
    from .pipeline_terrain import _extract_grid_tiles

    tiles = _extract_grid_tiles(filepath)
    if not tiles:
        return []

    stem = filepath.stem
    crop_dir = CROPS_DIR / stem
    crop_dir.mkdir(parents=True, exist_ok=True)

    crops = []
    for i, tile_bgr in enumerate(tiles):
        crop_id = f"crop_{i + 1:03d}"
        tile_rgba = cv2.cvtColor(tile_bgr, cv2.COLOR_BGR2RGBA)
        tile_rgba[:, :, 3] = 255

        crop_path = crop_dir / f"{crop_id}.png"
        cv2.imwrite(str(crop_path), cv2.cvtColor(tile_rgba, cv2.COLOR_RGBA2BGRA))

        h, w = tile_bgr.shape[:2]
        avg_bgr = np.mean(tile_bgr.reshape(-1, 3), axis=0)

        crops.append({
            "id": crop_id,
            "source_file": filepath.name,
            "source_type": "terrain",
            "crop_path": str(crop_path),
            "bbox": [0, 0, w, h],
            "size": [w, h],
            "color_mean": avg_bgr.tolist(),
            "image": tile_rgba,
        })

    return crops


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _save_crops(filepath: Path, source_type: str, sprites: list[dict]) -> list[dict]:
    """Save extracted sprites as individual PNGs and return crop metadata."""
    stem = filepath.stem
    crop_dir = CROPS_DIR / stem
    crop_dir.mkdir(parents=True, exist_ok=True)

    crops = []
    for i, sprite in enumerate(sprites):
        crop_id = f"crop_{i + 1:03d}"
        crop_path = crop_dir / f"{crop_id}.png"

        cv2.imwrite(str(crop_path), sprite["image"])

        crops.append({
            "id": crop_id,
            "source_file": filepath.name,
            "source_type": source_type,
            "crop_path": str(crop_path),
            "bbox": list(sprite["bbox"]),
            "size": [sprite["width"], sprite["height"]],
            "color_mean": sprite["color_mean"],
            "image": sprite["image"],
        })

    return crops


def crop_batch(groups: dict[str, list[Path]]) -> list[dict]:
    """Crop all images in classified groups."""
    CROPS_DIR.mkdir(parents=True, exist_ok=True)

    all_crops = []
    for asset_type, filepaths in groups.items():
        if asset_type == AssetType.SCENE_REF:
            continue

        for fp in filepaths:
            print(f"  Cropping [{asset_type}]: {fp.name}")
            crops = crop_image(fp, asset_type)
            print(f"    -> {len(crops)} crops")
            all_crops.extend(crops)

    print(f"  Total crops: {len(all_crops)}")
    return all_crops
