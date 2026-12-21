import { registerHooks } from 'node:module'
import { readFileSync } from 'node:fs'
import { createInterface } from 'node:readline'
import assert from 'node:assert/strict'

registerHooks({
  resolve(id, context, next) {
    return next(id.startsWith('src/') ? new URL('./source/' + id, import.meta.url).href : id, context)
  },
})
const canonical = JSON.parse(readFileSync('workflow.json', 'utf8'))
canonical['10'].inputs.filename_prefix = 'real_agent'
const localFetch = globalThis.fetch
let expected, filename
globalThis.fetch = (url, opts = {}) => {
  const u = new URL(url)
  assert.equal(u.origin, 'http://127.0.0.1:18765')
  if (u.pathname === '/api/view') filename = u.searchParams.get('filename')
  if (opts.method === 'POST') {
    assert.equal(u.pathname, '/api/prompt')
    assert.ok(expected)
    assert.deepEqual(JSON.parse(opts.body).prompt, expected)
    expected = undefined
  }
  return localFetch(url, {...opts, redirect:'error'})
}
const { ComfyTS } = await import('./source/src/index.ts')
const host = ComfyTS.create().host({id:'trial',host:'127.0.0.1',port:18765})
const send = result => console.log('SDK_RESULT ' + JSON.stringify(result))
try {
  await host.connect({schema:'refresh'})
  const flow = seed => {
    const graph = structuredClone(canonical)
    graph['8'].inputs.seed = seed
    const wf = host.importApiJson(structuredClone(graph), {id:'fox'})
    // The host SDK fills this optional default on import. Preserve the original prompt.
    delete wf.getNodeOrCrash('4').json.inputs.sampling
    assert.deepEqual(wf.toApiJson(), graph)
    assert.equal(wf.problems.length, 0)
    return {wf, graph}
  }
  for(const seed of [47001,47002,47003]) flow(seed)
  send({ready:true, nodes:host.schema.nodes.length})
  for await (const line of createInterface({input:process.stdin})) {
    const {seed} = JSON.parse(line)
    assert.ok([47001,47002,47003].includes(seed))
    const {wf, graph} = flow(seed)
    filename = undefined
    expected = graph
    const result = await wf.run({save:false})
    assert.equal(result.images.length, 1)
    const image = result.images[0]
    assert.equal(image.width,512)
    assert.equal(image.height,512)
    assert.ok(filename)
    send({seed, filename, width:image.width, height:image.height})
  }
} finally {
  host.disconnect()
}

