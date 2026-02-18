import torch
import torch.optim as optim
from torch.utils.data import DataLoader, Subset
from torch.cuda.amp import autocast, GradScaler # For AMP
import torch.nn.functional as F # For the padding function
from tqdm.auto import tqdm
import os
import sys
import numpy as np # Import numpy

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)

# --- THIS IS THE FIX ---
# Use relative imports (dots) to find files inside the 'model' package
from .data.dataset import AudioDataset # Our dataset class
from .models.unet import UNet          # Our UNet model
from .losses import mse_loss           # Our loss function
# --- END FIX ---

# --- Configuration ---
DATA_ROOT_DIR = "/mnt/d/AudioCleaner/audioscope/data"
CSV_FILE = os.path.join(DATA_ROOT_DIR, "meta", "final_train.csv")
LEARNING_RATE = 1e-3
BATCH_SIZE = 1 # CRITICAL: Stays at 1 for 4GB GPU
NUM_EPOCHS = 30 
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
MAX_STEPS_TINY = 200

print(f"Using device: {DEVICE}")

# --- Custom Collate Function (for padding) ---
def pad_collate_fn(batch):
    max_len = max(item[0].shape[1] for item in batch)
    noisy_mags, noisy_phases, clean_mags = [], [], []
    
    for noisy_mag, noisy_phase, clean_mag in batch:
        pad_len = max_len - noisy_mag.shape[1]
        padded_nm = F.pad(noisy_mag, (0, pad_len), "constant", 0)
        padded_np = F.pad(noisy_phase, (0, pad_len), "constant", 0)
        padded_cm = F.pad(clean_mag, (0, pad_len), "constant", 0)
        noisy_mags.append(padded_nm)
        noisy_phases.append(padded_np)
        clean_mags.append(padded_cm)

    noisy_mags_batch = torch.stack(noisy_mags, dim=0)
    noisy_phases_batch = torch.stack(noisy_phases, dim=0)
    clean_mags_batch = torch.stack(clean_mags, dim=0)

    return noisy_mags_batch, noisy_phases_batch, clean_mags_batch

# --- Data Loading ---
print("Loading dataset...")
full_dataset = AudioDataset(csv_file=CSV_FILE, data_root_dir=DATA_ROOT_DIR)

is_tiny_run = '--max_steps' in " ".join(sys.argv)
if is_tiny_run:
    num_samples_needed = MAX_STEPS_TINY * BATCH_SIZE
    print(f"Running TINY training with {num_samples_needed} samples.")
    indices = list(range(num_samples_needed))
    train_dataset = Subset(full_dataset, indices)
else:
    print(f"Running FULL training on {len(full_dataset)} samples.")
    train_dataset = full_dataset

# --- MEMORY SAVING FIX ---
# Set num_workers=0 and pin_memory=False to save VRAM
train_loader = DataLoader(
    train_dataset, 
    batch_size=BATCH_SIZE, 
    shuffle=True, 
    num_workers=0, # Use 0 for safety
    pin_memory=False, # Turn off for safety
    collate_fn=pad_collate_fn
)
print("Dataset loaded.")

# --- Model, Loss, Optimizer ---
print("Initializing model...")
model = UNet(n_channels=1, n_classes=1).to(DEVICE)
criterion = mse_loss
optimizer = optim.Adam(model.parameters(), lr=LEARNING_RATE)
scaler = GradScaler() # For AMP
print("Model initialized.")

torch.cuda.empty_cache() # Clear any cached memory

# --- Training Loop ---
print(f"\nStarting training for {NUM_EPOCHS} epoch(s)...")
model.train() 

for epoch in range(NUM_EPOCHS):
    running_loss = 0.0
    progress_bar = tqdm(enumerate(train_loader), total=len(train_loader), desc=f"Epoch {epoch+1}/{NUM_EPOCHS}")
    
    for i, data in progress_bar:
        noisy_mag, noisy_phase, clean_mag = data
        noisy_mag = noisy_mag.to(DEVICE)
        clean_mag = clean_mag.to(DEVICE)

        optimizer.zero_grad(set_to_none=True) # Saves a bit more memory

        # Use Mixed Precision (AMP)
        with autocast():
            outputs = model(noisy_mag)
            loss = criterion(outputs, clean_mag)

        # AMP Scaler steps
        scaler.scale(loss).backward()
        scaler.step(optimizer)
        scaler.update()

        running_loss += loss.item()
        progress_bar.set_postfix({'loss': running_loss / (i + 1)})

        if is_tiny_run and i >= MAX_STEPS_TINY - 1:
             print(f"\nReached max steps ({MAX_STEPS_TINY}) for tiny run.")
             break

    avg_epoch_loss = running_loss / (i + 1)
    print(f"\nEpoch {epoch+1} finished. Average Loss: {avg_epoch_loss:.4f}")

print("\nTraining complete!")
