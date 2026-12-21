# Sol render audit

The December 18, 2026 run used the isolated CUDA server on `127.0.0.1:18765` and the existing local model files. The preflight recorded an empty queue, empty history, and zero PNGs. It also checked that the official MCP exposed 48 skill files, the native TypeScript SDK reproduced its saved export with a dry build, and the Kit MCP initialized with an empty registry before the new recipe was imported.

The dispatch driver waited for each job to finish before submitting the next. It used the official MCP, native TypeScript SDK, and native Recipe Kit MCP in that order. Every route ran seeds 63101, 63102, and 63103 with one native replay validation, three successful native render calls, and 16 read-only host HTTP checks. [The audit](audit.json) records authoring counters separately from dispatch and compares the dispatch payloads, server histories, and embedded PNG prompts. Its timestamps are UTC. The TypeScript authoring session was recorded on December 17, 2026. The first official job paid the cold-start cost.

An initial official run attempt failed before submission because the Windows sandbox denied the subprocess pipe used to launch `comfy.exe`. The validation succeeded, the history and queue remained empty, and a retry outside that sandbox passed through the same official MCP route. [The failed attempt](diagnostics/official-sandbox-attempt.jsonl) is separate from the successful timing totals. The SDK emitted Node's experimental TypeScript transform warning. ComfyUI emitted its Windows single-GPU and server-side settings warnings. The isolated base directory contained the run's server-side settings.

The final queue was empty. All three history snapshots and all nine PNGs were preserved before [the isolated processes were stopped](sol-render-shutdown.json).

## Recheck the preserved results

With Python and Pillow available, run this from the report root. It uses the preserved history, logs, authored files, meter snapshots, and original PNGs with their embedded metadata.

```powershell
python -B evidence/brief/audit.py --persisted
```

For a fresh render, prepare a separate scratch copy with clean output and history. Recreate the isolated tool staging under `work/brief-*` using the pinned [source revisions](source-verification.json), the three authored graph records, the native SDK source program, and the Recipe Kit card and import record. Start ComfyUI from its repository root with the preflight arguments after directing the base and output paths to the fresh scratch copy and the models path to the existing inventory. Invoke `dispatch.py official`, `dispatch.py ts`, and `dispatch.py kit` serially with the ComfyUI Python environment, then `audit.py` while the server is available. The official MCP route requires permission to create the Windows subprocess pipe.
