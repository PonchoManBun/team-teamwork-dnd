#!/usr/bin/env python3
"""Generate pixel art tiles using Hugging Face Inference API.

Generates both square (32x32) and hex (121x140) tiles for all 20 terrain types
using free HF API endpoints. Tries models in order:
1. nerijs/pixel-art-xl
2. PublicPrompts/All-In-One-Pixel-Model
3. stabilityai/stable-diffusion-xl-base-1.0

Free tier: ~5 req/min with 12s delays. ~40 tiles total (~10 min).

Usage:
    python3 hf_api_tiles.py [--token YOUR_HF_TOKEN] [--model MODEL_ID]
"""

import sys
import os
import time
import argparse
import io
import numpy as np
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stardew_palette import TILE_DESCRIPTIONS, quantize_to_palette

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = PROJECT_ROOT / "assets" / "tilesets" / "sprites" / "experiment_hf_api"

MODELS = [
    "nerijs/pixel-art-xl",
    "PublicPrompts/All-In-One-Pixel-Model",
    "stabilityai/stable-diffusion-xl-base-1.0",
]

TILE_NAMES = list(TILE_DESCRIPTIONS.keys())


def generate_tile_hf(prompt, model_id, token=None, size=512):
    """Call HF Inference API to generate an image from a prompt.

    Returns PIL Image or None on failure.
    """
    try:
        import requests
    except ImportError:
        print("ERROR: requests not installed. Run: pip3 install requests")
        return None

    api_url = f"https://api-inference.huggingface.co/models/{model_id}"
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    payload = {
        "inputs": prompt,
        "parameters": {
            "width": size,
            "height": size,
            "num_inference_steps": 25,
        }
    }

    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=120)
        if response.status_code == 200:
            return Image.open(io.BytesIO(response.content))
        elif response.status_code == 503:
            print(f"    Model loading... waiting 30s")
            time.sleep(30)
            response = requests.post(api_url, headers=headers, json=payload, timeout=120)
            if response.status_code == 200:
                return Image.open(io.BytesIO(response.content))
        print(f"    API error {response.status_code}: {response.text[:200]}")
    except Exception as e:
        print(f"    Request failed: {e}")

    return None


def create_hex_mask(w, h):
    """Create a hexagonal alpha mask (pointy-top hex shape)."""
    mask = np.zeros((h, w), dtype=np.uint8)
    cx, cy = w // 2, h // 2
    # Pointy-top hexagon vertices
    import math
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


def process_square_tile(img, name, output_dir, quantize=True):
    """Downscale generated image to 32x32 and save."""
    tile = img.resize((32, 32), Image.NEAREST)
    tile_np = np.array(tile.convert("RGB"))
    if quantize:
        tile_np = quantize_to_palette(tile_np)
    tile = Image.fromarray(tile_np)
    out_path = output_dir / f"{name.lower()}.png"
    tile.save(str(out_path))
    return tile


def process_hex_tile(img, name, output_dir, quantize=True):
    """Crop/mask generated image to hex shape at 121x140 and save."""
    # Resize to 121x140, apply hex mask
    tile = img.resize((121, 140), Image.NEAREST)
    tile_rgba = tile.convert("RGBA")
    tile_np = np.array(tile_rgba)

    # Apply hex mask to alpha channel
    hex_mask = create_hex_mask(121, 140)
    tile_np[:, :, 3] = hex_mask

    if quantize:
        rgb = tile_np[:, :, :3]
        rgb = quantize_to_palette(rgb)
        tile_np[:, :, :3] = rgb

    tile = Image.fromarray(tile_np)
    out_path = output_dir / f"{name.lower()}_hex.png"
    tile.save(str(out_path))
    return tile


def main():
    parser = argparse.ArgumentParser(description="Generate pixel art tiles via HF API")
    parser.add_argument("--token", help="HuggingFace API token", default=os.environ.get("HF_TOKEN"))
    parser.add_argument("--model", help="Model ID to use", default=None)
    parser.add_argument("--no-quantize", action="store_true", help="Skip palette quantization")
    parser.add_argument("--square-only", action="store_true")
    parser.add_argument("--hex-only", action="store_true")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Select model
    model_id = args.model or MODELS[0]
    quantize = not args.no_quantize

    print(f"=== HF API Tile Generation ===")
    print(f"  Model: {model_id}")
    print(f"  Output: {OUTPUT_DIR}")
    print(f"  Quantize: {quantize}")
    print()

    for name in TILE_NAMES:
        desc = TILE_DESCRIPTIONS[name]

        if not args.hex_only:
            # Square tile
            prompt = (f"pixel art, stardew valley style, {desc}, top-down 3/4 view, "
                     f"seamless tileable texture, 32x32, warm cozy palette, game asset, no text")
            print(f"  [{name}] square: generating...")
            img = generate_tile_hf(prompt, model_id, args.token, size=512)
            if img:
                process_square_tile(img, name, OUTPUT_DIR, quantize)
                print(f"    -> saved {name.lower()}.png")
            else:
                print(f"    -> FAILED")
            time.sleep(12)

        if not args.square_only:
            # Hex tile
            prompt = (f"pixel art, stardew valley style, {desc}, top-down view, "
                     f"hexagonal tile, warm cozy palette, game terrain, no text")
            print(f"  [{name}] hex: generating...")
            img = generate_tile_hf(prompt, model_id, args.token, size=512)
            if img:
                process_hex_tile(img, name, OUTPUT_DIR, quantize)
                print(f"    -> saved {name.lower()}_hex.png")
            else:
                print(f"    -> FAILED")
            time.sleep(12)

    print("\nDone. Run compare_results.py to see side-by-side comparison.")


if __name__ == "__main__":
    main()
