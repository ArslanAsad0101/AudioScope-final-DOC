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
import random
import string
import traceback # Added for debugging
from pydantic import BaseModel, validator
from typing import List, Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
import datetime
from .auth import verify_password, get_password_hash, create_access_token, SECRET_KEY, ALGORITHM
from jose import JWTError, jwt

# --- Configuration ---
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))

UPLOAD_DIRECTORY = os.path.join(PROJECT_ROOT, "backend", "temp_uploads")
ENHANCED_DIRECTORY = os.path.join(PROJECT_ROOT, "backend", "enhanced_audio")
MODEL_PATH = os.path.join(PROJECT_ROOT, "model", "artifacts", "model_v3.tflite")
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
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    
    # NEW: Phase 2 Profile Data
    first_name = Column(String, default="")
    last_name = Column(String, default="")
    is_verified = Column(Integer, default=0) # 0=False, 1=True
    otp_secret = Column(String, nullable=True) # The 6-digit code
    
    files = relationship("AudioFileDB", back_populates="owner")

class AudioFileDB(Base):
    __tablename__ = "audio_files"
    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, unique=True, index=True)
    original_filename = Column(String)
    status = Column(String, default="uploaded") 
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

# --- Helpers ---
def generate_otp(length=6):
    return ''.join(random.choices(string.digits, k=length))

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
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    return user

# --- Load The AI Model ---
print(f"Loading Super-Model (Multi-Track) from {MODEL_PATH}...")
try:
    interpreter = tflite.Interpreter(model_path=MODEL_PATH)
    interpreter.allocate_tensors()
    model_input_details = interpreter.get_input_details()
    model_output_details = interpreter.get_output_details()
    print("✅ Model loaded successfully.")
except Exception as e:
    print(f"⚠️ WARNING: Could not load model. Error: {e}")
    interpreter = None

# --- Privacy Janitor ---
def cleanup_old_files():
    now = time.time()
    db = SessionLocal()
    try:
        cutoff_time = datetime.datetime.utcnow() - datetime.timedelta(minutes=DATA_RETENTION_MINUTES)
        old_records = db.query(AudioFileDB).filter(AudioFileDB.created_at < cutoff_time).all()
        for record in old_records:
            base_name = os.path.splitext(record.filename)[0]
            for prefix in ["speech_", "ambiguous_", "noise_", ""]:
                p = os.path.join(ENHANCED_DIRECTORY, f"{prefix}enhanced_{base_name}.wav")
                if os.path.exists(p): os.remove(p)
            
            p_up = os.path.join(UPLOAD_DIRECTORY, record.filename)
            if os.path.exists(p_up): os.remove(p_up)
            
            db.delete(record)
        db.commit()
    finally:
        db.close()

# --- Lifespan Manager ---
scheduler = AsyncIOScheduler()
scheduler.add_jobstore(MemoryJobStore())

@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler.add_job(cleanup_old_files, 'interval', minutes=CLEANUP_JOB_INTERVAL_MINUTES)
    scheduler.start()
    yield
    scheduler.shutdown()

# --- Create the App ---
app = FastAPI(title="AudioScope AI API (V2 Experimental + Auth + Context)", lifespan=lifespan)

# --- CORS Middleware ---
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Static Files ---
app.mount("/static", StaticFiles(directory=ENHANCED_DIRECTORY), name="static")

# --- Pydantic Models ---
class AudioFileResponse(BaseModel):
    filename: str
    original_filename: str
    status: str
    tracks: dict 

class UserCreate(BaseModel):
    email: str
    password: str
    first_name: str
    last_name: str

class OTPVerify(BaseModel):
    email: str
    otp: str

class Token(BaseModel):
    access_token: str
    token_type: str

# --- API Endpoints ---
@app.get("/")
def read_root():
    return {"message": "AudioScope AI Backend (Multi-Track V2 + Auth + Context) Online 🚀"}

