# Artokun follow-up authoring

The route uses the pinned, restricted Artokun stdio adapter for model and node inspection, graph authoring and validation. The trusted external renderer performs every submitted job after handoff. Keep the compact operations, wrapper protocol, direct host metadata, local editing and render work separately attributable.

The launcher and exact approved actions are documented in [Restricted Artokun compact authoring](compact-authoring.md).

## Authoring checkpoints

Use the assigned fresh GPT-6.2 Sol thread. For each stage or round, set `$window` to the given existing absolute scratch directory. Execute the first command before reading the assigned creative request, prior image, or relevant task artifacts. Execute the second after validation and handoff files, before notifying the coordinator.

```powershell
python -B agent-comparison/evidence/intelligence/meter.py --tools --output "$window/meter-start.json"
python -B agent-comparison/evidence/intelligence/meter.py --tools --baseline "$window/meter-start.json" --output "$window/meter-end.json"
```

Keep the start and end files on the same thread for each window. If the cumulative event is unavailable, state that in the receipt. Each phase has its own meter. The renderer waits outside the authoring windows.

## Blank brief

Use `agent-comparison/work/fill-suite/brief` as `$window`. Start metering, read the full supplied official local skill corpus, then read `requests/blank-brief.txt` in this evidence directory. Choose a safe native 512 × 512 Z-Image Turbo graph using the available image assets and sampler. Keep seed bindable and the prompt your own. Deliver `authored.json` with `graph` and `seed_binding`, plus `design.json` describing model, sampling, graph edits, validation, attempts, errors, direct metadata and local scripting. The host dispatches seeds 63101–63103 one by one after a separate unrelated warm-up.

## Prompt-only and reference revisions

Use separately assigned worker threads for the two sequences. In your assigned scratch directory under `work/fill-suite`, record setup in `round-0`, then one window in each of `round-1` through `round-4`. Start the setup meter before inspecting the path; close it when the editing mechanism and output contract are ready. Each measured round opens with the archived prior still ready. After its start checkpoint, read only the matching `requests/rN.txt` from this evidence directory and view the actual prior PNG.

Change the positive text to fulfill that round and keep earlier requested edits, the fixed seed 63102, and the same model and sampler. The prompt-only route samples from its empty latent at denoise 1.0. The reference route actually conditions on the staged prior image through `LoadImage` and `VAEEncode` at denoise 0.65. Use the exact basename supplied by the coordinator. Both sequences begin from the Artokun seed-63102 blank-brief render and their later rounds view each chain's own output.

Deliver the runnable raw API `graph.json` and `edit.json` in each round directory, including cutover/validation, output prefix, prior source, tool attempts, errors, and graph changes. Include native receipts or their sanitized operation counts. The renderer verifies and dispatches each round after its meter is closed, then releases the next request.

The matched render-only control reuses the exact positive text from each Artokun prompt-only round in the reference graph. It starts from the same seed-63102 image and rolls forward its own outputs. There is no author meter for this replay.
