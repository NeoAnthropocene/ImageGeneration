"""Measure active revision rounds using this worker's sanitized Codex counters."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "brief"))
from meter import COUNTERS, snapshot


def seconds_between(start, finish):
    elapsed = (datetime.fromisoformat(finish) - datetime.fromisoformat(start)).total_seconds()
    if elapsed < 0:
        raise SystemExit("Meter timestamps are out of sequence")
    return elapsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", choices=("official", "ts", "kit"))
    parser.add_argument("round", type=int, choices=range(5), help="0 for setup or 1–4 for a revision")
    parser.add_argument("checkpoint", choices=("start", "end"))
    args = parser.parse_args()

    route = HERE / args.route
    directory = route / f"round-{args.round}"
    target = directory / f"meter-{args.checkpoint}.json"
    if target.exists():
        raise SystemExit("The requested checkpoint already exists")

    current = snapshot()
    if set(current["total_token_usage"]) != set(COUNTERS):
        raise SystemExit("The cumulative token record does not contain all expected counters")
    if args.checkpoint == "end":
        prior = json.loads((directory / "meter-start.json").read_bytes())
    elif args.round:
        prior = json.loads((route / f"round-{args.round - 1}" / "meter-end.json").read_bytes())
    else:
        prior = None

    result = {"route": args.route, "round": args.round, "checkpoint": args.checkpoint, **current}
    if prior:
        if current["thread_digest"] != prior["thread_digest"]:
            raise SystemExit("All revision rounds for a route must use the same editor thread")
        observed_span = seconds_between(prior["observed_utc"], current["observed_utc"])
        event_span = seconds_between(prior["event_utc"], current["event_utc"])
        delta = {key: current["total_token_usage"][key] - prior["total_token_usage"][key] for key in COUNTERS}
        if min(delta.values()) < 0:
            raise SystemExit("The cumulative token counters are out of sequence")
        if args.checkpoint == "start":
            result["excluded_seconds_since_previous_end"] = observed_span
        else:
            uncached = delta["input_tokens"] - delta["cached_input_tokens"]
            if (event_span == 0 or uncached < 0 or delta["reasoning_output_tokens"] > delta["output_tokens"]
                    or delta["total_tokens"] != delta["input_tokens"] + delta["output_tokens"]):
                raise SystemExit("The closing checkpoint does not contain a valid new token event")
            result.update(
                baseline_event_utc=prior["event_utc"],
                active_seconds=observed_span,
                token_event_span_seconds=event_span,
                token_delta={**delta, "uncached_input_tokens": uncached},
            )

    directory.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
