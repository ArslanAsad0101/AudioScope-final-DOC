from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.memory import MemoryJobStore
from contextlib import asynccontextmanager
import shutil
import os
import tflite_runtime.interpreter as tflite
import numpy as np
import soundfile as sf
import librosa
import torch 
import torch.nn.functional as F
from tqdm.auto import tqdm
import sys
import time 
from pydantic import BaseModel, validator
from typing import List, Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
import datetime
from .auth import verify_password, get_password_hash, create_access_token, SECRET_KEY, ALGORITHM
from jose import JWTError, jwt

# --- Configuration ---
# NOTE: We are now in the NEW project structure
# Dynamically determine the project root (2 levels up from backend/server/main.py)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))

UPLOAD_DIRECTORY = os.path.join(PROJECT_ROOT, "backend", "temp_uploads")
ENHANCED_DIRECTORY = os.path.join(PROJECT_ROOT, "backend", "enhanced_audio")
MODEL_PATH = os.path.join(PROJECT_ROOT, "model", "artifacts", "model.tflite")
DATABASE_URL = "sqlite:///./audioscope.db"

# Audio Params
TARGET_SAMPLE_RATE = 16000
CROP_TIME_FRAMES = 256
DATA_RETENTION_MINUTES = 60
CLEANUP_JOB_INTERVAL_MINUTES = 10

# Ensure directories exist
os.makedirs(UPLOAD_DIRECTORY, exist_ok=True)
os.makedirs(ENHANCED_DIRECTORY, exist_ok=True)

# --- Database Setup ---
print(f"DEBUG: Database URL: {DATABASE_URL}")
print(f"DEBUG: Absolute DB Path: {os.path.abspath('audioscope.db')}")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    files = relationship("AudioFileDB", back_populates="owner")

class AudioFileDB(Base):
    __tablename__ = "audio_files"
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, unique=True, index=True)
    original_filename = Column(String)
    status = Column(String, default="uploaded") # uploaded, enhancing, completed, failed
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    file_size = Column(Integer)
    owner_id = Column(Integer, ForeignKey("users.id"))
    owner = relationship("User", back_populates="files")

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Auth Dependency ---
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            print("DEBUG: Auth Failed - No email in token")
            raise credentials_exception
    except JWTError as e:
        print(f"DEBUG: Auth Failed - JWT Error: {e}")
        raise credentials_exception
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        print(f"DEBUG: Auth Failed - User {email} not found in DB")
        raise credentials_exception
    print(f"DEBUG: User authenticated: {user.email}")
    return user

# --- Load The AI Model ---
print(f"Loading TFLite model from {MODEL_PATH}...")
try:
    interpreter = tflite.Interpreter(model_path=MODEL_PATH)
    interpreter.allocate_tensors()
    model_input_details = interpreter.get_input_details()
    model_output_details = interpreter.get_output_details()
    print("✅ Model loaded successfully.")
except Exception as e:
    print(f"⚠️ CRITICAL WARNING: Could not load model. Error: {e}")
    interpreter = None

# --- Helper Functions (In-lined for simplicity in fresh start) ---
def waveform_to_stft(waveform):
    return torch.stft(waveform, n_fft=512, hop_length=128, win_length=512, return_complex=True)

def magnitude_phase(stft):
    return torch.abs(stft), torch.angle(stft)

def magnitude_phase_to_stft(magnitude, phase):
    return magnitude * torch.exp(1j * phase)

def stft_to_waveform(stft, length=None):
    return torch.istft(stft, n_fft=512, hop_length=128, win_length=512, length=length)

# --- Privacy Janitor ---
def cleanup_old_files():
    print(f"--- RUNNING PRIVACY CLEANUP (Deleting files older than {DATA_RETENTION_MINUTES} mins) ---")
    now = time.time()
    deleted_count = 0
    
    # 1. Clean up physical files
    for directory in [UPLOAD_DIRECTORY, ENHANCED_DIRECTORY]:
        for filename in os.listdir(directory):
            file_path = os.path.join(directory, filename)
            try:
                file_time = os.path.getmtime(file_path)
                if (now - file_time) > (DATA_RETENTION_MINUTES * 60):
                    os.remove(file_path)
                    print(f"Deleted old file: {filename}")
                    deleted_count += 1
            except Exception as e:
                print(f"Error deleting file {file_path}: {e}")

    # 2. Clean up database records
    db = SessionLocal()
    try:
        cutoff_time = datetime.datetime.utcnow() - datetime.timedelta(minutes=DATA_RETENTION_MINUTES)
        old_records = db.query(AudioFileDB).filter(AudioFileDB.created_at < cutoff_time).all()
        for record in old_records:
            db.delete(record)
        db.commit()
        print(f"Deleted {len(old_records)} old database records.")
    except Exception as e:
        print(f"Error cleaning database: {e}")
    finally:
        db.close()

    print(f"--- Cleanup complete. Deleted {deleted_count} files. ---")

