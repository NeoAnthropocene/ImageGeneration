"""Summarize Artokun native operations without archiving reply bodies or arguments."""
from collections import Counter
from hashlib import sha256

from fixture import HERE, WORK, load, write


def main():
    root = WORK / "arms" / "artokun"
    stages = {}
    for stage in ("still", "video"):
        batches = []
        operation_counts = Counter()
        errors = 0
        bridge_gets = 0
        for ops_path in sorted(root.glob(f"{stage}-*.ops.json")):
            receipt_path = ops_path.with_name(ops_path.name.replace(".ops.", ".receipt."))
            receipt = load(receipt_path)
            operations = load(ops_path)
            replies = receipt["replies"]
            if isinstance(replies, dict):
                replies = list(replies.values())
            assert len(replies) == len(operations) + 2
            batch_errors = sum(bool(reply.get("error") or reply.get("result", {}).get("isError"))
                               for reply in replies[2:])
            errors += batch_errors
            actions = []
            for operation in operations:
                mode = operation["mode"]
                operation_counts[mode] += 1
                actions.append({"mode": mode, "tool": operation.get("name"),
                                "action": operation.get("args", {}).get("action")})
            gets = len(receipt["bridge_requests"])
            bridge_gets += gets
            batches.append({"file": receipt_path.name, "sha256": sha256(receipt_path.read_bytes()).hexdigest(),
                            "operations": actions, "mcp_error_results": batch_errors,
                            "metadata_bridge_requests": gets})
        stages[stage] = {"archived_native_calls": dict(operation_counts), "error_results": errors,
                         "metadata_bridge_requests": bridge_gets, "sessions": len(batches),
                         "protocol_messages": len(batches) * 3, "batches": batches}
    write(HERE / "artokun-native-accounting.json", stages)


if __name__ == "__main__":
    main()
