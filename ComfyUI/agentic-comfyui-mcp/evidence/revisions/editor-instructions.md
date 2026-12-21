# Revision editor protocol

Use the same fresh thread for setup and all four rounds. Replace ROUTE with your assigned key, `official`, `ts`, or `kit`. Wait for the coordinator to release each round.

1. Run `python -B agent-comparison/evidence/revisions/meter.py ROUTE 0 start` before reading the baseline graph, route guidance, or inspecting tools. Set up your assigned editing path and record any setup tool attempts and errors. Run the same command with `0 end` when you are ready for round one. Leave the baseline PNG for round one.
2. When released for round N and the prior PNG is ready, run `python -B agent-comparison/evidence/revisions/meter.py ROUTE N start`. Read only `agent-comparison/evidence/revisions/requests/rN.txt` and inspect the actual prior PNG with `view_image`. Round one starts from your route's original seed-63102 PNG and graph. Later rounds start from your previous revision and its rendered PNG.
3. Make the smallest native workflow edit that fulfills the new instruction and carries forward prior requested changes. Keep seed 63102, the graph settings and assets fixed. Validate the candidate and write the handoff receipt with all route-native and direct metadata attempts, errors, prior PNG path and graph changes.
4. Run `python -B agent-comparison/evidence/revisions/meter.py ROUTE N end` once the graph and receipt are ready. Signal the coordinator and end the turn pending the next release. The render driver handles submission and waiting after the closing checkpoint.

The meter stores only a hashed thread identifier, timestamps and cumulative counters. Report setup separately. The active windows include reading the request, inspecting the prior image, editing, validation and the handoff receipt. Time between windows stays outside the editor total. Token deltas reflect observed cumulative events and can include normal session context carried into the measured turn.
