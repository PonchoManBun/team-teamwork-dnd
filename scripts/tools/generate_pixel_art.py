#!/usr/bin/env python3
"""Generate pixel art using kohbanye/pixel-art-style (SD 1.5) on Jetson Orin Nano.

General-purpose pixel art model — works for terrain, characters, environments.
Optimized for 8GB unified memory with sequential CPU offload.
"""

import gc
import torch
from diffusers import StableDiffusionPipeline
import os
import sys

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output", "pixel_art")
MODEL_ID = "kohbanye/pixel-art-style"


def load_pipeline():
    print(f"Loading model: {MODEL_ID}")
    free = torch.cuda.mem_get_info()[0] / 1024**3
    print(f"Free GPU memory: {free:.1f} GB")

    pipe = StableDiffusionPipeline.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16,
        safety_checker=None,
        requires_safety_checker=False,
        low_cpu_mem_usage=True,
    )

    pipe.enable_sequential_cpu_offload()
    pipe.enable_attention_slicing(1)
    pipe.enable_vae_slicing()
    pipe.enable_vae_tiling()

    gc.collect()
    torch.cuda.empty_cache()

    free = torch.cuda.mem_get_info()[0] / 1024**3
    print(f"Model ready! Free GPU memory: {free:.1f} GB")
    return pipe


def generate(pipe, prompt, filename="pixel_art.png", steps=20, width=512, height=512):
    print(f"Generating: {prompt}")
    print(f"Steps: {steps}, Size: {width}x{height}")

    with torch.no_grad():
        image = pipe(
            prompt,
            num_inference_steps=steps,
            width=width,
            height=height,
            guidance_scale=7.5,
        ).images[0]

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, filename)
    image.save(path)
    print(f"Saved to: {path}")

    gc.collect()
    torch.cuda.empty_cache()
    return path


if __name__ == "__main__":
    prompt = sys.argv[1] if len(sys.argv) > 1 else "pixel art, forest floor terrain, top down view"
    filename = sys.argv[2] if len(sys.argv) > 2 else "pixel_art.png"

    pipe = load_pipeline()
    generate(pipe, prompt, filename)
