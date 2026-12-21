import json
from pathlib import Path
p=Path(__file__).parent
ops=json.loads((p/"still-convert.ops.json").read_bytes())
raw=json.loads((p/"still.workflow.json").read_bytes())
graph=ops[0]["args"]["graph"]
graph["definitions"]["subgraphs"][0]["links"]=[e for e in raw["definitions"]["subgraphs"][0]["links"] if e["origin_id"] != -10]
(p/"still-normalize.ops.json").write_text(json.dumps(ops[:1]),encoding="utf-8")
