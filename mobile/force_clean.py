import shutil
import os

dirs_to_delete = ["build", ".dart_tool", "linux/flutter/ephemeral"]

print("🧹 Starting deep clean...")
for d in dirs_to_delete:
    if os.path.exists(d):
        try:
            shutil.rmtree(d)
            print(f"✅ Deleted: {d}")
        except Exception as e:
            print(f"❌ Failed to delete {d}: {e}")
    else:
        print(f"ℹ️  Not found (already clean): {d}")

print("✨ Clean complete. Now run 'flutter run'.")
