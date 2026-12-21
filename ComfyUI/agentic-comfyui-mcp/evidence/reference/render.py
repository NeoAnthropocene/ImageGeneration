"""Run one guarded native img2img job with byte-verified input provenance."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys
from time import perf_counter
from urllib.request import build_opener, ProxyHandler

from PIL import Image, ImageDraw

from reference_input import DENOISE, INPUT, SERVER, get_graph, graph_bindings, round_folder, stage_input
from stage import AUTHOR_SEED, HERE, ROUTES, kit, load, native_valid, official, sdk, write


OUT = SERVER / 'output'
HTTP = build_opener(ProxyHandler({}))
ORDER = [('warmup', 'ts', 0), *((mode, route, step) for mode in ('main', 'control') for route in ROUTES for step in range(1, 5))]
WARMUP_PROMPT = 'A plain white stoneware mug on a simple gray worktop in daylight.'


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def timestamp(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(timespec='milliseconds')


def elapsed(tick):
    return round(1000 * (perf_counter() - tick), 2)


def folder_for(mode, route, step):
    return HERE / 'warmup' if mode == 'warmup' else round_folder(route, step, mode == 'control')


@contextmanager
def lock():
    path = SERVER / 'dispatch.lock'
    with path.open('x', encoding='utf-8') as stream:
        print(now(), file=stream)
    try:
        yield
    finally:
        path.unlink()


def put(graph, binding, value):
    node, field = binding.split('.')
    graph[node]['inputs'][field] = value


def get_text(graph, binding):
    node, field = binding.split('.')
    return graph[node]['inputs'][field]


def adapt(graph, base, prompt, name, seed=AUTHOR_SEED):
    sampler, encoder, vae, loader, _ = graph_bindings(graph, base)
    result = deepcopy(graph)
    result[loader] = {'class_type': 'LoadImage', 'inputs': {'image': name}}
    result[encoder] = {'class_type': 'VAEEncode', 'inputs': {'pixels': [loader, 0], 'vae': [vae, 0]}}
    result[sampler]['inputs']['denoise'] = DENOISE
    put(result, base['seed_binding'], seed)
    put(result, base['prompt_binding'], prompt)
    return result


def sdk_source(graph, encoder, loader):
    source = load(sdk.FOLDER / 'baseline-source.json')
    calls = [{'id': node['id'], 'node': graph[node['id']]['class_type'], 'inputs': graph[node['id']]['inputs']} for node in source['calls']]
    position = next(i for i, call in enumerate(calls) if call['id'] == encoder)
    calls.insert(position, {'id': loader, 'node': 'LoadImage', 'inputs': graph[loader]['inputs']})
    return {'calls': calls, 'seed_binding': source['seed_binding']}


def result_text(result):
    if 'content' in result:
        result = {'error': result.get('isError', False), 'texts': [item['text'] for item in result['content'] if item['type'] == 'text']}
    raw = json.dumps(result, ensure_ascii=False)
    root = json.dumps(str(official.WORK.parents[1]))[1:-1]
    for escaped in (root, root.replace('\\', '\\\\')):
        raw = raw.replace(escaped, '<workspace>')
    return json.loads(raw)


def warmup_input(folder):
    name = 'ref_unscored_input.png'
    path = INPUT / name
    if not path.exists():
        image = Image.new('RGB', (512, 512), (175, 177, 182))
        ImageDraw.Draw(image).rounded_rectangle((191, 170, 321, 344), 22, fill=(225, 222, 209))
        image.save(path)
    data = path.read_bytes()
    with Image.open(path) as image:
        digest = sha256(image.tobytes()).hexdigest()
    result = {'source': 'isolated unscored calibration input', 'basename': name, 'sha256_png': sha256(data).hexdigest(),
              'sha256_rgb': digest, 'bytes': len(data), 'prepared_utc': now()}
    write(folder / 'reference.json', result)
    return result


def run(mode, route, step):
    index = ORDER.index((mode, route, step))
    folder = folder_for(mode, route, step)
    folder.mkdir(parents=True, exist_ok=True)
    guards = []

    def get(endpoint):
        start = perf_counter()
        with HTTP.open(f'http://127.0.0.1:18765/{endpoint}', timeout=10) as response:
            data = json.load(response)
        guards.append({'method': 'GET', 'path': '/' + endpoint, 'elapsed_ms': elapsed(start)})
        return data

    with lock():
        assert not (folder / 'render.json').exists()
        before = get('history')
        prior = [load(folder_for(*item) / 'render.json') for item in ORDER[:index]]
        assert len(before) == len(list(OUT.glob('*.png'))) == index
        assert set(before) == {row['prompt_id'] for row in prior}
        assert not any(get('queue').values())
        system = get('system_stats')
        flags = system['system']['argv']
        assert system['devices'][0]['type'] == 'cuda'
        assert flags[flags.index('--base-directory') + 1] == str(SERVER) and flags[flags.index('--output-directory') + 1] == str(OUT)
        assert {'--offline', '--disable-all-custom-nodes', '--disable-assets', '--disable-product-tips', '--disable-auto-launch'}.issubset(flags)

        graph, base = get_graph(route)
        sampler, encoder, vae, loader, saver = graph_bindings(graph, base)
        meter_end = None
        if mode == 'main':
            meter_start = load(folder / 'meter-start.json')
            meter_end = load(folder / 'meter-end.json')
            assert meter_start['thread_digest'] == meter_end['thread_digest'] and meter_start['event_utc'] == meter_end['baseline_event_utc']
            load(folder / 'edit.json')
            reference = load(folder / 'reference.json')
            assert datetime.fromisoformat(reference['prepared_utc']) <= datetime.fromisoformat(meter_start['observed_utc'])
            if route == 'kit':
                settings = load(folder / 'settings.json')
                prompt = settings['prompt']
            else:
                candidate = load(folder / 'graph.json')
                prompt = get_text(candidate, base['prompt_binding'])
            preceding = load(folder_for(mode, route, step - 1) / 'render.json')['prompt'] if step > 1 else get_text(graph, base['prompt_binding'])
            assert prompt != preceding
        elif mode == 'control':
            stage_input(route, step, True)
            reference = load(folder / 'reference.json')
            previous_run = HERE.parent / 'revisions' / route / f'round-{step}' / 'render.json'
            old = load(previous_run)
            assert old['route'] == route and old['round'] == step and old['seed'] == AUTHOR_SEED
            prompt = old['prompt']
        else:
            reference = warmup_input(folder)
            prompt = WARMUP_PROMPT
        assert isinstance(prompt, str) and prompt.strip() and len(prompt) <= 3500
        name = reference['basename']
        assert name == Path(name).name and name.startswith('ref_') and name.endswith('.png')
        approved = INPUT / name
        assert approved.resolve().parent == INPUT.resolve()
        data = approved.read_bytes()
        assert sha256(data).hexdigest() == reference['sha256_png']
        seed = 63100 if mode == 'warmup' else AUTHOR_SEED
        expected = adapt(graph, base, prompt, name, seed)
        if mode == 'main' and route != 'kit':
            assert candidate == expected, 'Unexpected graph edits beyond the approved image-to-image conversion and positive prompt'

        if mode == 'warmup':
            prefix = 'reference_unscored'
        elif mode == 'control' and route != 'kit':
            prefix = f'reference_control_{route}'
        else:
            prefix = f'reference_{route}'
        put(expected, f'{saver}.filename_prefix', prefix)

        if route == 'ts':
            backend = sdk.session
            candidate_source = load(folder / 'source.json') if mode == 'main' else sdk_source(expected, encoder, loader)
            runtime = deepcopy(candidate_source)
            out_call, = [call for call in runtime['calls'] if call['id'] == saver]
            out_call['inputs']['filename_prefix'] = prefix
        elif route == 'official':
            backend = official.session
        else:
            backend = kit.session
            kit_relative = f'reference-inputs/{name}'
            assert reference['kit_setting'] == kit_relative
            local = kit.FOLDER / kit_relative
            assert local.resolve().parent == kit.FOLDER.resolve() / 'reference-inputs' and local.read_bytes() == data
            approved_settings = {'prompt': prompt, 'seed': seed, 'reference': kit_relative}
            if mode == 'main':
                assert settings == approved_settings
            recipe = kit.FOLDER / 'recipes/brief'
            card = load(recipe / 'card.json')
            inputs = card['inputs']
            assert set(inputs) == {'prompt', 'seed', 'reference'}
            assert inputs['prompt']['set'] in (base['prompt_binding'], [base['prompt_binding']])
            assert inputs['seed']['set'] in (base['seed_binding'], [base['seed_binding']])
            assert inputs['reference']['set'] in (f'{loader}.image', [f'{loader}.image']) and inputs['reference']['type'] == 'image'
            assert not card['needs']['nodes'] and not any(entry.get('url') for entry in card['needs']['models'])
            recipe_graph = load(recipe / 'prompt.json')
            restored = adapt(graph, base, get_text(graph, base['prompt_binding']), 'reference.png')
            put(restored, f'{saver}.filename_prefix', prefix)
            assert recipe_graph == restored
            uploaded_name = sha1(data).hexdigest()[:8] + '-' + name
            upload_destination = INPUT / uploaded_name
            assert upload_destination.resolve().parent == INPUT.resolve()
            assert not upload_destination.exists(), 'This round must make a fresh native upload'
            put(expected, f'{loader}.image', uploaded_name)

        started = perf_counter()
        with backend() as (_, call):
            setup_ms = elapsed(started)
            started = perf_counter()
            if route == 'ts':
                checked = call('build_sdk', candidate_source)
                assert checked['graph'] == (candidate if mode == 'main' else expected)
                assert candidate_source['seed_binding'] == base['seed_binding']
                validation_tool, render_tool = 'build_sdk', 'run_sdk'
                args = {'seed': seed, 'calls': runtime['calls'], 'binding': base['seed_binding'], 'prompt': expected}
            elif route == 'official':
                write(official.GRAPHS / 'authored.json', expected)
                assert native_valid(call('validate_workflow', {'workflow_path': 'authored.json'}))
                write(official.GRAPHS / f'{seed}.json', expected)
                validation_tool, render_tool = 'validate_workflow', 'run_workflow'
                args = {'workflow_path': f'{seed}.json'}
            else:
                shown = call('show_recipe', {})
                assert not shown.get('isError') and 'reference:' in shown['content'][0]['text']
                validation_tool, render_tool = 'show_recipe', 'generate'
                args = {'settings': approved_settings}
            validation_ms = elapsed(started)
            assert get('history') == before and not any(get('queue').values())
            started = perf_counter()
            submitted = now()
            result = call(render_tool, args)
            waited_ms = elapsed(started)
            assert not any(get('queue').values())
            after = get('history')
            write(HERE / 'history.json', after)
            added = set(after) - set(before)
            assert len(added) == 1 and not result.get('isError'), result_text(result)
            prompt_id, = added
            job = after[prompt_id]

        effective = {key: {'class_type': node['class_type'], 'inputs': node['inputs']} for key, node in job['prompt'][2].items()}
        assert effective == expected and job['status']['completed'] and job['status']['status_str'] == 'success'
        actual_input = INPUT / effective[loader]['inputs']['image']
        assert actual_input.resolve().parent == INPUT.resolve() and actual_input.read_bytes() == data
        if route == 'kit':
            assert actual_input == upload_destination
        events = dict(job['status']['messages'])
        queued = job['prompt'][3]['create_time']
        start = events['execution_start']['timestamp']
        end = events['execution_success']['timestamp']
        assert queued <= start < end
        if meter_end:
            assert datetime.fromisoformat(meter_end['observed_utc']) <= datetime.fromisoformat(timestamp(queued))
        if prior:
            assert datetime.fromisoformat(prior[-1]['ended_utc']) <= datetime.fromisoformat(timestamp(queued))
        cached = sorted(events['execution_cached']['nodes'])
        assert not {loader, encoder, sampler, saver} & set(cached)
        png, = [image for output in job['outputs'].values() for image in output.get('images', [])]
        filename = png['filename']
        assert filename == Path(filename).name and filename.startswith(prefix + '_') and png['type'] == 'output' and not png['subfolder']
        output = OUT / filename
        image_bytes = output.read_bytes()
        with Image.open(output) as image:
            assert image.mode == 'RGB' and image.format == 'PNG' and image.size == (512, 512)
            embedded = json.loads(image.info['prompt'])
            embedded_reference_sha256, = embedded[loader].pop('is_changed')
            assert embedded_reference_sha256 == reference['sha256_png']
            assert embedded == job['prompt'][2]
            rgb_digest = sha256(image.tobytes()).hexdigest()
        assert len(list(OUT.glob('*.png'))) == index + 1
        if mode != 'warmup':
            (folder / 'image.png').write_bytes(image_bytes)
        write(folder / 'history.json', {prompt_id: job})
        write(folder / 'render.json', {'mode': mode, 'route': route, 'round': step, 'unscored': mode != 'main', 'seed': seed,
              'denoise': DENOISE, 'prompt': prompt, 'reference': reference, 'reference_effective_basename': actual_input.name,
              'reference_sha256_in_png': embedded_reference_sha256,
              'native_reference_upload': route == 'kit', 'load_image_node': loader, 'vae_encode_node': encoder, 'vae_loader_node': vae,
              'sampler_node': sampler, 'prompt_id': prompt_id, 'submitted_utc': submitted, 'queued_utc': timestamp(queued),
              'started_utc': timestamp(start), 'ended_utc': timestamp(end), 'server_ms': end-start, 'native_tool_ms': waited_ms,
              'setup_ms': setup_ms, 'validation_tool': validation_tool, 'validation_ms': validation_ms, 'render_tool': render_tool,
              'cached_nodes': cached, 'graph_match': True, 'source_filename': filename, 'sha256_rgb': rgb_digest,
              'sha256_png': sha256(image_bytes).hexdigest(), 'receipt': result_text(result), 'guards': guards})
        print(mode, route, step, f'{end-start} ms server / {waited_ms} ms native', flush=True)


if __name__ == '__main__':
    mode, route, step = sys.argv[1:]
    run(mode, route, int(step))
