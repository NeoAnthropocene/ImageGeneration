"""Run one independently authored Sol workflow through its native route."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from PIL import Image

from driver import HERE, OUT, SEEDS, WORK, compact, elapsed, request, text_result, verify_graph, write
import kit
import official
import sdk


ROUTES = ('official','ts','kit')


def native_validation(result):
    if result.get('isError'):
        return False
    structured = result.get('structuredContent') or {}
    if structured.get('valid') is True:
        return True
    for item in result.get('content',[]):
        if item.get('type') != 'text':
            continue
        try:
            decoded = json.loads(item['text'])
        except json.JSONDecodeError:
            continue
        if isinstance(decoded,dict) and decoded.get('valid') is True:
            return True
    return False


def main(route):
    started = time.perf_counter()
    raw_http = []
    def get(endpoint):
        tick = time.perf_counter()
        response = request(18765,endpoint)
        raw_http.append(dict(method='GET',path=f'/{endpoint}',elapsed_ms=elapsed(tick)))
        return response
    def idle():
        if any(get('queue').values()):
            raise RuntimeError('Render queue is occupied')
    idx = ROUTES.index(route)
    folder = WORK / f'brief-{route}'
    path = HERE / f'{route}-authored.json'
    authored_bytes = path.read_bytes()
    config = json.loads(authored_bytes)
    graph, binding = config['graph'],config['seed_binding']
    prefix = f'brief_{route}'
    schema = get('object_info')
    vetted = deepcopy(graph)
    bid, field = verify_graph(vetted,binding,schema,prefix)
    if vetted != graph:
        raise RuntimeError('Authored graph must already include the approved output prefix')
    info = get('system_stats')
    required = {'--offline','--disable-all-custom-nodes','--disable-assets','--disable-auto-launch'}
    if not required.issubset(info['system']['argv']) or info['devices'][0]['type'] != 'cuda':
        raise RuntimeError('Unexpected server configuration')
    idle()
    initial = get('history')
    pngs = set(OUT.glob('*.png'))
    if len(initial)!=idx*len(SEEDS) or len(pngs)!=len(initial):
        raise RuntimeError('History and output do not match the authorized render order')
    log = HERE / f'{route}.jsonl'
    with log.open('x',encoding='utf-8'):
        pass
    def record(data):
        row = compact({'ms_since_start':elapsed(started),**data})
        if os.environ.get('USERPROFILE'):
            row = row.replace(compact(os.environ['USERPROFILE'])[1:-1],'%USERPROFILE%')
        with log.open('a',encoding='utf-8') as stream:
            print(row,file=stream)

    backend = {'official':official.session,'ts':sdk.session,'kit':kit.session}[route]
    with backend() as (_toolset,call):
        record(dict(phase='setup',route=route,setup_ms=elapsed(started),author='independent Sol',
                    authored_sha256=sha256(authored_bytes).hexdigest(),inference_model='Z-Image Turbo family',guard_http=raw_http.copy()))
        raw_http.clear()
        active = time.perf_counter()
        if route=='official':
            if json.loads((folder/'authored.json').read_bytes())!=graph:
                raise RuntimeError('Official authored graph differs from portable source')
            tick = time.perf_counter()
            answer = call('validate_workflow',{'workflow_path':'authored.json'})
            record(dict(phase='tool',tool='validate_workflow',tool_ms=elapsed(tick),result=text_result(answer),dispatch=False))
            if not native_validation(answer):
                raise RuntimeError(f'Native validation did not pass: {text_result(answer)}')
        elif route=='ts':
            source = json.loads((HERE/'ts-builder-source.json').read_bytes())
            tick = time.perf_counter()
            result = call('build_sdk',source)
            record(dict(phase='tool',tool='build_sdk',tool_ms=elapsed(tick),result=result,dispatch=False))
            if source['seed_binding']!=binding or result['graph']!=graph:
                raise RuntimeError('Native SDK builds a graph different from portable source')
        else:
            path = folder/'recipes'/'brief'
            card = json.loads((path/'card.json').read_bytes())
            if json.loads((path/'prompt.json').read_bytes())!=graph:
                raise RuntimeError('Native Kit import differs from portable source')
            seed_setting, = [name for name,spec in card['inputs'].items() if spec.get('set') in (binding,[binding])]
            for name,spec in card['inputs'].items():
                if name==seed_setting:
                    continue
                for target in [spec['set']] if isinstance(spec['set'],str) else spec['set']:
                    node,field_name = target.split('.',1)
                    if spec.get('default')!=graph[node]['inputs'][field_name] or spec.get('type') in ('image','video','audio'):
                        raise RuntimeError('Kit card would override independent authored inputs')
            tick = time.perf_counter()
            result = text_result(call('show_recipe',{}))
            record(dict(phase='tool',tool='show_recipe',tool_ms=elapsed(tick),result=result,dispatch=False))
            if result.get('error'):
                raise RuntimeError(f'Kit recipe read failed: {result}')
        completed = []
        for seed in SEEDS:
            expected = deepcopy(graph)
            expected[bid]['inputs'][field]=seed
            if route=='official':
                filename = f'{seed}.json'
                write(folder/filename,expected)
                name,args = 'run_workflow',dict(workflow_path=filename)
                actual = args
            elif route=='ts':
                name,args = 'run_sdk',dict(seed=seed)
                actual = dict(seed=seed,calls=source['calls'],binding=binding,prompt=expected)
            else:
                name,args = 'generate',dict(settings={seed_setting:seed})
                actual = args
            idle()
            before = get('history')
            if len(before)!=len(initial)+len(completed):
                raise RuntimeError('History changed outside this serial driver')
            record(dict(phase='dispatch',tool=name,args=args,seed=seed,graph=expected,guard_http=raw_http.copy()))
            raw_http.clear()
            tick = time.perf_counter()
            try:
                result = text_result(call(name,actual))
            except BaseException as error:
                record(dict(phase='dispatch_error',tool=name,seed=seed,error=str(error),tool_ms=elapsed(tick)))
                raise
            tool_ms = elapsed(tick)
            idle()
            after = get('history')
            write(HERE/f'history-after-{route}.json',after)
            changed = [job for key,job in after.items() if key not in before]
            if len(changed)!=1:
                record(dict(phase='dispatch_error',tool=name,seed=seed,result=result,tool_ms=tool_ms,new_jobs=len(changed)))
                raise RuntimeError(f'Expected one native render, found {len(changed)}: {result}')
            job = changed[0]
            sent = {key:{'class_type':node['class_type'],'inputs':node['inputs']} for key,node in job['prompt'][2].items()}
            if sent!=expected or job['status']['status_str']!='success':
                record(dict(phase='server_failure',tool=name,seed=seed,result=result,tool_ms=tool_ms,history=job))
                raise RuntimeError('Server did not complete the exact independent authored graph')
            png, = [image for node in job['outputs'].values() for image in node.get('images',[])]
            image_name = png['filename']
            if image_name!=Path(image_name).name or not image_name.startswith(prefix+'_') or png.get('subfolder') or png['type']!='output':
                raise RuntimeError('Unexpected output location')
            with Image.open(OUT/image_name) as image:
                if image.size!=(512,512) or image.format!='PNG' or image.mode!='RGB' or json.loads(image.info['prompt'])!=job['prompt'][2]:
                    raise RuntimeError('PNG does not match the exact server receipt')
                digest = sha256(image.tobytes()).hexdigest()
            record(dict(phase='rendered',tool=name,seed=seed,filename=image_name,rgb_sha256=digest,tool_ms=tool_ms,
                        result=result,guard_http=raw_http.copy()))
            raw_http.clear()
            completed.append(seed)
            print(route,seed,image_name,tool_ms,'tool ms',flush=True)
        record(dict(phase='summary',completed=completed,active_ms=elapsed(active),author='independent Sol'))


if __name__=='__main__':
    main(sys.argv[1])
