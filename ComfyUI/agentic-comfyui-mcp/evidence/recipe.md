# Recipe Kit | Local test record

16 December 2026 • [GitHub metadata](https://api.github.com/repos/ausboss/comfy-recipe-kit) • 20 stars, 1 fork, pushed 14 December 2026 at 17:41 UTC. No declared license in the API or LICENSE file at [main 5fcc7a3](https://github.com/ausboss/comfy-recipe-kit/tree/5fcc7a3975b1b683122513e39d4b184d7f9b6c15).

## Pre-use security review

Conditional go for trusted local recipes. I fetched a shallow Git tree without checkout, enumerated all file modes and sizes, checked out the pinned revision with hooks and line-ending conversion disabled, checked the script blob against Git and hashed it. All files were regular, with no symlinks, submodules, build system or package hooks. Before running any repository code, I inspected the sole runtime from imports through command dispatch, AGENTS.md, CLAUDE.md, [SKILL.md](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/SKILL.md) and bundled recipe download metadata. The CLI uses Python's standard library. The test runner checks the script SHA-256 and absence of local config before launch.

- Keep [installation](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/comfy_agent.py#L891-L962) outside agent permissions. Even a plan can contact model hosts. Installation can pull unpinned node code, run pip and execute install.py, or download weights without a digest check. Review recipe paths and model sources independently. Do not supply download credentials to the runtime.
- Leave the [shell command used to unload a model](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/comfy_agent.py#L561-L576) unset. Control the environment and local config. Disable [sharing](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/comfy_agent.py#L610-L631) in the agent host, including the optional MCP send argument. Treat workflow notes as untrusted text. Allow only reviewed recipe names, file roots, settings and batch sizes. The CLI's raw overrides and shell access bypass a curated menu.
- Scope was source review and restricted functional runs. No malware scan, dependency advisory scan, traffic capture, untrusted node execution or blanket security assurance. No model downloads, user configuration changes, exposed HTTP service, restart, delivery, gallery or installation. A dedicated local output folder also keeps job state and a generated index separate.

## Short test

Windows, Python 3.13.14, CPU-only ComfyUI 0.49.0 with custom nodes disabled. Loopback on port 18765. The live doctor check flagged every bundled recipe as missing at least one model on this server. It reported missing nodes for two. No bundled model workflow was run.

I supplied an API-format graph with EmptyImage feeding SaveImage. The native add command took 174.25 ms and inferred width and height. I bound color to 1.color in card.json and removed the other two settings. This is a one-time manual integration cost. Recipes expose named controls, not arbitrary graph design or a general node browser. The default CLI list of five recipes produced 540 bytes and show klein-outpaint produced 898 bytes. The custom swatch card produced 98 bytes.

| Surface | First, ms | Next three, ms | Median of next three, ms | Exact PNG checks |
|---|---:|---|---:|---:|
| CLI, fresh process each time | 1,414.51 | 1,226.01 / 1,242.01 / 230.06 | 1,226.01 | 4/4 |
| Kit MCP, persistent stdio | 150.50 | 49.69 / 1,038.06 / 1,043.18 | 1,038.06 | 4/4 |

One CLI run command or MCP generate call per image. CLI timing spans process launch through exit after download. MCP timing spans request construction through parsed response with download and JPEG preview, excluding initialization. Both include [history polling](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/comfy_agent.py#L507-L551), which sleeps one second between unsuccessful checks. The spread is consistent with polling. All eight results matched the server PNG byte for byte. Pillow independently checked all 16,384 pixels per PNG and exact dimensions, outside the timer. These are tiny orchestration tests on a shared server. No agent reasoning, model inference, quality or token billing was measured.

The [three-tool interface](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/comfy_agent.py#L1190-L1264) returned 911 compact UTF-8 bytes for the tools array. A generate result with text, a local path and a JPEG preview occupied 1,415 compact UTF-8 bytes. The CLI wrote 139 bytes per run including local path. Paths and image content affect these sizes.

## Example and reproduction

After registering the swatch recipe, the second run was equivalent to the following command with the same environment.

```text
python -IS comfy_agent.py run swatch color=6723891
```

For a new run, use a fresh work/recipe folder beside work/server, with the reviewed Git checkout under work/recipe/source. Preserve LF in the checkout for the hash check. Start an isolated ComfyUI at 127.0.0.1 on port 18765 with output under work/server/output. Run [recipe-test.py](recipe-test.py) using Python 3.13 with Pillow and isolated mode, without optimization. It uses the base Python for the kit, restricts inherited variables and writes only test data in work. The [recorded JSON](recipe-results.json) lists milliseconds and output bytes for setup, milliseconds, bytes and filename for each trial, then tool count and compact array bytes.

## What the maintainer measured

The [published demonstration](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/docs/tokens.md) used pi with local Qwen3.8 27B and Z-Image Turbo on an RTX 5090. For a three-image task it counted cumulative input tokens of 11,067 using Kit MCP, 28,266 using the CLI and 1,016,227 using official MCP 0.11.0. Times were 17, 36 and 166 seconds respectively. The CLI repeat reached 39,742 input tokens. The roughly 92-fold ratio compares the two MCP routes in one run each. Counts include cache hits, only the CLI of these three checked the images and the official route had to fix a model path. This did not evaluate the current official skills stack. Client tool loading and caching can change the outcome substantially.
