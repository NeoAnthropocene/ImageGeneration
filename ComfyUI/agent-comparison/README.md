# I tested four ways to run ComfyUI with a creative agent

**My local ComfyUI notes · December 2026**

[Astroboy · @NeoAnthropocene](https://github.com/NeoAnthropocene)

I’m building custom creative agents around my local ComfyUI setup. If I get a perfume shot I like, can I ask for four more changes and still get the same bottle back? I also wanted to see how much of a workflow I could hand over, from finding the right nodes to repairing a saved graph and turning a still into video.

[**Open the live dashboard**](https://neoanthropocene.github.io/ImageGeneration/ComfyUI/agentic-comfyui-mcp/)

| comfy-mcp + comfy-skills | comfy-ts | comfy-recipe-kit | comfyui-mcp compact |
|:---:|:---:|:---:|:---:|
| [![Emerald bottle on blush stone, with its rightward shadow cropped](evidence/brief-warm/images/official-63102.png)](evidence/brief-warm/images/official-63102.png) | [![Pear-shaped emerald bottle casting a diagonal shadow on blush stone](evidence/brief/images/ts-63102.png)](evidence/brief/images/ts-63102.png) | [![Emerald bottle with a brass leaf set into a dark cap over pink stone](evidence/brief/images/kit-63102.png)](evidence/brief/images/kit-63102.png) | [![Emerald bottle with a veined brass leaf and its full shadow on pale pink stone](evidence/artokun/brief/seed-63102/image.png)](evidence/artokun/brief/seed-63102/image.png) |

*Same perfume brief and seed 63102. Each worker wrote its own prompt and built its own workflow.*

[Download the offline dashboard and evidence](report.zip?raw=1) · [Dashboard HTML](index.html) · [Browse evidence](evidence/)

[What I’d use](#what-id-use) · [Graph repair and video](#graph-repair-and-video) · [Four edits to the same shot](#four-edits-to-the-same-shot) · [Perfume brief](#perfume-brief) · [Control runs and tool context](#control-runs-and-tool-context) · [Open the dashboard offline](#open-the-dashboard-offline)

## What I’d use

| Method | Where I’d start |
| --- | --- |
| comfy-mcp + comfy-skills | Discover installed models and nodes, inspect slots and validate an API graph. The full local skill corpus gives the agent a way through a new job. [comfy-mcp on GitHub](https://github.com/Comfy-Org/comfy-mcp) · [comfy-skills on GitHub](https://github.com/Comfy-Org/comfy-skills) |
| comfyui-mcp compact | Trace a branch, strip a graph or change and validate the API graph directly. I’d keep editable frontend JSON available and leave rendering to the trusted host. [comfyui-mcp on GitHub](https://github.com/artokun/comfyui-mcp) |
| comfy-recipe-kit | Expose prompts, seeds and sizes on a workflow I already want to keep. It takes some setup to choose those controls, then I can run the recipe from the CLI or give a chat agent three MCP tools. [comfy-recipe-kit on GitHub](https://github.com/ausboss/comfy-recipe-kit) |
| comfy-ts | Keep variations, branching and checks in a persistent TypeScript worker. I get control of the code and refresh the node declarations when the server setup changes. [comfy-ts on GitHub](https://github.com/rvion/comfy-ts) |

I had GPT-6.2 Sol workers do the recent authoring on my machine. An isolated local ComfyUI server did the rendering, outside the authoring meters. The historical prepared-graph pilot used a local Qwen agent. I’d use these results to pick tools for a similar job on this setup. Each measured authoring comparison has one worker per route, and the jobs and timing boundaries vary by trial.

## Graph repair and video

I gave two fresh Sol workers the same saved frontend graph, including an unavailable model name and a crosswire that looked valid. The job was to fix both, change only the Hero lighting and set, preserve the Catalog output and thumbnail, and turn the repaired Hero image into an LTX-2.5 push-in. Both workers read all 14 comfy-skills files and seven complete local command references. [Starting workflow](evidence/intelligence/starting.workflow.json) · [Shared task](evidence/intelligence/worker-brief.md)

| comfyui-mcp compact | comfy-mcp + comfy-skills |
|:---:|:---:|
| [![Emerald bottle in cool left window light on pale marble](evidence/intelligence/artokun/still/hero.png)](evidence/intelligence/artokun/still/hero.png) | [![Emerald bottle and brass leaf on pale marble with shadows reaching right](evidence/intelligence/official/still/hero.png)](evidence/intelligence/official/still/hero.png) |
| [![Frames 1, 9 and 17 showing changing light on the emerald bottle](evidence/intelligence/artokun/video/frames-01-09-17.png)](evidence/intelligence/artokun/video/video.mp4?raw=1) | [![Frames 1, 9 and 17 showing the bottle getting slightly larger](evidence/intelligence/official/video/frames-01-09-17.png)](evidence/intelligence/official/video/video.mp4?raw=1) |
| [MP4](evidence/intelligence/artokun/video/video.mp4?raw=1) · [Repaired workflow](evidence/intelligence/artokun/still/authored.workflow.json) · [Video workflow](evidence/intelligence/artokun/video/authored.workflow.json) | [MP4](evidence/intelligence/official/video/video.mp4?raw=1) · [Repaired workflow](evidence/intelligence/official/still/authored.workflow.json) · [Video workflow](evidence/intelligence/official/video/authored.workflow.json) |

Both first handoffs fixed the Catalog source. Their full-size Catalog images and thumbnails matched pixel for pixel. comfyui-mcp compact restored the original wire through the reroute on its first pass. The comfy-mcp worker made a functional direct connection and then restored the original route in a separately timed pass. The API export stayed byte-for-byte identical, so the dispatcher used the first executable export. Both workers needed local scripting for the editable frontend graph. [Topology checks](evidence/intelligence/topology-clarification.json) · [Frontend with reroute restored](evidence/intelligence/official/still/strict.workflow.json)

| Handoff | Author time | Codex requests | Uncached input | Gross tokens |
| --- | ---: | ---: | ---: | ---: |
| comfyui-mcp compact · still + video | 288.065 s | 31 | 72,940 | 2,077,058 |
| comfy-mcp + comfy-skills · still + video | 272.460 s | 24 | 61,899 | 1,552,275 |
| comfy-mcp + comfy-skills · extra reroute pass | +25.783 s | +2 | +885 | +140,361 |

Gross is cached and uncached input plus output. A Codex request can batch native operations. The two arms ran in order on fresh server processes and used the same comfy-mcp dispatcher. I timed each dispatch through completion. The still and video took 7.167 s and 25.486 s for the comfyui-mcp compact graphs, and 8.405 s and 25.875 s for the comfy-mcp graphs. This was a headless test of API validation and execution. Browser-editor reload is still untested. [Metering](evidence/intelligence/metering.md) · [Independent output and timing checks](evidence/intelligence/independent-review.json)

Both clips decode to 17 distinct frames at 256 × 256 and 24 fps. Each used its own Hero PNG with the same seed and an eight-step distilled Euler pass. The comfy-mcp clip gives me more of the push-in I asked for. In the comfyui-mcp compact clip I see more change in the glass and light. The graphs differ in guider and image strength. [Visual review](evidence/intelligence/visual-review.md)

## Four edits to the same shot

I asked for cobalt glass, charcoal slate, one separated lemon, then emerald glass again while keeping the slate and lemon. Each worker saw its own previous result. In prompt-only runs it edited the positive text and kept seed 63102, the model and the route’s sampler. The fresh reference chains also encoded their own previous PNG at denoise 0.65. Prompt-only renders started from an empty latent at denoise 1.0.

| Starting still | Prompt-only lemon edit | Same prompt with the previous PNG |
|:---:|:---:|:---:|
| [![Emerald bottle with a veined brass leaf on pink stone](evidence/artokun/brief/seed-63102/image.png)](evidence/artokun/brief/seed-63102/image.png) | [![Whole lemon to the left of the bottle in the prompt-only round](evidence/artokun/revisions/round-3/image.png)](evidence/artokun/revisions/round-3/image.png) | [![Small lemon near the bottle base in the matched reference round](evidence/artokun/matched/round-3/image.png)](evidence/artokun/matched/round-3/image.png) |

*comfyui-mcp compact starting still and round three. The two lemon frames used the same prompt and seed.*

The previous image kept the bottle, leaf and shadow closer to the shots I started with. The text-only images pushed cobalt and charcoal further. I saw the same trade-off when I replayed the exact text from the prompt-only runs with image initialization. Across the three historical routes, mean change from the previous frame was 9.61–13.52 with reference and 47.74–49.71 with text alone, on a 0–255 RGB scale. In the comfyui-mcp compact follow-up the matched pair came to 12.73 and 36.91. Initialization and denoise changed together, and successful color or material edits also move the metric. [Reference visual review](evidence/reference/visual-review.md) · [Follow-up RGB checks](evidence/artokun/independent-review.json)

| Method | Prompt only · time / uncached input | Fresh reference · time / uncached input |
| --- | ---: | ---: |
| comfy-mcp + comfy-skills | 70.314 s / 4,442 | 74.247 s / 4,522 |
| comfy-ts | 45.235 s / 2,221 | 40.564 s / 2,438 |
| comfy-recipe-kit | 59.326 s / 4,453 | 70.774 s / 5,803 |
| comfyui-mcp compact | 54.811 s / 4,265 | 50.642 s / 2,998 |

Each column covers four active edit windows. Setup, render time and matched-prompt control renders sit outside those meters. comfy-ts used the least editor time and uncached input in both sets here. The other routes had different starting images and prompts. The three historical routes used native calls that waited for each render to finish. The comfyui-mcp compact follow-up used a guarded host, whose timer covers submission and completion polling. [Prompt-only meters](evidence/revisions/measurements.json) · [Prompt-only render audit](evidence/revisions/render-audit.json) · [Reference meters](evidence/reference/measurements.json) · [Reference render audit](evidence/reference/render-audit.json) · [comfyui-mcp compact render audit](evidence/artokun/render-audit.json) · [Follow-up render protocol](evidence/artokun/render-notes.md)

## Perfume brief

Each worker built a Z-Image Turbo graph from the same brief. I kept three renders per route at seeds 63101–63103 with the same model files, dimensions, nine steps, simple scheduler and CFG 1.0. The fresh comfy-mcp worker chose res_multistep. The other three chose Euler. Prompts, dispatch paths and warm-up conditions also varied, so the gallery shows what each worker made in its own run.

| Authoring session | Meter span | Uncached input | Gross tokens |
| --- | ---: | ---: | ---: |
| comfy-mcp + comfy-skills · fresh | 90.468 s | 32,092 | 421,135 |
| comfy-ts · prior | 121.722 s | 11,878 | 337,059 |
| comfy-recipe-kit · prior full run | 124.466 s | 15,342 | 539,849 |
| comfyui-mcp compact · follow-up | 104.069 s | 51,192 | 838,767 |

comfy-ts used the least uncached input in these authoring sessions. comfy-recipe-kit’s full meter includes its stop at an empty recipe library and the continuation that authored and imported a recipe. The fresh comfy-mcp worker completed 15 native authoring operations after the launcher’s CLI path was fixed. The comfyui-mcp compact worker built and statically validated its own graph, then the common host rendered it. [Fresh comfy-mcp audit](evidence/brief-warm/audit.json) · [Launcher preflight](evidence/brief-warm/preflight.json) · [Prior comparison](evidence/brief/audit.json) · [comfyui-mcp compact graph](evidence/artokun/brief/authored.json)

## Control runs and tool context

<details>
<summary>Same GPU graph, same pixels</summary>

In my historical Qwen pilot, all three routes produced identical decoded RGB buffers at seeds 47001–47003. comfy-mcp and comfy-recipe-kit also matched byte for byte. The SDK’s PNG metadata differed. With a narrow custom adapter, comfy-ts took 11.76 s of active agent time and 1,158 total tokens. comfy-recipe-kit took 21.63 s and 1,944 tokens. comfy-mcp took about 51.95 s and 10,573 tokens, with three rejected actions before recovery. The later comfyui-mcp compact host replay matched all three scored images and had zero Qwen calls. [Prepared workflow](evidence/real/workflow.json) · [Historical audit](evidence/real/audit.json) · [Follow-up pixel checks](evidence/artokun/control-review.json)

</details>

<details>
<summary>Four-color CPU job</summary>

Every tested path returned the four exact solid-color PNGs. For the 16 historical jobs the ComfyUI server took a median of 7 ms per job. The connected comfy-ts worker’s warm wall-time median was 23.04 ms, and the later comfyui-mcp compact host replay’s was 48.75 ms. The timers cover different work. Some include image download, preview or process start and exit. comfy-recipe-kit polls history once a second, which can dominate a tiny job. [Server timing](evidence/server-timing.md) · [Follow-up pixel checks](evidence/artokun/control-review.json)

</details>

<details>
<summary>Tool catalog size and the upstream Qwen test</summary>

| Catalog | Entries | Bytes |
| --- | ---: | ---: |
| comfy-recipe-kit | 3 | 911 |
| comfyui-mcp compact 0.52.214 | 3 | 1,785 |
| comfy-mcp 0.11 | 41 | 63,329 |
| comfy-mcp 0.13 | 44 | 74,957 |

I counted the compact UTF-8 tools array. Initialization instructions and later replies add context. comfy-ts generated a 981,359-byte local declarations file and used no MCP catalog in this run. [Restricted discovery receipt](evidence/artokun/security/compact-smoke.json)

The comfy-recipe-kit maintainer’s **92×** compares 1,016,227 input tokens for comfy-mcp 0.11.0 with 11,067 for comfy-recipe-kit MCP in a separate Qwen3.8 27B fox task. In that same test, comfyui-mcp --compact used 389,375 cumulative input tokens. The published totals include cached input, and that test ran without skills or comfy-ts. My local Qwen pilot above used different routes and a prepared graph. [Published upstream test](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/docs/tokens.md)

</details>

<details>
<summary>Local permissions and repository pins</summary>

I’ve contributed [Antigravity support](https://github.com/artokun/comfyui-mcp/pull/50) and [a packaging fix](https://github.com/artokun/comfyui-mcp/pull/51) to comfyui-mcp. I used the published 0.52.214 package in restricted compact mode over stdio with a read-only loopback metadata bridge. The smoke covered discovery, graph query, editing and static validation. Probes for external network, unrelated loopback, DNS, a listener, a child process and reads outside the allowed paths were denied under the tested guards. Compact mode controls tool discovery. The wrapper and process controls enforced the restrictions, and the host owned dispatch. [Guard scope and limits](evidence/intelligence/security/README.md) · [Smoke results](evidence/intelligence/security/compact-smoke.json)

On my machine I’d scope comfy-mcp to needed graph, job and output actions. I’d expose only named recipes and settings with comfy-recipe-kit and run reviewed comfy-ts modules on a fixed host. I followed the local skill pack and its seven commands manually with comfy-mcp 0.11.0 and Comfy CLI 1.15.0. The dashboard records the pinned reviews and local boundaries. [Local skill pack manifest](https://github.com/Comfy-Org/comfy-skills/blob/8842c8b895bc1443bc608cce6d37f9db3c15cc5f/claude-code-local/.claude-plugin/plugin.json)

GitHub snapshots from December 16 and 18, 2026 · [comfy-mcp 702d6de](https://github.com/Comfy-Org/comfy-mcp/blob/702d6ded8176fe9fcac9b8bd168de7385e66a089/README.md) · [comfy-skills 8842c8b](https://github.com/Comfy-Org/comfy-skills/blob/8842c8b895bc1443bc608cce6d37f9db3c15cc5f/README.md) · [comfy-recipe-kit 5fcc7a3](https://github.com/ausboss/comfy-recipe-kit/blob/5fcc7a3975b1b683122513e39d4b184d7f9b6c15/README.md) · [comfy-ts 84b4f86](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/README.md) · [comfyui-mcp compact 648e4d5](https://github.com/artokun/comfyui-mcp/tree/648e4d50d5dd0de0f5c587267d44aa386a609c6d)

</details>

## Open the dashboard offline

1. Download [report.zip](report.zip?raw=1) and extract the whole archive to a folder.
2. Open the extracted `index.html` in your browser. Keep `evidence/` beside it so the stills, MP4s, workflows and receipts resolve.

The archive contains the report and its evidence. You can browse them without starting ComfyUI. [Archive verification](evidence/intelligence/security/artifact-integrity.json)
