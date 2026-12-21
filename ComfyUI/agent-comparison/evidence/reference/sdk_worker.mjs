import assert from 'node:assert/strict'
import { registerHooks } from 'node:module'
import { createInterface } from 'node:readline'

registerHooks({
  resolve(id, context, next) {
    return next(id.startsWith('src/') ? new URL('./source/' + id, import.meta.url).href : id, context)
  },
})

const origin = 'http://127.0.0.1:18765'
const localFetch = globalThis.fetch
let expected
let filename
let requests = []
globalThis.fetch = async (url, opts = {}) => {
  const u = new URL(url)
  assert.equal(u.origin, origin)
  if (u.pathname === '/api/view') filename = u.searchParams.get('filename')
  if (opts.method === 'POST') {
    assert.equal(u.pathname, '/api/prompt')
    assert.ok(expected)
    assert.deepEqual(JSON.parse(opts.body).prompt, expected)
    expected = undefined
  }
  const started = performance.now()
  const response = await localFetch(url, {...opts, redirect:'error'})
  requests.push({method:opts.method ?? 'GET',path:u.pathname,status:response.status,headers_ms:performance.now()-started})
  return response
}

const { ComfyTS } = await import('./source/src/index.ts')
const host = ComfyTS.create().host({id:'brief',host:'127.0.0.1',port:18765})
const send = result => console.log('SDK_RESULT ' + JSON.stringify(result))

function design(calls, binding, seed) {
  assert.ok(Array.isArray(calls) && calls.length > 0 && calls.length <= 24)
  const [seedNode, seedField] = binding.split('.')
  return host.defineWorkflow({
    id:'brief',
    vars:{},
    build(builder) {
      const byId = new Map()
      for (const {id, node, inputs} of calls) {
        assert.match(id,/^[1-9][0-9]{0,3}$/)
        assert.ok(!byId.has(id))
        assert.ok(Object.hasOwn(host.schema.nodesByNameInComfy,node), `Unknown live class ${node}`)
        const {nodeKey} = host.schema.nodesByNameInComfy[node]
        const values = Object.fromEntries(Object.entries(inputs).map(([field,value]) => {
          if (Array.isArray(value)) {
            assert.equal(value.length,2)
            assert.ok(Number.isInteger(value[1]))
            const linked = byId.get(value[0])?.$outputs[value[1]]
            assert.ok(linked, `Missing earlier node output ${value[0]}.${value[1]}`)
            return [field,linked]
          }
          assert.ok(['string','number','boolean'].includes(typeof value))
          return [field,id===seedNode && field===seedField && seed!==undefined ? seed : value]
        }))
        byId.set(id,builder[nodeKey](values,{id}))
      }
    },
  })
}

try {
  await host.connect({schema:'refresh'})
  send({ready:true, nodes:host.schema.nodes.length, http:requests})
  for await (const line of createInterface({input:process.stdin})) {
    try {
      requests = []
      const {action, calls, binding, seed, prompt} = JSON.parse(line)
      assert.ok(action==='build' || action==='run')
      const exposed = design(calls,binding,seed)
      const graph = await exposed.build({dry:true})
      if (graph.problems.length) {
        send({error:graph.problems})
        continue
      }
      if (action==='build') {
        send({graph:graph.toApiJson(),http:requests})
        continue
      }
      assert.deepEqual(graph.toApiJson(),prompt)
      expected = prompt
      filename = undefined
      const result = await exposed.run({save:false})
      assert.equal(result.images.length,1)
      const [{width,height}] = result.images
      assert.deepEqual([width,height],[512,512])
      assert.ok(filename)
      send({seed,filename,width,height,http:requests})
    } catch (error) {
      send({error:String(error)})
    } finally {
      expected = undefined
    }
  }
} finally {
  host.disconnect()
}
