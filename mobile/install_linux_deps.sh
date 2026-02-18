#!/bin/bash

echo "🐧 Installing Linux dependencies for Flutter & Audio..."

# Update package list
sudo apt-get update

# Install build tools
sudo apt-get install -y clang cmake ninja-build pkg-config libgtk-3-dev liblzma-dev

# Install audio libraries (Required by audioscope plugins)
sudo apt-get install -y libasound2-dev libpulse-dev
sudo apt-get install -y libgstreamer1.0-dev libgstreamer-plugins-base1.0-dev
sudo apt-get install -y gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly gstreamer1.0-libav

# NEW: Install PulseAudio utilities (provides 'parecord' command)
sudo apt-get install -y pulseaudio-utils

# NEW: Install Secure Storage dependencies
sudo apt-get install -y libsecret-1-dev libjsoncpp-dev

# NEW: Install File Picker dependencies (Required for file selection dialogs)
sudo apt-get install -y zenity

echo "✅ Dependencies installed. Try running 'flutter run' again."
