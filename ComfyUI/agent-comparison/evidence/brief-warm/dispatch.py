"""Run one unscored warm-up and three waited native official MCP renders."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

from PIL import Image, ImageChops, ImageStat

import official

sys.path.append(str(official.HERE.parent / "brief"))
from driver import compact, elapsed, request, text_result, verify_graph, write


HERE = official.HERE
SERVER = official.WORK / "warm-server"
OUT = SERVER / "output"
PREFIX = "brief_warm_official"
SEEDS = (63101, 63102, 63103)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def timestamp(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(timespec="milliseconds")


def main():
    authored_bytes = (HERE / "official-authored.json").read_bytes()
    authored = json.loads(authored_bytes)
    graph, binding = authored["graph"], authored["seed_binding"]
    meter = json.loads((HERE / "sol-official-end.json").read_bytes())
    baseline = json.loads((HERE / "sol-official-start.json").read_bytes())
    json.loads((HERE / "sol-official-design.json").read_bytes())
    assert meter["thread_digest"] == baseline["thread_digest"] and meter["baseline_event_utc"] == baseline["event_utc"]
    token_delta = meter["token_delta"]
    assert all(value == meter["total_token_usage"][key] - baseline["total_token_usage"][key] >= 0
               for key, value in token_delta.items())
    meter_end = datetime.fromisoformat(meter["observed_utc"])
    assert (meter_end - datetime.fromisoformat(baseline["observed_utc"])).total_seconds() == meter["elapsed_seconds"]
    assert json.loads((official.GRAPHS / "authored.json").read_bytes()) == graph

    guards = []
    def get(path):
        start = perf_counter()
        result = request(18765, path)
        guards.append({"path": f"/{path}", "method": "GET", "elapsed_ms": elapsed(start)})
        return result

    schema = get("object_info")
    vetted = deepcopy(graph)
    node_id, field = verify_graph(vetted, binding, schema, PREFIX)
    assert vetted == graph
    system = get("system_stats")
    args = system["system"]["argv"]
    assert system["devices"][0]["type"] == "cuda" and args[args.index("--base-directory") + 1] == str(SERVER)
    assert args[args.index("--output-directory") + 1] == str(OUT)
    assert {"--offline", "--disable-all-custom-nodes", "--disable-assets", "--disable-product-tips", "--disable-auto-launch"}.issubset(args)
    assert not get("history") and not any(get("queue").values()) and not list(OUT.glob("*.png"))
    cold_vram_free = system["devices"][0]["vram_free"]
    save, = [key for key, node in graph.items() if node["class_type"] == "SaveImage"]
    encoders = {key for key, node in graph.items() if node["class_type"] == "CLIPTextEncode" and isinstance(node["inputs"]["text"], str)}
    assert encoders
    required = {key for key, node in graph.items() if "sampler" in node["class_type"].casefold() or "vaedecode" in node["class_type"].casefold()}
    required |= {node_id, save}
    warm = deepcopy(graph)
    warm[node_id]["inputs"][field] = 63100
    warm[save]["inputs"]["filename_prefix"] = "warmup_unscored"
    for key in encoders:
        warm[key]["inputs"]["text"] = "A matte cobalt-blue ceramic coffee mug on a white kitchen counter in soft morning light."
        assert warm[key]["inputs"]["text"] != graph[key]["inputs"]["text"]

    log_path = HERE / "dispatch.jsonl"
    started = perf_counter()
    with log_path.open("x", encoding="utf-8") as log:
        def record(**row):
            print(compact({"elapsed_ms": elapsed(started), "utc": now(), **row}), file=log, flush=True)

        images = HERE / "images"
        images.mkdir(exist_ok=True)
        previous_end = None
        jobs = []
        record(phase="initial", guards=guards.copy(), authored_sha256=sha256(authored_bytes).hexdigest())
        guards.clear()
        begin_setup = perf_counter()
        with official.session(allow_warmup=True) as (_, native):
            setup_ms = elapsed(begin_setup)
            record(phase="setup", setup_ms=setup_ms)
            validation_start = perf_counter()
            result = native("validate_workflow", {"workflow_path": "authored.json"})
            validation_ms = elapsed(validation_start)
            summary = text_result(result)
            structured = result.get("structuredContent") or {}
            valid = structured.get("valid") is True or any(
                text.lstrip().startswith("{") and json.loads(text).get("valid") is True for text in summary["texts"])
            record(phase="validation", tool="validate_workflow", tool_ms=validation_ms, passed=valid, error=summary["error"])
            assert valid and not summary["error"]
            for seed in (63100, *SEEDS):
                unscored = seed == 63100
                expected = deepcopy(warm if unscored else graph)
                expected[node_id]["inputs"][field] = seed
                path = f"{seed}.json"
                write(official.GRAPHS / path, expected)
                assert not any(get("queue").values())
                before = get("history")
                assert len(before) == len(jobs)
                record(phase="dispatch", tool="run_workflow", wait=True, seed=seed, unscored=unscored, guards=guards.copy())
                guards.clear()
                tick = perf_counter()
                result = native("run_workflow", {"workflow_path": path})
                tool_ms = elapsed(tick)
                assert not any(get("queue").values())
                after = get("history")
                write(HERE / "history.json", after)
                added = set(after) - set(before)
                if len(added) != 1 or result.get("isError"):
                    record(phase="failure", seed=seed, new_jobs=len(added), tool_ms=tool_ms, error=result.get("isError"))
                    raise RuntimeError(f"Native run_workflow did not complete successfully for {seed}")
                prompt_id, = added
                receipt = text_result(result)
                receipts_json = compact(receipt)
                workspace_json = compact(str(official.WORK.parents[1]))[1:-1]
                for escaped_path in (workspace_json, workspace_json.replace("\\", "\\\\")):
                    receipts_json = receipts_json.replace(escaped_path, "<workspace>")
                receipt = json.loads(receipts_json)
                job = after[prompt_id]
                effective = {key: {"class_type": node["class_type"], "inputs": node["inputs"]} for key, node in job["prompt"][2].items()}
                assert effective == expected, (seed, "wrong graph in ComfyUI history")
                assert job["status"]["completed"] and job["status"]["status_str"] == "success"
                events = dict(job["status"]["messages"])
                queued = job["prompt"][3]["create_time"]
                started_server = events["execution_start"]["timestamp"]
                end = events["execution_success"]["timestamp"]
                assert queued <= started_server < end and (previous_end is None or previous_end <= queued)
                assert meter_end <= datetime.fromtimestamp(queued / 1000, tz=timezone.utc)
                previous_end = end
                cached = sorted(events["execution_cached"]["nodes"])
                assert required.isdisjoint(cached)
                if seed == SEEDS[0]:
                    assert encoders.isdisjoint(cached), "Fresh prompt encoder reused the unrelated warm-up"
                png, = [image for output in job["outputs"].values() for image in output.get("images", [])]
                name = png["filename"]
                assert name == Path(name).name and png["type"] == "output" and not png["subfolder"]
                assert name.startswith(("warmup_unscored" if unscored else PREFIX) + "_")
                data = (OUT / name).read_bytes()
                with Image.open(OUT / name) as image:
                    assert image.size == (512, 512) and image.format == "PNG" and image.mode == "RGB"
                    assert json.loads(image.info["prompt"]) == job["prompt"][2]
                    assert all(lo < hi for lo, hi in image.getextrema())
                    rgb = sha256(image.tobytes()).hexdigest()
                stable = None if unscored else f"images/official-{seed}.png"
                if stable:
                    (HERE / stable).write_bytes(data)
                detail = dict(seed=seed, unscored=unscored, prompt_id=prompt_id, source=name, file=stable,
                              queued_utc=timestamp(queued), started_utc=timestamp(started_server), finished_utc=timestamp(end),
                              server_ms=end - started_server, render_tool_ms=tool_ms, cached_nodes=cached,
                              graph_match=True, sha256_rgb=rgb, sha256_png=sha256(data).hexdigest())
                jobs.append(detail)
                record(phase="rendered", **detail, receipt=receipt, guards=guards.copy())
                guards.clear()
                if unscored:
                    warmed_vram_free = get("system_stats")["devices"][0]["vram_free"]
                print(seed, "warm-up" if unscored else "measured", detail["server_ms"], tool_ms, flush=True)

        final_queue = get("queue")
        final_history = get("history")
        assert not any(final_queue.values()) and len(final_history) == len(jobs) == 4
        assert len(list(OUT.glob("*.png"))) == 4
        measured = jobs[1:]
        assert len({job["sha256_rgb"] for job in measured}) == 3
        measured_server_ms = sum(job["server_ms"] for job in measured)
        measured_native_ms = round(sum(job["render_tool_ms"] for job in measured), 2)
        comparisons = []
        for i, a in enumerate(measured):
            for b in measured[i + 1:]:
                with Image.open(HERE / a["file"]) as first, Image.open(HERE / b["file"]) as second:
                    diff = ImageChops.difference(first, second)
                    comparisons.append({"seeds": [a["seed"], b["seed"]], "mae_rgb": sum(ImageStat.Stat(diff).mean) / 3})
        write(HERE / "audit.json", dict(authored_sha256=sha256(authored_bytes).hexdigest(), seed_binding=binding,
              started_utc=baseline["observed_utc"], ended_utc=meter["observed_utc"], authoring_seconds=meter["elapsed_seconds"],
              token_delta=token_delta, setup_ms=setup_ms, native_validation_ms=validation_ms, native_validation_calls=1,
              measured_native_calls=3, unscored_native_calls=1, measured_native_ms=measured_native_ms,
              measured_server_ms=measured_server_ms, jobs=jobs, comparisons=comparisons, queue_empty=True,
              serial=True, warmup_changes=["seed", "prompt text", "output prefix"],
              cold_vram_free=cold_vram_free, warmed_vram_free=warmed_vram_free,
              first_measured_encoder_recomputed=True))
        record(phase="summary", guards=guards, measured_native_ms=measured_native_ms, measured_server_ms=measured_server_ms)


if __name__ == "__main__":
    main()
