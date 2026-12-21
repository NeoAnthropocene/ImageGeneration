import { registerHooks } from 'node:module'
import { createHash } from 'node:crypto'
registerHooks({
  resolve(id, context, next) {
    return next(id.startsWith('src/') ? new URL('./source/' + id, import.meta.url).href : id, context)
  },
})
const requests = []
const originalFetch = globalThis.fetch
globalThis.fetch = (url, opts = {}) => {
  const u = new URL(url)
  if (u.origin !== 'http://127.0.0.1:18765') throw Error('off-host fetch')
  requests.push([opts.method ?? 'GET', u.pathname, performance.now()])
  return originalFetch(url, {...opts, redirect: 'error'})
}
const ms = (start) => +(performance.now() - start).toFixed(2)
const t0 = performance.now()
const { ComfyTS, v } = await import('./source/src/index.ts')
const importMs = ms(t0)
const host = ComfyTS.create().host({ id: 'localtest', host: '127.0.0.1', port: 18765 })
const timeout = setTimeout(() => process.exit(2), 30000)
try {
  const t = performance.now()
  await host.connect({ schema: 'refresh' })
  const connectMs = ms(t)
  const color = v.int(0x669933, {min: 0, max: 0xffffff})
  const swatch = host.defineWorkflow({
    id: 'swatch', vars: { color },
    build: (b, vars) => {
      const images = b.EmptyImage({width: 128, height: 128, batch_size: 1, color: vars.color})
      b.SaveImage({images, filename_prefix: 'agent_ts'})
    },
  })
  console.log(JSON.stringify({importMs, connectMs, nodes: host.schema.nodes.length, setup: requests.splice(0).map(r=>r.slice(0,2))}))
  for (const rgb of [0x669933, 0x993366, 0x336699, 0xcc6633]) {
    color.set(rgb)
    const start = performance.now()
    const result = await swatch.run({save:false})
    const runMs = ms(start)
    const postMs = ms(requests.find(r=>r[0] === 'POST')[2])
    const image = result.images[0]
    console.log(JSON.stringify({rgb: rgb.toString(16), runMs, postMs, requests: requests.splice(0).map(r=>r.slice(0,2)), width: image.width, height: image.height, bytes: image.buffer.length, sha256: createHash('sha256').update(image.buffer).digest('hex')}))
  }
  const graph = host.workflow()
  graph.builder.SaveImage({filename_prefix:'agent_ts'})
  console.log(JSON.stringify({invalidGraph:graph.problems, httpCalls: requests.length}))
} finally {
  host.disconnect()
  clearTimeout(timeout)
}
