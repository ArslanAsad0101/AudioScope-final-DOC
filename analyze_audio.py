import librosa
import numpy as np
import os

# Paths to the latest files (Updated)
ORIGINAL_PATH = r"backend/temp_uploads/1766840599_recording_1766840577983.m4a"
ENHANCED_PATH = r"backend/enhanced_audio/enhanced_1766840599_recording_1766840577983.wav"

def analyze_file(path, label):
    print(f"--- Analyzing {label} ---")
    if not os.path.exists(path):
        print(f"❌ File not found: {path}")
        return None

    try:
        y, sr = librosa.load(path, sr=None)
        
        # RMS (Volume)
        rms = np.sqrt(np.mean(y**2))
        print(f"RMS (Volume): {rms:.4f}")
        
        # Silence Check (for Noise Gate verification)
        # Count exact zeros (gate output) or near-zeros
        silence_count = np.sum(np.abs(y) == 0)
        total_samples = len(y)
        silence_pct = (silence_count / total_samples) * 100
        print(f"Silence (Exact 0.0): {silence_pct:.2f}%")
        
        # Zero Crossing Rate
        zcr = np.mean(librosa.feature.zero_crossing_rate(y))
        print(f"Zero Crossing Rate: {zcr:.4f}")
        
        # Spectral Centroid (Brightness)
        centroid = np.mean(librosa.feature.spectral_centroid(y=y, sr=sr))
        print(f"Spectral Centroid: {centroid:.2f} Hz")
        
        return y
    except Exception as e:
        print(f"Error analyzing {path}: {e}")
        return None

def main():
    print("🔍 Audio Quality Analysis")
    
    y_orig = analyze_file(ORIGINAL_PATH, "Original")
    y_enh = analyze_file(ENHANCED_PATH, "Enhanced")
    
    if y_orig is not None and y_enh is not None:
        # Ensure same length for comparison
        min_len = min(len(y_orig), len(y_enh))
        y_orig = y_orig[:min_len]
        y_enh = y_enh[:min_len]
        
        # Estimate Noise (assuming noise is the difference)
        noise = y_orig - y_enh
        
        # Calculate SNR
        power_signal = np.mean(y_enh**2)
        power_noise = np.mean(noise**2)
        
        if power_noise > 0:
            snr = 10 * np.log10(power_signal / power_noise)
            print(f"\nEstimated SNR Improvement: {snr:.2f} dB")
        else:
            print("\nSNR: Infinite (Perfect Silence?)")

if __name__ == "__main__":
    main()
