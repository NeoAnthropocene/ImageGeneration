# Measurement protocol

Use one fresh worker for each route with the same model, reasoning settings and full local official skills inventory. Supply identical `workflow.json` bytes to both. The evaluator keeps the clean reference, generation code and scoring checks private. Give the worker its route setup and the metering commands first. Deliver each stage's brief only after that stage's start checkpoint is saved. Complete one route before starting the other.

Run the same pair of checkpoints for each stage from the repo root. Substitute the absolute assigned scratch directory and the stage name `still` or `video`.

```powershell
python -B agent-comparison/evidence/intelligence/meter.py --tools --output "$trialScratch/$trialStage-start.json"
python -B agent-comparison/evidence/intelligence/meter.py --tools --baseline "$trialScratch/$trialStage-start.json" --output "$trialScratch/$trialStage-end.json"
```

Capture the end as the last authoring tool call, after the handoff files and validation are complete, before submitting the handoff to the evaluator. Save four checkpoint files per route. Report launch/bootstrap, between-stage evaluator work, model loading and inference, and final adjudication outside these windows. Also retain timestamps and logical call counts for the native route and shared conversion separately. Batch calls count once per logged Codex tool request and separately per logical native operation if a wrapper batches multiple operations.

The meter stores only time, a hashed thread identifier, numeric token counters and tool record counts from the worker's own Codex session. Token counts are the latest completed cumulative event observed by each checkpoint. The tool delta counts recorded `function_call`, `custom_tool_call` and `web_search_call` entries. The baseline and end commands should use the same tool mechanism so their checkpoint calls cancel symmetrically. If a checkpoint is missing or results are incompatible, report missing metrics rather than estimating them from another session.
