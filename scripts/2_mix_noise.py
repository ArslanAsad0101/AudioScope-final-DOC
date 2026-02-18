import os
import numpy as np
import soundfile as sf
import random
from tqdm.auto import tqdm
import csv
import subprocess
import sys

# --- SETUP ---
DATA_DIR = "/mnt/d/AudioCleaner/audioscope/data"
output_dir = os.path.join(DATA_DIR, "processed", "final_train")
output_clean_dir = os.path.join(output_dir, "clean")
output_noisy_dir = os.path.join(output_dir, "noisy")
os.makedirs(output_noisy_dir, exist_ok=True) # Ensure noisy folder exists

print(f"✅ Reading clean files from: {output_clean_dir}")
print(f"✅ Noisy files will be saved in: {output_noisy_dir}")

# --- MIX WITH NOISE ---
print("\n➡️ Generating synthetic noise and mixing audio pairs...")
csv_rows = []
snr_levels_db = [-5, 0, 5, 10, 15]
clean_files = sorted([f for f in os.listdir(output_clean_dir) if f.endswith('.wav')])

try:
    import librosa
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "librosa"])
    import librosa

target_sampling_rate = 16000

for file_name in tqdm(clean_files, desc="Mixing Audio Pairs"):
    try:
        clean_path = os.path.join(output_clean_dir, file_name)
        clean_audio, _ = librosa.load(clean_path, sr=target_sampling_rate, mono=True)

        # Generate new synthetic noise for every file
        noise = np.cumsum(np.random.randn(len(clean_audio)).astype(np.float32))
        noise -= np.mean(noise)
        noise /= np.max(np.abs(noise))

        clean_power = np.mean(clean_audio**2)
        noise_power = np.mean(noise**2)

        snr_db = random.choice(snr_levels_db)
        snr = 10**(snr_db / 10)
        scale_factor = np.sqrt(clean_power / (snr * noise_power + 1e-8))
        noisy_audio = clean_audio + noise * scale_factor

        max_val = np.max(np.abs(noisy_audio))
        if max_val > 1.0:
            noisy_audio /= max_val

        sf.write(os.path.join(output_clean_dir, file_name), clean_audio, target_sampling_rate)
        sf.write(os.path.join(output_noisy_dir, file_name), noisy_audio, target_sampling_rate)

        duration_sec = len(clean_audio) / target_sampling_rate
        csv_rows.append([f"processed/final_train/noisy/{file_name}", f"processed/final_train/clean/{file_name}", snr_db, "vctk_speaker", duration_sec])
    except Exception as e:
        print(f"Skipping file {file_name} due to error: {e}")

# --- WRITE THE FINAL CSV FILE ---
csv_path = os.path.join(DATA_DIR, "meta", "final_train.csv")
os.makedirs(os.path.dirname(csv_path), exist_ok=True)
with open(csv_path, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['noisy_path', 'clean_path', 'snr_db', 'speaker_id', 'duration_sec'])
    writer.writerows(csv_rows)

print(f"\n🎉🎉🎉 BRICK 4 IS COMPLETE! {len(csv_rows)} files were created. 🎉🎉🎉")
