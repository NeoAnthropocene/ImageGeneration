import json
from pathlib import Path
p=Path(__file__).parent
read=lambda name: json.loads((p/name).read_bytes())
source=read("video.prompt.json")
receipt=read("video-validate.receipt.json")
summary,result=receipt["replies"][-1]["result"]["content"]
assert "Stripped to 20 nodes" in summary["text"] and "warning" not in summary["text"]
prompt=json.loads(result["text"])
assert {k:v for k,v in source.items() if k not in ("19","20")} == {k:v for k,v in prompt.items() if k not in ("19","20")}
assert all(prompt[k]["inputs"][field] == value for k in ("19","20") for field,value in source[k]["inputs"].items())
(p/"video.prompt.json").write_text(json.dumps(prompt,indent=2)+"\n",encoding="utf-8")
ops=[{"mode":"call_tool","name":"create_workflow","args":{"action":"validate","workflow":prompt}}]
(p/"video-final.ops.json").write_text(json.dumps(ops,indent=2),encoding="utf-8")
