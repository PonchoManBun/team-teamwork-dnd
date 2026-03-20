"""Validation module for sprite pipeline outputs.

Performs automated checks on generated assets:
- Atlas dimensions and format
- Spritesheet cell alignment
- Transparency correctness
- Asset manifest completeness
"""

import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .config import (
    ATLAS_WIDTH, ATLAS_HEIGHT, TILE_SIZE, ATLAS_COLS, ATLAS_ROWS,
    TERRAIN_DIR, CHARACTER_DIR, PROPS_DIR, EFFECTS_DIR, MANIFEST_PATH,
)


def validate_all() -> list[str]:
    """Run all validation checks. Returns list of issues found."""
    issues = []
    issues.extend(validate_terrain_atlas())
    issues.extend(validate_characters())
    issues.extend(validate_props())
    issues.extend(validate_effects())
    issues.extend(validate_manifest())
    return issues


def validate_terrain_atlas() -> list[str]:
    """Validate terrain atlas format and content."""
    issues = []
    atlas_path = TERRAIN_DIR / "terrain_atlas.png"

    if not atlas_path.exists():
        return ["terrain: atlas file not found"]

    img = Image.open(atlas_path)
    if img.size != (ATLAS_WIDTH, ATLAS_HEIGHT):
        issues.append(f"terrain: atlas size {img.size} != expected ({ATLAS_WIDTH}, {ATLAS_HEIGHT})")

    if img.mode != "RGBA":
        issues.append(f"terrain: atlas mode {img.mode} != expected RGBA")

    # Check for populated rows
    arr = np.array(img)
    populated = 0
    for row in range(ATLAS_ROWS):
        y = row * TILE_SIZE
        row_region = arr[y:y + TILE_SIZE, :TILE_SIZE * 4, 3]  # Base variants only
        if row_region.max() > 0:
            populated += 1

    if populated == 0:
        issues.append("terrain: no terrain types populated in atlas")
    else:
        print(f"  terrain: {populated}/{ATLAS_ROWS} rows populated")

    return issues


def validate_characters() -> list[str]:
    """Validate character spritesheets."""
    issues = []

    if not CHARACTER_DIR.exists():
        return ["characters: output directory not found"]

    for char_dir in sorted(CHARACTER_DIR.iterdir()):
        if not char_dir.is_dir():
            continue

        sheet_path = char_dir / "spritesheet.png"
        data_path = char_dir / "sprite_data.json"

        if not sheet_path.exists():
            issues.append(f"characters/{char_dir.name}: missing spritesheet.png")
            continue

        if not data_path.exists():
            issues.append(f"characters/{char_dir.name}: missing sprite_data.json")
            continue

        # Validate sheet dimensions match metadata
        with open(data_path) as f:
            data = json.load(f)

        img = Image.open(sheet_path)
        expected_size = tuple(data["sheet_size"])
        if img.size != expected_size:
            issues.append(
                f"characters/{char_dir.name}: sheet size {img.size} != metadata {expected_size}"
            )

        cell_w, cell_h = data["cell_size"]
        if img.size[0] % cell_w != 0 or img.size[1] % cell_h != 0:
            issues.append(
                f"characters/{char_dir.name}: sheet not evenly divisible by cell size {cell_w}x{cell_h}"
            )

        print(f"  character: {char_dir.name} - {len(data.get('animations', {}))} animations")

    return issues


def validate_props() -> list[str]:
    """Validate prop outputs."""
    issues = []

    if not PROPS_DIR.exists():
        return ["props: output directory not found"]

    total = 0
    for cat_dir in sorted(PROPS_DIR.iterdir()):
        if not cat_dir.is_dir():
            continue
        count = len(list(cat_dir.glob("*.png")))
        total += count
        print(f"  props/{cat_dir.name}: {count} assets")

    if total == 0:
        issues.append("props: no prop assets generated")

    return issues


def validate_effects() -> list[str]:
    """Validate effect outputs."""
    issues = []

    if not EFFECTS_DIR.exists():
        return ["effects: output directory not found"]

    effects = list(EFFECTS_DIR.glob("*.png"))
    if not effects:
        issues.append("effects: no effect assets generated")
    else:
        # Check transparency
        for ep in effects:
            img = Image.open(ep)
            if img.mode != "RGBA":
                issues.append(f"effects/{ep.name}: not RGBA mode")
            else:
                arr = np.array(img)
                if arr[:, :, 3].min() == 255:
                    issues.append(f"effects/{ep.name}: no transparency (all opaque)")

        print(f"  effects: {len(effects)} assets")

    return issues


def validate_manifest() -> list[str]:
    """Validate asset manifest."""
    issues = []

    if not MANIFEST_PATH.exists():
        return ["manifest: asset_manifest.json not found"]

    with open(MANIFEST_PATH) as f:
        manifest = json.load(f)

    if not manifest.get("batches_processed"):
        issues.append("manifest: no batches recorded")

    return issues
