import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from PIL import Image

root = Path(__file__).resolve().parents[1] / 'work' / 'recipe'
source = root / 'source'
assert hashlib.sha256((source/'comfy_agent.py').read_bytes()).hexdigest() == 'e632a57bb9f3654272cfc752efa4780c607a720786b74be01a0715da6bfd994b'
assert not (source/'comfy-agent.local.json').exists()
env = {k:os.environ[k] for k in ('SystemRoot','TEMP','TMP') if k in os.environ}
env.update(COMFY_URL='http://127.0.0.1:18765', COMFY_AGENT_OUT=str(root/'outputs'),
           COMFY_AGENT_RECIPES=str(root/'recipes'), NO_PROXY='127.0.0.1')
base = [sys._base_executable, '-IS', str(source/'comfy_agent.py')]
colors = [0xCC6633, 0x669933, 0x993366, 0x336699]
def cli(*args):
    start = time.perf_counter()
    p = subprocess.run([*base,*args], cwd=root, env=env, capture_output=True, timeout=30)
    ms = round(1000*(time.perf_counter()-start),2)
    print(args, ms, p.stdout.decode(),p.stderr.decode(),flush=True)
    p.check_returncode()
    return ms, len(p.stdout)

def verify(prefix, color):
    server = max((root.parent/'server'/'output').glob(prefix+'_?????_.png'),key=lambda p:p.name)
    local = max((root/'outputs'/'swatch').glob('*.png'),key=lambda p:p.stat().st_mtime_ns)
    assert server.read_bytes() == local.read_bytes()
    with Image.open(server) as im:
        rgb = tuple(color.to_bytes(3,'big'))
        assert im.size == (128,128) and im.convert('RGB').getcolors()==[(128*128,rgb)]
        print(server.name,im.size,rgb)
        return server.name

def size(value):
    return len(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode())

graph = {'1':{'class_type':'EmptyImage','inputs':dict(width=128,height=128,batch_size=1,color=colors[0])},
         '2':{'class_type':'SaveImage','inputs':dict(images=['1',0],filename_prefix='agent_recipe')}}
(root/'graph.json').write_text(json.dumps(graph))
metrics = {'setup':{},'cli':[],'mcp':[]}
metrics['setup']['list'] = cli('list')
metrics['setup']['show_klein'] = cli('show','klein-outpaint')
metrics['setup']['add'] = cli('add','graph.json','--name','swatch','--into','recipes')
folder = root/'recipes'/'swatch'
card = json.loads((folder/'card.json').read_text())
print('draft',card)
card['inputs']={'color':{'set':'1.color','default':colors[0],'help':'Packed RGB as decimal'}}
(folder/'card.json').write_text(json.dumps(card,indent=2))
metrics['setup']['show'] = cli('show','swatch')
for c in colors:
    ms,nbytes=cli('run','swatch',f'color={c}')
    metrics['cli'].append((ms,nbytes,verify('agent_recipe',c)))
(root/'measured.json').write_text(json.dumps(metrics,indent=2))
graph['2']['inputs']['filename_prefix']='agent_recipe_mcp'
(folder/'prompt.json').write_text(json.dumps(graph))
with subprocess.Popen([*base,'mcp'], cwd=root, env=env, stdout=subprocess.PIPE, stdin=subprocess.PIPE) as p:
    def request(num,method,params):
        start=time.perf_counter()
        msg={'jsonrpc':'2.0','id':num,'method':method,'params':params}
        p.stdin.write(json.dumps(msg).encode()+b'\n')
        p.stdin.flush()
        result=json.loads(p.stdout.readline())['result']
        ms=round(1000*(time.perf_counter()-start),2)
        print(method,ms,size(result),str(result)[:230],flush=True)
        assert not result.get('isError')
        return ms,result
    ms,r=request(1,'initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='local-test',version='1')))
    p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    ms,r=request(2,'tools/list',{})
    metrics['tools']=[len(r['tools']),size(r['tools'])]
    for i,c in enumerate(colors):
        ms,r=request(i+3,'tools/call',dict(name='generate',arguments=dict(recipe='swatch',settings=dict(color=c))))
        metrics['mcp'].append((ms,size(r),verify('agent_recipe_mcp',c)))
    p.stdin.close()
print(metrics)
(root/'measured.json').write_text(json.dumps(metrics,indent=2))
