"""Independently verify service history, authored graphs and original PNGs."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re
from statistics import median
from urllib.request import build_opener, ProxyHandler

from PIL import Image, ImageChops, ImageStat


HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[1] / "work" / "brief-server" / "output"
SEEDS = (63101, 63102, 63103)
ROUTES = ("official", "ts", "kit")
HTTP = build_opener(ProxyHandler({}))


def get(path):
    with HTTP.open(f"http://127.0.0.1:18765/{path}", timeout=10) as response:
        return json.load(response)


def utc(timestamp):
    return datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc).isoformat(timespec="milliseconds")


def digest(data):
    return sha256(data).hexdigest()


def compare(a, b):
    diff = ImageChops.difference(a, b)
    red, green, blue = diff.split()
    unchanged = ImageChops.lighter(ImageChops.lighter(red, green), blue).histogram()[0]
    return dict(mae_rgb=sum(ImageStat.Stat(diff).mean) / 3,
                max_abs_channel=max(high for _, high in diff.getextrema()),
                different_pixels=a.width * a.height - unchanged)


def route_records(route):
    rows = [json.loads(line) for line in (HERE / f"{route}.jsonl").read_bytes().splitlines()]
    fired = [r for r in rows if r.get("phase") == "dispatch"]
    rendered = [r for r in rows if r.get("phase") == "rendered"]
    assert tuple(r["seed"] for r in fired) == tuple(r["seed"] for r in rendered) == SEEDS
    tools = [r for r in rows if r.get("phase") == "tool" and not r["dispatch"]]
    setup, = [r for r in rows if r.get("phase") == "setup"]
    summary, = [r for r in rows if r.get("phase") == "summary"]
    assert tuple(summary["completed"]) == SEEDS
    guards = [item for row in rows for item in row.get("guard_http", [])]
    totals = dict(setup_ms=setup["setup_ms"], active_ms=summary["active_ms"],
                  native_validation_calls=len(tools), native_validation_ms=sum(r["tool_ms"] for r in tools),
                  native_render_calls=len(rendered), render_tool_ms=sum(r["tool_ms"] for r in rendered),
                  host_guard_http_calls=len(guards), host_guard_http_ms=sum(item["elapsed_ms"] for item in guards))
    return fired, rendered, totals


def audit(routes, persisted=False):
    assert tuple(routes) == ROUTES[:len(routes)] and routes
    if persisted:
        history = json.loads((HERE / f"history-after-{routes[-1]}.json").read_bytes())
        preflight = json.loads((HERE / "sol-render-preflight.json").read_bytes())
        info = {"system": preflight["system"], "devices": [preflight["device"]]}
    else:
        assert not any(get("queue").values()), "Wait until the isolated queue is idle"
        history = get("history")
        info = get("system_stats")
    runs = list(history.values())
    runs.sort(key=lambda run: run["prompt"][3]["create_time"])
    assert len(runs) == len(routes) * len(SEEDS), "Unexpected job count"
    assert info["devices"][0]["type"] == "cuda"
    flags = ("--offline", "--disable-all-custom-nodes", "--disable-assets", "--disable-auto-launch")
    assert all(flag in info["system"]["argv"] for flag in flags)
    stats = {key: info["system"][key] for key in ("os", "python_version", "pytorch_version", "comfyui_version")}
    stats.update(device={key: info["devices"][0][key] for key in ("name", "type", "vram_total")}, flags=flags)
    result = dict(environment=stats, route_order=routes, no_warmup=True, jobs=[], routes={}, comparisons=[])
    assets = {}
    previous_end = None
    for route_index, route in enumerate(routes):
        source = (HERE / f"{route}-authored.json").read_bytes()
        authored = json.loads(source)
        node_id, field = authored["seed_binding"].split(".")
        assert field in {"seed", "noise_seed"} and authored["graph"][node_id]["inputs"][field] == SEEDS[0]
        graph = authored["graph"]
        save, = [key for key, node in graph.items() if node["class_type"] == "SaveImage"]
        assert graph[save]["inputs"]["filename_prefix"] == f"brief_{route}"
        model, = [value for node in graph.values() for key, value in node["inputs"].items() if key in {"unet_name", "ckpt_name"}]
        assert re.search(r"z[ _-]?image[ _-]?turbo", model, re.I)
        dims, = [node["inputs"] for node in graph.values() if {"width", "height", "batch_size"} <= node["inputs"].keys()]
        assert (dims["width"], dims["height"], dims["batch_size"]) == (512, 512, 1)
        first = route_index * len(SEEDS)
        fired, rendered, totals = route_records(route)
        meter_start = json.loads((HERE / f"sol-{route}-start.json").read_bytes())
        meter_end = json.loads((HERE / f"sol-{route}-end.json").read_bytes())
        assert meter_start["thread_digest"] == meter_end["thread_digest"]
        assert meter_start["event_utc"] == meter_end["baseline_event_utc"]
        meter_delta = meter_end["token_delta"]
        for key, delta in meter_delta.items():
            assert delta >= 0 and meter_end["total_token_usage"][key] - meter_start["total_token_usage"][key] == delta
        start_observed = datetime.fromisoformat(meter_start["observed_utc"])
        end_observed = datetime.fromisoformat(meter_end["observed_utc"])
        authoring_time = (end_observed - start_observed).total_seconds()
        assert authoring_time == meter_end["elapsed_seconds"] and authoring_time > 0
        first_queue = runs[first]["prompt"][3]["create_time"]
        assert end_observed <= datetime.fromtimestamp(first_queue / 1000, tz=timezone.utc)
        authoring = dict(started_utc=meter_start["observed_utc"], ended_utc=meter_end["observed_utc"],
                         elapsed_seconds=authoring_time, token_delta=meter_delta,
                         uncached_input_tokens=meter_delta["input_tokens"] - meter_delta["cached_input_tokens"])
        route_times = []
        rgb_hashes = set()
        for seed, run, dispatch, receipt in zip(SEEDS, runs[first:first + len(SEEDS)], fired, rendered):
            expected = deepcopy(graph)
            expected[node_id]["inputs"][field] = seed
            sent = run["prompt"][2]
            effective = {key: {"class_type": node["class_type"], "inputs": node["inputs"]} for key, node in sent.items()}
            assert effective == expected == dispatch["graph"], (route, seed, "Graph mismatch")
            status = run["status"]
            assert status["completed"] and status["status_str"] == "success"
            events = dict(status["messages"])
            queued = run["prompt"][3]["create_time"]
            start = events["execution_start"]["timestamp"]
            end = events["execution_success"]["timestamp"]
            assert queued <= start < end and (previous_end is None or queued >= previous_end), "Job intervals overlap"
            cached = sorted(events["execution_cached"]["nodes"])
            required = {node_id, save} | {key for key, node in graph.items() if "sampler" in node["class_type"].casefold() or "vaedecode" in node["class_type"].casefold()}
            assert required.isdisjoint(cached), (route, seed, "Sampler or output cached")
            png, = [image for output in run["outputs"].values() for image in output.get("images", [])]
            name = png["filename"]
            assert png["type"] == "output" and not png["subfolder"] and name == receipt["filename"]
            assert name == Path(name).name and name.startswith(f"brief_{route}_") and name.endswith(".png")
            stable = f"images/{route}-{seed}.png"
            image_path = HERE / stable if persisted else OUTPUT / name
            data = image_path.read_bytes()
            with Image.open(image_path) as im:
                assert im.format == "PNG" and im.mode == "RGB" and im.size == (512, 512)
                assert json.loads(im.info["prompt"]) == sent
                assert all(low < high for low, high in im.getextrema())
                rgb = digest(im.tobytes())
                assert rgb == receipt["rgb_sha256"]
                metadata = sorted(im.info)
            rgb_hashes.add(rgb)
            assets[route, seed] = (stable, data)
            route_times.append(end - start)
            result["jobs"].append(dict(route=route, seed=seed, source=name, file=stable, queued_utc=utc(queued),
                                       started_utc=utc(start), finished_utc=utc(end), server_ms=end - start,
                                       first_job_of_server=previous_end is None, first_job_of_route=seed == SEEDS[0],
                                       gap_ms=None if previous_end is None else queued - previous_end,
                                       render_tool_ms=receipt["tool_ms"], cached=cached, graph_match=True,
                                       png_metadata_keys=metadata, sha256_rgb=rgb, sha256_png=digest(data)))
            previous_end = end
        result["routes"][route] = dict(seed_binding=authored["seed_binding"], authored_sha256=digest(source), model=model,
                                       node_classes=[node["class_type"] for node in graph.values()],
                                       distinct_rgb_images=len(rgb_hashes), server_total_ms=sum(route_times),
                                       server_median_ms=median(route_times), authoring=authoring, **totals)

    if not persisted:
        (HERE / "images").mkdir(exist_ok=True)
        for relative, data in assets.values():
            (HERE / relative).write_bytes(data)
    pairs = [(r, a, r, b) for r in routes for a, b in combinations(SEEDS, 2)]
    pairs += [(a, seed, b, seed) for seed in SEEDS for a, b in combinations(routes, 2)]
    for a, seed_a, b, seed_b in pairs:
        file_a, bytes_a = assets[a, seed_a]
        file_b, bytes_b = assets[b, seed_b]
        with Image.open(HERE / file_a) as image_a, Image.open(HERE / file_b) as image_b:
            result["comparisons"].append(dict(routes=[a, b], seeds=[seed_a, seed_b], same_png_bytes=bytes_a == bytes_b,
                                              **compare(image_a, image_b)))
    suffix = "" if len(routes) == len(ROUTES) else f"-after-{routes[-1]}"
    path = HERE / f"audit{suffix}.json"
    if persisted:
        assert json.loads(path.read_bytes()) == json.loads(json.dumps(result)), "Saved audit differs from the persisted evidence"
    else:
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(runs)} serial jobs and {len(pairs)} image comparisons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("routes", nargs="*")
    parser.add_argument("--persisted", action="store_true", help="Recheck the receipts and PNGs without a running server")
    args = parser.parse_args()
    audit(args.routes or ROUTES, persisted=args.persisted)
