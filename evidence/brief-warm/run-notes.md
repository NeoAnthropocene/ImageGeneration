# Repaired official Comfy MCP run

The previous launcher derived `COMFY_BIN` from the process invoking the benchmark. System Python therefore pointed at a missing `comfy.exe`, while the repository's existing `python313/Scripts` held both executables. The [fixed adapter](official.py) derives both paths from the workspace and adds that directory to the subprocess search path. It leaves the calling shell and the user's Comfy configuration untouched.

[The regression](preflight.json) used three model searches and ten node lookups covering the previous error pattern. The original trace retained the counts without the exact request strings. All 13 calls failed with the old executable resolution, and all 13 completed through the fixed official MCP from system Python. The fixed adapter passed native workflow validation. These checks submitted zero jobs.

Windows separately denies the asynchronous pipe through which the official MCP starts `comfy.exe` for a waited render. [The version-only pipe check](windows-pipe-check.json) exercised the same subprocess transport outside the sandbox without dispatching a job. The rendering command uses the same narrowly scoped permission and the same official `run_workflow` with `wait=True` as the earlier trial.

## Restore the isolated staging

Run from the ComfyUI repository root on Windows. The commands require the existing workspace `python313` environment and local models. The two downloads restore the reviewed tool and skill artifacts.

```powershell
$warmWork = Join-Path (Get-Location) 'agent-comparison/work'
$warmMcp = Join-Path $warmWork 'warm-mcp'
$warmSkills = Join-Path $warmWork 'warm-skills'
$warmServer = Join-Path $warmWork 'warm-server'
$warmOutput = Join-Path $warmServer 'output'
$warmPython = Join-Path (Get-Location) 'python313/Scripts/python.exe'
$warmModels = Join-Path (Get-Location) 'models'
New-Item -ItemType Directory -Force $warmMcp,$warmSkills,$warmOutput,(Join-Path $warmWork 'warm-official') | Out-Null
uv pip install --no-build --target (Join-Path $warmMcp 'vendor') --cache-dir (Join-Path $warmMcp 'uvcache') --python $warmPython 'comfy-mcp==0.11.0' 'mcp==2.3.0'
$warmPin = '919ca17db5f3782353118bf2b96ddeb93ca70c0a'
$warmSkillsZip = Join-Path $warmSkills 'source.zip'
Invoke-WebRequest -UseBasicParsing -Uri "https://codeload.github.com/Comfy-Org/comfy-skills/zip/$warmPin" -OutFile $warmSkillsZip
Expand-Archive -LiteralPath $warmSkillsZip -DestinationPath $warmSkills
& $warmPython -B agent-comparison/evidence/brief-warm/official.py inventory
& $warmPython -B -u main.py --listen 127.0.0.1 --port 18765 --base-directory $warmServer --models-directory $warmModels --output-directory $warmOutput --offline --disable-all-custom-nodes --disable-assets --disable-product-tips --disable-auto-launch
```

With the isolated server up, run `python -B agent-comparison/evidence/brief-warm/preflight.py` from a system Python installation with no neighboring `comfy.exe`. It checks the MCP server source digest and every skill digest against the original pin. Use the fixed `official.session()` for discovery and `validate_workflow` with `work/warm-official/authored.json` as the local workflow path. The default launcher accepts a system Python caller because it starts the server with the workspace interpreter.

## Replay the warm render

Use a fresh scratch copy with clean history and output, and preserve the original evidence separately. Export the graph object from `evidence/brief-warm/official-authored.json` into `work/warm-official/authored.json`. Retain the authoring meters and design receipt. Run `python313/Scripts/python.exe -B agent-comparison/evidence/brief-warm/dispatch.py` with permission for the local Windows asynchronous subprocess pipe. The driver validates the graph, warms the same components with an unrelated prompt at seed 63100, and executes measured seeds 63101–63103 one at a time. It records server execution and native call durations separately and saves the measured PNGs, exact dispatch history and hashes. The warm-up PNG stays in scratch and the warm-up is excluded from all measured totals.

## Replay the Euler control

The fresh designer selected `res_multistep`. For the same-graph comparison, [the control](control/audit.json) replayed the historical official Euler workflow using the original prompt, model and sampler settings. The seeds and output prefix were the only per-job changes. Run `python313/Scripts/python.exe -B agent-comparison/evidence/brief-warm/control.py` with the same pipe permission after the four warm-trial jobs and before stopping the isolated server. The control checks the preserved historical RGB hashes and reports its own times and pixel comparisons. The fresh authoring and render totals exclude the control.
