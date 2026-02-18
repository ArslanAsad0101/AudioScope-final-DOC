import os
import torch
import torch.nn.functional as F
import soundfile as sf
import librosa
import numpy as np
from tqdm import tqdm
import sys

# Add project root to path to import our modules
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)

from model.models.unet import UNet
from model.data.features import waveform_to_stft, magnitude_phase, magnitude_phase_to_stft, stft_to_waveform

# --- Configuration ---
CHECKPOINT_PATH = "/mnt/d/AudioCleaner/audioscope/model/checkpoints/best.pth"

# We will grab a sample noisy file to test
# You can change this path later to clean any file you want
NOISY_FILE_PATH = "/mnt/d/AudioCleaner/audioscope/data/processed/final_train/noisy/100.wav"

# Where to save the final cleaned audio
OUTPUT_CLEAN_PATH = "/mnt/d/AudioCleaner/audioscope/enhanced_sample.wav"

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
TARGET_SAMPLE_RATE = 16000
CROP_TIME_FRAMES = 256 # The chunk size our model was trained on

# STFT parameters (must match features.py)
N_FFT = 512
HOP_LENGTH = 128

print(f"Using device: {DEVICE}")

# --- 1. Load Model ---
print(f"Loading model from {CHECKPOINT_PATH}...")
model = UNet(n_channels=1, n_classes=1).to(DEVICE)
checkpoint = torch.load(CHECKPOINT_PATH, map_location=DEVICE)
model.load_state_dict(checkpoint['model_state_dict'])
model.eval() # Set model to evaluation mode (very important!)
print("✅ Model loaded successfully.")

# --- 2. Load Noisy Audio File ---
print(f"Loading noisy audio from {NOISY_FILE_PATH}...")
noisy_wav, sr = librosa.load(NOISY_FILE_PATH, sr=TARGET_SAMPLE_RATE, mono=True)
noisy_tensor = torch.tensor(noisy_wav, dtype=torch.float32).to(DEVICE)
original_length = len(noisy_tensor)
print(f"✅ Audio loaded. (Length: {original_length} samples)")

# --- 3. Process the Audio in Chunks ---
print("Converting audio to spectrogram chunks...")
noisy_stft = waveform_to_stft(noisy_tensor)
noisy_mag, noisy_phase = magnitude_phase(noisy_stft)

# Pad the spectrogram to be a multiple of our crop size
total_time_frames = noisy_mag.shape[1]
pad_needed = (CROP_TIME_FRAMES - (total_time_frames % CROP_TIME_FRAMES)) % CROP_TIME_FRAMES
noisy_mag_padded = F.pad(noisy_mag, (0, pad_needed), "constant", 0)
noisy_phase_padded = F.pad(noisy_phase, (0, pad_needed), "constant", 0)

# Split into chunks
noisy_mag_chunks = torch.split(noisy_mag_padded, CROP_TIME_FRAMES, dim=1)

clean_mag_chunks = []
print(f"➡️  Processing {len(noisy_mag_chunks)} chunks through the AI model...")

with torch.no_grad(): # Disable gradient calculation to save memory
    for chunk in tqdm(noisy_mag_chunks, desc="Cleaning audio"):
        # Add batch and channel dims: (Freq, Time) -> (Batch=1, Chan=1, Freq, Time)
        chunk = chunk.unsqueeze(0).unsqueeze(0)

        # Run the model
        predicted_mag_chunk = model(chunk)

        # Remove batch and channel dims
        clean_mag_chunks.append(predicted_mag_chunk.squeeze(0).squeeze(0))

# --- 4. Reconstruct the Audio ---
print("Reconstructing clean audio from chunks...")
# Stitch the predicted chunks back together
clean_mag_padded = torch.cat(clean_mag_chunks, dim=1)

# Remove the padding we added
clean_mag_full = clean_mag_padded[:, :total_time_frames]
noisy_phase_full = noisy_phase_padded[:, :total_time_frames]

# Combine our model's predicted magnitude with the original noisy phase
clean_stft_reconstructed = magnitude_phase_to_stft(clean_mag_full, noisy_phase_full)

# Convert back to a waveform
clean_waveform = stft_to_waveform(clean_stft_reconstructed, length=original_length)

# Move final audio back to CPU and convert to numpy
clean_waveform_cpu = clean_waveform.cpu().numpy()

# --- 5. Save the Final Audio ---
print(f"✅ Done! Saving enhanced audio to {OUTPUT_CLEAN_PATH}...")
sf.write(OUTPUT_CLEAN_PATH, clean_waveform_cpu, TARGET_SAMPLE_RATE)
print("\n🎉🎉🎉 BRICK 8 IS COMPLETE! 🎉🎉🎉")
print(f"You can now listen to the cleaned file at: {OUTPUT_CLEAN_PATH}")
