"""Run pinned Artokun compact behind a read-only ComfyUI metadata bridge."""

import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from threading import Thread, Timer
import urllib.error
import urllib.request


HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / "work" / "intel-artokun"
RUNTIME = WORK / "runtime"
GUARD = HERE / "security" / "loopback-guard.cjs"
SOURCE = "http://127.0.0.1:18765"
SAFE_ACTIONS = {
    "get_workflow": {"query", "strip", "slice", "list", "analyze", "get"},
    "create_workflow": {"modify", "validate", "node_info", "create"},
    "visualize_workflow": {"render", "render_hierarchical", "to_dsl", "from_dsl"},
    "get_system_stats": {"stats"},
}
SAFE_FILENAME = "benchmark.json"
MAX_REPLY = 32 * 1024 * 1024
COMPACT = ["list_tools", "describe_tool", "call_tool"]


@contextmanager
def bridge(workflow=None):
    trace = []
    workflow_json = json.dumps(workflow).encode() if workflow is not None else None
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, data):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path, _, query = self.path.partition("?")
            trace.append(f"GET {path}")
            if self.path == "/health":
                self.reply(200, b'{"ready":true}')
            elif workflow_json is not None and path in {
                "/userdata/workflows%2Fbenchmark.json", "/userdata/workflows/benchmark.json",
                "/api/userdata/workflows%2Fbenchmark.json", "/api/userdata/workflows/benchmark.json",
            }:
                self.reply(200, workflow_json)
            elif workflow_json is not None and path in {"/userdata", "/api/userdata"}:
                self.reply(200, b'["benchmark.json"]')
            elif query in {"", "clientId=comfyui-mcp"} and (
                path in {"/object_info", "/system_stats", "/features"} or
                re.fullmatch(r"/object_info/[A-Za-z0-9._+-]+", path)
            ):
                try:
                    with opener.open(SOURCE + path, timeout=15) as result:
                        payload = result.read(MAX_REPLY + 1)
                        if len(payload) > MAX_REPLY:
                            self.reply(502, b'{"error":"metadata too large"}')
                            return
                        self.reply(result.status, payload)
                except (urllib.error.URLError, TimeoutError):
                    self.reply(502, b'{"error":"approved metadata server unavailable"}')
            else:
                self.reply(403, b'{"error":"endpoint denied"}')

        def do_POST(self):
            trace.append("POST denied")
            self.reply(403, b'{"error":"method denied"}')

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port, trace
        finally:
            server.shutdown()
            thread.join()


def command(port, probe=None):
    scratch = WORK / "scratch"
    for path in (scratch, scratch / "profile", scratch / "data", scratch / "temp"):
        path.mkdir(parents=True, exist_ok=True)
    profile, data, temp = (scratch / component for component in ("profile", "data", "temp"))
    env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR") if key in os.environ}
    env.update({
        "USERPROFILE": str(profile), "APPDATA": str(profile), "LOCALAPPDATA": str(profile),
        "TEMP": str(temp), "TMP": str(temp), "ARTOKUN_SNAPSHOT_PORT": str(port),
        "COMFYUI_MCP_DATA_DIR": str(data), "COMFYUI_MCP_ENV_FILE": str(profile / "empty.env"),
        "COMFYUI_MCP_LOCAL_TARGET_FILE": str(profile / "empty-target.json"),
        "COMFYUI_MCP_PANEL_AUTOINSTALL": "0", "COMFYUI_MCP_AUTOUPDATE": "0",
        "COMFYUI_MCP_NO_SHARP": "1", "COMFYUI_MCP_BLIND": "1",
        "COMFYUI_URL": f"http://127.0.0.1:{port}", "COMFYUI_MCP_FORCE_REMOTE": "1",
        "COMFYUI_MCP_TOOL_ALLOW": ",".join(SAFE_ACTIONS),
        "COMFYUI_MCP_TOOL_ACTION_ALLOW": ",".join(
            f"{name}:{action}" for name, actions in SAFE_ACTIONS.items() for action in sorted(actions)
        ),
    })
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Node is unavailable")
    args = [node, "--permission", f"--allow-fs-read={RUNTIME}", f"--allow-fs-read={scratch}",
            f"--allow-fs-read={GUARD}", f"--allow-fs-write={scratch}", "--require", str(GUARD)]
    if probe is None:
        args += [str(RUNTIME / "node_modules" / "comfyui-mcp" / "dist" / "index.js"), "--compact"]
    else:
        args += ["-e", probe]
    return args, {"cwd": scratch, "env": env}


def safe_call(name, args):
    if name not in SAFE_ACTIONS or not isinstance(args, dict):
        raise ValueError(f"Tool denied: {name}")
    actions = SAFE_ACTIONS[name]
    if (actions and args.get("action") not in actions) or (not actions and args):
        raise ValueError(f"Action denied: {name}")
    if any(key in args for key in ("path", "image_path", "source_path", "url", "destination")):
        raise ValueError("File paths and remote sources are denied")
    if "filename" in args and args["filename"] != SAFE_FILENAME:
        raise ValueError("Only the benchmark workflow is available by filename")
    return {"name": name, "args": args}


def requests(operations):
    yield {"id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "artokun-local-benchmark", "version": "1"}
    }}
    yield {"method": "notifications/initialized"}
    yield {"id": 2, "method": "tools/list"}
    for seq, operation in enumerate(operations, 3):
        mode = operation["mode"]
        if mode == "list_tools":
            arguments = {}
        elif mode == "describe_tool" and operation.get("name") in SAFE_ACTIONS:
            arguments = {"name": operation["name"]}
        elif mode == "call_tool":
            arguments = safe_call(operation["name"], operation.get("args", {}))
        else:
            raise ValueError(f"Compact operation denied: {mode}")
        yield {"id": seq, "method": "tools/call", "params": {"name": mode, "arguments": arguments}}


def run(operations, workflow=None):
    messages = list(requests(operations))
    with bridge(workflow) as (port, trace):
        args, kwargs = command(port)
        with subprocess.Popen(args, **kwargs, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, encoding="utf-8") as node:
            replies = []
            failure = None
            deadline = Timer(45, node.kill)
            deadline.start()
            try:
                for message in messages:
                    node.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
                    node.stdin.flush()
                    if "id" not in message:
                        continue
                    while line := node.stdout.readline():
                        reply = json.loads(line)
                        if reply.get("id") == message["id"]:
                            break
                    else:
                        raise RuntimeError("Artokun closed its stdio before replying")
                    replies.append(reply)
                    if message["id"] == 2:
                        names = [entry["name"] for entry in reply.get("result", {}).get("tools", [])]
                        if sorted(names) != sorted(COMPACT):
                            raise RuntimeError(f"Unexpected MCP tools: {names}")
            except (OSError, ValueError, RuntimeError) as error:
                failure = error
            finally:
                deadline.cancel()
                node.terminate()
                _, log = node.communicate(timeout=5)
        if failure is not None:
            raise RuntimeError(f"{failure}\n{log}") from failure
        return {"replies": replies, "bridge_requests": trace, "server_log": log}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operations", type=Path, help="JSON list of compact operation objects")
    parser.add_argument("--workflow", type=Path, help="Register exactly this approved file as benchmark.json")
    arguments = parser.parse_args()
    operations = json.loads(arguments.operations.read_text(encoding="utf-8"))
    workflow = json.loads(arguments.workflow.read_text(encoding="utf-8")) if arguments.workflow else None
    print(json.dumps(run(operations, workflow), indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
