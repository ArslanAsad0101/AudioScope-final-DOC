import datasets
from TTS.api import TTS
import torch

print("--> Starting asset download. This may take a while but only needs to run once.")

# Determine if a GPU is available
device = "cuda" if torch.cuda.is_available() else "cpu"
use_gpu = (device == "cuda")

try:
    print("\n[1/3] Downloading sentence dataset...")
    # The 'timeout' argument is removed as it was causing the error.
    datasets.load_dataset("cnn_dailymail", "3.0.0", split="train", streaming=True).take(1)
    print("✅ Sentence dataset is ready.")

    print("\n[2/3] Downloading multi-speaker TTS model...")
    TTS(model_name="tts_models/en/vctk/vits", gpu=use_gpu)
    print("✅ Multi-speaker TTS model is ready.")

    print("\n[3/3] Downloading real-world noise dataset...")
    # The 'timeout' argument is removed here as well.
    datasets.load_dataset("google/musan", "noise", split="train")
    print("✅ Noise dataset is ready.")

    print("\n🎉🎉🎉 All required assets have been successfully downloaded! 🎉🎉🎉")

except Exception as e:
    print(f"\n❌ An error occurred during download: {e}")
    print("Please check your internet connection and try running the script again.")
