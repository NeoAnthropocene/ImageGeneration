"""Replay the original official Euler graph after the fresh warm trial."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from PIL import Image, ImageChops, ImageStat

import official
from dispatch import HERE, OUT, SEEDS, elapsed, now, request, timestamp, verify_graph, write


def main():
    previous = HERE.parent / "brief"
    original_bytes = (previous / "official-authored.json").read_bytes()
    original = json.loads(original_bytes)
    graph, binding = original["graph"], original["seed_binding"]
    save, = [key for key, node in graph.items() if node["class_type"] == "SaveImage"]
    prefix = "brief_warm_control"
    graph[save]["inputs"]["filename_prefix"] = prefix
    vetted = deepcopy(graph)
    sampler, seed_field = verify_graph(vetted, binding, request(18765, "object_info"), prefix)
    assert vetted == graph and graph[sampler]["inputs"]["sampler_name"] == "euler"
    original_audit = json.loads((previous / "audit.json").read_bytes())
    baseline = {job["seed"]: job for job in original_audit["jobs"] if job["route"] == "official"}
    assert set(baseline) == set(SEEDS)
    saved_primary = json.loads((HERE / "history.json").read_bytes())
    history = request(18765, "history")
    assert history == saved_primary and len(history) == 4
    assert len(list(OUT.glob("*.png"))) == 4
    assert not any(request(18765, "queue").values())
    previous_finish = max(dict(job["status"]["messages"])["execution_success"]["timestamp"] for job in history.values())

    scratch = official.WORK / "warm-control"
    scratch.mkdir(exist_ok=True)
    control = HERE / "control"
    control.mkdir(exist_ok=True)
    images = control / "images"
    images.mkdir(exist_ok=True)
    write(scratch / "authored.json", graph)
    jobs = []
    with (control / "dispatch.jsonl").open("x", encoding="utf-8") as log:
        def record(**row):
            print(json.dumps({"utc": now(), **row}, separators=(",", ":")), file=log, flush=True)

        start = perf_counter()
        with patch.object(official, "GRAPHS", scratch), official.session() as (_, call):
            setup_ms = elapsed(start)
            start = perf_counter()
            result = call("validate_workflow", {"workflow_path": "authored.json"})
            validation_ms = elapsed(start)
            valid = (result.get("structuredContent") or {}).get("valid") is True or any(
                item["type"] == "text" and item["text"].lstrip().startswith("{") and json.loads(item["text"]).get("valid") is True
                for item in result.get("content", []))
            assert valid and not result.get("isError")
            record(phase="validation", tool="validate_workflow", setup_ms=setup_ms, validation_ms=validation_ms, valid=valid)
            for seed in SEEDS:
                expected = deepcopy(graph)
                expected[sampler]["inputs"][seed_field] = seed
                name = f"{seed}.json"
                write(scratch / name, expected)
                assert not any(request(18765, "queue").values())
                assert request(18765, "history") == history
                record(phase="dispatch", tool="run_workflow", seed=seed, wait=True)
                start = perf_counter()
                result = call("run_workflow", {"workflow_path": name})
                native_ms = elapsed(start)
                assert not any(request(18765, "queue").values())
                after = request(18765, "history")
                write(control / "history.json", after)
                prompt_id, = set(after) - set(history)
                assert not result.get("isError")
                history = after
                job = history[prompt_id]
                effective = {key: {"class_type": node["class_type"], "inputs": node["inputs"]} for key, node in job["prompt"][2].items()}
                assert effective == expected and job["status"]["completed"] and job["status"]["status_str"] == "success"
                events = dict(job["status"]["messages"])
                queued = job["prompt"][3]["create_time"]
                begun = events["execution_start"]["timestamp"]
                finished = events["execution_success"]["timestamp"]
                assert previous_finish <= queued <= begun < finished
                previous_finish = finished
                cached = sorted(events["execution_cached"]["nodes"])
                assert not {sampler, save} & set(cached)
                image, = [image for output in job["outputs"].values() for image in output.get("images", [])]
                filename = image["filename"]
                assert filename == Path(filename).name and filename.startswith(prefix + "_")
                assert image["type"] == "output" and not image["subfolder"]
                data = (OUT / filename).read_bytes()
                historical = baseline[seed]
                with Image.open(OUT / filename) as new, Image.open(previous / historical["file"]) as old:
                    assert new.size == old.size == (512, 512) and new.mode == old.mode == "RGB" and new.format == "PNG"
                    assert json.loads(new.info["prompt"]) == job["prompt"][2]
                    rgb = sha256(new.tobytes()).hexdigest()
                    assert sha256(old.tobytes()).hexdigest() == historical["sha256_rgb"]
                    diff = ImageChops.difference(new, old)
                    different = ImageChops.lighter(ImageChops.lighter(diff.getchannel(0), diff.getchannel(1)), diff.getchannel(2))
                    different_pixels = new.width * new.height - different.histogram()[0]
                    mae = sum(ImageStat.Stat(diff).mean) / 3
                stable = f"images/official-euler-{seed}.png"
                (control / stable).write_bytes(data)
                row = dict(seed=seed, prompt_id=prompt_id, file=stable, queued_utc=timestamp(queued), started_utc=timestamp(begun),
                           finished_utc=timestamp(finished), server_ms=finished-begun, native_ms=native_ms, cached_nodes=cached,
                           sha256_png=sha256(data).hexdigest(), sha256_rgb=rgb, original_sha256_rgb=historical["sha256_rgb"],
                           same_rgb=rgb == historical["sha256_rgb"], different_pixels=different_pixels, mae_rgb=mae)
                jobs.append(row)
                record(phase="rendered", **row)
                print(seed, row["server_ms"], row["native_ms"], row["same_rgb"], flush=True)
        assert len(history) == len(list(OUT.glob("*.png"))) == 7
        write(control / "audit.json", dict(original_authored_sha256=sha256(original_bytes).hexdigest(),
              graph_changes=["per-job seed", "SaveImage filename_prefix"], history_preceding_control=4, serial=True,
              setup_ms=setup_ms, native_validation_ms=validation_ms, native_validation_calls=1, native_render_calls=3,
              server_ms=sum(job["server_ms"] for job in jobs), native_ms=round(sum(job["native_ms"] for job in jobs), 2), jobs=jobs))
        record(phase="summary", jobs=len(jobs))


if __name__ == "__main__":
    main()
