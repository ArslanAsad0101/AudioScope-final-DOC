import os
# FORCE CPU: Avoids CUDA JIT errors on misconfigured Linux environments
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'

import tensorflow as tf
import tensorflow_hub as hub
import numpy as np
import csv
import io
import librosa

# Load YAMNet from TensorFlow Hub
# Note: This requires internet access on first run to download the model cache.
YAMNET_MODEL_HANDLE = 'https://tfhub.dev/google/yamnet/1'
_model = None
_class_names = None

def load_yamnet_model():
    global _model, _class_names
    if _model is not None:
        return _model

    print("🧠 Loading YAMNet Context Model...")
    _model = hub.load(YAMNET_MODEL_HANDLE)
    
    # Load Class Map using ABSOLUTE PATH
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(current_dir, "..", ".."))
    class_map_path = os.path.join(project_root, "model", "artifacts", "yamnet_class_map.csv")
    
    _class_names = []
    
    # Read CSV
    try:
        print(f"📂 Reading Class Map form: {class_map_path}")
        with open(class_map_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader) # Skip header
            for row in reader:
                _class_names.append(row[2]) # Display Name
        print(f"✅ YAMNet Loaded with {len(_class_names)} classes.")
    except Exception as e:
        print(f"⚠️ Error loading YAMNet Class Map: {e}")
        # Fallback: We won't have names, just indices
        
    return _model

def classify_audio(audio_path, threshold=0.3):
    """
    Returns the top detected event in the audio file.
    """
    model = load_yamnet_model()
    if not model: return None

    # 1. Load Audio (YAMNet expects 16kHz Mono)
    wav_data, sr = librosa.load(audio_path, sr=16000, mono=True)
    
    # 2. Normalize -1.0 to 1.0 (Librosa does this, but good to be sure)
    waveform = wav_data.astype(np.float32)

    # 3. Predict
    # YAMNet returns (scores, embeddings, spectrogram)
    # scores shape: (N, 521) where N is number of 0.48s chunks
    scores, embeddings, spectrogram = model(waveform)
    
    # 4. Average scores across all chunks
    # (We want the *overall* context of the file)
    mean_scores = np.mean(scores, axis=0)
    
    # 5. Get Top Class
    top_class_index = np.argmax(mean_scores)
    top_score = mean_scores[top_class_index]
    
    if top_score < threshold:
        return None # Unsure
        
    if _class_names:
        label = _class_names[top_class_index]
        return f"{label} ({int(top_score*100)}%)"
    
    return f"Class {top_class_index}"
