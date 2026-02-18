import os
import pandas as pd
import soundfile as sf
from torch.utils.data import Dataset
import numpy as np
import torch
import torch.nn.functional as F
from .features import waveform_to_stft, magnitude_phase
import random # <-- THE FIX: Kimi was right, this was missing.

# --- Define a fixed crop size for our spectrograms ---
CROP_TIME_FRAMES = 256
FREQ_BINS = 257 # (N_FFT / 2 + 1) -> (512 / 2 + 1) = 257

class AudioDataset(Dataset):
    def __init__(self, csv_file, data_root_dir):
        self.manifest = pd.read_csv(csv_file)
        self.data_root_dir = data_root_dir

    def __len__(self):
        return len(self.manifest)

    def __getitem__(self, idx):
        # Define dummy tensors to return on any error
        dummy_mag = torch.zeros((FREQ_BINS, CROP_TIME_FRAMES), dtype=torch.float32)
        dummy_phase = torch.zeros((FREQ_BINS, CROP_TIME_FRAMES), dtype=torch.float32)

        try:
            noisy_path_relative = self.manifest.iloc[idx]['noisy_path']
            clean_path_relative = self.manifest.iloc[idx]['clean_path']

            noisy_path_full = os.path.join(self.data_root_dir, os.path.dirname(noisy_path_relative), os.path.basename(noisy_path_relative))
            clean_path_full = os.path.join(self.data_root_dir, os.path.dirname(clean_path_relative), os.path.basename(clean_path_relative))

            noisy_audio, _ = sf.read(noisy_path_full, dtype='float32')
            clean_audio, _ = sf.read(clean_path_full, dtype='float32')

            if len(noisy_audio) < 100 or len(clean_audio) < 100:
                return dummy_mag, dummy_phase, dummy_mag

            noisy_tensor = torch.tensor(noisy_audio)
            clean_tensor = torch.tensor(clean_audio)

            noisy_stft = waveform_to_stft(noisy_tensor)
            clean_stft = waveform_to_stft(clean_tensor)

            noisy_mag, noisy_phase = magnitude_phase(noisy_stft)
            clean_mag, _ = magnitude_phase(clean_stft)

            # --- Cropping and Padding Logic ---
            current_time_frames = noisy_mag.shape[1]

            if current_time_frames > CROP_TIME_FRAMES:
                # Crop: Pick a random start and cut out a chunk
                start_frame = random.randint(0, current_time_frames - CROP_TIME_FRAMES)
                noisy_mag = noisy_mag[:, start_frame : start_frame + CROP_TIME_FRAMES]
                noisy_phase = noisy_phase[:, start_frame : start_frame + CROP_TIME_FRAMES]
                clean_mag = clean_mag[:, start_frame : start_frame + CROP_TIME_FRAMES]

            elif current_time_frames < CROP_TIME_FRAMES:
                # Pad: Add zeros to the end to reach the crop size
                pad_len = CROP_TIME_FRAMES - current_time_frames
                noisy_mag = F.pad(noisy_mag, (0, pad_len), "constant", 0)
                noisy_phase = F.pad(noisy_phase, (0, pad_len), "constant", 0)
                clean_mag = F.pad(clean_mag, (0, pad_len), "constant", 0)

        except Exception as e:
            print(f"Error processing index {idx}: {e}")
            return dummy_mag, dummy_phase, dummy_mag

        return noisy_mag, noisy_phase, clean_mag
