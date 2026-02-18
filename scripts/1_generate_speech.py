import os
import torch
from TTS.api import TTS
from tqdm.auto import tqdm
import random
import glob

# --- SETUP ---
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Using device: {device}")
use_gpu = (device == "cuda")

output_clean_dir = "/mnt/d/AudioCleaner/audioscope/data/processed/final_train/clean"
os.makedirs(output_clean_dir, exist_ok=True)
print(f"✅ Clean speech files will be saved in: {output_clean_dir}")

# --- STEP 1: LOAD ASSETS (FROM LOCAL CACHE ONLY) ---
print("\n--> Loading TTS Model from your local cache...")
try:
    tts = TTS(model_name="tts_models/en/vctk/vits", gpu=use_gpu)
    speaker_ids = tts.speakers
    print("✅ TTS model loaded successfully.")
except Exception as e:
    print(f"❌ A critical error occurred while loading the cached TTS model: {e}")
    exit()

# --- STEP 2: USE A BUILT-IN, OFFLINE LIST OF SENTENCES ---
# This list is embedded in the script, so no download is needed.
sentences = [
    "The quick brown fox jumps over the lazy dog.", "Never underestimate the power of a good book.",
    "To be or not to be, that is the question.", "The sun always shines brightest after the rain.",
    "Technology has revolutionized the way we live and work.", "The journey of a thousand miles begins with a single step.",
    "Success is not final, failure is not fatal: it is the courage to continue that counts.",
    "In the middle of every difficulty lies opportunity.", "The only way to do great work is to love what you do.",
    "Artificial intelligence is shaping the future of humanity.", "The beauty of the natural world is unparalleled.",
    "A simple act of kindness can change someone's entire day.", "Learning a new language opens up a world of possibilities.",
    "The financial markets are showing signs of recovery.", "Climate change is one of the most pressing issues of our time.",
    "Regular exercise has numerous benefits for physical and mental health.", "The old library at the end of the street is a treasure trove of knowledge.",
    "She found the missing key under the welcome mat.", "The train is scheduled to arrive at platform nine.",
    "He baked a delicious chocolate cake for the birthday party.", "The night sky was filled with a million twinkling stars.",
    "Exploring new cultures can be a transformative experience.", "The company announced record profits this quarter.",
    "Honesty and integrity are the foundations of trust.", "The sound of the ocean waves is incredibly calming.",
    "A well-balanced diet is essential for a healthy lifestyle.", "The symphony performed a breathtaking rendition of the classic piece.",
    "He finally solved the puzzle that had stumped him for weeks.", "The small village was nestled in a picturesque valley.",
    "Innovation is the key to staying competitive in today's market.", "The museum's new exhibit features ancient artifacts.",
    "She wrote a heartfelt letter to her oldest friend.", "The government passed new legislation to protect the environment.",
    "The aroma of freshly brewed coffee filled the air.", "Volunteering in the community is a rewarding experience.",
    "The majestic eagle soared high above the mountains.", "He discovered a hidden talent for painting landscapes.",
    "The ancient castle stood as a testament to a bygone era.", "Building a strong team is crucial for any successful project.",
    "The detective carefully examined the clues at the crime scene.", "The first step towards solving a problem is acknowledging it.",
    "The laughter of children is a truly joyful sound.", "He felt a great sense of accomplishment after finishing the marathon.",
    "The storm passed, leaving a beautiful rainbow in its wake.", "Preserving historical landmarks is important for future generations.",
    "The chef prepared an exquisite meal with fresh, local ingredients.", "Critical thinking is a skill that can be developed over time.",
    "The old sailor told fascinating stories of his adventures at sea.", "The algorithm processes vast amounts of data in seconds.",
    "She dedicated her life to helping those in need.", "The quiet forest was a perfect place for contemplation."
] * 50 # Repeat this list 50 times to get 2500 total files.

print(f"✅ Using a built-in list of {len(sentences)} sentences.")

# --- STEP 3: GENERATE CLEAN SPEECH ---
print(f"\n➡️ Generating unique clean speech files...")

existing_files = glob.glob(os.path.join(output_clean_dir, "*.wav"))
start_index = len(existing_files)
if start_index > 0:
    print(f"✅ Found {start_index} existing files. Resuming generation from file #{start_index}.")

for i in tqdm(range(start_index, len(sentences)), desc="Generating Clean Speech", initial=start_index, total=len(sentences)):
    sentence = sentences[i]

    if len(sentence) > 250:
        continue

    file_path = os.path.join(output_clean_dir, f"{i}.wav")
    random_speaker = random.choice(speaker_ids)

    try:
        tts.tts_to_file(text=sentence, speaker=random_speaker, file_path=file_path)
    except Exception as e:
        print(f"❌ ERROR on sentence {i}: {e}. Skipping to next sentence.")
        continue

print("\n🎉🎉🎉 STEP 1 COMPLETE: All clean speech files have been generated! 🎉🎉🎉")
