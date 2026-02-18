import os
import glob
import numpy as np
import soundfile as sf

ENHANCED_DIR = "backend/enhanced_audio"

def check_latest():
    files = sorted(glob.glob(os.path.join(ENHANCED_DIR, "speech_enhanced_*.wav")), key=os.path.getmtime)
    if not files:
        print("No files found.")
        return

    latest_speech = files[-1]
    base = latest_speech.replace("speech_enhanced_", "")
    
    p_speech = latest_speech
    p_amb = os.path.join(ENHANCED_DIR, f"ambiguous_enhanced_{base}")
    p_noise = os.path.join(ENHANCED_DIR, f"noise_enhanced_{base}")

    print(f"Checking Set: {base}")
    
    try:
        s, _ = sf.read(p_speech)
        a, _ = sf.read(p_amb)
        n, _ = sf.read(p_noise)
        
        diff_sa = np.mean(np.abs(s - a))
        diff_sn = np.mean(np.abs(s - n))
        
        print(f"Mean Diff (Speech vs Amb): {diff_sa:.6f}")
        print(f"Mean Diff (Speech vs Noise): {diff_sn:.6f}")
        
        if diff_sa < 0.0001 and diff_sn < 0.0001:
            print("❌ FAILURE: Tracks are identical (Model outputs same audio).")
        else:
            print("✅ SUCCESS: Tracks are distinct.")
            
    except Exception as e:
        print(f"Error reading files: {e}")

if __name__ == "__main__":
    check_latest()
