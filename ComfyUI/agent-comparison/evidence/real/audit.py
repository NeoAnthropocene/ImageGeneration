"""Read a dedicated ComfyUI's completed history, compare graphs and pair decoded PNGs."""
from datetime import datetime, timezone
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import shutil
import sys
from urllib.request import build_opener, ProxyHandler

from PIL import Image, ImageChops, ImageStat


here = Path(__file__).resolve().parent
work = here.parents[1] / "work"
output = work / "real-server" / "reviewed-output"
images = here / "images"
images.mkdir(exist_ok=True)
methods = sys.argv[1:]
assert sorted(methods) == ["kit", "official", "ts"], "Supply the three method names in execution order"
order = [("warmup", 47000)] + [(method, seed) for method in methods for seed in range(47001, 47004)]
http = build_opener(ProxyHandler({}))
base = "http://127.0.0.1:18765"
with http.open(f"{base}/queue", timeout=10) as response:
    queue = json.load(response)
    assert not queue["queue_running"] and not queue["queue_pending"]
with http.open(f"{base}/history", timeout=10) as response:
    runs = list(json.load(response).values())
with http.open(f"{base}/system_stats", timeout=10) as response:
    stats = json.load(response)
runs.sort(key=lambda run: run["status"]["messages"][0][1]["timestamp"])
assert len(runs) == len(order), f"{len(runs)} history records, expected {len(order)}"

workflow = (here / "workflow.json").read_bytes()
canonical = json.loads(workflow)
environment = {k: stats["system"][k] for k in ("os", "comfyui_version", "python_version", "pytorch_version")}
environment["device"] = {k: stats["devices"][0][k] for k in ("name", "type", "vram_total")}
flags = ["--offline", "--disable-all-custom-nodes", "--disable-assets", "--disable-product-tips", "--disable-auto-launch"]
assert environment["device"]["type"] == "cuda" and all(flag in stats["system"]["argv"] for flag in flags)
environment["flags"] = flags
report = {"order": methods, "environment": environment, "workflow_sha256": sha256(workflow).hexdigest(),
          "jobs": [], "comparisons": [],
          "excluded_pilot": {"generated": 4, "reason": "Previous server stopped before a complete comparison; its in-memory history was lost."}}
receipts = {}
for method in methods:
    rows = [json.loads(line) for line in (work / "real-ts" / f"{method}.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows[-1]["summary"] == {"completed": 3}
    for row in rows:
        if "filename" in row:
            receipts[method, row["seed"]] = row
assert len(receipts) == 9


def utc(timestamp):
    return datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc).isoformat(timespec="milliseconds")


previous = None
for run, (method, seed) in zip(runs, order):
    status = run["status"]
    assert status["completed"] and status["status_str"] == "success"
    events = dict(status["messages"])
    start = events["execution_start"]["timestamp"]
    end = events["execution_success"]["timestamp"]
    cached = sorted(events["execution_cached"]["nodes"])
    queued = run["prompt"][3]["create_time"]
    assert queued <= start < end and (previous is None or queued >= previous), "Overlapping or invalid job interval"
    assert "8" not in cached and "9" not in cached and "10" not in cached
    expected_prefix = "real_agent" if method != "warmup" else "real_warmup"
    canonical["8"]["inputs"]["seed"] = seed
    canonical["10"]["inputs"]["filename_prefix"] = expected_prefix
    graph = run["prompt"][2]
    settings = {key: {"class_type": node["class_type"], "inputs": node["inputs"]} for key, node in graph.items()}
    assert settings == canonical, f"Unexpected workflow for {method} {seed}"
    record, = run["outputs"]["10"]["images"]
    name = record["filename"]
    assert record["type"] == "output" and not record["subfolder"]
    assert Path(name).name == name and name.startswith(expected_prefix + "_") and name.endswith(".png")
    src = output / name
    dest = images / f"{method}-{seed}.png"
    with Image.open(src) as im:
        assert im.format == "PNG" and im.size == (512, 512) and im.mode == "RGB"
        metadata_keys = {"prompt"}
        if method == "ts":
            metadata_keys.update(("workflow", "comfy_ts_workflow_id", "comfy_ts_version"))
        assert set(im.info) == metadata_keys and json.loads(im.info["prompt"]) == graph
        pixels = im.tobytes()
        assert all(lo < hi for lo, hi in im.getextrema())
    shutil.copyfile(src, dest)
    assert src.read_bytes() == dest.read_bytes()
    rgb_hash = sha256(pixels).hexdigest()
    if method != "warmup":
        receipt = receipts[method, seed]
        assert receipt["filename"] == name and receipt["rgb_sha256"] == rgb_hash
    report["jobs"].append(dict(method=method, seed=seed, source=name, file=f"images/{dest.name}",
                               queued_utc=utc(queued), started_utc=utc(start), finished_utc=utc(end), server_ms=end-start,
                               gap_ms=None if previous is None else start-previous,
                               cached=cached, graph_match=True, png_metadata_keys=sorted(metadata_keys), sha256_rgb=rgb_hash,
                               sha256_png=sha256(dest.read_bytes()).hexdigest()))
    previous = end

for method in methods:
    assert len({job["sha256_rgb"] for job in report["jobs"] if job["method"] == method}) == 3

for seed in range(47001, 47004):
    for left, right in combinations(methods, 2):
        left_path = images / f"{left}-{seed}.png"
        right_path = images / f"{right}-{seed}.png"
        with Image.open(left_path) as a, Image.open(right_path) as b:
            diff = ImageChops.difference(a, b)
            mae = sum(ImageStat.Stat(diff).mean) / 3
            maximum = max(hi for lo, hi in diff.getextrema())
            red, green, blue = diff.split()
            changed = a.width * a.height - ImageChops.lighter(ImageChops.lighter(red, green), blue).histogram()[0]
            report["comparisons"].append(dict(seed=seed, methods=[left, right], mae_rgb=mae,
                                              max_abs_channel=maximum, different_pixels=changed,
                                              same_png_bytes=left_path.read_bytes() == right_path.read_bytes()))
(here / "audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print("Verified", len(runs), "jobs.", len(report["comparisons"]), "same-seed pairs.")
