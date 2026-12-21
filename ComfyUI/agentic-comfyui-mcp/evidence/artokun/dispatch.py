"""One host-authorized serial ComfyUI submission per exact or metered handoff."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter, sleep
from urllib.request import Request

from PIL import Image, ImageChops, ImageStat

from preflight import COLORS, FOX_SEEDS, HERE, HTTP, OLD, PREPARED, WORK, get, load, now, write


SERVER = WORK / 'fill-server'
INPUT = SERVER / 'input'
SEED = 63102
DENOISE = 0.65
ORDER = ([('swatches', c) for c in COLORS] + [('fox', str(s)) for s in FOX_SEEDS]
         + [('brief', str(s)) for s in (63101, 63102, 63103)]
         + [(series, str(step)) for series in ('revisions', 'reference', 'matched') for step in range(1, 5)])
LOCAL_NODES = {'UNETLoader', 'CLIPLoader', 'VAELoader', 'CLIPTextEncode', 'ConditioningZeroOut', 'EmptySD3LatentImage',
               'EmptyLatentImage', 'ModelSamplingAuraFlow', 'ModelSamplingSD3', 'KSampler', 'VAEDecode', 'SaveImage', 'LoadImage', 'VAEEncode'}


def tick_ms(tick):
    return round(1000 * (perf_counter() - tick), 2)


def timestamp(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(timespec='milliseconds')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def folder_for(series, index):
    if series == 'swatches':
        leaf = index
    elif series in ('fox', 'brief'):
        leaf = 'warmup' if index == '47000' else f'seed-{index}'
    else:
        leaf = f'round-{index}'
    return HERE / series / leaf


@contextmanager
def lock():
    path = PREPARED.parent / 'dispatch.lock'
    with path.open('x', encoding='utf-8') as stream:
        print(now(), file=stream)
    try:
        yield
    finally:
        path.unlink()


def read_field(graph, binding):
    node, field = binding.split('.')
    return graph[node]['inputs'][field]


def put(graph, binding, value):
    node, field = binding.split('.')
    graph[node]['inputs'][field] = value


def normalize(graph):
    return {key: {'class_type': item['class_type'], 'inputs': item['inputs']} for key, item in graph.items()}


def baseline():
    authored = load(HERE / 'brief/authored.json')
    graph = normalize(authored['graph'])
    seed_binding = authored['seed_binding']
    sampler, field = seed_binding.split('.')
    assert field == 'seed' and graph[sampler]['class_type'] == 'KSampler'
    assert graph[sampler]['inputs']['seed'] == 63101
    encoder, slot = graph[sampler]['inputs']['positive']
    assert slot == 0 and graph[encoder]['class_type'] == 'CLIPTextEncode'
    source, slot = graph[sampler]['inputs']['latent_image']
    assert slot == 0 and graph[source]['class_type'] in ('EmptySD3LatentImage', 'EmptyLatentImage')
    vae, = [key for key, node in graph.items() if node['class_type'] == 'VAELoader']
    saver, = [key for key, node in graph.items() if node['class_type'] == 'SaveImage']
    loader = str(max(map(int, graph)) + 1)
    return graph, seed_binding, f'{encoder}.text', sampler, source, vae, saver, loader


def reference_input(series, step):
    assert series in ('reference', 'matched') and 1 <= step <= 4
    started = perf_counter()
    prior = HERE / 'brief/seed-63102/image.png' if step == 1 else folder_for(series, str(step-1)) / 'image.png'
    data = prior.read_bytes()
    prior_result = load(prior.with_name('render.json'))
    assert sha256(data).hexdigest() == prior_result['sha256_png']
    name = f'ref_artokun_r{step}.png' if series == 'reference' else f'ref_matched_r{step}.png'
    target = INPUT / name
    assert target.resolve().parent == INPUT.resolve()
    with Image.open(prior) as im:
        assert im.format == 'PNG' and im.mode == 'RGB' and im.size == (512, 512)
        rgb = sha256(im.tobytes()).hexdigest()
        assert rgb == prior_result['sha256_rgb']
    if target.exists():
        assert target.read_bytes() == data
    else:
        with target.open('xb') as stream:
            stream.write(data)
    receipt = {'source': prior.relative_to(HERE.parent).as_posix(), 'basename': name, 'sha256_png': digest(prior),
               'sha256_rgb': rgb, 'stage_ms': tick_ms(started), 'prepared_utc': now()}
    path = folder_for(series, str(step)) / 'reference.json'
    if path.exists():
        assert all(load(path)[key] == receipt[key] for key in ('source', 'basename', 'sha256_png', 'sha256_rgb'))
    else:
        write(path, receipt)
    print(series, step, name, receipt['sha256_png'], flush=True)


def meter(folder):
    start = load(folder / 'meter-start.json')
    end = load(folder / 'meter-end.json')
    assert start['thread_digest'] == end['thread_digest'] and start['event_utc'] == end['baseline_event_utc']
    return start, end


def candidate(series, index):
    if series in ('swatches', 'fox'):
        path = PREPARED / f'{"swatch" if series == "swatches" else "fox"}-{index}.json'
        checks = load(HERE / 'control-authoring/manifest.json')
        item, = [it for it in checks if it['name'] == path.stem]
        assert item['native_static_validation_passed'] is True and item['graph_equal'] is True
        assert item['source_sha256'] == digest(path)
        return load(path), None, None, None, None

    original, seed_binding, text_binding, sampler, source, vae, saver, loader = baseline()
    graph = deepcopy(original)
    ref = None
    start = end = None
    if series == 'brief':
        load(HERE / 'brief/design.json')
        start, end = meter(HERE / 'brief')
        prompt = read_field(graph, text_binding)
    else:
        step = int(index)
        folder = folder_for(series, index)
        if series == 'matched':
            prior = load(folder_for('revisions', index) / 'render.json')
            prompt = prior['prompt']
            reference_input(series, step)
        else:
            actual = normalize(load(folder / 'graph.json'))
            prompt = read_field(actual, text_binding)
            load(folder / 'edit.json')
            start, end = meter(folder)
            previous = folder_for(series, str(step-1)) / 'render.json'
            assert prompt != (load(previous)['prompt'] if step > 1 else read_field(original, text_binding))
            prior_end = load(previous if step > 1 else HERE / 'brief/seed-63102/render.json')['ended_utc']
            assert datetime.fromisoformat(prior_end) <= datetime.fromisoformat(start['observed_utc'])
        put(graph, text_binding, prompt)
        put(graph, seed_binding, SEED)
        if series in ('reference', 'matched'):
            ref = load(folder / 'reference.json')
            name = ref['basename']
            assert name == Path(name).name and (INPUT / name).resolve().parent == INPUT.resolve()
            assert digest(INPUT / name) == ref['sha256_png']
            if start:
                assert datetime.fromisoformat(ref['prepared_utc']) <= datetime.fromisoformat(start['observed_utc'])
            graph[source] = {'class_type': 'VAEEncode', 'inputs': {'pixels': [loader, 0], 'vae': [vae, 0]}}
            graph[loader] = {'class_type': 'LoadImage', 'inputs': {'image': name}}
            graph[sampler]['inputs']['denoise'] = DENOISE
        if series != 'matched':
            assert actual == graph, 'Edited graph changed an input or node outside the shared task'
    seed = int(index) if series == 'brief' else SEED
    put(graph, seed_binding, seed)
    put(graph, f'{saver}.filename_prefix', f'fill_{series}')
    return graph, seed, prompt, end, (ref, loader, source, sampler) if ref else None


def check_graph(graph, series, schema):
    assert 1 <= len(graph) <= 24 and all(re.fullmatch(r'[1-9][0-9]{0,3}', key) for key in graph)
    allowed = {'EmptyImage', 'SaveImage'} if series == 'swatches' else LOCAL_NODES
    parents = {}
    sizes = 0
    for key, node in graph.items():
        name, inputs = node['class_type'], node['inputs']
        assert name in allowed and name in schema
        spec = schema[name]['input']
        required, optional = spec.get('required', {}), spec.get('optional', {})
        assert required.keys() <= inputs.keys() <= (required | optional).keys()
        parents[key] = set()
        for field, value in inputs.items():
            options = (required | optional)[field][0]
            if isinstance(value, list):
                assert len(value) == 2 and value[0] in graph and type(value[1]) is int
                outputs = schema[graph[value[0]]['class_type']]['output']
                assert 0 <= value[1] < len(outputs) and outputs[value[1]] == options
                parents[key].add(value[0])
            else:
                assert isinstance(value, (str, int, float, bool))
                assert not isinstance(value, str) or len(value) <= 3500
                assert not isinstance(options, list) or value in options
            if field == 'steps':
                assert type(value) is int and 1 <= value <= 40
        if 'width' in inputs and 'height' in inputs:
            size = 128 if series == 'swatches' else 512
            assert inputs['width'] == inputs['height'] == size and inputs['batch_size'] == 1
            sizes += 1
        if name == 'UNETLoader':
            assert inputs['unet_name'] == 'z_image_turbo_int8_convrot.safetensors'
        if name == 'CLIPLoader':
            assert inputs['clip_name'] == 'qwen_3_4b.safetensors' and inputs['type'] == 'lumina2'
        if name == 'VAELoader':
            assert inputs['vae_name'] == 'ae.safetensors'
        if name == 'LoadImage':
            assert series in ('reference', 'matched')
        if name == 'SaveImage':
            assert re.fullmatch(r'fill_[a-z]+', inputs['filename_prefix'])
    assert sizes == (0 if series in ('reference', 'matched') else 1)
    assert not any(schema[node['class_type']]['output_node'] and node['class_type'] != 'SaveImage' for node in graph.values())
    save, = [k for k, n in graph.items() if n['class_type'] == 'SaveImage']

    def ancestors(key, upstream=frozenset()):
        assert key not in upstream
        return {key} | {k for parent in parents[key] for k in ancestors(parent, upstream | {key})}

    assert ancestors(save) == set(graph)
    return save


def run(series, index):
    position = ORDER.index((series, index))
    folder = folder_for(series, index)
    port, server, device = (18766, WORK / 'fill-cpu', 'cpu') if series == 'swatches' else (18765, SERVER, 'cuda')
    output = server / 'output'
    with lock():
        prior = [load(folder_for(*item) / 'render.json') for item in ORDER[:position]]
        before = get(port, 'history')
        assert set(before) == {row['prompt_id'] for row in prior if row['port'] == port}
        assert len(list(output.glob('*.png'))) == len(before) and not any(get(port, 'queue').values())
        info = get(port, 'system_stats')
        assert info['devices'][0]['type'] == device
        flags = info['system']['argv']
        assert flags[flags.index('--base-directory') + 1] == str(server)
        assert {'--offline', '--disable-all-custom-nodes', '--disable-assets', '--disable-product-tips', '--disable-auto-launch'}.issubset(flags)
        assert not (folder / 'render.json').exists()
        graph, seed, prompt, author_end, reference = candidate(series, index)
        validation = perf_counter()
        saver = check_graph(graph, series, get(port, 'object_info'))
        validation_ms = tick_ms(validation)
        write(folder / 'dispatched.json', graph)
        assert get(port, 'history') == before and not any(get(port, 'queue').values())
        submitted = now()
        started = perf_counter()
        request = Request(f'http://127.0.0.1:{port}/prompt', data=json.dumps({'prompt': graph}, allow_nan=False).encode(),
                          headers={'Content-Type': 'application/json'})
        with HTTP.open(request, timeout=15) as result:
            response = json.load(result)
        enqueue_ms = tick_ms(started)
        prompt_id = response['prompt_id']
        write(folder / 'submitted.json', {'submitted_utc': submitted, 'prompt_id': prompt_id, 'enqueue_ms': enqueue_ms})
        polls = 0
        while True:
            status = get(port, f'history/{prompt_id}')
            polls += 1
            if prompt_id in status and not any(get(port, 'queue').values()):
                break
            assert tick_ms(started) < 300000, 'Bounded wait expired; inspect current job without resubmitting'
            sleep(.12)
        host_wait_ms = tick_ms(started)
        after = get(port, 'history')
        write(HERE / f'history-{device}.json', after)
        assert set(after) - set(before) == {prompt_id}
        job = after[prompt_id]
        write(folder / 'history.json', {prompt_id: job})
        assert job['status']['completed'] and job['status']['status_str'] == 'success' and normalize(job['prompt'][2]) == graph
        events = dict(job['status']['messages'])
        queued, start, end = job['prompt'][3]['create_time'], events['execution_start']['timestamp'], events['execution_success']['timestamp']
        assert queued <= start < end
        assert not prior or datetime.fromisoformat(prior[-1]['ended_utc']) <= datetime.fromisoformat(timestamp(queued))
        assert not author_end or datetime.fromisoformat(author_end['observed_utc']) <= datetime.fromisoformat(timestamp(queued))
        cached = events['execution_cached']['nodes']
        assert saver not in cached
        image, = job['outputs'][saver]['images']
        name = image['filename']
        assert name == Path(name).name and image['type'] == 'output' and not image['subfolder']
        with Image.open(output / name) as rendered:
            size = 128 if series == 'swatches' else 512
            assert rendered.size == (size, size) and rendered.mode == 'RGB' and rendered.format == 'PNG'
            embedded = json.loads(rendered.info['prompt'])
            if reference:
                ref, loader, encode, sampler = reference
                assert not {loader, encode, sampler} & set(cached)
                assert embedded[loader].pop('is_changed') == [ref['sha256_png']]
                assert digest(INPUT / ref['basename']) == ref['sha256_png']
            assert normalize(embedded) == graph
            if series == 'swatches':
                color = tuple(bytes.fromhex(index))
                assert rendered.getcolors() == [(128 * 128, color)]
            rgb = sha256(rendered.tobytes()).hexdigest()
        data = (output / name).read_bytes()
        (folder / 'image.png').write_bytes(data)
        assert len(list(output.glob('*.png'))) == len(after)
        if series == 'fox':
            seed = int(index)
        result = dict(series=series, index=index, seed=seed, port=port, engine=device, prompt=prompt, prompt_id=prompt_id,
                      unscored=index == '47000' or series == 'matched', route='common guarded ComfyUI POST', submitted_utc=submitted,
                      queued_utc=timestamp(queued), started_utc=timestamp(start), ended_utc=timestamp(end), server_ms=end-start,
                      queue_to_success_ms=end-queued, enqueue_ms=enqueue_ms, host_wait_ms=host_wait_ms, history_polls=polls,
                      host_graph_validation_ms=validation_ms, cached_nodes=cached, sha256_rgb=rgb, sha256_png=sha256(data).hexdigest(),
                      native_artokun_render_calls=0, source_filename=name)
        if reference:
            result.update(reference=ref, embedded_reference_sha256_png=ref['sha256_png'], loader=loader, vae_encode=encode, sampler=sampler, denoise=DENOISE)
        write(folder / 'render.json', result)
        print(series, index, f'{end-queued} ms queue-to-success; {host_wait_ms} ms host waited', flush=True)


if __name__ == '__main__':
    mode, series, index = sys.argv[1:]
    if mode == 'stage':
        reference_input(series, int(index))
    else:
        assert mode == 'render'
        run(series, index)
