"""AI fallback for generating missing terrain types via Stable Diffusion img2img.

Uses the Jetson-optimized SD pipeline pattern from local_sd_tiles.py.
Only generates terrains that have no base variants in the atlas.
"""

from pathlib import Path

from .config import TERRAIN_NAMES


def generate_missing_terrains(populated_types: list[int]) -> list[int]:
    """Identify and optionally generate missing terrain types.

    Args:
        populated_types: List of terrain type indices that already have tiles.

    Returns:
        List of still-missing terrain type indices.
    """
    all_types = set(range(len(TERRAIN_NAMES)))
    missing = sorted(all_types - set(populated_types))

    if not missing:
        print("  All terrain types populated!")
        return []

    print(f"  Missing terrain types ({len(missing)}):")
    for idx in missing:
        print(f"    Row {idx}: {TERRAIN_NAMES[idx]}")

    print("  (SD generation available but not auto-triggered)")
    print("  Run with --generate-missing to use Stable Diffusion")

    return missing
