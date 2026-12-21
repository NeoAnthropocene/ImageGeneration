"""Local comparison harness. Run with the ComfyUI interpreter from this workspace."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from PIL import Image

root = Path(__file__).resolve().parents[1]
work = root / "work" / "mcp"
vendor = work / "vendor"
cli = Path(sys.executable).with_name("comfy.exe")
assert cli.exists() and vendor.is_dir()
home = work / "home"
for folder in ("AppData/Local", "AppData/Roaming", "tmp"):
    (home / folder).mkdir(parents=True, exist_ok=True)
env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "COMSPEC", "PATHEXT", "WINDIR") if k in os.environ}
env.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData/Roaming"),
           LOCALAPPDATA=str(home / "AppData/Local"), TEMP=str(home / "tmp"), TMP=str(home / "tmp"),
           COMFY_BIN=str(cli), COMFY_LOCAL_URL="http://127.0.0.1:18765",
           COMFY_NO_UPDATE_CHECK="1", COMFY_NO_TELEMETRY="1", DO_NOT_TRACK="1",
           PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", NO_PROXY="127.0.0.1,localhost",
           HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1")
imports = [str(vendor)]
if "--release-tools" in sys.argv:
    assert (work / "release" / "comfy_mcp").is_dir()
    imports.insert(0, str(work / "release"))
entry = f"import sys,site; sys.path[:0]={imports!r}; site.addsitedir({str(vendor)!r}); import comfy_mcp, comfy_mcp.server as s; print(comfy_mcp.__version__,file=sys.stderr); s.main()"
serial = 0


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def rpc(method, **params):
    global serial
    serial += 1
    payload = dict(jsonrpc="2.0", method=method, params=params)
    if not method.startswith("notifications/"):
        payload["id"] = serial
    start = time.perf_counter()
    proc.stdin.write(compact(payload) + b"\n")
    proc.stdin.flush()
    if "id" not in payload:
        return
    while True:
        line = proc.stdout.readline()
        assert line, "MCP server disconnected"
        response = json.loads(line)
        if response.get("id") == serial:
            break
    ms = round(1000 * (time.perf_counter() - start), 2)
    assert "result" in response, response
    result = response["result"]
    print(params.get("name", method), ms, "ms", len(compact(result)), "result bytes", flush=True)
    assert not result.get("isError"), result
    return result


def call(tool, **arguments):
    return rpc("tools/call", name=tool, arguments=arguments)


start = time.perf_counter()
with subprocess.Popen([sys.executable, "-c", entry], cwd=work, env=env,
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
    try:
        hello = rpc("initialize", protocolVersion="2025-11-25", capabilities={},
                    clientInfo={"name": "local-check", "version": "1"})
        print("Spawn to initialize", round((time.perf_counter() - start)*1000, 2), "ms",
              hello["serverInfo"], "instruction bytes", len(hello.get("instructions", "").encode()))
        rpc("notifications/initialized")
        listing = rpc("tools/list")
        assert not listing.get("nextCursor")
        tools = listing["tools"]
        print("Tools", len(tools), len(compact(tools)), "bytes", [t["name"] for t in tools], flush=True)
        if "--release-tools" in sys.argv:
            sys.exit()
        info = call("server_info")
        print(str(info)[:500])
        node = call("nodes", action="get", name="EmptyImage")
        assert "EmptyImage" in str(node) and "color" in str(node)
        path = work / "graph.json"
        for i, color in enumerate([0x336699, 0xCC6633, 0x669933, 0x993366]):
            graph = {"1": {"class_type": "EmptyImage", "_meta": {"title": "Swatch"},
                           "inputs": dict(width=128, height=128, batch_size=1, color=color)},
                     "2": {"class_type": "SaveImage", "_meta": {"title": "Save"},
                           "inputs": dict(images=["1", 0], filename_prefix="agent_mcp")}}
            path.write_bytes(compact(graph))
            if i == 0:
                status = call("validate_workflow", workflow_path=str(path))
                print(str(status)[:900], flush=True)
                verdict = json.loads(status["content"][0]["text"])
                assert verdict["valid"] and not verdict["spends_credits"]
                assert verdict["object_info_source"]["port"] == 18765
            output = root / "work/server/output"
            previous = set(output.glob("agent_mcp_*.png"))
            result = call("run_workflow", workflow_path=str(path), wait=True)
            if not i:
                print(str(result)[:1400], flush=True)
            saved, = set(output.glob("agent_mcp_*.png")) - previous
            with Image.open(saved) as im:
                expected = tuple(color.to_bytes(3, "big"))
                assert im.size == (128, 128) and im.convert("RGB").getcolors() == [(128*128, expected)]
                print(saved.name, im.size, expected, flush=True)
    finally:
        proc.stdin.close()
