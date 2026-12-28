"""Write down one recorded sentence with Parakeet. Used by the control panel. The microphone is never opened."""
import os
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
import onnx_asr
from onnx_asr.models.nemo import NemoConformerTdt
HERE=Path(__file__).resolve().parent
NemoConformerTdt._features_size=property(lambda self:128)      # As in parakeet_worker.py.
model=onnx_asr.load_model('nemo-parakeet-tdt-0.6b-v3',path=str(HERE/'speech-model'),quantization='int8',providers=['CPUExecutionProvider'])
text=model.recognize(str(HERE/'Phase8'/'Savannah.wav')).strip()
if not text:raise SystemExit('Parakeet heard nothing in the test recording.')
print(text)
