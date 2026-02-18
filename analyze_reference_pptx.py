from pptx import Presentation
import os

# Path to the Reference File
REF_PATH = r"/mnt/d/AudioCleaner/prolabour-poster.pptx"

def analyze_ref():
    if not os.path.exists(REF_PATH):
        print(f"❌ File not found: {REF_PATH}")
        return

    prs = Presentation(REF_PATH)
    print(f"--- Analyzing Reference: {os.path.basename(REF_PATH)} ---")
    
    slide = prs.slides[0]
    
    # Sort shapes by position (Top-to-Bottom, Left-to-Right)
    shapes = sorted(slide.shapes, key=lambda s: (s.top, s.left))
    
    for i, shape in enumerate(shapes):
        text = ""
        if shape.has_text_frame:
            text = shape.text.strip()
            # Print first 100 chars to identify content type
            print(f"[Shape #{i}] Text: '{text[:100]}...'")
        else:
            print(f"[Shape #{i}] <No Text Frame>")

if __name__ == "__main__":
    analyze_ref()
