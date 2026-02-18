import requests
import os

BASE_URL = "http://127.0.0.1:8000"

def test_backend():
    print(f"Testing Backend at {BASE_URL}...")
    
    # 1. Test Root
    try:
        resp = requests.get(f"{BASE_URL}/")
        if resp.status_code == 200:
            print("✅ Root endpoint is UP.")
        else:
            print(f"❌ Root endpoint failed: {resp.status_code}")
            return
    except Exception as e:
        print(f"❌ Could not connect to backend: {e}")
        print("Make sure you are running the server with: uvicorn backend.server.main:app --reload")
        return

    # 2. Test Upload
    print("\nTesting Upload...")
    dummy_file = "test_audio.wav"
    with open(dummy_file, "w") as f:
        f.write("dummy audio content")
    
    try:
        with open(dummy_file, "rb") as f:
            files = {"file": (dummy_file, f, "audio/wav")}
            resp = requests.post(f"{BASE_URL}/upload", files=files)
            if resp.status_code == 200:
                data = resp.json()
                print(f"✅ Upload successful. Filename: {data['filename']}")
                uploaded_filename = data['filename']
            else:
                print(f"❌ Upload failed: {resp.text}")
                return
    finally:
        if os.path.exists(dummy_file):
            os.remove(dummy_file)

    # 3. Test History
    print("\nTesting History...")
    resp = requests.get(f"{BASE_URL}/history")
    if resp.status_code == 200:
        print(f"✅ History endpoint works. Found {len(resp.json())} files.")
    else:
        print(f"❌ History endpoint failed: {resp.status_code}")

    print("\n🎉 Backend Verification Complete!")

if __name__ == "__main__":
    test_backend()
