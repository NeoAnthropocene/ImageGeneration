import json
from pathlib import Path
p=Path(__file__).parent
names=["LTXAVTextEncoderLoader","CLIPLoader","VAELoader","LTXVImgToVideo","LTXVEmptyLatentAudio","LTXVConcatAVLatent","LTXVSeparateAVLatent","LTXVConditioning","LTXVPreprocess","RandomNoise","BasicGuider","SamplerCustomAdvanced","KSamplerSelect","ManualSigmas","CreateVideo","SaveVideo","LoadImage"]
ops=[{"mode":"call_tool","name":"create_workflow","args":{"action":"node_info","node_type":name,"verbose":True}} for name in names]
(p/"video-schema.ops.json").write_text(json.dumps(ops,indent=2),encoding="utf-8")
