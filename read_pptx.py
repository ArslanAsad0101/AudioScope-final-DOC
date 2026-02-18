from pptx import Presentation
import os

# Path to the PPTX file
PPTX_PATH = r"/mnt/d/AudioCleaner/Open House-Standee-Template-24x60.pptx"

def read_pptx(path):
    if not os.path.exists(path):
        print(f"❌ File not found: {path}")
        return

    try:
        prs = Presentation(path)
        print(f"--- Reading: {os.path.basename(path)} ---")
        
        for i, slide in enumerate(prs.slides):
            print(f"\n[Slide {i+1}]")
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    print(f"- {shape.text}")
                    
    except Exception as e:
        print(f"Error reading PPTX: {e}")

if __name__ == "__main__":
    read_pptx(PPTX_PATH)
