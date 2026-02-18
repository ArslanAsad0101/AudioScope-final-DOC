# This is the final script for Brick 4. Its only job is to create high-quality, audible noise.

import os
import numpy as np
import soundfile as sf
import random
from tqdm.auto import tqdm
import csv
import subprocess
import sys
import shutil

# --- SETUP ---
# Install the 'acoustics' library for better noise generation
try:
    import acoustics
except ImportError:
    print("--> Installing 'acoustics' library for high-quality noise...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "acoustics"])
    import acoustics

DATA_DIR = "/mnt/d/AudioCleaner/audioscope/data"
output_dir = os.path.join(DATA_DIR, "processed", "final_train")
output_clean_dir = os.path.join(output_dir, "clean")
output_noisy_dir = os.path.join(output_dir, "noisy")

# --- CRITICAL STEP: DELETE OLD BAD NOISY FILES ---
if os.path.exists(output_noisy_dir):
    print(f"--> Deleting old, incorrect noisy files from: {output_noisy_dir}")
    shutil.rmtree(output_noisy_dir)
os.makedirs(output_noisy_dir)
print("✅ Clean slate ready for new, high-quality noisy files.")

# --- THE REMIXING PROCESS ---
print(f"\n➡️ Remixing {len(os.listdir(output_clean_dir))} clean files with high-quality noise...")
csv_rows = []
snr_levels_db = [-5, 0, 5, 10, 15]
clean_files = sorted([f for f in os.listdir(output_clean_dir) if f.endswith('.wav')])

target_sampling_rate = 16000

for file_name in tqdm(clean_files, desc="Remixing Audio Pairs"):
    try:
        clean_path = os.path.join(output_clean_dir, file_name)
        clean_audio, sr = sf.read(clean_path)

        # Ensure the clean audio is at the correct sample rate (16kHz)
        if sr != target_sampling_rate:
            # This should not happen if the previous script worked, but it's a good safety check
            print(f"Warning: File {file_name} has wrong sample rate. Skipping.")
            continue

        # --- GENERATE HIGH-QUALITY NOISE ---
        # We'll randomly pick between white, pink, or brown noise for more variety.
        noise_type = random.choice(['white', 'pink', 'brown'])
        if noise_type == 'white':
            noise = np.random.normal(0, 1, len(clean_audio)).astype(np.float32)
        elif noise_type == 'pink':
            noise = acoustics.generator.pink(len(clean_audio)).astype(np.float32)
        else: # Brown
            noise = acoustics.generator.brown(len(clean_audio)).astype(np.float32)

        # --- STABLE MIXING LOGIC ---
        # 1. Normalize both clean audio and noise to have the same peak volume
        clean_audio /= np.max(np.abs(clean_audio))
        noise /= np.max(np.abs(noise))

        # 2. Calculate power based on these normalized signals
        clean_power = np.mean(clean_audio**2)
        noise_power = np.mean(noise**2)

        # 3. Mix to the desired SNR
        snr_db = random.choice(snr_levels_db)
        snr = 10**(snr_db / 10)
        scale_factor = np.sqrt(clean_power / (snr * noise_power + 1e-8))
        noisy_audio = clean_audio + noise * scale_factor

        # 4. Final normalization to prevent clipping before saving
        max_val = np.max(np.abs(noisy_audio))
        if max_val > 0:
            noisy_audio /= max_val

        # Save the new, properly noisy file
        sf.write(os.path.join(output_noisy_dir, file_name), noisy_audio, target_sampling_rate)
        # Re-save the normalized clean file
        sf.write(os.path.join(output_clean_dir, file_name), clean_audio, target_sampling_rate)

        duration_sec = len(clean_audio) / target_sampling_rate
        csv_rows.append([f"processed/final_train/noisy/{file_name}", f"processed/final_train/clean/{file_name}", snr_db, "vctk_speaker", duration_sec])
    except Exception as e:
        print(f"Skipping file {file_name} due to error: {e}")

# --- WRITE THE FINAL CSV FILE ---
csv_path = os.path.join(DATA_DIR, "meta", "final_train.csv")
with open(csv_path, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['noisy_path', 'clean_path', 'snr_db', 'speaker_id', 'duration_sec'])
    writer.writerows(csv_rows)

print(f"\n🎉🎉🎉 BRICK 4 IS COMPLETE! {len(csv_rows)} high-quality pairs were created. 🎉🎉🎉")
