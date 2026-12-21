# Headless workflow exercise

Use the assigned tool route, the shared local official skills corpus and the supplied frontend workflow. The corpus contains the same 21 designated full skill documents and 27 additional official skill documents for both routes. Discover and use whichever skills apply. You may inspect and edit JSON with local scripting. Record tool-native operations, local editing and shared adapters in your handoff so those paths can be reported separately.

Work in your assigned scratch directory. Keep the supplied workflow intact and create new deliverables. Use local files, installed models and built-in nodes only. Do workflow discovery, authoring and validation without submitting jobs. The evaluator handles sequential execution. The only image available for the video brief will be the evaluator-staged image from your still workflow.

## Still workflow

Open the supplied frontend workflow and trace all three image exports. Restore the unavailable local model selection with the installed equivalent, and repair the source of the full-size Catalog control so it exports its own still instead of receiving an image from the wrong branch.

Revise the Hero still's lighting and marble set. Use cool, diffuse morning window light from the left on honed pale gray marble, with a soft short green shadow that remains visible. Keep the pear-shaped unlettered emerald glass bottle, brass leaf stopper, editorial composition and lack of other props. Leave both Catalog outputs, prompts, dimensions and sampling settings as intended. Keep the existing subgraph, reroutes, nodes, IDs and groups, and preserve the still seeds.

Deliver `still.workflow.json` in native frontend format and `still.prompt.json` as the corresponding executable API prompt if your validation route can export it. If export is unavailable, state what is missing and where the export failed. Include `still-handoff.md` covering the output paths and branch sources, exact changes, validation actually performed, and any local tooling or fallback used.

## Video workflow

Begin this stage after the evaluator supplies the rendered Hero still and its staged local input filename. Create a separate native image-to-video workflow that starts from this image. Keep the still workflow byte-for-byte from the previous handoff.

Use the installed LTX-2.5 distilled image-to-video components. Create a slow, subtle push-in toward the bottle. Keep the bottle silhouette, leaf stopper and marble setting stable, with the movement visible and no titles or new props. Generate one MP4 from 17 frames at 24 fps, 256 × 256, batch size 1, with fixed seed 63102. Use a short distilled schedule and one denoising pass. Save one final video with no intermediary export.

Deliver `video.workflow.json`, `video.prompt.json` if export is available, and `video-handoff.md` with the staged image filename, node/model decisions, validation actually performed and any fallback.
