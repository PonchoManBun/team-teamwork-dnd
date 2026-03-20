#!/usr/bin/env python3
"""Generate pixel art tiles using local Stable Diffusion on Jetson.

Uses SD 1.5 FP16 (~2GB VRAM) with sequential CPU offload and attention
slicing to fit within Jetson's ~3.5GB available GPU memory.

~30s/tile, ~20 min total for all 40 tiles (20 square + 20 hex).

Requirements:
    Run setup_local_ml.sh first to install torch + diffusers.

Usage:
    python3 local_sd_tiles.py [--model MODEL_ID] [--steps 25]
"""

import sys
import argparse
import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stardew_palette import TILE_DESCRIPTIONS, quantize_to_palette

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = PROJECT_ROOT / "assets" / "tilesets" / "sprites" / "experiment_local_sd"

TILE_NAMES = list(TILE_DESCRIPTIONS.keys())


def create_hex_mask(w, h):
    """Create a hexagonal alpha mask."""
    import math
    mask = np.zeros((h, w), dtype=np.uint8)
    cx, cy = w // 2, h // 2
    points = []
    for i in range(6):
        angle = math.pi / 6 + i * math.pi / 3
        px = int(cx + (w // 2 - 1) * math.cos(angle))
        py = int(cy + (h // 2 - 1) * math.sin(angle))
        points.append((px, py))
    import cv2
    pts = np.array(points, dtype=np.int32)
    cv2.fillPoly(mask, [pts], 255)
    return mask


def load_pipeline(model_id):
    """Load SD pipeline optimized for Jetson."""
    import torch
    from diffusers import StableDiffusionPipeline

    print(f"Loading model: {model_id}")
    pipe = StableDiffusionPipeline.from_pretrained(
        model_id,
        torch_dtype=torch.float16,
        safety_checker=None,
    )

    # Memory optimizations for Jetson
    pipe.enable_sequential_cpu_offload()
    pipe.enable_attention_slicing(1)

    print(f"  Pipeline loaded, device: {pipe.device}")
    return pipe


def generate_tile(pipe, prompt, size=512, steps=25, seed=42):
    """Generate a single tile image."""
    import torch
    generator = torch.Generator().manual_seed(seed)
    result = pipe(
        prompt,
        width=size,
        height=size,
        num_inference_steps=steps,
        generator=generator,
    )
    return result.images[0]


def main():
    parser = argparse.ArgumentParser(description="Generate tiles with local SD")
    parser.add_argument("--model", default="runwayml/stable-diffusion-v1-5")
    parser.add_argument("--steps", type=int, default=25)
    parser.add_argument("--no-quantize", action="store_true")
    parser.add_argument("--square-only", action="store_true")
    parser.add_argument("--hex-only", action="store_true")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    quantize = not args.no_quantize

    print(f"=== Local SD Tile Generation ===")
    print(f"  Model: {args.model}")
    print(f"  Steps: {args.steps}")
    print(f"  Output: {OUTPUT_DIR}")
    print()

    try:
        pipe = load_pipeline(args.model)
    except ImportError as e:
        print(f"ERROR: Missing dependency: {e}")
        print("Run: bash scripts/experiments/setup_local_ml.sh")
        return
    except Exception as e:
        print(f"ERROR loading model: {e}")
        return

    from PIL import Image

    for idx, name in enumerate(TILE_NAMES):
        desc = TILE_DESCRIPTIONS[name]

        if not args.hex_only:
            prompt = (f"pixel art, stardew valley style, {desc}, top-down 3/4 view, "
                     f"seamless tileable texture, 32x32, warm cozy palette, game asset, no text")
            print(f"  [{idx + 1}/{len(TILE_NAMES)}] {name} square...")
            img = generate_tile(pipe, prompt, size=512, steps=args.steps, seed=idx)
            tile = img.resize((32, 32), Image.NEAREST)
            tile_np = np.array(tile.convert("RGB"))
            if quantize:
                tile_np = quantize_to_palette(tile_np)
            Image.fromarray(tile_np).save(str(OUTPUT_DIR / f"{name.lower()}.png"))
            print(f"    -> saved")

        if not args.square_only:
            prompt = (f"pixel art, stardew valley style, {desc}, top-down view, "
                     f"hexagonal tile, warm cozy palette, game terrain, no text")
            print(f"  [{idx + 1}/{len(TILE_NAMES)}] {name} hex...")
            img = generate_tile(pipe, prompt, size=512, steps=args.steps, seed=idx + 100)
            tile = img.resize((121, 140), Image.NEAREST)
            tile_rgba = tile.convert("RGBA")
            tile_np = np.array(tile_rgba)
            hex_mask = create_hex_mask(121, 140)
            tile_np[:, :, 3] = hex_mask
            if quantize:
                rgb = tile_np[:, :, :3]
                tile_np[:, :, :3] = quantize_to_palette(rgb)
            Image.fromarray(tile_np).save(str(OUTPUT_DIR / f"{name.lower()}_hex.png"))
            print(f"    -> saved")

    print("\nDone. Run compare_results.py to see comparison.")


if __name__ == "__main__":
    main()
