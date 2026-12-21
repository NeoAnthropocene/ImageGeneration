import json
from pathlib import Path

arm = Path(__file__).parent
receipt = json.loads((arm / "still-normalize.receipt.json").read_bytes())
summary, result = receipt["replies"][2]["result"]["content"]
assert "Stripped to 22 nodes" in summary["text"] and "warning" not in summary["text"]
prompt = json.loads(result["text"])
assert prompt["101"]["inputs"]["images"] == ["207", 0]
assert prompt["201"]["inputs"]["images"] == prompt["202"]["inputs"]["image"] == ["148", 0]
assert prompt["203"]["inputs"]["images"] == ["202", 0]
assert prompt["143"]["inputs"]["seed"] == prompt["212"]["inputs"]["seed"] == 63102
assert prompt["153"]["inputs"] == prompt["210"]["inputs"] == {"width":512,"height":512,"batch_size":1}
(arm / "still.prompt.json").write_text(json.dumps(prompt, indent=2) + "\n", encoding="utf-8")
ops = [{"mode":"call_tool","name":"create_workflow","args":{"action":"validate","workflow":prompt}}]
(arm / "still-validate.ops.json").write_text(json.dumps(ops, indent=2), encoding="utf-8")
