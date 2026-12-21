"""Verify archived run evidence and extract three representative frames per video."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

import av
from PIL import Image, ImageChops, ImageStat

from evaluate import assess, links
from fixture import load, write


HERE = Path(__file__).resolve().parent
ROUTES = ("artokun", "official")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dt(value):
    return datetime.fromisoformat(value)


def rgb_delta(first, second):
    return sum(ImageStat.Stat(ImageChops.difference(first, second)).mean) / 3


def frames_review(folder, receipt, source):
    path = folder / "video.mp4"
    with av.open(str(path)) as media:
        stream, = media.streams.video
        assert stream.average_rate == 24 and (stream.width, stream.height) == (256, 256)
        assert "mp4" in media.format.name.split(",")
        prompt = json.loads(media.metadata["prompt"])
        loader, = [item for item in prompt.values() if item["class_type"] == "LoadImage"]
        assert loader["inputs"]["image"] == receipt["reference"]["basename"]
        assert loader["is_changed"] == [source]
        frames = [frame.to_image() for frame in media.decode(stream)]
    assert len(frames) == 17
    unique = len({sha256(frame.tobytes()).hexdigest() for frame in frames})
    assert unique > 1
    strip = Image.new("RGB", (256 * 3, 256))
    for column, index in enumerate((0, 8, 16)):
        strip.paste(frames[index], (256 * column, 0))
    strip.save(folder / "frames-01-09-17.png")
    return {"frames": len(frames), "unique_decoded_frames": unique,
            "first_last_mae_rgb": rgb_delta(frames[0], frames[-1]),
            "source_png_sha256": source, "width": 256, "height": 256, "fps": 24}


def graph_review(folder, stage):
    workflow = load(folder / "authored.workflow.json")
    prompt = load(folder / "authored.prompt.json")
    scopes = [workflow, *workflow.get("definitions", {}).get("subgraphs", [])]
    layout_nodes = 0
    for scope in scopes:
        for node in scope["nodes"]:
            pos, size = node["pos"], node["size"]
            if isinstance(pos, dict):
                pos = [pos["0"], pos["1"]]
            if isinstance(size, dict):
                size = [size["0"], size["1"]]
            assert len(pos) == len(size) == 2 and all(isfinite(x) for x in (*pos, *size))
            assert min(size) > 0
            layout_nodes += 1
    if stage == "still":
        _, receipt = assess(workflow, prompt)
        assert receipt["structure"] == "pass"
        return layout_nodes
    nodes = {str(node["id"]): node for node in workflow["nodes"]}
    assert len(nodes) == len(workflow["nodes"]) and set(nodes) == set(prompt)
    assert all(node["type"] == prompt[key]["class_type"] for key, node in nodes.items())
    frontend = {}
    for link in links(workflow):
        source, target = str(link["origin_id"]), str(link["target_id"])
        target_slot = nodes[target]["inputs"][link["target_slot"]]
        source_slot = nodes[source]["outputs"][link["origin_slot"]]
        assert target_slot["link"] == link["id"] and link["id"] in source_slot["links"]
        frontend[(target, target_slot["name"])] = (source, link["origin_slot"])
    executable = {(key, name): tuple(value) for key, node in prompt.items()
                  for name, value in node["inputs"].items() if isinstance(value, list)}
    assert frontend == executable
    return layout_nodes


def stage_review(route, stage, source=None):
    folder = HERE / route / stage
    record = load(folder / "render.json")
    assert (route, stage) == (record["route"], record["stage"])
    for key in ("workflow", "prompt"):
        assert digest(folder / f"authored.{key}.json") == record[f"authored_{key}_sha256"]
    layout_nodes = graph_review(folder, stage)
    start, end = (load(folder / f"meter-{boundary}.json") for boundary in ("start", "end"))
    assert start["thread_digest"] == end["thread_digest"]
    assert start["event_utc"] == end["baseline_event_utc"]
    assert dt(start["observed_utc"]) <= dt(end["observed_utc"]) <= dt(record["queued_utc"])
    totals = end["token_delta"]
    assert all(end["total_token_usage"][key] - start["total_token_usage"][key] == value
               for key, value in totals.items())
    assert all(end["tool_calls"][key] - start["tool_calls"][key] == value
               for key, value in end["tool_call_delta"].items())
    pixels = {}
    for role, detail in record["files"].items():
        path = folder / detail["file"]
        assert digest(path) == detail["sha256_file"]
        if stage == "still":
            with Image.open(path) as image:
                assert image.mode == "RGB" and image.size == (detail["width"], detail["height"])
                pixels[role] = sha256(image.tobytes()).hexdigest()
                assert pixels[role] == detail["sha256_rgb"]
    assert source is not None or len(set(pixels.values())) == 3
    return {"author_elapsed_s": end["elapsed_seconds"], "token_delta": totals,
            "uncached_input": totals["input_tokens"] - totals["cached_input_tokens"],
            "tool_call_total": end["tool_call_total"], "server_ms": record["server_ms"],
            "waited_ms": record["waited_ms"], "native_validation_ms": record["native_validation_ms"],
            "meter_start_utc": start["observed_utc"], "meter_end_utc": end["observed_utc"],
            "queued_utc": record["queued_utc"], "ended_utc": record["ended_utc"],
            "thread_digest": start["thread_digest"],
            "frontend_and_api_links_equal": True, "frontend_layout_nodes_checked": layout_nodes,
            "outputs": pixels if stage == "still" else frames_review(folder, record, source)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--route", choices=ROUTES, help="Review one finished arm before the pair is ready")
    args = parser.parse_args()
    fixture_hash = load(HERE / "fixture-lock.json")["workflow_sha256"]
    assert digest(HERE / "starting.workflow.json") == fixture_hash
    routes = (args.route,) if args.route else ROUTES
    evidence = {}
    for route in routes:
        still = stage_review(route, "still")
        video = stage_review(route, "video", digest(HERE / route / "still/hero.png"))
        assert still["thread_digest"] == video["thread_digest"]
        assert dt(still["ended_utc"]) <= dt(video["meter_start_utc"])
        evidence[route] = {"still": still, "video": video}
    summary = {"fixture_sha256": fixture_hash, "arms": evidence}
    if not args.route:
        artokun, official = (evidence[route] for route in ROUTES)
        assert artokun["still"]["thread_digest"] != official["still"]["thread_digest"]
        assert dt(artokun["video"]["ended_utc"]) <= dt(official["still"]["meter_start_utc"])
        summary["paired_still_rgb_equal"] = {
            role: rgb == official["still"]["outputs"][role] for role, rgb in artokun["still"]["outputs"].items()
        }
        with Image.open(HERE / "artokun/still/hero.png") as first, Image.open(HERE / "official/still/hero.png") as second:
            summary["paired_hero_mae_rgb"] = rgb_delta(first, second)
    write(HERE / (f"{args.route}-review.json" if args.route else "independent-review.json"), summary)


if __name__ == "__main__":
    main()
