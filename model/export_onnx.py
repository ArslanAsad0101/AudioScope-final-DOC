import torch, os, sys
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)
from model.models.unet import UNet

CHECKPOINT = "/mnt/d/AudioCleaner/audioscope/model/checkpoints/best.pth"
ONNX_OUT   = "/mnt/d/AudioCleaner/audioscope/model/artifacts/model.onnx"

model = UNet(1,1).cpu()
model.load_state_dict(torch.load(CHECKPOINT, map_location="cpu")["model_state_dict"])
model.eval()

dummy = torch.randn(1, 1, 257, 256)          # exact tracer shape
torch.onnx.export(model, dummy, ONNX_OUT,
                  input_names=["input_spectrogram"],
                  output_names=["output_spectrogram"],
                  opset_version=11)
print("🎉 Static-shape ONNX exported")
