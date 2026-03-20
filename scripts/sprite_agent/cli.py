"""CLI entry point for the sprite agent pipeline.

Usage:
    python3 -m scripts.sprite_agent.cli process assets/tilesets/sprites/inbox/batch-1/
    python3 scripts/sprite_agent/cli.py process assets/tilesets/sprites/inbox/batch-1/
"""

import argparse
import json
import sys
from pathlib import Path

# Support running as script or module
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from scripts.sprite_agent.config import (
    AssetType, IMAGE_EXTENSIONS, REVIEW_DIR, MANIFEST_PATH,
    TERRAIN_DIR, CHARACTER_DIR, PROPS_DIR, EFFECTS_DIR, REFERENCE_DIR,
    CROPS_DIR, CROPS_MANIFEST_PATH, INBOX_DIR,
)
from scripts.sprite_agent.classifier import classify_batch
from scripts.sprite_agent.crop import crop_batch
from scripts.sprite_agent.label import build_manifest, load_manifest
from scripts.sprite_agent.pipeline_terrain import process_terrain
from scripts.sprite_agent.pipeline_character import process_characters
from scripts.sprite_agent.pipeline_props import process_props
from scripts.sprite_agent.pipeline_effects import process_effects
from scripts.sprite_agent.pipeline_scene_ref import process_scene_ref


def discover_images(batch_dir: Path) -> list[Path]:
    """Find all image files in a batch directory."""
    images = []
    for f in sorted(batch_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS:
            images.append(f)
    return images


def ensure_dirs():
    """Create output directories if they don't exist."""
    for d in [REVIEW_DIR, CROPS_DIR, TERRAIN_DIR, CHARACTER_DIR, PROPS_DIR, EFFECTS_DIR, REFERENCE_DIR]:
        d.mkdir(parents=True, exist_ok=True)
    for sub in ["bg_removed", "extracted", "normalized"]:
        (REVIEW_DIR / sub).mkdir(exist_ok=True)


def save_classification(groups: dict[str, list[Path]]):
    """Save classification results for review."""
    result = {}
    for asset_type, files in groups.items():
        result[asset_type] = [f.name for f in files]

    out_path = REVIEW_DIR / "classified.json"
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)
    print(f"  Classification saved to {out_path}")


def load_asset_manifest() -> dict:
    """Load existing asset manifest or create empty one."""
    if MANIFEST_PATH.exists():
        with open(MANIFEST_PATH) as f:
            return json.load(f)
    return {
        "version": 1,
        "batches_processed": [],
        "terrain": {"types_populated": [], "atlas_path": ""},
        "characters": {},
        "props": {},
        "effects": {},
    }


class _NumpyEncoder(json.JSONEncoder):
    """Handle numpy types in JSON serialization."""
    def default(self, obj):
        import numpy as np
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


def save_manifest(manifest: dict):
    """Save asset manifest."""
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_PATH, "w") as f:
        json.dump(manifest, f, indent=2, cls=_NumpyEncoder)
    print(f"  Manifest saved to {MANIFEST_PATH}")


def crop_batch_cmd(batch_dir: Path):
    """Run classify -> crop -> label, then STOP for human review.

    This is the new v2 entry point that produces individual crop PNGs
    and a manifest before assembly.
    """
    print(f"=== Sprite Agent v2: Crop + Label ===")
    print(f"Processing: {batch_dir}")

    ensure_dirs()
    images = discover_images(batch_dir)
    print(f"Found {len(images)} images")

    if not images:
        print("No images found. Exiting.")
        return

    # Stage 1: Classify
    print("\n--- Stage 1: Classification ---")
    groups = classify_batch(images)
    save_classification(groups)

    for asset_type in AssetType.ALL:
        files = groups[asset_type]
        if files:
            print(f"  {asset_type}: {len(files)} images")
            for f in files:
                print(f"    - {f.name}")

    # Stage 2: Crop (individual sprite extraction)
    print("\n--- Stage 2: Individual Crop Extraction ---")
    all_crops = crop_batch(groups)

    # Stage 3: Label (build manifest with auto-names)
    print("\n--- Stage 3: Auto-Labeling ---")
    batch_name = batch_dir.name
    manifest = build_manifest(all_crops, batch_name=batch_name)

    # Stage 4: Scene reference (non-crop, still process directly)
    if groups[AssetType.SCENE_REF]:
        print("\n--- Stage 4: Scene Reference ---")
        process_scene_ref(groups[AssetType.SCENE_REF])

    print(f"\n=== Crop + Label Complete ===")
    print(f"Review crops at: {CROPS_DIR}")
    print(f"Edit manifest at: {CROPS_MANIFEST_PATH}")
    print(f"Then run: cli.py assemble")


