"""Summarize Official MCP native receipts without retaining raw arguments or replies."""
from collections import Counter
from hashlib import sha256
import json

from fixture import HERE, WORK, write


def main():
    root = WORK / "arms" / "official"
    outputs = {}
    for path in sorted(root.glob("*-native.jsonl")):
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        calls = Counter(row["tool"] for row in rows)
        validation = []
        for row in rows:
            if row["tool"] == "validate_workflow" and not row["result"].get("isError"):
                verdict = json.loads(row["result"]["content"][0]["text"])
                validation.append({key: verdict[key] for key in ("workflow", "valid", "error_count", "warning_count")})
        outputs[path.name] = {"sha256": sha256(path.read_bytes()).hexdigest(),
                              "archived_native_calls": dict(calls),
                              "mcp_error_results": sum(bool(row["result"].get("isError")) for row in rows),
                              "validation": validation}
    for path in sorted(root.glob("*-direct-metadata.jsonl")):
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        outputs[path.name] = {"sha256": sha256(path.read_bytes()).hexdigest(),
                              "manual_metadata_requests": dict(Counter(row["method"] for row in rows))}
    write(HERE / "official-native-accounting.json", outputs)


if __name__ == "__main__":
    main()
