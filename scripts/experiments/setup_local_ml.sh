#!/bin/bash
# Setup local ML environment for Stable Diffusion on Jetson Orin Nano
# Installs PyTorch (Jetson-optimized) + diffusers + transformers

set -e

echo "=== Setting up local ML for Jetson ==="

# Check if we're on Jetson
if [ -f /etc/nv_tegra_release ]; then
    echo "Detected Jetson platform"

    # Install PyTorch from NVIDIA's Jetson repo
    echo "Installing PyTorch (Jetson-optimized)..."
    pip3 install --no-cache-dir torch torchvision \
        --index-url https://developer.download.nvidia.com/compute/redist/jp/v61/pytorch/

else
    echo "Not on Jetson, installing standard PyTorch..."
    pip3 install torch torchvision
fi

# Install diffusers and related packages
echo "Installing diffusers, transformers, accelerate..."
pip3 install diffusers[torch] transformers accelerate safetensors

echo ""
echo "=== Setup complete ==="
echo "Test with: python3 -c 'import torch; print(torch.cuda.is_available())'"
echo "Then run: python3 scripts/experiments/local_sd_tiles.py"
