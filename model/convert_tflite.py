import onnx, os, sys, shutil, tensorflow as tf
from onnx_tf.backend import prepare

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)

ONNX_PATH   = "/mnt/d/AudioCleaner/audioscope/model/artifacts/model.onnx"
SAVED_DIR   = "/mnt/d/AudioCleaner/audioscope/model/artifacts/temp_tf_model"
TFLITE_PATH = "/mnt/d/AudioCleaner/audioscope/model/artifacts/model.tflite"

print("Loading ONNX ...")
onnx_model = onnx.load(ONNX_PATH)
tf_rep = prepare(onnx_model)

if os.path.exists(SAVED_DIR): shutil.rmtree(SAVED_DIR)
os.makedirs(SAVED_DIR)
tf_rep.export_graph(SAVED_DIR)

print("Converting to TFLite ...")
converter = tf.lite.TFLiteConverter.from_saved_model(SAVED_DIR)
converter.target_spec.supported_ops = [
    tf.lite.OpsSet.TFLITE_BUILTINS,
    tf.lite.OpsSet.SELECT_TF_OPS
]
converter.optimizations = [tf.lite.Optimize.DEFAULT]
tflite_model = converter.convert()

with open(TFLITE_PATH, "wb") as f: f.write(tflite_model)
print("🎉 Static-shape TFLite created")
shutil.rmtree(SAVED_DIR)
