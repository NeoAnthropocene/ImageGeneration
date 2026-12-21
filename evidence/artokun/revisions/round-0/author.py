import copy
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path("agent-comparison")
WORK = ROOT / "work/fill-suite/revisions"
EVIDENCE = ROOT / "evidence/artokun"
LAUNCHER = ROOT / "work/fill-artokun/artokun.py"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


round_num = int(sys.argv[1])
window = WORK / f"round-{round_num}"
authored = EVIDENCE / "brief/authored.json"
source = WORK / f"round-{round_num-1}/graph.json" if round_num else authored
graph = read(source)
if not round_num:
    seed_binding = graph["seed_binding"]
    graph = graph["graph"]
    assert seed_binding == "8.seed"
    node, key, value = "8", "seed", 63102
else:
    node, key = "5", "text"
    value = (window / "prompt.txt").read_text(encoding="utf-8-sig").strip()
assert graph["8"]["inputs"]["denoise"] == 1
prior = graph[node]["inputs"][key]
assert prior != value
prior_image = EVIDENCE / ("brief/seed-63102/image.png" if round_num == 1 else f"revisions/round-{round_num-1}/image.png")
edit = {
    "round": round_num, "method": "Artokun compact prompt-only",
    "source_graph": source.as_posix(), "seed_binding": "8.seed", "seed": 63102,
    "output_prefix": graph["10"]["inputs"]["filename_prefix"],
    "prior_image": prior_image.as_posix() if round_num else None,
    "prior_prompt": graph["5"]["inputs"]["text"],
    "new_prompt": value if round_num else graph["5"]["inputs"]["text"],
    "changes": {f"{node}.{key}": {"before": prior, "after": value}},
    "tool_calls": [], "harness_errors": [],
}
if not round_num:
    edit["read"] = [
        "agent-comparison/evidence/artokun/worker-protocol.md",
        "agent-comparison/evidence/artokun/compact-authoring.md",
        "agent-comparison/work/fill-skills/core-documents.txt (21 documents, 859 lines)",
    ]
    edit["harness_errors"] = [
        "Initial usage checkpoint found no cumulative event. Retry succeeded.",
        "Two PowerShell stdout capture attempts failed before Python started with Access denied to a local dotnet pipe. Direct launcher succeeded. Native receipts below were captured through Python subprocess.",
    ]
elif (window / "observation.txt").exists():
    edit["prior_image_observation"] = (window / "observation.txt").read_text(encoding="utf-8-sig").strip()


def native(label, ops):
    ops_path = window / f"{label}.ops.json"
    receipt = window / f"{label}.native.json"
    write(ops_path, ops)
    calls = edit["tool_calls"]
    calls.append({"operations": [op["args"]["action"] if "args" in op else op["mode"] for op in ops], "request": ops_path.name, "native_receipt": receipt.name})
    result = subprocess.run([sys.executable, "-B", str(LAUNCHER), str(ops_path)], capture_output=True)
    receipt.write_bytes(result.stdout)
    if result.stderr:
        (window / f"{label}.stderr.txt").write_bytes(result.stderr)
    result.check_returncode()
    payload = read(receipt)
    edit["tool_calls"][-1]["bridge_requests"] = payload["bridge_requests"]
    reply = payload["replies"][-1]["result"]
    assert not reply.get("isError"), reply
    content = reply["content"][0]["text"]
    if label == "validate":
        return {"valid": content.startswith("## Static workflow checks passed"), "native_text": content}
    return json.loads(content)


try:
    prefix = [{"mode": "list_tools"}, {"mode": "describe_tool", "name": "create_workflow"}] if not round_num else []
    modified = native("modify", prefix + [{"mode": "call_tool", "name": "create_workflow", "args": {
        "action": "modify", "workflow": graph,
        "operations": [{"op": "set_input", "node_id": node, "input_name": key, "value": value}],
    }}])
    expected = copy.deepcopy(graph)
    expected[node]["inputs"][key] = value
    returned = modified["workflow"]
    assert returned == expected, "Native graph differs from the intended single-input edit"
    write(window / "graph.json", returned)
    edit["validation"] = native("validate", [{"mode": "call_tool", "name": "create_workflow", "args": {
        "action": "validate", "workflow": returned,
    }}])
    assert edit["validation"]["valid"], edit["validation"]
    print(json.dumps({"round": round_num, "valid": True, "changes": edit["changes"]}))
except Exception as error:
    edit["harness_errors"].append(repr(error))
    raise
finally:
    write(window / "edit.json", edit)
