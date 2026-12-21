import json
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timezone

root = Path(__file__).parent
stage = sys.argv[1]
operations = root / (stage + ".ops.json")
start = datetime.now(timezone.utc)
timer = time.perf_counter()
process = subprocess.run([sys.executable, "-B", "agent-comparison/work/fill-artokun/artokun.py", str(operations)], capture_output=True, text=True, encoding="utf-8")
elapsed = time.perf_counter() - timer
if process.returncode:
    raise SystemExit(process.stderr)
receipt = json.loads(process.stdout)
receipt.pop("server_log")
receipt["timing"] = {"start_utc": start.isoformat(), "elapsed_seconds": elapsed}
(root / (stage + ".native.json")).write_text(json.dumps(receipt, indent=2), encoding="utf-8")
for reply in receipt["replies"][2:]:
    print(reply["result"]["content"][0]["text"].encode("ascii", "backslashreplace").decode())

