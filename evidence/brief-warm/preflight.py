"""Reproduce the failed CLI lookup and verify fixed native calls without rendering."""
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch
from urllib.request import build_opener, ProxyHandler

import official


HTTP = build_opener(ProxyHandler({}))
PROBES = [
    ("models", {"query": "z_image_turbo", "folder": "diffusion_models"}),
    ("models", {"query": "qwen_3_4b", "folder": "text_encoders"}),
    ("models", {"query": "ae.safetensors", "folder": "vae"}),
] + [("nodes", {"action": "get", "name": name}) for name in (
    "UNETLoader", "CLIPLoader", "VAELoader", "CLIPTextEncode", "ConditioningZeroOut",
    "EmptySD3LatentImage", "ModelSamplingAuraFlow", "KSampler", "VAEDecode", "SaveImage",
)]


def get(endpoint):
    with HTTP.open(f"http://127.0.0.1:18765/{endpoint}", timeout=10) as response:
        return json.load(response)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def probe(call, tool, args):
    start = perf_counter()
    result = call(tool, args)
    messages = [item["text"] for item in result.get("content", []) if item["type"] == "text"]
    # MCP isError is insufficient for older tool error envelopes.
    failure = result.get("isError", False) or any("could not start comfy-cli" in line.casefold() for line in messages)
    return {"tool": tool, "args": args, "error": failure, "elapsed_ms": round(1000 * (perf_counter() - start), 2),
            "result_sha256": sha256(official.json_bytes(result)).hexdigest()}, result


async def pipe_probe():
    start = perf_counter()
    try:
        proc = await asyncio.create_subprocess_exec(str(official.CLI), "--version", stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE, env=official._environment())
        stdout, stderr = await proc.communicate()
        return {"exit_code": proc.returncode, "version_confirmed": b"1.15.0" in stdout + stderr,
                "elapsed_ms": round(1000 * (perf_counter() - start), 2)}
    except OSError as error:
        return {"error": type(error).__name__, "winerror": error.winerror,
                "elapsed_ms": round(1000 * (perf_counter() - start), 2)}


def main():
    started = utc()
    old_dir = official.HERE.parent / "brief"
    source = json.loads((old_dir / "source-verification.json").read_bytes())
    server_hash = sha256((official.MCP / "vendor" / "comfy_mcp" / "server.py").read_bytes()).hexdigest()
    assert server_hash == source["official_mcp"]["server_py_sha256"]
    expected_skills = json.loads((old_dir / "official-skills-inventory.json").read_bytes())
    assert expected_skills == {"pin": official.PIN, "files": official.inventory()}
    before_queue, before_history = get("queue"), get("history")
    assert not any(before_queue.values()) and not before_history
    system = get("system_stats")
    assert system["devices"][0]["type"] == "cuda"
    assert {"--offline", "--disable-all-custom-nodes", "--disable-assets", "--disable-product-tips", "--disable-auto-launch"}.issubset(system["system"]["argv"])

    env = official._environment()
    legacy = dict(env, COMFY_BIN=str(Path(sys.executable).with_name("comfy.exe")), PATH=os.environ.get("PATH", ""))
    assert not Path(legacy["COMFY_BIN"]).exists(), "Launch the regression with default system Python"
    started_legacy = perf_counter()
    with patch.object(official, "_environment", return_value=legacy), official.session() as (_, call):
        old_setup_ms = round(1000 * (perf_counter() - started_legacy), 2)
        before = [probe(call, tool, args)[0] for tool, args in PROBES]
    assert all(row["error"] for row in before), before

    fixture_dir = official.WORK / "warm-regression"
    fixture_dir.mkdir(exist_ok=True)
    fixture = json.loads((old_dir / "official-authored.json").read_bytes())["graph"]
    (fixture_dir / "authored.json").write_bytes(official.json_bytes(fixture))
    started_fixed = perf_counter()
    with patch.object(official, "GRAPHS", fixture_dir), official.session() as (_, call):
        fixed_setup_ms = round(1000 * (perf_counter() - started_fixed), 2)
        after = [probe(call, tool, args)[0] for tool, args in PROBES]
        validation, result = probe(call, "validate_workflow", {"workflow_path": "authored.json"})
        valid = (result.get("structuredContent") or {}).get("valid") is True
        if not valid:
            for item in result["content"]:
                if item["type"] == "text" and item["text"].lstrip().startswith("{"):
                    valid |= json.loads(item["text"]).get("valid") is True
    assert not any(row["error"] for row in after), after
    assert valid and not validation["error"], validation
    assert get("queue") == before_queue and get("history") == before_history
    for arg_index, arg in enumerate(system["system"]["argv"]):
        prefix = str(official.WORK.parents[1]) + os.sep
        if arg.startswith(prefix):
            system["system"]["argv"][arg_index] = "<workspace>/" + Path(arg).relative_to(official.WORK.parents[1]).as_posix()
    evidence = {"started_utc": started, "finished_utc": utc(), "system": system, "skill_files_verified": 48,
                "mcp_source_sha256": server_hash, "regression_scope": "Three model searches and ten node lookups covering the prior failure pattern; exact historic argument strings were not retained.",
                "legacy_setup_ms": old_setup_ms, "fixed_setup_ms": fixed_setup_ms, "legacy_missing_cli": True,
                "workspace_cli": "python313/Scripts/comfy.exe", "workspace_interpreter": "python313/Scripts/python.exe",
                "legacy": before, "fixed": after, "validation": {**validation, "valid": valid},
                "async_cli_subprocess": asyncio.run(pipe_probe()), "history_count": 0, "queue_empty": True}
    (official.HERE / "preflight.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("13 of 13 legacy calls failed; 13 of 13 fixed calls and official validation passed.")
    print("Windows asynchronous subprocess probe:", evidence["async_cli_subprocess"])


if __name__ == "__main__":
    main()
