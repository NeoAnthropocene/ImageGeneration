# Independent visual review

The brief called for a square editorial product photograph of a pear-shaped emerald green glass perfume bottle with a single brass leaf for a stopper, on pale pink stone in hard afternoon sunlight, with a long green shadow falling to the right and no lettering, logos or people.

All nine PNGs show a single unlabeled green glass bottle with one brass-colored leaf, pale stone, hard directional light and a long rightward shadow. No visible lettering, logos or people. The shadows combine a vividly green transmitted highlight with darker olive, gray or brown areas. The exact metal, stone and time of day are visual interpretations.

| Route and seed | Observations |
|---|---|
| [Official MCP · 63101](images/official-63101.png) | Tall pear silhouette and clean single-leaf stopper. The pale stone reads warm and nearly cream. The shadow runs right to the edge along the slab and rises onto the backdrop, with green streaks on both planes. |
| [Official MCP · 63102](images/official-63102.png) | Clear pear shape, thin leaf and pink stone. The redirection of the shadow up the backdrop dominates the shorter tabletop section. Green is strongest at the wall junction. |
| [Official MCP · 63103](images/official-63103.png) | Rich emerald body, distinct brass collar below the leaf and pale, warm stone. Long diagonal rightward shadow stays on the slab and is cropped. The green caustic is concentrated near the base. |
| [comfy-ts · 63101](images/ts-63101.png) | Narrow-necked pear form, clean single leaf and lightly pink slab. Long diagonal shadow and bright green streak read clearly, with the far edge cropped. |
| [comfy-ts · 63102](images/ts-63102.png) | Clear pear silhouette and leaf on an uninterrupted blush-pink stone field. The diagonal shadow has a bright branching green caustic and a readable leaf form at the frame edge. |
| [comfy-ts · 63103](images/ts-63103.png) | Centered broad pear silhouette and straight single leaf. Pink slab and crisp glass highlights. The long shadow has a concentrated green highlight and extends beyond the edge. |
| [Recipe Kit · 63101](images/kit-63101.png) | Squat pear form, substantial leaf and visible brass collar. The pale stone reads nearly cream. A sharp rightward shadow with a recognizable leaf silhouette reaches the edge, with a green streak near the bottle. |
| [Recipe Kit · 63102](images/kit-63102.png) | Strong pink ground and thick green glass. The leaf sits in a separate dark cap. A triangular green caustic shows in the rightward shadow, which is cropped. |
| [Recipe Kit · 63103](images/kit-63103.png) | Rounded pear form, wide brass leaf and brass collar. The long diagonal shadow tip is clearly inside the frame and the transmitted green area is substantial. The stone reads beige-pink and a separate diagonal band of shade competes near the top. |

comfy-ts gave the most consistent pear silhouette and plain leaf stopper across these samples. Its 63102 image is my strongest all-around match for the pink stone, bottle and lighting. Recipe Kit 63103 gives the most complete tabletop shadow. Official MCP varies the setting most, with two seeds sending the shadow up a backdrop. These judgments apply to the nine images reviewed by one reviewer.

## Design and receipts

All three authored graphs use the same local Z-Image Turbo diffusion weights, Qwen3 4B encoder, AE VAE, zeroed negative conditioning, 512 × 512 latent, nine Euler/simple steps, CFG 1.0 and full denoise. Official MCP adds a tenth node to set the AuraFlow shift explicitly to 3.0. The nine-node comfy-ts and Recipe Kit graphs inherit the native shift of 3.0. All three use a different written prompt. Seed matching controls the initial seed, while prompt and graph differences prevent attributing the image differences to the tool interface.

The published PNGs matched server history, their authored graphs with only the seed replaced, and the reported RGB and file hashes in all nine cases. Server history records successful 512 × 512 outputs in official → comfy-ts → Recipe Kit order, with all nine queue and execution intervals serialized. The PNGs contain their workflow prompt. comfy-ts additionally embeds workflow JSON, a workflow identifier and SDK version.

## Authoring meters

| Route | Total | Cached input | Uncached input | Output | Reasoning within output | Meter span |
|---|---:|---:|---:|---:|---:|---:|
| Official MCP | 778,205 | 727,801 | 47,084 | 3,320 | 308 | 123.746 s |
| comfy-ts | 337,059 | 321,880 | 11,878 | 3,301 | 165 | 121.722 s |
| Recipe Kit full | 539,849 | 520,072 | 15,342 | 4,435 | 385 | 124.466 s |
| Recipe Kit empty-registry stop | 98,285 | 94,586 | 3,418 | 281 | 0 | 12.653 s |

Each row subtracts the matching same-session baseline from the cumulative counters. Cached and uncached input sum to reported input, and input plus output equals total. The Kit stop is an included intermediate checkpoint with no workflow. These are authoring-meter windows, excluding serial rendering. Inputs include repeated context and cached tokens, and the meters do not establish dollar cost or isolate documentation overhead. The first Official MCP render loaded the cold server, so server timings depend on execution order and cache state.

The Official MCP record documents 14 complete skill files and seven complete local command files. It reports 27 authoring MCP operation attempts, including 13 failed discoveries that retried after a local interpreter mismatch, plus nine MCP protocol calls. comfy-ts made one native SDK build and two direct local metadata reads. Recipe Kit made three native authoring calls and two direct local metadata reads. The call records count different layers of work, with the SDK and Kit adapters also fetching metadata internally. The per-route dispatch logs separately record three successful native render calls each.
