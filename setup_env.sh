#!/bin/bash

echo "🚀 Starting AudioScope Setup..."

# 1. Install PyTorch with CUDA 11.7 support
echo "📦 Installing PyTorch (CUDA 11.7)..."
pip install torch==1.13.1+cu117 torchvision==0.14.1+cu117 torchaudio==0.13.1 --extra-index-url https://download.pytorch.org/whl/cu117

# 2. Install other dependencies
echo "📦 Installing other dependencies..."
pip install -r requirements.txt

echo "✅ Setup Complete! You can now run the server."
