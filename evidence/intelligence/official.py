"""Local-only benchmark adapter for official Comfy MCP 0.11.0 and pinned skills."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import site
import subprocess
import sys


HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / "work"
MCP = WORK / "intel-mcp"
GRAPHS = WORK / "intel-official"
SCRIPTS = WORK.parents[1] / "python313" / "Scripts"
PYTHON = SCRIPTS / "python.exe"
CLI = SCRIPTS / "comfy.exe"
PIN = "919ca17db5f3782353118bf2b96ddeb93ca70c0a"
SKILLS = WORK / "intel-skills" / f"comfy-skills-{PIN}"
GROUPS = {
    "local-command": "claude-code-local/commands/**/*.md",
    "cloud-skill": "claude-code/skills/**/*.md",
    "cloud-command": "claude-code/commands/**/*.md",
    "cloud-portable": "skills/**/*.md",
    "cloud-openclaw": "openclaw/**/*.md",
    "sdk-skill": "claude-code-sdk/skills/**/*.md",
}
PAGE_CHARS = 6000
VALIDATION_FILES = {"fixture.json", "still.workflow.json", "still.prompt.json", "video.workflow.json", "video.prompt.json", "image.json", "video.json"}
RENDER_FILES = {"image.json", "video.json"}
CATALOGUE = {
    "skill_index": "No arguments. List all 48 official docs with path, scope, lengths and page counts. Cloud and SDK docs are informational here.",
    "skill_page": "Arguments path (exact path from skill_index), page (1-based optional, default 1). Read a page of verbatim official documentation.",
    "nodes": "Arguments action (get/search), name (exact class type for get) or query (specific keyword(s) for search). Consult the live local schema.",
    "models": "Arguments query (model name substring), optional folder (diffusion_models, unet, text_encoders, clip, vae or checkpoints). Search installed local models.",
    "validate_workflow": "Argument workflow_path. Check a scoped fixture or authored workflow with official Comfy MCP.",
    "list_workflow_slots": "Argument workflow_path. Inspect exposed fields in a scoped workflow.",
    "list_workflow_notes": "Argument workflow_path. Inspect notes in a scoped workflow.",
    "run_workflow": "Dispatcher only. Arguments workflow_path (image.json or video.json), for a vetted graph.",
}


def inventory():
    files = {}
    for scope, glob in GROUPS.items():
        for path in sorted(SKILLS.glob(glob)):
            data = path.read_bytes()
            text = data.decode("utf-8")
            files[path.relative_to(SKILLS).as_posix()] = {
                "scope": scope, "bytes": len(data), "characters": len(text),
                "pages": (len(text) + PAGE_CHARS - 1) // PAGE_CHARS,
                "sha256": sha256(data).hexdigest(),
            }
    assert len(files) == 48
    return files


def core_documents(files):
    paths = [path for path, meta in files.items() if meta["scope"] in {"local-command", "cloud-skill", "cloud-openclaw", "sdk-skill"}]
    return "\n\n".join(f"=== {path} ({files[path]['scope']}) ===\n{(SKILLS / path).read_bytes().decode('utf-8')}" for path in paths)


def json_bytes(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def _environment():
    env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "COMSPEC", "PATHEXT", "WINDIR") if key in os.environ}
    env["PATH"] = os.pathsep.join((str(SCRIPTS), env.get("PATH", "")))
    home = MCP / "profile"
    for name in ("AppData/Local", "AppData/Roaming", "tmp"):
        (home / name).mkdir(parents=True, exist_ok=True)
    return dict(env, HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData/Roaming"),
                LOCALAPPDATA=str(home / "AppData/Local"), TEMP=str(home / "tmp"), TMP=str(home / "tmp"),
                COMFY_BIN=str(CLI), COMFY_LOCAL_URL="http://127.0.0.1:18765",
                COMFYUI_URL="http://127.0.0.1:18765", COMFY_NO_UPDATE_CHECK="1", COMFY_NO_TELEMETRY="1",
                DO_NOT_TRACK="1", PYTHONUTF8="1", NO_PROXY="127.0.0.1,localhost",
                HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1")


@contextmanager
def session(*, dispatch=False):
    files = inventory()
    if not PYTHON.is_file() or not CLI.is_file():
        raise FileNotFoundError(f"Workspace Python and Comfy CLI are required under {SCRIPTS}")
    GRAPHS.mkdir(exist_ok=True)
    cmd = [str(PYTHON), "-B", str(Path(__file__).resolve()), "serve"]
    with subprocess.Popen(cmd, cwd=GRAPHS, env=_environment(), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        serial = 0

        def request(method, **params):
            nonlocal serial
            serial += 1
            message = dict(jsonrpc="2.0", method=method, params=params)
            if method != "notifications/initialized":
                message["id"] = serial
            proc.stdin.write(json_bytes(message) + b"\n")
            proc.stdin.flush()
            if "id" not in message:
                return
            for line in proc.stdout:
                reply = json.loads(line)
                if reply.get("id") == serial:
                    if "error" in reply:
                        raise RuntimeError(reply["error"])
                    return reply["result"]
            raise RuntimeError("Official MCP closed its connection")

        def call(name, arguments):
            args = dict(arguments)
            if name == "skill_index" and not args:
                return files
            if name == "skill_page" and set(args) in ({"path"}, {"path", "page"}):
                path, page = args["path"], args.get("page", 1)
                if path not in files or type(page) is not int or not 1 <= page <= files[path]["pages"]:
                    raise ValueError("Invalid skill path or page")
                data = (SKILLS / path).read_bytes()
                assert files[path]["sha256"] == sha256(data).hexdigest()
                offset = (page - 1) * PAGE_CHARS
                return dict(path=path, page=page, pages=files[path]["pages"], text=data.decode("utf-8")[offset:offset + PAGE_CHARS])
            if name == "models" and set(args) in ({"query"}, {"query", "folder"}):
                if args.get("folder", "") not in {"", "diffusion_models", "unet", "text_encoders", "clip", "vae", "checkpoints"}:
                    raise ValueError("Choose a local model folder from the catalogue")
                name = "search_models"
            elif name == "nodes" and (args.get("action"), set(args)) in (("get", {"action", "name"}), ("search", {"action", "query"})):
                if args["action"] == "search":
                    args["exclude_api"] = True
            elif name in {"validate_workflow", "list_workflow_slots", "list_workflow_notes", "run_workflow"} and set(args) == {"workflow_path"}:
                allowed = (RENDER_FILES if dispatch else set()) if name == "run_workflow" else VALIDATION_FILES
                if args["workflow_path"] not in allowed:
                    raise ValueError("Use a workflow filename allowed for this action")
                path = GRAPHS / args["workflow_path"]
                if not path.is_file() or path.resolve().parent != GRAPHS.resolve():
                    raise ValueError("Workflow is absent from the benchmark folder")
                if name == "run_workflow":
                    args.update(wait=True, timeout_seconds=300)
            else:
                raise ValueError("Action or argument keys are outside the offered catalogue")
            return request("tools/call", name=name, arguments=args)

        try:
            initialized = request("initialize", protocolVersion="2025-11-25", capabilities={},
                                  clientInfo={"name": "brief-benchmark", "version": "1"})
            request("notifications/initialized")
            listing = request("tools/list")
            assert initialized["serverInfo"]["version"] == "0.11.0"
            assert {"search_models", "nodes", "validate_workflow", "list_workflow_slots", "list_workflow_notes", "run_workflow"} <= {tool["name"] for tool in listing["tools"]}
            yield CATALOGUE, call
        finally:
            proc.stdin.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        site.addsitedir(str(MCP / "vendor"))
        import comfy_mcp.server

        comfy_mcp.server.main()
    elif sys.argv[1:] == ["inventory"]:
        files = inventory()
        (HERE / "official-skills-inventory.json").write_text(json.dumps({"pin": PIN, "files": files}, indent=2) + "\n", encoding="utf-8")
        (WORK / "intel-skills" / "core-documents.txt").write_bytes(core_documents(files).encode("utf-8"))
