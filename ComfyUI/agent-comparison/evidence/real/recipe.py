"""Prepare the restricted Z-Image card and check three API prompts without calling a server."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path

here = Path(__file__).resolve().parent
scratch = here.parents[1] / "work" / "real-recipe"
script = scratch / "comfy_agent.py"
expected = "e632a57bb9f3654272cfc752efa4780c607a720786b74be01a0715da6bfd994b"
if hashlib.sha256(script.read_bytes()).hexdigest() != expected or (scratch / "comfy-agent.local.json").exists():
    raise SystemExit("Use the reviewed 5fcc7a3 script with no local config.")

graph = json.loads((here / "workflow.json").read_text(encoding="utf-8"))
graph["10"]["inputs"]["filename_prefix"] = "real_agent"
card = {"title": "Z-Image Turbo", "inputs": {
    "seed": {"set": "8.seed", "required": True, "help": "One integer seed for one image."}
}}
folder = scratch / "recipes" / "zimage"
folder.mkdir(parents=True, exist_ok=True)
(folder / "prompt.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")
(folder / "card.json").write_text(json.dumps(card, indent=2), encoding="utf-8")

for key in list(os.environ):
    if key.startswith("COMFY_"):
        del os.environ[key]
spec = importlib.util.spec_from_file_location("kit", script)
kit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit)

# Record queue requests locally. No HTTP, real model discovery, generation or result polling.
captured = []
def record(path, body=None):
    if path.startswith("/object_info/"):
        return {path.split("/")[-1]: {}}
    if path != "/prompt":
        raise RuntimeError(path)
    captured.append(body["prompt"])
    return {"prompt_id": str(len(captured))}

kit.comfy = record
kit.load_state = lambda: {"pending": [], "last": []}
kit.save_state = lambda state: None
recipe = kit.get_recipe("zimage")
for seed in range(47001, 47004):
    kit.queue_jobs(recipe, [("seed", seed)], count=1)
    graph["8"]["inputs"]["seed"] = seed
    if captured[-1] != graph or graph["7"]["inputs"]["batch_size"] != 1:
        raise RuntimeError(f"Graph mismatch for seed {seed}")
if len(captured) != 3:
    raise RuntimeError("Unexpected job count")
print("Prepared zimage. Three offline prompts matched the graph with prefix real_agent and sequential seed changes.")

