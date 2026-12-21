"""Launch the pinned official MCP over stdio with a disposable CLI profile."""
import json
import os
from pathlib import Path
import site
import sys


here = Path(__file__).resolve().parent
work = here.parents[1] / "work" / "real-mcp"
vendor = work / "vendor"
cli = Path(sys.executable).with_name("comfy.exe")
assert cli.is_file() and (vendor / "comfy_mcp").is_dir()
home = work / "profile"
for folder in ("AppData/Local", "AppData/Roaming", "tmp"):
    (home / folder).mkdir(parents=True, exist_ok=True)
env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "COMSPEC", "PATHEXT", "WINDIR") if k in os.environ}
env.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData/Roaming"),
           LOCALAPPDATA=str(home / "AppData/Local"), TEMP=str(home / "tmp"), TMP=str(home / "tmp"),
           COMFY_BIN=str(cli), COMFY_LOCAL_URL="http://127.0.0.1:18765",
           COMFY_NO_UPDATE_CHECK="1", COMFY_NO_TELEMETRY="1", DO_NOT_TRACK="1",
           PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", NO_PROXY="127.0.0.1,localhost",
           HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1")
os.environ.clear()
os.environ.update(env)
os.chdir(work)
graph = json.loads((here / "workflow.json").read_bytes())
graph["10"]["inputs"]["filename_prefix"] = "real_agent"
for seed in (47001, 47002, 47003):
    graph["8"]["inputs"]["seed"] = seed
    (work / f"{seed}.json").write_text(json.dumps(graph), encoding="utf-8")

sys.path.insert(0, str(vendor))
site.addsitedir(str(vendor))
import comfy_mcp.server

comfy_mcp.server.main()