def assemble_cmd():
    """Read crops_manifest.json and build final assets (spritesheets, props, effects, atlas).

    This consumes the manifest produced by crop_batch_cmd, allowing human
    corrections before assembly.
    """
    print(f"=== Sprite Agent v2: Assemble ===")

    manifest_data = load_manifest()
    if manifest_data is None:
        print(f"Error: No manifest found at {CROPS_MANIFEST_PATH}")
        print("Run 'crop' first to generate the manifest.")
        return

    crops = manifest_data.get("crops", [])
    print(f"Loaded manifest: {len(crops)} crops")

    # Group crops by category for pipeline dispatch
    char_crops = [c for c in crops if c["auto_category"] == "character"]
    prop_crops = [c for c in crops if c["auto_category"] in ("vegetation", "containers", "natural", "architecture", "debris", "props", "misc")]
    effect_crops = [c for c in crops if c["auto_category"] in ("spell_area", "particle", "ambient", "projectile")]
    terrain_crops = [c for c in crops if c["auto_category"] == "terrain"]

    asset_manifest = load_asset_manifest()
    batch_name = manifest_data.get("batch", "unknown")

    if terrain_crops:
        print(f"\n--- Terrain Pipeline ({len(terrain_crops)} tiles) ---")
        # Terrain uses the original pipeline since it works on grid tiles directly
        # Collect unique terrain source files
        terrain_files = list(set(c["source_file"] for c in terrain_crops))
        # We need the full paths — reconstruct from manifest
        terrain_paths = []
        for tf in terrain_files:
            # Search in inbox dirs for the actual file
            for batch_dir in INBOX_DIR.iterdir():
                candidate = batch_dir / tf
                if candidate.exists():
                    terrain_paths.append(candidate)
                    break
        if terrain_paths:
            terrain_result = process_terrain(terrain_paths)
            asset_manifest["terrain"] = terrain_result

    if char_crops:
        print(f"\n--- Character Pipeline ({len(char_crops)} crops) ---")
        char_result = process_characters(char_crops, from_manifest=True)
        asset_manifest["characters"].update(char_result)

    if prop_crops:
        print(f"\n--- Props Pipeline ({len(prop_crops)} crops) ---")
        props_result = process_props(prop_crops, from_manifest=True)
        asset_manifest["props"].update(props_result)

    if effect_crops:
        print(f"\n--- Effects Pipeline ({len(effect_crops)} crops) ---")
        effects_result = process_effects(effect_crops, from_manifest=True)
        asset_manifest["effects"].update(effects_result)

    if batch_name not in asset_manifest["batches_processed"]:
        asset_manifest["batches_processed"].append(batch_name)
    save_manifest(asset_manifest)

    print(f"\n=== Assembly Complete ===")


def process_batch(batch_dir: Path):
    """Process an entire batch: crop + label + assemble (combined v2 pipeline)."""
    crop_batch_cmd(batch_dir)
    print("\n" + "=" * 50)
    print("Proceeding directly to assembly (no review pause)...")
    print("=" * 50 + "\n")
    assemble_cmd()


def main():
    parser = argparse.ArgumentParser(description="Sprite Agent Pipeline v2")
    subparsers = parser.add_subparsers(dest="command")

    # crop: classify + crop + label, stops for review
    crop_parser = subparsers.add_parser("crop", help="Crop + label (stops before assembly)")
    crop_parser.add_argument("batch_dir", type=Path, help="Path to batch directory")

    # assemble: reads manifest, builds final assets
    subparsers.add_parser("assemble", help="Assemble final assets from crops manifest")

    # process: crop + assemble combined
    proc = subparsers.add_parser("process", help="Full pipeline (crop + assemble)")
    proc.add_argument("batch_dir", type=Path, help="Path to batch directory")

    args = parser.parse_args()

    if args.command in ("crop", "process"):
        batch_path = args.batch_dir
        if not batch_path.is_absolute():
            batch_path = Path.cwd() / batch_path
        if not batch_path.is_dir():
            print(f"Error: {batch_path} is not a directory")
            sys.exit(1)
        if args.command == "crop":
            crop_batch_cmd(batch_path)
        else:
            process_batch(batch_path)
    elif args.command == "assemble":
        assemble_cmd()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
