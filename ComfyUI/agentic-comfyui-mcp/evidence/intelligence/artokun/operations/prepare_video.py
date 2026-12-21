import json
from pathlib import Path

p = Path(__file__).parent
prompt = {
    "1": {"class_type": "LoadImage", "inputs": {"image":"intel_artokun_hero.png"}},
    "2": {"class_type": "UNETLoader", "inputs": {"unet_name":"ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors","weight_dtype":"default"}},
    "3": {"class_type": "CLIPLoader", "inputs": {"clip_name":"gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors","type":"ltxv","device":"default"}},
    "4": {"class_type": "VAELoader", "inputs": {"vae_name":"ltx-2.5-video-vae-bf16.safetensors"}},
    "5": {"class_type": "VAELoader", "inputs": {"vae_name":"ltx-2.5-audio-vae-bf16.safetensors"}},
    "6": {"class_type": "CLIPTextEncode", "inputs": {"clip":["3",0],"text":(
        "An elegant editorial perfume product shot continues from the first frame. In one continuous shot, the camera "
        "makes a slow, subtle, clearly visible forward dolly toward the emerald glass perfume bottle. The bottle grows "
        "slightly larger in the frame and stays fully visible; the camera angle stays level. The same pear-shaped glass "
        "silhouette and sculpted brass leaf stopper remain perfectly still. The pale gray honed marble, cool morning light "
        "from the left window, and soft green shadow stay consistent. The set stays clean and unlettered throughout."
    )}},
    "7": {"class_type": "ConditioningZeroOut", "inputs":{"conditioning":["6",0]}},
    "8": {"class_type": "LTXVConditioning", "inputs":{"positive":["6",0],"negative":["7",0],"frame_rate":24}},
    "9": {"class_type": "LTXVImgToVideo", "inputs":{"positive":["8",0],"negative":["8",1],"vae":["4",0],"image":["1",0],
                                                   "width":256,"height":256,"length":17,"batch_size":1,"strength":1.0}},
    "10": {"class_type": "LTXVEmptyLatentAudio", "inputs":{"frames_number":17,"frame_rate":24,"batch_size":1,"audio_vae":["5",0]}},
    "11": {"class_type": "LTXVConcatAVLatent", "inputs":{"video_latent":["9",2],"audio_latent":["10",0]}},
    "12": {"class_type": "BasicGuider", "inputs":{"model":["2",0],"conditioning":["9",0]}},
    "13": {"class_type": "RandomNoise", "inputs":{"noise_seed":63102}},
    "14": {"class_type": "KSamplerSelect", "inputs":{"sampler_name":"euler"}},
    "15": {"class_type": "ManualSigmas", "inputs":{"sigmas":"1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"}},
    "16": {"class_type": "SamplerCustomAdvanced", "inputs":{"noise":["13",0],"guider":["12",0],"sampler":["14",0],"sigmas":["15",0],"latent_image":["11",0]}},
    "17": {"class_type": "LTXVSeparateAVLatent", "inputs":{"av_latent":["16",0]}},
    "18": {"class_type": "VAEDecode", "inputs":{"samples":["17",0],"vae":["4",0]}},
    "19": {"class_type": "CreateVideo", "inputs":{"images":["18",0],"fps":24}},
    "20": {"class_type": "SaveVideo", "inputs":{"video":["19",0],"filename_prefix":"intel/hero-motion","format":"mp4","format.codec":"h264"}},
}
titles = ["Load verified Hero", "LTX 2.5 distilled transformer", "Projected Gemma text encoder", "LTX video VAE", "LTX audio VAE",
          "Describe the push-in", "Zero negative conditioning", "Condition at 24 fps", "Anchor video to Hero",
          "Create matching audio latent", "Join video and audio latents", "Distilled guidance", "Fixed seed 63102",
          "Euler sampler", "Eight-step distilled schedule", "Denoise once", "Extract video latent", "Decode video frames",
          "Assemble video at 24 fps", "Save final MP4"]
for node, title in zip(prompt.values(), titles):
    node["_meta"] = {"title":title}

# Use compact modify for the final still-conditioned controls and save its result verbatim.
edits = [{"op":"connect","source_id":"1","output_index":0,"target_id":"9","input_name":"image"},
         {"op":"set_input","node_id":"13","input_name":"noise_seed","value":63102},
         {"op":"set_input","node_id":"20","input_name":"format","value":"mp4"},
         {"op":"set_input","node_id":"20","input_name":"format.codec","value":"h264"}]
del prompt["9"]["inputs"]["image"], prompt["13"]["inputs"]["noise_seed"]
del prompt["20"]["inputs"]["format"], prompt["20"]["inputs"]["format.codec"]
ops = [{"mode":"call_tool","name":"create_workflow","args":{"action":"modify","workflow":prompt,"operations":edits}}]
for name in ["UNETLoader","CLIPTextEncode","ConditioningZeroOut","VAEDecode"]:
    ops.append({"mode":"call_tool","name":"create_workflow","args":{"action":"node_info","node_type":name,"verbose":True}})
(p / "video-author.ops.json").write_text(json.dumps(ops,indent=2),encoding="utf-8")
