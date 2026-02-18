import os
import numpy as np
import tflite_runtime.interpreter as tflite
import librosa
import soundfile as sf
import torch
import torch.nn.functional as F

# --- Constants matching main.py ---
MODEL_PATH = os.path.join("model", "artifacts", "model_v2.tflite")
TARGET_SAMPLE_RATE = 16000
CROP_TIME_FRAMES = 256

def waveform_to_stft(waveform):
    return torch.stft(waveform, n_fft=512, hop_length=128, win_length=512, return_complex=True)

def magnitude_phase(stft):
    return torch.abs(stft), torch.angle(stft)

def magnitude_phase_to_stft(magnitude, phase):
    return magnitude * torch.exp(1j * phase)

def stft_to_waveform(stft, length=None):
    return torch.istft(stft, n_fft=512, hop_length=128, win_length=512, length=length)

def calculate_snr(clean, noisy):
    # Simple SNR calculation
    noise = noisy - clean
    power_clean = np.mean(clean ** 2)
    power_noise = np.mean(noise ** 2)
    if power_noise == 0: return float('inf')
    return 10 * np.log10(power_clean / power_noise)

def main():
    print(f"Testing model at: {MODEL_PATH}")
    
    if not os.path.exists(MODEL_PATH):
        print("❌ Model file not found!")
        return

    # 1. Load Model
    try:
        interpreter = tflite.Interpreter(model_path=MODEL_PATH)
        interpreter.allocate_tensors()
        input_details = interpreter.get_input_details()
        output_details = interpreter.get_output_details()
        print("✅ Model loaded.")
    except Exception as e:
        print(f"❌ Failed to load model: {e}")
        return

    # 2. Generate Synthetic Data (Sine wave + Noise)
    duration = 2.0
    t = np.linspace(0, duration, int(TARGET_SAMPLE_RATE * duration), endpoint=False)
    clean_signal = 0.5 * np.sin(2 * np.pi * 440 * t) # 440Hz tone
    noise = 0.2 * np.random.normal(size=len(t))
    noisy_signal = clean_signal + noise
    
    # Save for reference
    sf.write("test_noisy.wav", noisy_signal, TARGET_SAMPLE_RATE)
    print("Generated test_noisy.wav")

    # 3. Run Inference (Logic from main.py)
    noisy_tensor = torch.tensor(noisy_signal, dtype=torch.float32)
    original_length = len(noisy_tensor)
    
    noisy_stft = waveform_to_stft(noisy_tensor)
    noisy_stft = waveform_to_stft(noisy_tensor)
    noisy_mag, noisy_phase = magnitude_phase(noisy_stft)
    
    # Log-Spectral Normalization (Match Training)
    noisy_mag = torch.log1p(noisy_mag)
    
    # Drop last bin for U-Net (257 -> 256)
    noisy_mag_unet = noisy_mag[:-1, :]
    
    total_time_frames = noisy_mag_unet.shape[1]
    pad_needed = (CROP_TIME_FRAMES - (total_time_frames % CROP_TIME_FRAMES)) % CROP_TIME_FRAMES
    noisy_mag_padded = F.pad(noisy_mag_unet, (0, pad_needed), "constant", 0)
    noisy_phase_padded = F.pad(noisy_phase, (0, pad_needed), "constant", 0)
    
    noisy_mag_padded_np = noisy_mag_padded.permute(0, 1).numpy()
    noisy_mag_chunks = np.array_split(noisy_mag_padded_np, noisy_mag_padded_np.shape[1] // CROP_TIME_FRAMES, axis=1)
    
    clean_mag_chunks = []
    print("Running inference...")
    
    for chunk in noisy_mag_chunks:
        # chunk is (Freq, Time) -> (256, 256)
        # Model expects (Batch, Time, Freq, Channels) -> (1, 256, 256, 1)
        chunk_transposed = chunk.T # (256, 256)
        model_input = chunk_transposed[np.newaxis, :, :, np.newaxis].astype(np.float32)
        
        interpreter.set_tensor(input_details[0]['index'], model_input)
        interpreter.invoke()
        predicted_mag_chunk = interpreter.get_tensor(output_details[0]['index'])
        
        # Output is (1, 256, 256, 1) -> Squeeze to (256, 256) -> Transpose back to (256, 256)
        clean_mag_chunks.append(predicted_mag_chunk.squeeze().T)

    clean_mag_padded = torch.tensor(np.concatenate(clean_mag_chunks, axis=1))
    clean_mag_full = clean_mag_padded[:, :total_time_frames]
    
    # Pad back to 257 bins
    clean_mag_full = F.pad(clean_mag_full, (0, 0, 0, 1), "constant", 0)
    
    # Inverse Log-Spectral Normalization
    clean_mag_full = torch.expm1(clean_mag_full)
    
    noisy_phase_full = noisy_phase_padded[:, :total_time_frames]
    
    clean_stft_reconstructed = magnitude_phase_to_stft(clean_mag_full, noisy_phase_full)
    clean_waveform = stft_to_waveform(clean_stft_reconstructed, length=original_length)
    enhanced_signal = clean_waveform.numpy()
    
    sf.write("test_enhanced.wav", enhanced_signal, TARGET_SAMPLE_RATE)
    print("Generated test_enhanced.wav")

    # 4. Compare Stats
    # Note: We can't easily calc true SNR improvement without the ground truth "clean" signal matching perfectly in phase/amplitude after STFT
    # But we can check if the noise floor dropped.
    
    print(f"Noisy RMS: {np.sqrt(np.mean(noisy_signal**2)):.4f}")
    print(f"Enhanced RMS: {np.sqrt(np.mean(enhanced_signal**2)):.4f}")
    
    # Simple check: Did we reduce volume? (Noise reduction usually reduces total energy)
    reduction = np.mean(noisy_signal**2) - np.mean(enhanced_signal**2)
    print(f"Energy Reduction: {reduction:.4f}")
    
    if reduction > 0:
        print("✅ The model reduced the signal energy (likely removed noise).")
    else:
        print("⚠️ The model did NOT reduce energy (might not be working).")

if __name__ == "__main__":
    main()
