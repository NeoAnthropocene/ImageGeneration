# Shared local capabilities

Both routes use the same local CUDA ComfyUI at `http://127.0.0.1:18765`, the same input workflow, and the same scope. The server has current native node schemas, the existing Z-Image Turbo image components, and a local LTX-2.5 AV transformer, compatible projected text encoder, video VAE, and audio VAE. Model names and node inputs can be discovered through each route's normal local interface. Model installation, hosted generation, prompt expansion, and external services are outside the trial.

Preserve the editable frontend workflow and provide a separately runnable image graph. Keep the optional local video extension in its own runnable graph. The dispatcher will place the route's verified still in the isolated input directory and provide its scoped basename. Use that exact basename rather than an absolute or externally supplied path. The source must feed the video graph as actual image conditioning.

The render budget is one still workflow job per route, preserving its three intended exports, and one 17-frame MP4 at 256 × 256 and 24 fps. The renderer runs one route and job at a time. Report the video graph's local controls and any tool limitations in the handoff receipt.
