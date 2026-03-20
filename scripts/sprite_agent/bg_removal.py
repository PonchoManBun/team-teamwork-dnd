"""Background removal for sprite extraction.

Two strategies:
- Dark backgrounds (~#3a3a3a): Euclidean distance threshold (fast, reliable)
- Bright backgrounds (white/light): GrabCut segmentation (handles light-colored
  sprites that are close to the background color)
"""

import cv2
import numpy as np


def detect_bg_color(img_bgr: np.ndarray, sample_size: int = 8) -> np.ndarray:
    """Auto-detect background color by sampling 4 corners.

    Returns BGR color as uint8 array of shape (3,).
    """
    h, w = img_bgr.shape[:2]
    s = min(sample_size, h // 4, w // 4)
    if s < 2:
        s = 2

    corners = [
        img_bgr[:s, :s],          # top-left
        img_bgr[:s, w - s:],      # top-right
        img_bgr[h - s:, :s],      # bottom-left
        img_bgr[h - s:, w - s:],  # bottom-right
    ]
    all_pixels = np.vstack([c.reshape(-1, 3) for c in corners])
    return np.median(all_pixels, axis=0).astype(np.uint8)


def remove_background(
    img_bgr: np.ndarray,
    threshold: int = 35,
    feather: bool = True,
    bg_color: np.ndarray | None = None,
) -> np.ndarray:
    """Remove background, returning BGRA image with alpha mask.

    Auto-selects strategy based on background brightness:
    - Dark bg: fast Euclidean distance threshold
    - Bright bg: GrabCut for better handling of light-colored sprites
    """
    bgr = img_bgr[:, :, :3] if img_bgr.shape[2] == 4 else img_bgr

    if bg_color is None:
        bg_color = detect_bg_color(bgr)

    bg_brightness = float(np.mean(bg_color))

    if bg_brightness > 100:
        return _remove_background_grabcut(bgr, bg_color, threshold, feather)
    return _remove_background_threshold(bgr, bg_color, threshold, feather)


def _remove_background_threshold(
    bgr: np.ndarray,
    bg_color: np.ndarray,
    threshold: int = 35,
    feather: bool = True,
) -> np.ndarray:
    """Euclidean distance threshold — fast, works well for dark backgrounds."""
    diff = np.sqrt(np.sum((bgr.astype(np.float32) - bg_color.astype(np.float32)) ** 2, axis=2))

    mask = (diff > threshold).astype(np.uint8) * 255

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    if feather:
        mask = cv2.GaussianBlur(mask, (3, 3), 0.5)

    rgba = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    rgba[:, :, 3] = mask
    return rgba


def _remove_background_grabcut(
    bgr: np.ndarray,
    bg_color: np.ndarray,
    threshold: int = 35,
    feather: bool = True,
) -> np.ndarray:
    """GrabCut segmentation — handles light sprites on bright backgrounds.

    Uses Euclidean distance to seed an initial mask, then refines with GrabCut
    which considers color distribution and spatial coherence.
    """
    h, w = bgr.shape[:2]

    # Seed mask from Euclidean distance
    diff = np.sqrt(np.sum((bgr.astype(np.float32) - bg_color.astype(np.float32)) ** 2, axis=2))

    gc_mask = np.full((h, w), cv2.GC_PR_BGD, dtype=np.uint8)

    # Definite background: very close to bg color
    gc_mask[diff < 15] = cv2.GC_BGD

    # Probable foreground: moderately different from bg
    gc_mask[diff > threshold] = cv2.GC_PR_FGD

    # Definite foreground: very different from bg (strong colors)
    gc_mask[diff > threshold * 2.5] = cv2.GC_FGD

    # Edge pixels are definitely background (border margin)
    margin = 2
    gc_mask[:margin, :] = cv2.GC_BGD
    gc_mask[-margin:, :] = cv2.GC_BGD
    gc_mask[:, :margin] = cv2.GC_BGD
    gc_mask[:, -margin:] = cv2.GC_BGD

    # GrabCut needs at least some FGD pixels
    if not np.any((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD)):
        # Fallback to threshold method if no foreground detected
        return _remove_background_threshold(bgr, bg_color, threshold, feather)

    bgd_model = np.zeros((1, 65), dtype=np.float64)
    fgd_model = np.zeros((1, 65), dtype=np.float64)

    try:
        cv2.grabCut(bgr, gc_mask, None, bgd_model, fgd_model, 3, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        # GrabCut can fail on very small or degenerate images
        return _remove_background_threshold(bgr, bg_color, threshold, feather)

    # Build binary mask from GrabCut result
    mask = np.where(
        (gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0
    ).astype(np.uint8)

    # Morphological cleanup
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    if feather:
        mask = cv2.GaussianBlur(mask, (3, 3), 0.5)

    rgba = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    rgba[:, :, 3] = mask
    return rgba


def remove_background_luminance(
    img_bgr: np.ndarray,
    threshold: int = 25,
    bg_color: np.ndarray | None = None,
) -> np.ndarray:
    """Remove background for effects using luminance-based alpha.

    Brighter pixels get higher alpha, preserving glow gradients.
    Used for spell effects, particles, etc.
    """
    bgr = img_bgr[:, :, :3] if img_bgr.shape[2] == 4 else img_bgr

    if bg_color is None:
        bg_color = detect_bg_color(bgr)

    # Distance from background
    diff = np.sqrt(np.sum((bgr.astype(np.float32) - bg_color.astype(np.float32)) ** 2, axis=2))

    # Luminance of the pixel (perceived brightness)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    bg_lum = float(np.mean(bg_color))

    # Alpha = combination of distance from bg and brightness above bg
    lum_diff = np.clip(gray - bg_lum, 0, 255)
    alpha = np.clip(diff * 1.5 + lum_diff * 2.0, 0, 255).astype(np.uint8)

    # Suppress near-bg pixels
    alpha[diff < threshold] = 0

    # Build BGRA
    if img_bgr.shape[2] == 4:
        result = img_bgr.copy()
    else:
        result = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2BGRA)
    result[:, :, 3] = alpha

    return result


def detect_and_strip_labels(
    img_bgr: np.ndarray,
    mask: np.ndarray,
) -> tuple[np.ndarray, list[str]]:
    """Detect white number labels like '(1)', '(2)' near image edges.

    Args:
        img_bgr: Original BGR image.
        mask: Binary foreground mask (255=foreground).

    Returns:
        (cleaned_mask, list_of_detected_labels)
    """
    h, w = img_bgr.shape[:2]
    gray = cv2.cvtColor(img_bgr[:, :, :3], cv2.COLOR_BGR2GRAY) if img_bgr.shape[2] > 1 else img_bgr

    # Labels are bright white text near corners/edges — use lower threshold to catch anti-aliased edges
    white_mask = (gray > 180).astype(np.uint8) * 255

    # Look in edge regions: all 4 edges (top/bottom 20%, left/right 15%)
    edge_mask = np.zeros_like(white_mask)
    margin_y = max(int(h * 0.2), 16)
    margin_x = max(int(w * 0.15), 16)
    edge_mask[:margin_y, :] = 255
    edge_mask[h - margin_y:, :] = 255
    edge_mask[:, :margin_x] = 255
    edge_mask[:, w - margin_x:] = 255

    label_pixels = cv2.bitwise_and(white_mask, edge_mask)

    # Find connected components in label region
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(label_pixels, connectivity=8)

    found_labels = []
    cleaned = mask.copy()
    label_mask = np.zeros_like(mask)

    for i in range(1, num_labels):
        x, y, lw, lh, area = stats[i]
        if 4 < area < 300 and lw < 40 and lh < 25:
            # Small white blob near edge — likely a label character
            label_mask[y:y + lh, x:x + lw] = 255
            found_labels.append(f"({len(found_labels) + 1})")

    # Dilate the label mask by 3px to catch residual anti-aliased pixels around label text
    if np.any(label_mask):
        dilate_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        label_mask = cv2.dilate(label_mask, dilate_kernel, iterations=1)
        cleaned[label_mask > 0] = 0

    return cleaned, found_labels
