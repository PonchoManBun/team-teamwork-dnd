"""Connected component extraction for splitting images into individual sprites."""

import cv2
import numpy as np


def extract_sprites(
    rgba_img: np.ndarray,
    min_area: int = 20,
    connectivity: int = 8,
) -> list[dict]:
    """Extract individual sprites from a BGRA image using connected components.

    Args:
        rgba_img: BGRA image with alpha channel indicating foreground.
        min_area: Minimum pixel area to consider a valid sprite.
        connectivity: 4 or 8 connectivity for component detection.

    Returns:
        List of sprite dicts sorted left-to-right, each containing:
        - image: BGRA numpy array of the extracted sprite
        - bbox: (x, y, w, h) bounding box in source image
        - center: (cx, cy) centroid
        - width, height, area: dimensions and pixel count
        - color_mean: mean BGR color of foreground pixels
        - color_std: std dev of BGR color
        - aspect_ratio: height / width
    """
    alpha = rgba_img[:, :, 3]
    binary = (alpha > 128).astype(np.uint8)

    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(
        binary, connectivity=connectivity
    )

    sprites = []
    for i in range(1, num_labels):  # skip background (label 0)
        x, y, w, h, area = stats[i]
        if area < min_area:
            continue

        # Extract bounding box region
        sprite_rgba = rgba_img[y:y + h, x:x + w].copy()

        # Zero out pixels not belonging to this component
        component_mask = labels[y:y + h, x:x + w] == i
        sprite_rgba[~component_mask] = [0, 0, 0, 0]

        # Compute color stats on foreground pixels
        fg_pixels = sprite_rgba[component_mask][:, :3]  # BGR only
        color_mean = fg_pixels.mean(axis=0) if len(fg_pixels) > 0 else np.zeros(3)
        color_std = fg_pixels.std(axis=0) if len(fg_pixels) > 0 else np.zeros(3)

        sprites.append({
            "image": sprite_rgba,
            "bbox": (x, y, w, h),
            "center": (float(centroids[i][0]), float(centroids[i][1])),
            "width": w,
            "height": h,
            "area": area,
            "color_mean": color_mean.tolist(),
            "color_std": color_std.tolist(),
            "aspect_ratio": h / w if w > 0 else 1.0,
        })

    # Sort left-to-right by x position
    sprites.sort(key=lambda s: s["bbox"][0])
    return sprites


def merge_nearby_sprites(
    sprites: list[dict],
    max_gap: int = 4,
    source_rgba: np.ndarray | None = None,
) -> list[dict]:
    """Merge sprites whose bounding boxes overlap or are within max_gap pixels.

    Useful for characters where limbs/weapons may disconnect.
    Requires source_rgba to re-extract merged regions.
    """
    if not sprites or source_rgba is None:
        return sprites

    merged = []
    used = set()

    for i, s1 in enumerate(sprites):
        if i in used:
            continue
        x1, y1, w1, h1 = s1["bbox"]
        # Expand bbox by gap
        group_x = x1 - max_gap
        group_y = y1 - max_gap
        group_r = x1 + w1 + max_gap
        group_b = y1 + h1 + max_gap

        group = [i]
        changed = True
        while changed:
            changed = False
            for j, s2 in enumerate(sprites):
                if j in used or j in group:
                    continue
                x2, y2, w2, h2 = s2["bbox"]
                # Check overlap with expanded group bbox
                if (x2 < group_r + max_gap and x2 + w2 > group_x - max_gap and
                        y2 < group_b + max_gap and y2 + h2 > group_y - max_gap):
                    group.append(j)
                    group_x = min(group_x, x2 - max_gap)
                    group_y = min(group_y, y2 - max_gap)
                    group_r = max(group_r, x2 + w2 + max_gap)
                    group_b = max(group_b, y2 + h2 + max_gap)
                    changed = True

        used.update(group)

        # Compute merged bbox (without gap padding)
        bboxes = [sprites[g]["bbox"] for g in group]
        mx = min(b[0] for b in bboxes)
        my = min(b[1] for b in bboxes)
        mr = max(b[0] + b[2] for b in bboxes)
        mb = max(b[1] + b[3] for b in bboxes)
        mw, mh = mr - mx, mb - my

        # Re-extract from source
        region = source_rgba[my:mb, mx:mr].copy()
        # Keep only pixels that have alpha
        total_area = sum(sprites[g]["area"] for g in group)

        fg_pixels = region[region[:, :, 3] > 128][:, :3]
        color_mean = fg_pixels.mean(axis=0) if len(fg_pixels) > 0 else np.zeros(3)
        color_std = fg_pixels.std(axis=0) if len(fg_pixels) > 0 else np.zeros(3)

        merged.append({
            "image": region,
            "bbox": (mx, my, mw, mh),
            "center": (mx + mw / 2, my + mh / 2),
            "width": mw,
            "height": mh,
            "area": total_area,
            "color_mean": color_mean.tolist(),
            "color_std": color_std.tolist(),
            "aspect_ratio": mh / mw if mw > 0 else 1.0,
        })

    merged.sort(key=lambda s: s["bbox"][0])
    return merged


def extract_sprites_for_props(
    rgba_img: np.ndarray,
    min_area: int = 20,
    merge_gap: int = 6,
) -> list[dict]:
    """Extract sprites with automatic nearby-blob merging for multi-part props.

    Trees (trunk + canopy), large structures, etc. often split into multiple
    connected components. This merges blobs within merge_gap pixels.
    """
    raw = extract_sprites(rgba_img, min_area=min_area)
    if not raw:
        return raw

    # Filter full-width horizontal artifacts (aspect_ratio < 0.1)
    filtered = [s for s in raw if s["aspect_ratio"] >= 0.1]

    return merge_nearby_sprites(filtered, max_gap=merge_gap, source_rgba=rgba_img)
