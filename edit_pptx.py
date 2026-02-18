from pptx import Presentation
import os

PPTX_PATH = r"/mnt/d/AudioCleaner/Open House-Standee-Template-24x60.pptx"
OUTPUT_PATH = r"/mnt/d/AudioCleaner/AudioScope_OpenHouse_Complete.pptx"

# User Data
TITLE = "AudioScope: Advanced Speech Isolation and Enhancement with Privacy-First Machine Learning"
TEAM = "Daniyal Yousaf (L1F21BSCS0447)\nArslan Asad (L1S22BSCS0101)\nAhmed Javed (L1F21BSCS0472)\nGroup ID: S25BS038"
SUPERVISOR = "Project Advisor\nEngr. Sajid Saleem"
ABSTRACT = "AudioScope is a machine learning-based application designed to isolate human speech in noisy environments while ensuring user privacy. It tackles the issue of unclear communication caused by background noise in everyday and professional settings. The project uses tools like Jupyter Notebook, Visual Studio Code, Postman, and Docker. By focusing on real-time audio clarity and secure data processing, AudioScope stands as an intelligent and privacy-first solution for speech enhancement. The product is a deployable software system that improves voice clarity and is suitable for business, public, and general use."

METHODS = """- U-Net Convolutional Autoencoder for Noise Reduction
- Spectral Subtraction for Post-Processing
- Tech Stack: Python (FastAPI), Flutter (Mobile), TensorFlow/TFLite
- Hybrid Dataset: Synthetic Speech + Real-World Noise (MUSAN)"""

RESULTS = """- Significant improvement in Signal-to-Noise Ratio (SNR).
- Real-time processing capability on mobile devices.
- Effective suppression of non-stationary noise (traffic, rain)."""

CONCLUSION = """AudioScope successfully demonstrates that privacy-focused AI can effectively enhance speech clarity. It provides a deployable, secure solution for business and general use, ensuring clear communication in any environment."""

def edit_pptx():
    if not os.path.exists(PPTX_PATH):
        print(f"❌ Template not found: {PPTX_PATH}")
        return

    prs = Presentation(PPTX_PATH)
    print("Opened Presentation...")
    
    # We assume it's a single slide poster
    slide = prs.slides[0]
    
    # Sort shapes by position (Top-to-Bottom, Left-to-Right)
    # This matches the indices found in inspect_pptx_detailed.py
    shapes = sorted(slide.shapes, key=lambda s: (s.top, s.left))
    
    # --- Targeted Updates based on Inspection ---
    
    # Shape #0: Title & Names (Usually combined in the header area)
    # We'll append names if they aren't there, or replace if it's the title box
    if len(shapes) > 0:
        text = shapes[0].text
        if "Project Title" in text or "AudioScope" in text:
            shapes[0].text = TITLE + "\n\n" + TEAM + "\n" + SUPERVISOR
            print("✅ Updated Title/Header (Shape #0)")

    # Shape #2: "Pno" -> Group ID
    if len(shapes) > 2:
        shapes[2].text = "Group ID: S25BS038"
        print("✅ Updated Group ID (Shape #2)")

    # Shape #4: Abstract Placeholder ("Click here to insert...")
    if len(shapes) > 4:
        shapes[4].text = ABSTRACT
        print("✅ Updated Abstract (Shape #4)")

    # Shape #6: Introduction (User provided Abstract/Intro combined)
    if len(shapes) > 6:
        shapes[6].text = ABSTRACT
        print("✅ Updated Introduction (Shape #6)")

    # Shape #8: Methods
    if len(shapes) > 8:
        shapes[8].text = METHODS
        print("✅ Updated Methods (Shape #8)")

    # Shape #10: Figure 1 Caption
    if len(shapes) > 10:
        shapes[10].text = "Figure 1. AudioScope System Architecture"
        print("✅ Updated Figure 1 Caption (Shape #10)")

    # Shape #14: Figure 2 Caption
    if len(shapes) > 14:
        shapes[14].text = "Figure 2. Noise Reduction Spectrogram (Before vs After)"
        print("✅ Updated Figure 2 Caption (Shape #14)")

    # Shape #17: Results
    if len(shapes) > 17:
        shapes[17].text = RESULTS
        print("✅ Updated Results (Shape #17)")

    # Shape #19: Conclusion
    if len(shapes) > 19:
        shapes[19].text = CONCLUSION
        print("✅ Updated Conclusion (Shape #19)")
        
    # Shape #21: Table 1 Caption
    if len(shapes) > 21:
        shapes[21].text = "Table 1. Performance Metrics (SNR & RTF)"
        print("✅ Updated Table 1 Caption (Shape #21)")

    # Shape #23: References (Was empty)
    if len(shapes) > 23:
        shapes[23].text = "1. Ronneberger et al., U-Net: Convolutional Networks for Biomedical Image Segmentation\n2. McFee et al., librosa: Audio and Music Analysis in Python\n3. Google MUSAN Dataset\n4. TensorFlow Lite Documentation"
        print("✅ Updated References (Shape #23)")

    # Fallback: Check for any remaining "Lorem ipsum" or "Click here"
    for i, shape in enumerate(shapes):
        if shape.has_text_frame:
            text = shape.text
            if "Lorem ipsum" in text or "Click here" in text or "Odio ut" in text:
                print(f"⚠️ Found leftover Placeholder in Shape #{i}. Filling it.")
                shape.text = "Additional Project Details: The system uses a client-server architecture with secure JWT authentication."

    prs.save(OUTPUT_PATH)
    print(f"✅ Saved to {OUTPUT_PATH}")

if __name__ == "__main__":
    edit_pptx()
