# Comfy MCP and Comfy Skills | Local test record

16 December 2026 • [MCP metadata](https://api.github.com/repos/Comfy-Org/comfy-mcp) • 407 stars, 64 forks, pushed 15 December at 08:21 UTC. [MCP main 702d6de](https://github.com/Comfy-Org/comfy-mcp/tree/702d6ded8176fe9fcac9b8bd168de7385e66a089) • [AGPL-3.0-or-later or commercial](https://github.com/Comfy-Org/comfy-mcp/blob/702d6ded8176fe9fcac9b8bd168de7385e66a089/LICENSE).

16 December 2026 • [Skills metadata](https://api.github.com/repos/Comfy-Org/comfy-skills) • 285 stars, 16 forks, pushed 16 December at 12:05 UTC. [Skills main 8842c8b](https://github.com/Comfy-Org/comfy-skills/tree/8842c8b895bc1443bc608cce6d37f9db3c15cc5f) • [MIT](https://github.com/Comfy-Org/comfy-skills/blob/8842c8b895bc1443bc608cce6d37f9db3c15cc5f/LICENSE).

## What ships

The [MCP README](https://github.com/Comfy-Org/comfy-mcp/blob/702d6ded8176fe9fcac9b8bd168de7385e66a089/README.md#L55-L87) reports a beta server with 44 tools and a live run through fetching a PNG. I found no comparable timing or agent-token benchmark in either README. The [local plugin](https://github.com/Comfy-Org/comfy-skills/blob/8842c8b895bc1443bc608cce6d37f9db3c15cc5f/claude-code-local/.claude-plugin/plugin.json) pins comfy-mcp >=0.11 and <0.12. This resolved to 0.11.0. It also requires a separate comfy-cli, minimum 1.14.0 for that release.

The [local package](https://github.com/Comfy-Org/comfy-skills/tree/8842c8b895bc1443bc608cce6d37f9db3c15cc5f/claude-code-local/commands) provides seven Claude Code slash commands covering image, video, templates, models, nodes, project status and help. The [broader Agent Skills](https://github.com/Comfy-Org/comfy-skills/blob/8842c8b895bc1443bc608cce6d37f9db3c15cc5f/README.md#skills) target the cloud. For a custom host, adapt the local command procedures to its instruction format. I followed the local image and node guidance by hand through an MCP client. I did not install a Claude plugin, run a language model or use a cloud service.

## Measured local behavior

Windows, Python 3.13.14, comfy-cli 1.15.0, mcp SDK 2.3.0. The official 0.11.0 server ran in one persistent stdio process. A small client wrote a two-node API JSON graph and changed only the color between runs. It measured each request from writing the JSON-RPC call to parsing the final response. Workflow file preparation, model reasoning and independent PNG verification are outside the timer.

| Step | Wall time in ms | What came back |
|---|---:|---|
| Spawn through initialize | 3,342.05 | Included 18,121 bytes of dynamic instructions |
| tools/list | 2.47 | 41 tools in 63,329 compact UTF-8 bytes |
| server_info | 17,297.53 | Includes CLI environment and freshness checks. External HTTP proxies pointed to a closed port, which may affect timing. |
| nodes with action get | 1,232.96 | EmptyImage schema with color |
| validate_workflow | 1,220.53 | Valid, zero warnings, no partner spend, correct loopback port |
| First run_workflow | 1,434.39 | Completed, 945 UTF-8 bytes for the result, including local output URL, IDs, state file and execution information |
| Three more run_workflow calls | 1,219.88 / 1,256.78 / 1,252.94 | **Median 1,252.94 ms** |

All four 128 × 128 PNGs matched at every pixel in order #336699, #CC6633, #669933, #993366. [Server history](server-history.json) recorded 10 / 8 / 7 / 7 ms from execution start to success for these jobs with no nodes cached. The first CLI result's own elapsed time was 218 ms. These three timers cover different parts of the path. Comfy MCP launches comfy-cli subprocesses, so even a persistent session incurs process overhead. The 945-byte result references the image. No extra fetch, image data transfer to the client or preview was timed.

I also initialized the [0.13.0 wheel](https://pypi.org/project/comfy-mcp/0.13.0/) and measured 44 tools in 74,957 bytes. The pinned main source returned the same count and size. Only 0.11.0 ran the graph. The three added tools were install_comfyui, check_template and workflow_models. Sizes refer to the full protocol tools array or the result object only, compacted with UTF-8, no ASCII escaping and no extra separator spaces. Against Recipe Kit's measured 911 bytes, these arrays are 69.5× and 82.3× as large. Host filtering, deferred loading, tokenization and billing can change effective context cost.

## Using this with creative agents

For a new graph, inspect the live node schema, write an API graph or adapt a template, then validate. For a known file, each tested iteration needed one tool call after the local file edit.

```text
nodes(action="get", name="EmptyImage")
validate_workflow(workflow_path="C:/.../graph.json")
run_workflow(workflow_path="C:/.../graph.json", wait=true)
```

For longer tasks, [the local command](https://github.com/Comfy-Org/comfy-skills/blob/8842c8b895bc1443bc608cce6d37f9db3c15cc5f/claude-code-local/commands/generate-image.md) recommends submitting with wait=false, then checking the job. The tool list also offered slot edits, vary_workflow, fetch_outputs and preview_media. Those were not exercised. A host should grant only the needed graph, job and output actions. Exclude credentials, paid partner generation, uploads, downloads, installation, updates and lifecycle tools unless separately authorized.

The reviewed server [warms the template gallery at startup](https://github.com/Comfy-Org/comfy-mcp/blob/702d6ded8176fe9fcac9b8bd168de7385e66a089/src/comfy_mcp/server.py) and a cold CLI cache can trigger a network fetch. A local ComfyUI target alone does not ensure offline operation. The test used a temporary CLI home, no inherited API keys, disabled CLI tracking and automatic update checks, and closed external HTTP proxy settings. No network capture or complete dependency audit was performed. Windows sandbox permissions blocked asynchronous subprocess pipes on the first attempt, also reproduced with plain Python. The successful run used the same isolated settings outside that sandbox. The smoke test required no change to ComfyUI or user configuration.

## Reproduce

Use the [test client](test_mcp.py) from a trusted copy of this folder. The commands below assume the original Windows workspace, existing Python environment with Pillow and comfy-cli, uv and a free port 18765. They create temporary dependencies under work. Start the server from the ComfyUI root and wait for readiness. Use a fresh, disposable server base directory.

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
New-Item -ItemType Directory -Force agent-comparison/work/server/user
.\python313\Scripts\python.exe -B -u main.py --base-directory "$PWD\agent-comparison\work\server" --listen 127.0.0.1 --port 18765 --cpu --offline --disable-all-custom-nodes --disable-assets --disable-product-tips --disable-auto-launch
```

In another terminal from the same root, run the following. The last two commands only check the separate 0.13.0 tool list. Stop the test server after use.

```powershell
$py = '.\python313\Scripts\python.exe'
$work = 'agent-comparison/work/mcp'
uv pip install --no-build --target "$work/vendor" --cache-dir "$work/uvcache" --python $py 'comfy-mcp==0.11.0' 'mcp==2.3.0'
& $py -B -u agent-comparison/evidence/test_mcp.py
uv pip install --no-deps --no-build --target "$work/release" --cache-dir "$work/uvcache" --python $py 'comfy-mcp==0.13.0'
& $py -B -u agent-comparison/evidence/test_mcp.py --release-tools
```
