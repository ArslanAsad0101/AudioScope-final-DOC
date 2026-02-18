import os
import torch
from TTS.api import TTS
import numpy as np
import soundfile as sf
import random
from tqdm.auto import tqdm
import csv

# --- SETUP ---
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Using device: {device} for the TTS model.")
use_gpu = (device == "cuda")

DATA_DIR = "/mnt/d/AudioCleaner/audioscope/data"
output_dir = os.path.join(DATA_DIR, "processed", "train")
output_clean_dir = os.path.join(output_dir, "clean")
output_noisy_dir = os.path.join(output_dir, "noisy")
os.makedirs(output_clean_dir, exist_ok=True)
os.makedirs(output_noisy_dir, exist_ok=True)
print(f"✅ Setup complete. Processed files will be saved in: {output_dir}")

# --- STEP 1: GENERATE CLEAN SPEECH USING AI ---
print("\nLoading the Text-to-Speech model...")
try:
    # --- THIS IS THE CORRECTED LINE FOR THE OLDER TTS VERSION ---
    tts = TTS(model_name="tts_models/en/ljspeech/tacotron2-DDC", gpu=use_gpu)
except Exception as e:
    print(f"❌ An error occurred while loading the TTS model. Error: {e}")
    exit()

sentences = [
    "The quick brown fox jumps over the lazy dog.", "Never underestimate the power of a good book.",
    "To be or not to be, that is the question.", "The sun always shines brightest after the rain.",
    "Technology has revolutionized the way we live and work.", "The journey of a thousand miles begins with a single step.",
    "Success is not final, failure is not fatal: it is the courage to continue that counts.",
    "In the middle of every difficulty lies opportunity.", "The only way to do great work is to love what you do.",
    "Stay hungry, stay foolish."
] * 50

print(f"\n➡️ Generating {len(sentences)} clean speech files...")
for i, sentence in enumerate(tqdm(sentences, desc="Generating Speech")):
    file_path = os.path.join(output_clean_dir, f"{i}.wav")
    tts.tts_to_file(text=sentence, file_path=file_path)
print("✅ Clean speech generation complete!")

# --- STEP 2: GENERATE & MIX NOISE ---
print("\n➡️ Generating noise and mixing audio pairs...")
csv_rows = []
snr_levels_db = [-5, 0, 5, 10]
sampling_rate = 22050

clean_files = sorted(os.listdir(output_clean_dir))
for file_name in tqdm(clean_files, desc="Mixing audio pairs"):
    try:
        clean_path = os.path.join(output_clean_dir, file_name)
        clean_audio, sr = sf.read(clean_path)
        noise = np.random.randn(len(clean_audio)).astype(np.float32)
        noise = np.cumsum(noise)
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
        sf.write(os.path.join(output_noisy_dir, file_name), noisy_audio, sampling_rate)
        duration_sec = len(clean_audio) / sampling_rate
        csv_rows.append([f"processed/train/noisy/{file_name}", f"processed/train/clean/{file_name}", snr_db, "tts_speaker", duration_sec])
    except Exception as e:
        print(f"Skipping an audio file due to error: {e}")

# --- STEP 3: WRITE THE FINAL CSV FILE ---
csv_path = os.path.join(DATA_DIR, "meta", "train.csv")
os.makedirs(os.path.dirname(csv_path), exist_ok=True)
with open(csv_path, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['noisy_path', 'clean_path', 'snr_db', 'speaker_id', 'duration_sec'])
    writer.writerows(csv_rows)

print(f"\n🎉🎉🎉 BRICK 4 IS FINALLY COMPLETE! {len(csv_rows)} files were created in your project folder. 🎉🎉🎉")
