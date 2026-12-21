"""Sole dispatch entry point for the serial revisions experiment."""
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch
from urllib.request import build_opener, ProxyHandler

from PIL import Image

from stage import AUTHOR_SEED, HERE, ROUTES, kit, load, native_valid, official, sdk, write


SERVER = official.WORK / 'revisions-server'
OUT = SERVER / 'output'
HTTP = build_opener(ProxyHandler({}))
PRE_RESTART = HERE / 'history-before-restart.json'
ORDER = [('ts', 0), *((route, step) for route in ROUTES for step in range(1, 5))]
if PRE_RESTART.is_file():
    ORDER.insert(5, ('official', 0))
WARMUP_TEXT = 'A plain cobalt-blue ceramic coffee mug on a white kitchen counter in soft morning light.'
RESUME_WARMUP_TEXT = 'A plain ivory ceramic bowl on a gray kitchen counter under soft morning light.'


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(timespec='milliseconds')


def elapsed(tick):
    return round(1000 * (perf_counter() - tick), 2)


def result_path(route, step):
    return HERE / route / f'round-{step}' / 'render.json' if step else HERE / ('warmup.json' if route == 'ts' else 'resume-warmup.json')


@contextmanager
def lock():
    path = SERVER / 'dispatch.lock'
    with path.open('x', encoding='utf-8') as stream:
        print(now(), file=stream)
    try:
        yield
    finally:
        path.unlink()


def replace_field(graph, binding, value):
    node, field = binding.split('.')
    graph[node]['inputs'][field] = value


def text_at(graph, binding):
    node, field = binding.split('.')
    return graph[node]['inputs'][field]


def compact_result(result):
    if 'content' in result:
        result = {'error': result.get('isError', False), 'texts': [item['text'] for item in result['content'] if item['type'] == 'text']}
    raw = json.dumps(result, ensure_ascii=False)
    root = json.dumps(str(official.WORK.parents[1]))[1:-1]
    for escaped in (root, root.replace('\\', '\\\\')):
        raw = raw.replace(escaped, '<workspace>')
    return json.loads(raw)


