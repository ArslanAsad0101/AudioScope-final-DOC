import os
from huggingface_hub import hf_hub_download

# This script will save files to D:\AudioCleaner\audioscope\data
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
save_directory = os.path.join(project_root, "data")
os.makedirs(save_directory, exist_ok=True)
print(f"Files will be saved to: {save_directory}\n")

# --- File 1: VCTK Corpus ---
print("--> Starting download for VCTK-Corpus.tar.gz (~4.1 GB)...")
try:
    hf_hub_download(
        repo_id="datasets/open-speech-dataset/VCTK-Corpus",
        filename="VCTK-Corpus.tar.gz",
        repo_type="dataset",
        local_dir=save_directory,
        local_dir_use_symlinks=False,
        resume_download=True
    )
    print("✅ VCTK-Corpus.tar.gz downloaded successfully!\n")
except Exception as e:
    print(f"❌ ERROR downloading VCTK: {e}")

# --- File 2: MUSAN Corpus ---
print("--> Starting download for musan.tar.gz (~1.2 GB)...")
try:
    hf_hub_download(
        repo_id="datasets/open-speech-dataset/MUSAN",
        filename="musan.tar.gz",
        repo_type="dataset",
        local_dir=save_directory,
        local_dir_use_symlinks=False,
        resume_download=True
    )
    print("✅ musan.tar.gz downloaded successfully!\n")
except Exception as e:
    print(f"❌ ERROR downloading MUSAN: {e}")

print("🎉 All downloads complete!")
import os
from huggingface_hub import hf_hub_download

# This script will save files to D:\AudioCleaner\audioscope\data
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
save_directory = os.path.join(project_root, "data")
os.makedirs(save_directory, exist_ok=True)
print(f"Files will be saved to: {save_directory}\n")

# --- File 1: VCTK Corpus ---
print("--> Starting download for VCTK-Corpus.tar.gz (~4.1 GB)...")
try:
    hf_hub_download(
        repo_id="open-speech-dataset/VCTK-Corpus", # CORRECTED NAME
        filename="VCTK-Corpus.tar.gz",
        repo_type="dataset",
        local_dir=save_directory,
        local_dir_use_symlinks=False,
        resume_download=True
    )
    print("✅ VCTK-Corpus.tar.gz downloaded successfully!\n")
except Exception as e:
    print(f"❌ ERROR downloading VCTK: {e}")


# --- File 2: MUSAN Corpus ---
print("--> Starting download for musan.tar.gz (~1.2 GB)...")
try:
    hf_hub_download(
        repo_id="open-speech-dataset/MUSAN", # CORRECTED NAME
        filename="musan.tar.gz",
        repo_type="dataset",
        local_dir=save_directory,
        local_dir_use_symlinks=False,
        resume_download=True
    )
    print("✅ musan.tar.gz downloaded successfully!\n")
except Exception as e:
    print(f"❌ ERROR downloading MUSAN: {e}")

print("🎉 All downloads complete!")
