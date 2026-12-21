# Restricted Artokun compact authoring

1. Use the restored launcher from the workspace root with the isolated ComfyUI server at port 18765. The security probe and live smoke passed under the standard command sandbox with Node 24.19.0 and Artokun 0.52.214. Save each operation array in the assigned benchmark work directory. Start with `list_tools`, then use `describe_tool` for the required catalog entry.
2. Start a fresh API graph with `create_workflow` action `modify`, `workflow: {}`, and ordered `add_node` operations. The known-good example at `agent-comparison/work/fill-artokun/authoring-guide.ops.json` adds an EmptyImage. An input link such as `["1",0]` selects node 1 output 0. Use `node_info` for required live schemas. For an assigned existing graph only, pass an explicit `--workflow APPROVED_API_JSON` to attach it as `benchmark.json` for read-only inspection. Raw API graph objects can be passed directly as the `workflow` argument to modify and validate.
3. Save the launcher output as JSON and parse the operation text at `replies[i].result.content[0].text`. For a successful modify, parse that text as JSON and save its `workflow` value as the API graph. Pass that exact graph to `create_workflow` action `validate` and preserve both native receipts. Treat the response as a static check. The independent dispatcher owns actual ComfyUI queueing and execution records.

```powershell
python -B agent-comparison/work/fill-artokun/artokun.py agent-comparison/work/fill-artokun/authoring-guide.ops.json
```

The compact MCP transport advertises `list_tools`, `describe_tool` and `call_tool`. The client and server gates allow these catalog actions.

| Catalog entry | Allowed actions |
| --- | --- |
| `get_workflow` | `query`, `strip`, `slice`, `list`, `analyze`, `get` |
| `create_workflow` | `modify`, `validate`, `node_info`, `create` |
| `visualize_workflow` | `render`, `render_hierarchical`, `to_dsl`, `from_dsl` |
| `get_system_stats` | `stats` |

The exact compact discovery array is 1,785 UTF-8 bytes minified. The native initialization instructions are 1,273 UTF-8 bytes and describe the upstream product surface. The action table governs this benchmark. The fixture and live metadata bridge accept GET only. All graph-diagram actions here are static visualization.

## Evidence

- `security/restage.json` reports the number of hash-matched files and mandatory dependency archives. The prior pinned hash and review are in `../intelligence/security/README.md`.
- `security/guard-probe.json`, `security/compact-smoke.json`, and `security/compact-smoke-native.json` record the denial checks, metadata route, and actual native stdio replies.
- `control-authoring/manifest.json` links all eight exact CPU swatch and fox inputs to native edit and validation replies by ID and SHA-256. A native same-value edit returned each graph unaltered in structure and values, then native static validation passed for all graphs. The independent dispatcher is responsible for any execution and hardware parity claims.
