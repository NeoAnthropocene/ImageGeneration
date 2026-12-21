# Official MCP still handoff

The editable graph is `still.workflow.json`. The executable API graph is `still.prompt.json`. They preserve the source `workflow.json` and use the same local weights.

| Output prefix | Export node | Image source |
| --- | --- | --- |
| `intel/hero` | 101 | Hero instance 100, inner VAE Decode 8, reached through link 311 and reroute 1. API source `100:8`. 512 × 512. |
| `intel/catalog` | 201 | Catalog VAE Decode 148 through existing Catalog reroute 2 over link 312. 512 × 512. |
| `intel/catalog-thumb` | 203 | Catalog VAE Decode 148 through reroutes 2 and 3 over link 313, area scale node 202, then link 314. 256 × 256. |

The full-size Catalog export originally shared the Hero link source. Link 312 now starts at node 148 and follows existing Catalog reroute 2. Node 100 and reroute 1 retain link 311. Node 148 exposes both 312 and 313. All node, group, subgraph, link and reroute IDs are preserved.

Hero inner loader 28 now selects `z_image_turbo_int8_convrot.safetensors` in place of `z_image_turbo_int8_convrot_legacy.safetensors`. The installed equivalent is the same filename already on the Catalog branch. Hero inner prompt 27 now asks for honed pale gray marble, cool diffuse morning window light from the left, and a short soft visible emerald-green shadow to the right. It retains the editorial composition with the entire pear-shaped transparent unlettered emerald bottle and its brass leaf stopper in frame, with no other props. The Catalog text, both 512 × 512 generator sizes, 256 × 256 thumbnail size, seeds (63102 in both branches), sampling settings (9 steps, Euler, simple, CFG 1, denoise 1, AuraFlow shift 3), and export prefixes are preserved.

## Checks and tool receipt

- Official notes inspection returned zero notes. Slot inspection resolved Hero subgraph proxy controls 100.text and 100.unet_name before and after the edit.
- The initial native validation identified the unavailable Hero model and reported missing SaveImage images inputs on all three exports. Both edited frontend validations cleared the model error. It still reports three missing `images` inputs after its frontend conversion, although the serialized frontend graph has inputs terminating in links 311, 312 and 314. The editable frontend graph therefore does not have a clean native validator receipt.
- The explicit API graph has 22 nodes and all three image inputs. Official live validation of that graph returned valid, zero errors and zero warnings. No job was queued.
- `still-native.jsonl` contains 20 semantic call records with exact adapter arguments and untouched MCP responses. These comprise 3 slot/notes inspections, 3 model queries, 11 node schema lookups and 3 validations. `models` is the approved adapter alias for native `search_models`. Initial and final UI validation's graph findings are application-level errors; MCP reported `isError: false`. Two successful stdio sessions each performed initialize, initialized notification and tools/list separately from the semantic calls. The adapter asserts server version 0.11.0.
- A local Python inspection traced the branches and reroutes. A local Python edit updated the frontend JSON, and a local conversion emitted the executable prompt from the fixed links, subgraph defaults and widget values, including filtering the frontend-only seed behavior widget. Native edit/export actions were unavailable through the approved catalogue. Native conversion was exercised by UI validation. There were no direct metadata HTTP reads. The fixed fixture copy already matched byte-for-byte, after an initial write attempt against that read-only copy was denied.

The driver rejected the initial direct ancestry before queueing. The retry assigns link 312 to existing Catalog reroute 2. The Catalog thumbnail retains its existing chain 2 → 3. Because reroutes resolve to their upstream node in API format, rechecking the API source yielded the identical prompt bytes. The retry made two official validation calls in one new stdio session, saved in `still-retry-native.jsonl`. UI conversion again reported the same three SaveImage inputs. API validation again passed with zero errors and warnings. Original graph files and handoff are in `still-initial.*`.
