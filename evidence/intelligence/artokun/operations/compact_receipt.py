import json
from pathlib import Path
import subprocess
import sys
sys.stdout.reconfigure(encoding="utf-8")

arm = Path(__file__).parent
stage, step = sys.argv[1:]
stem = arm / f"{stage}-{step}"
call = [sys.executable, "-B", "agent-comparison/evidence/intelligence/artokun.py",
        str(stem.with_suffix(".ops.json")), "--workflow", str(arm / "workflow.json")]
result = subprocess.run(call, capture_output=True)
stem.with_suffix(".receipt.json").write_bytes(result.stdout)
if result.stderr:
    stem.with_suffix(".stderr.txt").write_bytes(result.stderr)
result.check_returncode()
for reply in json.loads(result.stdout)["replies"][2:]:
    for content in reply.get("result", {}).get("content", []):
        print(content["text"][:4500])