# --- Lifespan Manager ---
scheduler = AsyncIOScheduler()
scheduler.add_jobstore(MemoryJobStore())

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting scheduler...")
    scheduler.add_job(cleanup_old_files, 'interval', minutes=CLEANUP_JOB_INTERVAL_MINUTES)
    scheduler.start()
    print("Privacy cleanup scheduler started.")
    yield
    print("Shutting down scheduler...")
    scheduler.shutdown()

# --- Create the App ---
app = FastAPI(
    title="AudioScope AI API (Fresh Start)",
    description="The clean, refactored backend for AudioScope.",
    version="1.0.0",
    lifespan=lifespan 
)

# --- CORS Middleware (Required for Ngrok/Mobile) ---
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (Ngrok, Mobile, etc.)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Static Files (for enhanced audio playback) ---
app.mount("/static", StaticFiles(directory=ENHANCED_DIRECTORY), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIRECTORY), name="uploads")

# --- Pydantic Models ---
class AudioFileResponse(BaseModel):
    filename: str
    storage_filename: str # The actual filename on disk (e.g. 123.m4a)
    original_filename: str
    status: str
    created_at: datetime.datetime
    size_bytes: int

class UserCreate(BaseModel):
    email: str
    password: str

    @validator("email")
    def validate_email(cls, v):
        import re
        if not re.match(r"[^@]+@[^@]+\.[^@]+", v):
            raise ValueError("Invalid email format")
        
        allowed_domains = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "protonmail.com"}
        domain = v.split("@")[-1].lower()
        if domain not in allowed_domains:
            raise ValueError(f"Domain '{domain}' is not allowed. Please use Gmail, Yahoo, Outlook, etc.")
        return v

    @validator("password")
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        return v

class Token(BaseModel):
    access_token: str
    token_type: str

# --- API Endpoints ---
@app.get("/")
def read_root():
    return {"message": "AudioScope Backend is Online! 🚀"}

