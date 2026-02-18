import os, torch, datasets, numpy as np, soundfile as sf, random, csv, sys, subprocess
from TTS.api import TTS
from tqdm.auto import tqdm

device = "cpu" # Force CPU to avoid WSL CUDA issues
use_gpu = False
DATA_DIR = "/mnt/d/AudioCleaner/AudioScope_New/data"
output_dir = os.path.join(DATA_DIR, "processed", "final_train")
output_clean = os.path.join(output_dir, "clean")
output_noisy = os.path.join(output_dir, "noisy")
os.makedirs(output_clean, exist_ok=True)
os.makedirs(output_noisy, exist_ok=True)

try:
    import librosa
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "librosa"])
    import librosa

import os, torch, datasets, numpy as np, soundfile as sf, random, csv, sys, subprocess
from TTS.api import TTS
from tqdm.auto import tqdm

device = "cpu"
DATA_DIR = "/mnt/d/AudioCleaner/AudioScope_New/data"
output_dir = os.path.join(DATA_DIR, "processed", "final_train")
path_mix = os.path.join(output_dir, "mix")
path_speech = os.path.join(output_dir, "speech")
path_ambiguous = os.path.join(output_dir, "ambiguous")
path_noise = os.path.join(output_dir, "noise")

for p in [path_mix, path_speech, path_ambiguous, path_noise]:
    os.makedirs(p, exist_ok=True)

try:
    import librosa
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "librosa"])
    import librosa

# --- Configuration ---
TARGET_SR = 16000
NUM_SAMPLES = 5000 # Increased from 200 to 5000 for robust "Super Model" training

# ESC-50 Categories (Indices)
# Correct Mapping:
# Ambiguous: Clapping(22), Laughter(26), Siren(12), Car Horn(13), Keyboard(32), Footsteps(25), Door Knock(30)
AMBIGUOUS_IDS = [22, 26, 12, 13, 32, 25, 30]

# Noise: Rain(40), Wind(46), Engine(14), Train(15), Vacuum(36), Washing Machine(35), Thunderstorm(49), Airplane(17)
NOISE_IDS = [40, 46, 14, 15, 36, 35, 49, 17]

# 1. Load Resources
print("🚀 Loading Resources...")
tts = TTS(model_name="tts_models/en/vctk/vits", gpu=False)
speaker_ids = tts.speakers

print("📦 Loading ESC-50 Dataset (for specialized sounds)...")
esc50 = datasets.load_dataset("ashraq/esc50", split="train")

# Segregate ESC-50
# NOTE: The column name is 'target', not 'category_idx'
ambiguous_pool = [x['audio']['array'] for x in esc50 if x['target'] in AMBIGUOUS_IDS]
noise_pool = [x['audio']['array'] for x in esc50 if x['target'] in NOISE_IDS]

if len(ambiguous_pool) == 0:
    print("⚠️ Warning: No Ambiguous samples found. Using raw dataset.")
    ambiguous_pool = [x['audio']['array'] for x in esc50] 

# Load Text
print("📚 Loading Text Source...")
ds_text = datasets.load_dataset("cnn_dailymail", "3.0.0", split="train", streaming=True)
sentences = [item['article'].split('\n')[0][:200] for item in ds_text.take(NUM_SAMPLES)]

# 2. Generative Loop
csv_rows = []
print(f"🎨 Generating {len(sentences)} multi-track samples...")

def load_and_prep(audio_array, target_len):
    # Resample if needed (ESC-50 is 44.1k usually)
    # Note: datasets library might output different SR, but we treat array as raw and resample
    # Ideally we check SR. Assuming 44100 for ESC-50.
    audio_16k = librosa.resample(audio_array, orig_sr=44100, target_sr=TARGET_SR)
    
    # Loop/Crop
    if len(audio_16k) < target_len:
        repeats = int(np.ceil(target_len / len(audio_16k)))
        audio_16k = np.tile(audio_16k, repeats)[:target_len]
    else:
        start = random.randint(0, len(audio_16k) - target_len)
        audio_16k = audio_16k[start:start+target_len]
    return audio_16k

for i, sentence in enumerate(tqdm(sentences)):
    filename = f"{i}.wav"
    p_mix = os.path.join(path_mix, filename)
    p_speech = os.path.join(path_speech, filename)
    p_amb = os.path.join(path_ambiguous, filename)
    p_noise = os.path.join(path_noise, filename)

    # A. Generate Speech
    tts.tts_to_file(text=sentence, speaker=random.choice(speaker_ids), file_path=p_speech)
    speech, _ = librosa.load(p_speech, sr=TARGET_SR)
    
    # B. Prepare Ambiguous Layer
    if ambiguous_pool:
        raw_amb = random.choice(ambiguous_pool)
        ambiguous = load_and_prep(raw_amb, len(speech))
        # Random Volume for Ambiguous (0.3 - 0.8)
        ambiguous = ambiguous * random.uniform(0.3, 0.8)
    else:
        ambiguous = np.zeros_like(speech)

    # C. Prepare Background Noise Layer
    if noise_pool:
        raw_noise = random.choice(noise_pool)
        noise = load_and_prep(raw_noise, len(speech))
        # Random Volume for Noise (0.1 - 0.5)
        noise = noise * random.uniform(0.1, 0.5)
    else:
        noise = np.zeros_like(speech)
        
    # D. Mix
    mix = speech + ambiguous + noise
    
    # Normalize
    max_amp = np.max(np.abs(mix))
    if max_amp > 0.9:
        scale = 0.9 / max_amp
        mix *= scale
        speech *= scale
        ambiguous *= scale
        noise *= scale

    # Save format: Float32
    sf.write(p_mix, mix, TARGET_SR)
    sf.write(p_speech, speech, TARGET_SR)
    sf.write(p_amb, ambiguous, TARGET_SR)
    sf.write(p_noise, noise, TARGET_SR)
    
    csv_rows.append([
        f"processed/final_train/mix/{filename}", 
        f"processed/final_train/speech/{filename}",
        f"processed/final_train/ambiguous/{filename}",
        f"processed/final_train/noise/{filename}"
    ])

# 3. Save Manifest
with open(os.path.join(DATA_DIR, "meta", "multitrack_manifest.csv"), 'w') as f:
    writer = csv.writer(f)
    writer.writerow(['mix_path', 'speech_path', 'ambiguous_path', 'noise_path'])
    writer.writerows(csv_rows)

print("✅ Dataset Generation Complete!")

