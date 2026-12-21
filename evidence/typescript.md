# comfy-ts | Local test record

16 December 2026 • [GitHub REST metadata](https://api.github.com/repos/rvion/comfy-ts) • 29 stars, 6 forks, MIT, pushed 15 December 2026 at 22:07 UTC. [main 84b4f86](https://github.com/rvion/comfy-ts/tree/84b4f869ce8d387e8ecaef74230fb1a1780e94d7), source package 2.25.1.

## What the repository reports

The [catalog](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/README.md#L545-L556) reports 86 cloud workflows across 50 model families. The pinned tree contains 86 cloud workflow files, 22 under examples/rvion, 5 Claude skills and 165 test files under tests. These are counts of files. The number of families is the maintainer's classification. The README's timing illustration lacks a reproducible comparative benchmark. No agent token or latency benchmark was found in the README or guide.

## Pre-use security review

Conditional go for the local SDK. We fetched Git objects with hooks disabled, inspected modes for symlinks and submodules (none), read the [manifest](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/package.json), Bun lock, build path, [agent guide](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/guide-for-agents.md) and skill instructions, then examined SDK imports, storage, network calls, execution and CLI trust boundaries before running code. No automatic install lifecycle hook was present in the root package. Only src, package.json, bun.lock and two text guides were checked out. No hooks, bundled examples, plugins or named skills were installed.

- The [CLI](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/src/cli/run/run-run.ts#L84) imports selected workflows as executable code. Allow only reviewed modules and fixed hosts. Keep Manager installs, remote hosts, partner nodes, cloud keys, tunnels and local shell access outside the agent's tool permissions. The [download path](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/src/host/ComfyHost.ts#L336-L351) can follow a server-supplied redirect with fresh headers. Keep the .comfy-ts schema, model inventory and output caches private.
- For the SDK path we selected 6 runtime packages and 3 transitive packages. All nine npm registry SHA-512 entries matched [bun.lock](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/bun.lock) before npm ci. Lifecycle scripts were disabled. Static dependency searches included child processes, fetch, WebSocket and sensitive environment references. The only matching line in that narrow scan was ws creating a WebSocket. A follow-up live npm advisory audit reported 0 known findings for these nine on 16 December (HTTP 200). See the [exact versions and hashes](typescript-test/package-lock.json). This excludes the full distribution, native image conversion, optional UI and dev dependencies.
- We restricted Node reads to the test folder and writes to its pre-created .comfy-ts folder. An initial run with the folder absent correctly failed at mkdir before connecting. The harness rejected non-loopback fetch targets and redirects, with a fixed local WebSocket. The check did not capture all network traffic, assess arbitrary modules or prove safety.

## Measured local behavior

Windows, Node 24.19.0, local CPU ComfyUI on 127.0.0.1 port 18765, no custom nodes. The test used the native SDK from pinned source. A small Node resolution hook mapped the repository's src/ imports. No CLI, Bun, SDK build or direct API submission was needed. Import with TypeScript transform took 419.29 ms. Fresh host.connect took 134.92 ms with one WebSocket and two GETs for object_info and embeddings. It discovered 720 nodes and wrote a 981,359-byte sdk.d.ts and 1,103,588-byte object_info.json. No TypeScript compiler check was run. The [agent guide](https://github.com/rvion/comfy-ts/blob/84b4f869ce8d387e8ecaef74230fb1a1780e94d7/guide-for-agents.md#L120) warns that using a host ID with no generated declarations leaves permissive types.

| Boundary in the same process, milliseconds | First | Warm 1 | Warm 2 | Warm 3 | Warm median |
|---|---:|---:|---:|---:|---:|
| SDK run through image bytes | 195.10 | 14.13 | 23.04 | 30.89 | 23.04 |
| Prompt POST start through image bytes | 191.30 | 13.35 | 22.53 | 30.39 | 22.53 |

Each run used a prompt POST and a view GET with WebSocket events. Four saved PNGs passed independent Pillow checks of every pixel and matched in-memory SHA-256 digests. The SDK save option was false, so SaveImage wrote only the server copy. Omitting the images input on a separate local SaveImage graph produced a field-specific graph.problems entry with zero HTTP calls. This tests a missing input, not general validation. Timings exclude setup, independent verification, LLM decisions and model inference. Three warm samples cannot establish a stable speed ranking.

## Agent pattern

A developer can expose one controlled function for a set of variations. A programming agent can also build a new topology using the host's schema. The key part of the [tested harness](typescript-test/bench.mjs) is below.

~~~ts
const color = v.int(0x669933, {min: 0, max: 0xffffff})
const swatch = host.defineWorkflow({
  id: 'swatch', vars: { color },
  build: (b, vars) => {
    const images = b.EmptyImage({width: 128, height: 128, batch_size: 1, color: vars.color})
    b.SaveImage({images, filename_prefix: 'agent_ts'})
  },
})
color.set(0x993366)
const result = await swatch.run({save:false})
~~~

## Repeat the short test

Use an isolated copy of [typescript-test](typescript-test/) with the same trusted server on port 18765 and no existing agent_ts_ files in ../server/output. Use the reviewed commit in a Git checkout named source under the copy. The harness expects source/src and source/package.json. Compare package-lock.json integrity entries to the pinned source/bun.lock before installing. The Node permission flag needs the write folder to exist on Windows.

~~~powershell
npm.cmd ci --ignore-scripts --no-audit --no-fund
New-Item -ItemType Directory -Force .comfy-ts | Out-Null
node --experimental-transform-types --permission --allow-fs-read=. --allow-fs-write=.comfy-ts bench.mjs
python verify.py
~~~

[Recorded measurements](typescript-test/results.jsonl) include request paths, dimensions, hashes and the invalid-graph result. [Verification](typescript-test/verify.py) needs Python with Pillow. Compare the printed hashes with the corresponding run's in-memory results, as saved metadata can differ across runs.
