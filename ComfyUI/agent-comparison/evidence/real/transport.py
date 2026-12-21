"""Stdio MCP sessions used by the local model harness."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


here = Path(__file__).resolve().parent
work = here.parents[1] / "work"


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


@contextmanager
def session(route):
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "COMSPEC", "PATHEXT", "WINDIR", "TEMP", "TMP")
           if k in os.environ}
    if route == "kit":
        folder = work / "real-recipe"
        script = folder / "comfy_agent.py"
        digest = hashlib.sha256(script.read_bytes()).hexdigest()
        if digest != "e632a57bb9f3654272cfc752efa4780c607a720786b74be01a0715da6bfd994b" or (folder / "comfy-agent.local.json").exists():
            raise RuntimeError("Unexpected Recipe Kit source or local config")
        command = [sys._base_executable, "-IS", str(script), "mcp"]
        env.update(COMFY_URL="http://127.0.0.1:18765", COMFY_AGENT_OUT=str(folder / "outputs"), COMFY_AGENT_MCP_WAIT="900",
                   NO_PROXY="127.0.0.1,localhost")
        name = "generate"
    elif route == "official":
        folder = work / "real-mcp"
        command = [sys.executable, "-B", str(here / "launch_mcp.py")]
        name = "run_workflow"
    else:
        raise ValueError(route)
    serial = 0

    def request(method, **params):
        nonlocal serial
        serial += 1
        message = dict(jsonrpc="2.0", method=method, params=params)
        if method != "notifications/initialized":
            message["id"] = serial
        proc.stdin.write(compact(message) + b"\n")
        proc.stdin.flush()
        if "id" not in message:
            return
        while True:
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError(f"{route} closed the MCP connection")
            response = json.loads(line)
            if response.get("id") == serial:
                if "error" in response:
                    raise RuntimeError(response["error"])
                return response["result"]

    start = time.perf_counter()
    with subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            hello = request("initialize", protocolVersion="2025-11-25", capabilities={},
                            clientInfo={"name": "local-check", "version": "1"})
            request("notifications/initialized")
            initialized = time.perf_counter()
            listing = request("tools/list")
            listed = time.perf_counter()
            assert not listing.get("nextCursor")
            tools = listing["tools"]
            tool, = [item for item in tools if item["name"] == name]
            setup = dict(server=hello["serverInfo"], init_ms=round((initialized-start)*1000, 2),
                         list_ms=round((listed-initialized)*1000, 2), tools=len(tools),
                         tools_bytes=len(compact(tools)), selected_bytes=len(compact(tool)),
                         instructions_bytes=len(hello.get("instructions", "").encode()))
            (folder / "setup.json").write_bytes(compact(setup))
            yield tool, lambda args: request("tools/call", name=name, arguments=args)
        finally:
            proc.stdin.close()
