"""Independently verify and summarize the archived Artokun follow-up outputs."""
from argparse import ArgumentParser
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from PIL import Image, ImageChops, ImageStat


HERE = Path(__file__).resolve().parent
PALETTE = ("669933", "993366", "336699", "cc6633")
SEEDS = (47001, 47002, 47003)


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def pixels(path, dimension):
    with Image.open(path) as image:
        assert image.mode == "RGB" and image.format == "PNG" and image.size == (dimension, dimension), path
        image.load()
        return image.copy()


def mae(left, right):
    return mean(ImageStat.Stat(ImageChops.difference(left, right)).mean)


def verify_controls():
    manifest = load(HERE / "control-authoring/manifest.json")
    assert len(manifest) == 8
    expected = {*(f"swatch-{color}" for color in PALETTE), "fox-47000", *(f"fox-{seed}" for seed in SEEDS)}
    assert set(row["name"] for row in manifest) == expected
    assert all(row["graph_equal"] and row["native_static_validation_passed"] for row in manifest)
    edits_path = HERE / "control-edits"
    edits = load(edits_path / "manifest.json")
    sent = load(edits_path / "edits.ops.json")
    replies = load(edits_path / "edits.native.json")["replies"][2:]
    for edit, request, reply in zip(edits, sent, replies, strict=True):
        rendered = HERE.parent / edit["rendered_graph"]
        assert digest(rendered) == edit["rendered_graph_sha256"]
        args = request["args"]
        operation, = args["operations"]
        target = args["workflow"][operation["node_id"]]["inputs"]
        field = operation["input_name"]
        assert target[field] == edit["before"] != edit["after"] == operation["value"]
        target[field] = operation["value"]
        native = json.loads(reply["result"]["content"][0]["text"])["workflow"]
        assert args["workflow"] == native == load(rendered)
        assert not edit["rendered_again"] and edit["native_static_validation_passed"]
    assert len(edits) == 8
    colors = {}
    swatch_server_ms = []
    for color in PALETTE:
        path = HERE / "swatches" / color / "image.png"
        image = pixels(path, 128)
        expected = tuple(bytes.fromhex(color))
        assert image.getextrema() == tuple((value, value) for value in expected), path
        receipt = load(path.with_name("render.json"))
        assert receipt["sha256_png"] == digest(path) and receipt["native_artokun_render_calls"] == 0
        swatch_server_ms.append(receipt["server_ms"])
        colors[color] = {"size": list(image.size), "sha256_png": digest(path), "sha256_rgb": sha256(image.tobytes()).hexdigest()}
    fox = {}
    for seed in SEEDS:
        path = HERE / "fox" / f"seed-{seed}" / "image.png"
        replay = pixels(path, 512)
        paired = {route: mae(pixels(HERE.parent / "real/images" / f"{route}-{seed}.png", 512), replay)
                  for route in ("official", "ts", "kit")}
        receipt = load(path.with_name("render.json"))
        assert receipt["sha256_png"] == digest(path) and receipt["native_artokun_render_calls"] == 0
        fox[seed] = {"mean_abs_rgb_by_archived_route": paired, "sha256_png": digest(path),
                     "sha256_rgb": sha256(replay.tobytes()).hexdigest()}
    fox_warmup_mae = mae(pixels(HERE / "fox/warmup/image.png", 512),
                         pixels(HERE.parent / "real/images/warmup-47000.png", 512))
    return {"swatches": colors, "swatch_server_ms": swatch_server_ms,
            "fox_vs_archived": fox, "fox_warmup_mae": fox_warmup_mae,
            "changed_value_native_edits_matching_rendered_graphs": len(edits)}


def author_window(folder):
    start = load(folder / "meter-start.json")
    end = load(folder / "meter-end.json")
    assert start["thread_digest"] == end["thread_digest"]
    assert start["event_utc"] == end["baseline_event_utc"]
    totals = end["token_delta"]
    assert all(end["total_token_usage"][key] - start["total_token_usage"][key] == value
               for key, value in totals.items())
    assert all(end["tool_calls"][key] - start["tool_calls"][key] == value
               for key, value in end["tool_call_delta"].items())
    assert totals["input_tokens"] + totals["output_tokens"] == totals["total_tokens"]
    return {"editor_seconds": end["elapsed_seconds"], "codex_requests": end["tool_call_total"],
            "uncached_input_tokens": totals["input_tokens"] - totals["cached_input_tokens"],
            **totals}


def summarize_chain(folders, baseline):
    prior = pixels(baseline, 512)
    prior_png_sha = digest(baseline)
    rounds = []
    for folder in folders:
        path = folder / "image.png"
        current = pixels(path, 512)
        receipt = load(folder / "render.json")
        png_sha, rgb_sha = digest(path), sha256(current.tobytes()).hexdigest()
        assert receipt["sha256_png"] == png_sha and receipt["sha256_rgb"] == rgb_sha
        assert receipt["native_artokun_render_calls"] == 0
        assert receipt["unscored"] == (receipt["series"] == "matched")
        if receipt["series"] in ("reference", "matched"):
            metadata = json.loads(current.info["prompt"])
            loader = metadata[receipt["loader"]]
            assert receipt["embedded_reference_sha256_png"] == prior_png_sha
            assert loader["is_changed"] == [prior_png_sha]
        row = {"previous_frame_rgb_mae": mae(prior, current), "sha256_png": png_sha, "sha256_rgb": rgb_sha,
               "server_ms": receipt["server_ms"], "host_wait_ms": receipt["host_wait_ms"],
               "prompt": receipt["prompt"]}
        if (folder / "meter-end.json").exists():
            end = load(folder / "meter-end.json")
            assert datetime.fromisoformat(end["observed_utc"]) <= datetime.fromisoformat(receipt["queued_utc"])
            row["author_window"] = author_window(folder)
        rounds.append(row)
        prior = current
        prior_png_sha = png_sha
    result = {"rounds": rounds, "mean_previous_frame_rgb_mae": mean(row["previous_frame_rgb_mae"] for row in rounds),
              "server_ms": sum(row["server_ms"] for row in rounds),
              "host_wait_ms": sum(row["host_wait_ms"] for row in rounds)}
    if "author_window" in rounds[0]:
        windows = [row["author_window"] for row in rounds]
        result["authoring_totals"] = {key: sum(window[key] for window in windows) for key in windows[0]}
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--controls", action="store_true", help="Review only the deterministic control trials")
    parser.add_argument("--baseline", type=Path, help="PNG for blank-brief seed 63102")
    parser.add_argument("--prompt-only", type=Path, nargs=4, help="Four prompt-only output directories")
    parser.add_argument("--reference", type=Path, nargs=4, help="Four fresh reference output directories")
    parser.add_argument("--matched", type=Path, nargs=4, help="Four matched reference control directories")
    args = parser.parse_args()
    result = verify_controls()
    if not args.controls:
        for key in ("prompt_only", "reference", "matched"):
            result[key] = summarize_chain(getattr(args, key), args.baseline)
        assert [row["prompt"] for row in result["matched"]["rounds"]] == [
            row["prompt"] for row in result["prompt_only"]["rounds"]]
    (HERE / ("control-review.json" if args.controls else "independent-review.json")).write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
