from pptx import Presentation
import os

# Inspect the OUTPUT file to see what was missed
PPTX_PATH = r"/mnt/d/AudioCleaner/AudioScope_OpenHouse.pptx"

def inspect_pptx():
    if not os.path.exists(PPTX_PATH):
        print(f"❌ File not found: {PPTX_PATH}")
        return

    prs = Presentation(PPTX_PATH)
    print(f"--- Inspecting: {os.path.basename(PPTX_PATH)} ---")
    
    slide = prs.slides[0]
    
    # Sort by position to make reading easier
    shapes = sorted(slide.shapes, key=lambda s: (s.top, s.left))
    
    for i, shape in enumerate(shapes):
        text = ""
        if shape.has_text_frame:
            text = shape.text.strip()
            # Print first 50 chars to identify content
            print(f"[Shape #{i}] Text: '{text[:50]}...'")
        else:
            print(f"[Shape #{i}] <No Text Frame>")

if __name__ == "__main__":
    inspect_pptx()