def main(route, step):
    index = ORDER.index((route, step))
    log_path = result_path(route, step)
    assert not log_path.exists(), 'This render already has an audit receipt'
    guards = []

    def get(endpoint):
        started = perf_counter()
        with HTTP.open(f'http://127.0.0.1:18765/{endpoint}', timeout=10) as response:
            data = json.load(response)
        guards.append({'method': 'GET', 'path': '/' + endpoint, 'elapsed_ms': elapsed(started)})
        return data

    with lock():
        live_before = get('history')
        earlier = load(PRE_RESTART) if PRE_RESTART.is_file() else {}
        assert not set(earlier) & set(live_before)
        before = earlier | live_before
        prior = [load(result_path(route, step)) for route, step in ORDER[:index]]
        assert len(before) == index == len(list(OUT.glob('*.png')))
        assert set(before) == {job['prompt_id'] for job in prior}
        assert not any(get('queue').values())
        system = get('system_stats')
        flags = system['system']['argv']
        assert system['devices'][0]['type'] == 'cuda'
        assert flags[flags.index('--base-directory') + 1] == str(SERVER)
        assert flags[flags.index('--output-directory') + 1] == str(OUT)
        assert {'--offline', '--disable-all-custom-nodes', '--disable-assets', '--disable-product-tips', '--disable-auto-launch'}.issubset(flags)

        route_base = HERE / route
        baseline = load(route_base / 'baseline.json')
        source_path = HERE.parent / baseline['source']
        assert sha256(source_path.read_bytes()).hexdigest() == baseline['source_sha256']
        original = load(source_path)['graph']
        seed_binding, text_binding = baseline['seed_binding'], baseline['prompt_binding']
        replace_field(original, seed_binding, AUTHOR_SEED)
        encoder, _ = text_binding.split('.')
        saver, = [node for node, entry in original.items() if entry['class_type'] == 'SaveImage']
        prefix = f'revisions_{route}' if step else 'revisions_unscored'
        seed = AUTHOR_SEED if step else 63100
        folder = route_base / f'round-{step}'
        if step:
            meter_start = load(folder / 'meter-start.json')
            meter_end = load(folder / 'meter-end.json')
            assert meter_start['thread_digest'] == meter_end['thread_digest']
            assert meter_start['event_utc'] == meter_end['baseline_event_utc']
            author_end = datetime.fromisoformat(meter_end['observed_utc'])
            load(folder / 'edit.json')
            if route == 'kit':
                settings = load(folder / 'settings.json')
                assert set(settings) == {'prompt', 'seed'} and settings['seed'] == AUTHOR_SEED
                prompt = settings['prompt']
                handoff = folder / 'settings.json'
            else:
                handoff = folder / 'graph.json'
                candidate = load(handoff)
                prompt = text_at(candidate, text_binding)
            previous = prior[-1]['prompt'] if step > 1 else text_at(original, text_binding)
            assert isinstance(prompt, str) and prompt.strip() and len(prompt) <= 3500 and prompt != previous
        else:
            prompt = WARMUP_TEXT if route == 'ts' else RESUME_WARMUP_TEXT
            previous = text_at(original, text_binding)
            assert prompt != previous

        expected = deepcopy(original)
        replace_field(expected, text_binding, prompt)
        if step and route != 'kit':
            assert candidate == expected, 'Native edit must change only the single positive prompt'
        replace_field(expected, seed_binding, seed)
        replace_field(expected, f'{saver}.filename_prefix', prefix)

        if route == 'ts':
            source = load(folder / 'source.json' if step else sdk.FOLDER / 'baseline-source.json')
            if not step:
                line, = [item for item in source['calls'] if item['id'] == encoder]
                line['inputs']['text'] = prompt
            dispatch_source = deepcopy(source)
            output, = [item for item in dispatch_source['calls'] if item['id'] == saver]
            output['inputs']['filename_prefix'] = prefix
            native = sdk.session
        elif route == 'official':
            native = lambda: official.session(allow_warmup=not step)
        else:
            native = kit.session

        official_graphs = official.GRAPHS if step else official.WORK / 'revisions-official-warmup'
        working_directory = patch.object(official, 'GRAPHS', official_graphs) if route == 'official' and not step else nullcontext()
        started = perf_counter()
        with working_directory, native() as (_, call):
            setup_ms = elapsed(started)
            started = perf_counter()
            if route == 'ts':
                result = call('build_sdk', source)
                if step:
                    assert result['graph'] == candidate
                assert source['seed_binding'] == seed_binding
                validate_tool = 'build_sdk'
                render_tool = 'run_sdk'
                arguments = {'seed': seed, 'calls': dispatch_source['calls'], 'binding': seed_binding, 'prompt': expected}
            elif route == 'official':
                write(official.GRAPHS / 'authored.json', expected)
                assert native_valid(call('validate_workflow', {'workflow_path': 'authored.json'}))
                write(official.GRAPHS / f'{seed}.json', expected)
                validate_tool = 'validate_workflow'
                render_tool = 'run_workflow'
                arguments = {'workflow_path': f'{seed}.json'}
            else:
                recipe = kit.FOLDER / 'recipes/brief'
                native_prompt = load(recipe / 'prompt.json')
                baseline_kit = deepcopy(original)
                replace_field(baseline_kit, f'{saver}.filename_prefix', prefix)
                assert native_prompt == baseline_kit
                assert load(recipe / 'card.json') == load(HERE.parent / 'brief/sol-kit-generated-card.json')
                result = call('show_recipe', {})
                assert not result.get('isError') and 'prompt:' in result['content'][0]['text']
                validate_tool = 'show_recipe'
                render_tool = 'generate'
                arguments = {'settings': settings}
            validation_ms = elapsed(started)
            assert get('history') == live_before and not any(get('queue').values())
            submitted = now()
            started = perf_counter()
            result = call(render_tool, arguments)
            waited_ms = elapsed(started)
            assert not any(get('queue').values())
            live_after = get('history')
            assert not set(earlier) & set(live_after)
            after = earlier | live_after
            if earlier:
                write(HERE / 'history-after-restart.json', live_after)
            write(HERE / 'history.json', after)
            added = set(after) - set(before)
            assert len(added) == 1 and not result.get('isError'), compact_result(result)
            prompt_id, = added
            job = after[prompt_id]

        effective = {key: {'class_type': node['class_type'], 'inputs': node['inputs']} for key, node in job['prompt'][2].items()}
        assert effective == expected, 'ComfyUI receipt differs from the native candidate'
        assert job['status']['completed'] and job['status']['status_str'] == 'success'
        events = dict(job['status']['messages'])
        queued = job['prompt'][3]['create_time']
        started = events['execution_start']['timestamp']
        ended = events['execution_success']['timestamp']
        assert queued <= started < ended
        if prior:
            assert datetime.fromisoformat(prior[-1]['ended_utc']) <= datetime.fromisoformat(stamp(queued))
        if step:
            assert author_end <= datetime.fromisoformat(stamp(queued))
        cached = sorted(events['execution_cached']['nodes'])
        sampler, _ = seed_binding.split('.')
        assert not {sampler, encoder, saver} & set(cached)
        image, = [image for output in job['outputs'].values() for image in output.get('images', [])]
        filename = image['filename']
        assert filename == Path(filename).name and filename.startswith(prefix + '_')
        assert image['type'] == 'output' and not image['subfolder']
        png = OUT / filename
        data = png.read_bytes()
        with Image.open(png) as picture:
            assert picture.size == (512, 512) and picture.format == 'PNG' and picture.mode == 'RGB'
            assert json.loads(picture.info['prompt']) == job['prompt'][2]
            rgb_digest = sha256(picture.tobytes()).hexdigest()
        assert len(list(OUT.glob('*.png'))) == index + 1
        if step:
            (folder / 'image.png').write_bytes(data)
            write(folder / 'history.json', {prompt_id: job})
        warmed_vram = None if step else get('system_stats')['devices'][0]['vram_free']
        write(log_path, dict(route=route, round=step, seed=seed, unscored=not step, prompt=prompt, previous_prompt=previous,
              submitted_utc=submitted, queued_utc=stamp(queued), started_utc=stamp(started), ended_utc=stamp(ended),
              prompt_id=prompt_id, server_ms=ended-started, native_tool_ms=waited_ms, setup_ms=setup_ms, setup_repeated=True,
              setup_operations={'ts': ['host.connect'], 'official': ['initialize', 'notifications/initialized', 'tools/list'],
                                'kit': ['initialize', 'notifications/initialized']}[route],
              preflight_tool=validate_tool, preflight_tool_ms=validation_ms, render_tool=render_tool, graph_match=True,
              cached_nodes=cached, source_filename=filename, sha256_rgb=rgb_digest, sha256_png=sha256(data).hexdigest(),
              receipt=compact_result(result), guards=guards, cold_vram_free=system['devices'][0]['vram_free'] if not step else None,
              warmed_vram_free=warmed_vram, handoff_sha256=sha256(handoff.read_bytes()).hexdigest() if step else None))
        print(route, step, f'{ended-started} ms server / {waited_ms} ms native', flush=True)


if __name__ == '__main__':
    route, step = sys.argv[1:]
    main(route, int(step))
