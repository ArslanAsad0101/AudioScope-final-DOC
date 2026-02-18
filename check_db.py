import sqlite3
import os

DB_PATH = "audioscope.db"

def check_db():
    if not os.path.exists(DB_PATH):
        print(f"❌ Database file not found at: {os.path.abspath(DB_PATH)}")
        return

    print(f"📂 Database found at: {os.path.abspath(DB_PATH)}\n")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        print("--- 👥 Registered Users ---")
        cursor.execute("SELECT id, email, hashed_password FROM users")
        users = cursor.fetchall()
        
        if not users:
            print("No users found.")
        else:
            print(f"{'ID':<5} {'Email':<30} {'Hashed Password (Truncated)'}")
            print("-" * 60)
            for user in users:
                uid, email, pwd = user
                print(f"{uid:<5} {email:<30} {pwd[:20]}...")
                
        print("\n--- 🎵 Audio Files ---")
        cursor.execute("SELECT id, filename, status, owner_id FROM audio_files")
        files = cursor.fetchall()
        
        if not files:
            print("No audio files found.")
        else:
            print(f"{'ID':<5} {'Filename':<30} {'Status':<15} {'Owner ID'}")
            print("-" * 65)
            for f in files:
                fid, fname, status, oid = f
                print(f"{fid:<5} {fname[:28]:<30} {status:<15} {oid}")

    except Exception as e:
        print(f"❌ Error reading database: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    check_db()