@app.post("/register", response_model=Token)
def register(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed_password = get_password_hash(user.password)
    new_user = User(email=user.email, hashed_password=hashed_password)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    access_token = create_access_token(data={"sub": new_user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/token", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/upload")
async def upload_audio(
    file: UploadFile = File(...), 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    timestamp = int(time.time())
    safe_filename = f"{timestamp}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIRECTORY, safe_filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        file_size = os.path.getsize(file_path)
        
        db_file = AudioFileDB(
            filename=safe_filename,
            original_filename=file.filename,
            status="uploaded",
            file_size=file_size,
            owner_id=current_user.id
        )
        db.add(db_file)
        db.commit()
        db.refresh(db_file)
        
    finally:
        file.file.close()
        
    return {"filename": safe_filename, "saved_path": file_path}

@app.post("/enhance/{filename}")
async def enhance_audio(
    filename: str, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Ensure user owns the file
    db_file = db.query(AudioFileDB).filter(AudioFileDB.filename == filename, AudioFileDB.owner_id == current_user.id).first()
    if not db_file:
        raise HTTPException(status_code=404, detail="File record not found or access denied.")

    noisy_file_path = os.path.join(UPLOAD_DIRECTORY, filename)
    if not os.path.exists(noisy_file_path):
        raise HTTPException(status_code=404, detail="Physical file not found.")

    if interpreter is None:
         raise HTTPException(status_code=503, detail="AI Model is not loaded.")

    try:
        db_file.status = "enhancing"
        db.commit()

        print(f"Loading noisy file: {noisy_file_path}")
        noisy_wav, _ = librosa.load(noisy_file_path, sr=TARGET_SAMPLE_RATE, mono=True)
        noisy_tensor = torch.tensor(noisy_wav, dtype=torch.float32)
        
        # Log Duration
        duration_sec = len(noisy_tensor) / TARGET_SAMPLE_RATE
        print(f"DEBUG: Loaded Audio Duration: {duration_sec:.2f} seconds ({len(noisy_tensor)} samples)")

        # --- Pre-processing: Robust Normalization ---
        # Use 99th percentile to ignore loud clicks/pops that crush the signal
        max_val = torch.quantile(torch.abs(noisy_tensor), 0.99)
        print(f"DEBUG: 99th Percentile Amplitude: {max_val:.4f}")
        
        if max_val > 0:
            # Scale so 99% of signal is within -1..1, clamp outliers
            scale_factor = 1.0 / max_val
            noisy_tensor = torch.clamp(noisy_tensor * scale_factor, -1.0, 1.0)
            print(f"DEBUG: Applied Robust Normalization (Scale Factor: {scale_factor:.2f})")
            
        original_length = len(noisy_tensor)
        
        print("Converting to spectrogram chunks...")
        noisy_stft = waveform_to_stft(noisy_tensor)
        noisy_mag, noisy_phase = magnitude_phase(noisy_stft)
        
        # Log-Spectral Normalization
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
        print(f"➡️  Processing {len(noisy_mag_chunks)} chunks...")
        
        for chunk in tqdm(noisy_mag_chunks, desc="Enhancing"):
            # chunk is (Freq, Time) -> (256, 256)
            # Model expects (Batch, Time, Freq, Channels) -> (1, 256, 256, 1)
            chunk_transposed = chunk.T # (256, 256)
            model_input = chunk_transposed[np.newaxis, :, :, np.newaxis].astype(np.float32)
            
            interpreter.set_tensor(model_input_details[0]['index'], model_input)
            interpreter.invoke()
            predicted_mag_chunk = interpreter.get_tensor(model_output_details[0]['index'])
            
            # Output is (1, 256, 256, 1) -> Squeeze to (256, 256) -> Transpose back to (256, 256)
            clean_mag_chunks.append(predicted_mag_chunk.squeeze().T)
            
        print("Reconstructing clean audio...")
        clean_mag_padded = torch.tensor(np.concatenate(clean_mag_chunks, axis=1))
        clean_mag_full = clean_mag_padded[:, :total_time_frames]
        
        # --- DEBUG: Analyze Model Performance ---
        input_mean = torch.mean(noisy_mag_unet)
        output_mean = torch.mean(clean_mag_full)
        diff_mean = torch.mean(torch.abs(noisy_mag_unet - clean_mag_full))
        print(f"DEBUG: Input Mean: {input_mean:.4f}, Output Mean: {output_mean:.4f}")
        print(f"DEBUG: Mean Absolute Difference: {diff_mean:.4f}")
        
        if diff_mean < 0.01:
             print("⚠️ WARNING: Model output is very similar to input (Identity Mapping?)")
        # ----------------------------------------
        
        # --- Post-Processing: Spectral Subtraction (Soft Gate) ---
        # Instead of a hard time-domain gate (which cuts words), we lower the noise floor.
        # This reduces hiss without causing "missing chunks".
        # INCREASED STRENGTH: 0.02 -> 0.15 to aggressively remove background noise
        # print("DEBUG: Applying Aggressive Spectral Subtraction (Floor Reduction)...")
        # clean_mag_full = torch.relu(clean_mag_full - 0.05)
        # ---------------------------------------------------------
        
        # Pad back to 257 bins
        clean_mag_full = F.pad(clean_mag_full, (0, 0, 0, 1), "constant", 0)
        
        # Inverse Log-Spectral Normalization
        clean_mag_full = torch.expm1(clean_mag_full)
        noisy_phase_full = noisy_phase_padded[:, :total_time_frames]
        
        clean_stft_reconstructed = magnitude_phase_to_stft(clean_mag_full, noisy_phase_full)
        clean_waveform = stft_to_waveform(clean_stft_reconstructed, length=original_length)
        clean_waveform_cpu = clean_waveform.cpu().numpy()
        
        # --- Post-Processing: Noise Gate ---
        # DISABLED: User reported missing chunks. 
        # The gate was cutting off quiet speech even at low thresholds.
        # GATE_THRESHOLD = 0.005 
        # mask = np.abs(clean_waveform_cpu) < GATE_THRESHOLD
        # gated_samples = np.sum(mask)
        # total_samples = len(clean_waveform_cpu)
        # print(f"DEBUG: Noise Gate applied. Silenced {gated_samples}/{total_samples} samples ({gated_samples/total_samples*100:.1f}%)")
        
        # clean_waveform_cpu[mask] = 0.0
        # -----------------------------------
        
        # Force .wav extension for output to avoid format errors with m4a
        base_name = os.path.splitext(filename)[0]
        output_filename = f"enhanced_{base_name}.wav"
        output_path = os.path.join(ENHANCED_DIRECTORY, output_filename)
        sf.write(output_path, clean_waveform_cpu, TARGET_SAMPLE_RATE)
        
        db_file.status = "completed"
        db.commit()
        
        print(f"✅ Enhanced file saved to: {output_path}")
        return {"filename": filename, "enhanced_filename": output_filename, "saved_path": output_path}
        
    except Exception as e:
        db_file.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Error during enhancement: {str(e)}")

@app.get("/history", response_model=List[AudioFileResponse])
async def get_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Only show files owned by the user
    files = db.query(AudioFileDB).filter(AudioFileDB.status == "completed", AudioFileDB.owner_id == current_user.id).order_by(AudioFileDB.created_at.desc()).all()
    response_files = []
    for f in files:
        # Look for the .wav enhanced file
        base_name = os.path.splitext(f.filename)[0]
        enhanced_filename = f"enhanced_{base_name}.wav"
        enhanced_path = os.path.join(ENHANCED_DIRECTORY, enhanced_filename)
        
        if os.path.exists(enhanced_path):
             response_files.append(AudioFileResponse(
                 filename=enhanced_filename,
                 storage_filename=f.filename, # Pass the original storage filename
                 original_filename=f.original_filename,
                 status=f.status,
                 created_at=f.created_at,
                 size_bytes=f.file_size
             ))
    return response_files
