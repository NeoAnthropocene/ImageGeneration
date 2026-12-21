# Official MCP warm rerun

The historical GPT-6.2 Sol authoring receipt records 13 failures out of 27 native MCP operation attempts. Three were model searches and ten were node lookups. The harness launched system Python and derived a nearby `comfy.exe` that was missing. The same operations succeeded after switching to workspace Python. The two shell errors in the historical receipt are separate from these 13 MCP failures.

The rerun adapter resolves workspace Python and Comfy CLI explicitly and checks that both executables exist before launching MCP. It exposes the same 48 documents. The 14 complete skill files and seven complete local command files in the core corpus match the original byte hashes. The local ComfyUI server listens on loopback with offline mode and custom nodes disabled.

The [regression preflight](preflight.json) used three reconstructed model searches and ten reconstructed node lookups. The exact strings from the historical authoring session were unavailable. All 13 calls failed with the old CLI resolution, and the same 13 succeeded with fixed resolution. A separate native workflow validation passed. The queue stayed empty throughout this probe. A separate asynchronous CLI pipe probe received Windows permission error 5 under the sandbox and succeeded when rerun with scoped named-pipe access. [Pipe check](windows-pipe-check.json)

The prior comfy-ts and Recipe Kit results provide context for the same brief and seeds. Each route authored its own prompt, and the historical Official run started with a cold model. Image observations describe the actual outputs. Timing and visual differences do not isolate an effect of the tool interface.

## Authoring

The fresh Sol session used 418,602 input tokens, including 386,510 cached and 32,092 uncached, plus 2,533 output tokens for a total of 421,135. Reasoning accounted for 179 output tokens. The observed meter window was 07:16:53.525–07:18:23.993 UTC on December 18, 2026, a span of 90.468 seconds. The cumulative token events themselves were timestamped 07:16:50.609 and 07:18:19.953 UTC. [Start meter](sol-official-start.json) · [End meter](sol-official-end.json)

The author made 15 native MCP operations with zero errors across three model searches, one node search, ten node lookups and one workflow validation. Two MCP sessions made six protocol calls. The initial local meter probe failed because no cumulative token event was available yet. No direct author metadata HTTP calls are recorded. [Design receipt](sol-official-design.json)

The fresh graph uses the same three model files, a single 512 × 512 latent, nine steps, CFG 1.0, shift 3.0, the simple scheduler and full denoise. It chooses `res_multistep` where each historical arm chose Euler. The fresh author also wrote a new prompt, reordered the text/latent nodes, explicitly set the default CLIP device and used a new output prefix. [Authored graph](official-authored.json)

## Render receipts

The same native MCP session completed a replay validation and four waited calls. Seed 63100 used an unrelated mug prompt to warm the components. Seeds 63101–63103 rendered the authored brief individually. Free VRAM fell from 15,767,437,312 to 8,240,123,472 bytes after warm-up. The first measured seed reused cached loader outputs and recomputed the text encoder, sampler and decoder. Later measured seeds reused conditioning, with the sampler and decoder recomputed. The warm-up issued three model load requests and the measured jobs issued zero. The host recorded 23 read-only HTTP guard calls across setup and replay. [Audit](audit.json) · [Dispatch log](dispatch.jsonl) · [Server load trace](server-warmth.json)

| Seed | Included in result | ComfyUI execution | Waited native call |
|---|---|---:|---:|
| 63100 | Warm-up | 4.908 s | 6.613 s |
| 63101 | Measured | 3.368 s | 4.379 s |
| 63102 | Measured | 0.927 s | 1.905 s |
| 63103 | Measured | 0.913 s | 1.915 s |
| | **Measured total** | **5.208 s** | **8.199 s** |

Independently checked that each of the four server history records matched the expected graph, that submissions were serial, and that each 512 × 512 image matched both recorded hashes and the embedded prompt. The three measured images are included in the gallery. The warm-up PNG was checked in scratch. [Server history](history.json)

## Visual review

All three measured images show a single unlabeled green glass pear-form bottle with a brass-colored leaf on pale stone under hard directional light. No lettering, logos or people are visible. All three send a sharply edged shadow to the right across the tabletop with a green transmitted highlight inside a darker shadow. All three shadows reach the frame edge.

| Seed | Observations |
|---|---|
| [63101](images/official-63101.png) | Bottle stands left on subtly pink cream stone. The leaf has clear veins and a gold highlight. The thin, nearly horizontal shadow shows a branching green caustic near the bottle, with the tip touching the right edge. |
| [63102](images/official-63102.png) | The clearest blush-pink stone of the three. A brass leaf is seated in a prominent dark collar, with a horizontal tabletop seam behind the bottle. The long shadow stays on the tabletop and is cropped to the right, with an especially distinct curved green streak. |
| [63103](images/official-63103.png) | A centered, broad green body and a broad brass leaf on a dark collar. Pale pink-beige slab with a long diagonal shadow and concentrated green caustic. The shadow is cropped at the lower right edge. |

The warm Official set keeps shadows on the tabletop more consistently than the historical Official set, where two shadows climbed the backdrop. SDK 63102 remains my strongest overall brief match for the blush-pink field and simpler leaf stopper. Kit 63103 remains the clearest full shadow silhouette within the frame. The trials used distinct prompts, and the fresh Official run also changed sampler. [Historical visual review](../brief/visual-review.md)

## Supplemental warm Euler replay

The repaired Official adapter replayed the archived Official Euler graph after the fresh run, keeping the archived prompt and changing only the output prefix and per-job seed. There was one native validation and three waited renders. The first measured seed requested the text encoder and recomputed the archived prompt conditioning. The denoiser and VAE were already prepared. The two repeats reused conditioning. Authoring for this graph remains historical. [Server load trace](server-warmth.json)

| Euler route | Waited native total | Server total | First server job | Later server jobs |
|---|---:|---:|---:|---:|
| Official MCP warm replay | 8.946 s | 5.731 s | 3.868 s | 0.930 / 0.933 s |
| comfy-ts prior | 5.614 s | 5.336 s | 3.495 s | 0.917 / 0.924 s |
| Recipe Kit prior | 7.540 s | 5.526 s | 3.584 s | 1.031 / 0.911 s |

The three archived Official images and the three replay images match exactly in decoded RGB by seed. The replay graph, embedded graph, serial server history and both reported file and pixel hashes also matched in all three cases. Across the Euler routes, the prompts and execution order still differ. [Euler replay audit](control/audit.json)
