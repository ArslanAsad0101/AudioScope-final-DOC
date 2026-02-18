import requests
import sys

BASE_URL = "http://127.0.0.1:8000"
TEST_EMAIL = "test_user@gmail.com"
TEST_PASSWORD = "securepassword123"

def test_auth():
    print(f"🔍 Testing Authentication on {BASE_URL}...\n")

    # 1. Register
    print("1️⃣  Registering new user...")
    try:
        reg_response = requests.post(f"{BASE_URL}/register", json={"email": TEST_EMAIL, "password": TEST_PASSWORD})
        if reg_response.status_code == 200:
            print("✅ Registration Successful!")
            print(f"   Response: {reg_response.json()}\n")
        elif reg_response.status_code == 400 and "already registered" in reg_response.text:
            print("ℹ️  User already registered (skipping registration).\n")
        else:
            print(f"❌ Registration Failed: {reg_response.text}")
            return
    except Exception as e:
        print(f"❌ Error connecting to server: {e}")
        print("   (Make sure the server is running!)\n")
        return

    # 2. Login
    print("2️⃣  Logging in...")
    try:
        login_data = {"username": TEST_EMAIL, "password": TEST_PASSWORD}
        login_response = requests.post(f"{BASE_URL}/token", data=login_data)
        
        if login_response.status_code == 200:
            token = login_response.json().get("access_token")
            print("✅ Login Successful!")
            print(f"   Token received: {token[:20]}... (truncated)")
            print("\n🎉 BACKEND AUTHENTICATION IS WORKING PERFECTLY!")
        else:
            print(f"❌ Login Failed: {login_response.text}")

    except Exception as e:
        print(f"❌ Error connecting to server: {e}")

if __name__ == "__main__":
    test_auth()