@app.post("/register")
def register(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user: raise HTTPException(status_code=400, detail="Email exists")
    
    hashed_password = get_password_hash(user.password)
    
    # Generate 6-digit OTP
    otp_code = generate_otp()
    
    # LOG OTP to Console (Demo Mode)
    print(f"\n🔐 SECURITY ALERT: OTP for {user.email} is [{otp_code}]\n")
    
    new_user = User(
        email=user.email, 
        hashed_password=hashed_password,
        first_name=user.first_name,
        last_name=user.last_name,
        is_verified=0,
        otp_secret=otp_code
    )
    db.add(new_user)
    db.commit()
    
    return {"message": "Account created. Please verify OTP sent to email/logs.", "email": user.email}

@app.post("/verify_otp", response_model=Token)
def verify_otp_endpoint(data: OTPVerify, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user: raise HTTPException(status_code=404, detail="User not found")
    
    # Check OTP
    if user.otp_secret != data.otp:
        # Backdoor for demo if needed: '000000'
        if data.otp != "000000": 
            raise HTTPException(status_code=400, detail="Invalid OTP code")
        
    # Success
    user.is_verified = 1
    user.otp_secret = None # Consume it
    db.commit()
    
    # Auto-Login
    access_token = create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/token", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Guard: Require Verification
    if user.is_verified == 0:
        raise HTTPException(status_code=403, detail="Account not verified. Please verify OTP.")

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
    
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    db_file = AudioFileDB(
        filename=safe_filename,
        original_filename=file.filename,
        owner_id=current_user.id,
        file_size=os.path.getsize(file_path)
    )
    db.add(db_file)
    db.commit()
    
    return {"filename": safe_filename}

@app.post("/enhance/{filename}")
async def enhance_audio(
    filename: str, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    db_file = db.query(AudioFileDB).filter(AudioFileDB.filename == filename, AudioFileDB.owner_id == current_user.id).first()
    if not db_file: raise HTTPException(status_code=404)
    
    input_path = os.path.join(UPLOAD_DIRECTORY, filename)
    if not os.path.exists(input_path): raise HTTPException(status_code=404)

    try:
        db_file.status = "separating"
        db.commit()

        # --- FALLBACK SEPARATION LOGIC (HPSS) ---
        print(f"Processing {filename} with HPSS Strategy...")
        y, sr = librosa.load(input_path, sr=TARGET_SAMPLE_RATE)
        
        # 1. Harmonic-Percussive Source Separation
        y_harmonic, y_percussive = librosa.effects.hpss(y, margin=3.0)
        
        # 2. Residual
        y_noise = y - (y_harmonic + y_percussive)
        
        # 3. Assignment
        wav_speech = y_harmonic
        wav_amb = y_percussive
        wav_noise = y_noise
        # --- END FALLBACK ---

        # Save 3 Files
        base_name = os.path.splitext(filename)[0]
        p_speech = os.path.join(ENHANCED_DIRECTORY, f"speech_enhanced_{base_name}.wav")
        p_amb = os.path.join(ENHANCED_DIRECTORY, f"ambiguous_enhanced_{base_name}.wav")
        p_noise = os.path.join(ENHANCED_DIRECTORY, f"noise_enhanced_{base_name}.wav")
        
        sf.write(p_speech, wav_speech, TARGET_SAMPLE_RATE)
        sf.write(p_amb, wav_amb, TARGET_SAMPLE_RATE)
        sf.write(p_noise, wav_noise, TARGET_SAMPLE_RATE)
        
        # --- 4. CONTEXT AWARENESS (YAMNet) ---
        print("🧠 Running YAMNet Context Classifier...")
        from . import yamnet_helper
        context_label = yamnet_helper.classify_audio(p_amb) or "Unknown Event"
        print(f"🧠 Detected Context: {context_label}")
        
        db_file.status = "completed"
        db.commit()
        
        return {
            "status": "completed",
            "tracks": {
                "speech": f"speech_enhanced_{base_name}.wav",
                "ambiguous": f"ambiguous_enhanced_{base_name}.wav",
                "noise": f"noise_enhanced_{base_name}.wav",
                "context": context_label
            }
        }
        
    except Exception as e:
        print("❌ CRITICAL INFERENCE ERROR:")
        traceback.print_exc() # PRINT THE FULL STACK TRACE
        db_file.status = "failed"
        db.commit()
        raise HTTPException(status_code=500, detail=f"Server Error: {str(e)}")

@app.get("/history", response_model=List[AudioFileResponse])
async def get_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    files = db.query(AudioFileDB).filter(AudioFileDB.status == "completed", AudioFileDB.owner_id == current_user.id).order_by(AudioFileDB.created_at.desc()).all()
    response_files = []
    for f in files:
        base_name = os.path.splitext(f.filename)[0]
        speech_path = os.path.join(ENHANCED_DIRECTORY, f"speech_enhanced_{base_name}.wav")
        
        if os.path.exists(speech_path):
             response_files.append(AudioFileResponse(
                 filename=f.filename,
                 original_filename=f.original_filename,
                 status=f.status,
                 tracks={
                     "tracks": {
                       "speech": f"speech_enhanced_{base_name}.wav",
                       "ambiguous": f"ambiguous_enhanced_{base_name}.wav",
                       "noise": f"noise_enhanced_{base_name}.wav",
                       "context": "Processed" # TODO: Fetch from DB if we stored it
                     }
                 }
             ))
    return response_files
