import os
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models
import librosa
import glob

# --- Configuration ---
TARGET_SAMPLE_RATE = 16000
N_FFT = 512
HOP_LENGTH = 128
CROP_TIME_FRAMES = 256
BATCH_SIZE = 16
EPOCHS = 20  # User Request: 20 Epochs
MODEL_SAVE_PATH = os.path.join("model", "artifacts", "model_v3.tflite")

# Paths (New Structure)
DATA_BASE = os.path.join("data", "processed", "final_train")
MIX_DIR = os.path.join(DATA_BASE, "mix")
SPEECH_DIR = os.path.join(DATA_BASE, "speech")
AMB_DIR = os.path.join(DATA_BASE, "ambiguous")
NOISE_DIR = os.path.join(DATA_BASE, "noise")

def load_and_preprocess(file_path):
    """Loads an audio file and splits it into chunks."""
    try:
        # Load audio (Fast loading with librosa)
        audio, _ = librosa.load(file_path, sr=TARGET_SAMPLE_RATE, mono=True)
        
        # STFT
        stft = librosa.stft(audio, n_fft=N_FFT, hop_length=HOP_LENGTH)
        magnitude = np.abs(stft)
        
        # Log-Spectral Normalization
        magnitude = np.log1p(magnitude)
        
        # Drop last frequency bin -> 256
        magnitude = magnitude[:-1, :]
        
        # Transpose to (Time, Freq)
        magnitude = magnitude.T 
        
        # Pad if short
        time_frames = magnitude.shape[0]
        pad_needed = (CROP_TIME_FRAMES - (time_frames % CROP_TIME_FRAMES)) % CROP_TIME_FRAMES
        if pad_needed > 0:
            magnitude = np.pad(magnitude, ((0, pad_needed), (0, 0)), mode='constant')
            
        # Split into chunks (Batch, 256, 256)
        num_chunks = magnitude.shape[0] // CROP_TIME_FRAMES
        chunks = np.array_split(magnitude, num_chunks, axis=0)
        
        # Add channel dim: (Batch, 256, 256, 1)
        # Filter out empty chunks
        valid_chunks = []
        for c in chunks:
            if c.shape[0] == CROP_TIME_FRAMES and c.shape[1] == 256:
                valid_chunks.append(c)
        
        if not valid_chunks: return np.zeros((0, CROP_TIME_FRAMES, 256, 1), dtype=np.float32)

        chunks = np.array(valid_chunks, dtype=np.float32)
        return chunks[..., np.newaxis]
        
    except Exception as e:
        print(f"Error processing {file_path}: {e}")
        return np.zeros((0, CROP_TIME_FRAMES, 256, 1), dtype=np.float32)

def data_generator():
    """Yields (Mix, Targets). Infinite Loop to prevent 'Out of Data' error."""
    mix_files = sorted(glob.glob(os.path.join(MIX_DIR, "*.wav")))
    
    while True: # Infinite loop for Keras generator
        indices = np.arange(len(mix_files))
        np.random.shuffle(indices)
        
        for idx in indices:
            filename = os.path.basename(mix_files[idx])
            
            p_mix = os.path.join(MIX_DIR, filename)
            p_speech = os.path.join(SPEECH_DIR, filename)
            p_amb = os.path.join(AMB_DIR, filename)
            p_noise = os.path.join(NOISE_DIR, filename)
            
            c_mix = load_and_preprocess(p_mix)
            c_speech = load_and_preprocess(p_speech)
            c_amb = load_and_preprocess(p_amb)
            c_noise = load_and_preprocess(p_noise)
            
            # Yield each chunk
            min_len = min(len(c_mix), len(c_speech))
            for i in range(min_len):
                yield (
                    c_mix[i], 
                    {
                        'speech_out': c_speech[i], 
                        'amb_out': c_amb[i], 
                        'noise_out': c_noise[i]
                    }
                )

