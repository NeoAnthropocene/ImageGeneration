"""Snapshot Codex token counters from this worker's own session."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re


COUNTERS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens",
            "output_tokens", "reasoning_output_tokens", "total_tokens")


def snapshot():
    thread = os.environ.get("CODEX_THREAD_ID", "")
    if not re.fullmatch(r"[A-Za-z0-9-]+", thread):
        raise SystemExit("The current worker has no usable CODEX_THREAD_ID")
    sessions = Path.home() / ".codex" / "sessions"
    paths = list(sessions.rglob(f"*-{thread}.jsonl"))
    if len(paths) != 1:
        raise SystemExit(f"Expected one session file for this worker, found {len(paths)}")
    session = paths[0]
    if not session.resolve().is_relative_to(sessions.resolve()):
        raise SystemExit("The matching worker session resolves outside the session directory")
    latest = None
    with session.open(encoding="utf-8") as stream:
        for line in stream:
            if '"token_count"' not in line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            body = event.get("payload") or {}
            if event.get("type") != "event_msg" or body.get("type") != "token_count":
                continue
            usage = (body.get("info") or {}).get("total_token_usage")
            if isinstance(usage, dict):
                latest = (event.get("timestamp"), {name: usage[name] for name in COUNTERS if type(usage.get(name)) is int})
    if not latest or not latest[0] or not latest[1]:
        raise SystemExit("No cumulative token-count event in this worker's session")
    timestamp, usage = latest
    return {"thread_digest": sha256(thread.encode()).hexdigest()[:16],
            "observed_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "event_utc": timestamp, "total_token_usage": usage}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write the sanitized snapshot to this JSON file")
    parser.add_argument("--baseline", type=Path, help="Add elapsed wall time and token deltas from a previously saved snapshot")
    args = parser.parse_args()
    result = snapshot()
    if args.baseline:
        baseline = json.loads(args.baseline.read_bytes())
        if baseline["thread_digest"] != result["thread_digest"]:
            raise SystemExit("The baseline belongs to a different worker thread")
        end = datetime.fromisoformat(result["observed_utc"])
        start = datetime.fromisoformat(baseline["observed_utc"])
        earlier = baseline["total_token_usage"]
        final = result["total_token_usage"]
        delta = {key: final[key] - earlier[key] for key in final.keys() & earlier.keys()}
        if end < start or not delta or min(delta.values()) < 0:
            raise SystemExit("The baseline counters or time are out of sequence")
        result.update(baseline_event_utc=baseline["event_utc"], elapsed_seconds=(end - start).total_seconds(),
                      token_delta=dict(sorted(delta.items())))
    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