def build_multitrack_unet(input_shape):
    inputs = layers.Input(shape=input_shape, name='mix_input')
    
    # --- Encoder (Shared) ---
    c1 = layers.Conv2D(32, (3, 3), activation='relu', padding='same')(inputs)
    c1 = layers.Conv2D(32, (3, 3), activation='relu', padding='same')(c1)
    p1 = layers.MaxPooling2D((2, 2))(c1)
    
    c2 = layers.Conv2D(64, (3, 3), activation='relu', padding='same')(p1)
    c2 = layers.Conv2D(64, (3, 3), activation='relu', padding='same')(c2)
    p2 = layers.MaxPooling2D((2, 2))(c2)
    
    c3 = layers.Conv2D(128, (3, 3), activation='relu', padding='same')(p2)
    c3 = layers.Conv2D(128, (3, 3), activation='relu', padding='same')(c3)
    p3 = layers.MaxPooling2D((2, 2))(c3)
    
    # Bottleneck
    b = layers.Conv2D(256, (3, 3), activation='relu', padding='same')(p3)
    b = layers.Conv2D(256, (3, 3), activation='relu', padding='same')(b)
    
    # --- Decoder (Shared Feature Processing) ---
    u3 = layers.UpSampling2D((2, 2))(b)
    u3 = layers.Concatenate()([u3, c3])
    d3 = layers.Conv2D(128, (3, 3), activation='relu', padding='same')(u3)
    
    u2 = layers.UpSampling2D((2, 2))(d3)
    u2 = layers.Concatenate()([u2, c2])
    d2 = layers.Conv2D(64, (3, 3), activation='relu', padding='same')(u2)
    
    u1 = layers.UpSampling2D((2, 2))(d2)
    u1 = layers.Concatenate()([u1, c1])
    d1 = layers.Conv2D(32, (3, 3), activation='relu', padding='same')(u1)
    
    # --- Multi-Head Output ---
    # Head 1: Speech
    speech = layers.Conv2D(32, (3,3), activation='relu', padding='same')(d1)
    speech_out = layers.Conv2D(1, (1, 1), activation='relu', name='speech_out')(speech)
    
    # Head 2: Ambiguous (Clapping, Siren)
    amb = layers.Conv2D(32, (3,3), activation='relu', padding='same')(d1)
    amb_out = layers.Conv2D(1, (1, 1), activation='relu', name='amb_out')(amb)
    
    # Head 3: Noise
    noise = layers.Conv2D(32, (3,3), activation='relu', padding='same')(d1)
    noise_out = layers.Conv2D(1, (1, 1), activation='relu', name='noise_out')(noise)
    
    model = models.Model(inputs=inputs, outputs=[speech_out, amb_out, noise_out])
    
    # Compile with weighted loss (Prioritize Speech)
    model.compile(
        optimizer='adam', 
        loss={'speech_out': 'mse', 'amb_out': 'mse', 'noise_out': 'mse'},
        loss_weights={'speech_out': 1.0, 'amb_out': 0.8, 'noise_out': 0.5} 
    )
    return model

def main():
    print("--- AudioScope Super-Model Trainer (Source Separation) ---")
    
    if not os.path.exists(MIX_DIR):
        print("❌ Dataset not found! Run generate_final_dataset.py first.")
        return

    # Dataset Pipeline
    dataset = tf.data.Dataset.from_generator(
        data_generator,
        output_signature=(
            tf.TensorSpec(shape=(CROP_TIME_FRAMES, 256, 1), dtype=tf.float32), # Input
            {
                'speech_out': tf.TensorSpec(shape=(CROP_TIME_FRAMES, 256, 1), dtype=tf.float32),
                'amb_out': tf.TensorSpec(shape=(CROP_TIME_FRAMES, 256, 1), dtype=tf.float32),
                'noise_out': tf.TensorSpec(shape=(CROP_TIME_FRAMES, 256, 1), dtype=tf.float32),
            }
        )
    )
    
    # Standard Pipeline
    dataset = dataset.batch(BATCH_SIZE).prefetch(tf.data.AUTOTUNE)
    
    model = build_multitrack_unet((CROP_TIME_FRAMES, 256, 1))
    model.summary()
    
    # Robust Steps Calculation
    mix_files = len(glob.glob(os.path.join(MIX_DIR, "*.wav")))
    # Estimate 3 chunks per file on avg (30s) -> 3 chunks of ~9s? No, chunks are small.
    # We use dynamic length, but let's set a fixed step size that is Guaranteed to be safe.
    # 5000 files * 3 chunks = 15000 chunks. 
    # Steps = 15000 / 16 (batch) ~= 937.
    # Let's be conservative to avoid "partial batch warnings" or just rely on the infinite gen.
    steps_per_epoch = 600 # Smaller steps, but we iterate longer.
    
    print(f"🚀 Training on {mix_files} files.")
    print(f"🚀 Epochs: {EPOCHS} | Steps per Epoch: {steps_per_epoch}")
    
    model.fit(dataset, epochs=EPOCHS, steps_per_epoch=steps_per_epoch)
    
    # Save as TFLite
    print("Saving TFLite model...")
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.target_spec.supported_ops = [
        tf.lite.OpsSet.TFLITE_BUILTINS, 
        tf.lite.OpsSet.SELECT_TF_OPS 
    ]
    tflite_model = converter.convert()
    
    with open(MODEL_SAVE_PATH, 'wb') as f:
        f.write(tflite_model)
        
    print(f"✅ Super Model saved to {MODEL_SAVE_PATH}")
    print("NOTE: The model now has 3 OUTPUTS. Update backend inference code!")

if __name__ == "__main__":
    main()
