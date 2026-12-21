"""Common locked renderer through pinned official MCP for the two author routes."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from time import perf_counter
from unittest.mock import patch

import av
from PIL import Image, ImageChops, ImageStat

import official
from evaluate import assess
from preflight import CLASSES, FILES, HERE, SERVER, get, write


ROUTES = ('official', 'artokun')
EXTRA_NODES = {'ImageScale', 'ImageScaleBy', 'ResizeImageMaskNode', 'LTXVScheduler', 'LTXVCropGuides', 'BasicGuider', 'CFGGuider'}
STILLS = {'intel/hero': 'hero', 'intel/catalog': 'catalog', 'intel/catalog-thumb': 'catalog-thumb'}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(timespec='milliseconds')


def ms(tick):
    return round(1000 * (perf_counter()-tick), 2)


def load(path):
    return json.loads(path.read_bytes())


def clean(graph):
    return {key: {'class_type': node['class_type'], 'inputs': node['inputs']} for key, node in graph.items()}


def valid(result):
    if result.get('isError'):
        return False
    structured = result.get('structuredContent') or {}
    if structured.get('valid') is True:
        return True
    return any(item['type'] == 'text' and item['text'].lstrip().startswith('{') and json.loads(item['text']).get('valid') is True
               for item in result.get('content', []))


def server_for(route):
    return SERVER if route == 'artokun' else official.WORK / 'intel-server-official'


@contextmanager
def lock():
    path = official.WORK / 'intel-mcp' / 'dispatch.lock'
    with path.open('x', encoding='utf-8') as stream:
        print(now(), file=stream)
    try:
        yield
    finally:
        path.unlink()


def prepare(graph, route, stage, schema, reference):
    assert 1 <= len(graph) <= 55
    assert set(node['class_type'] for node in graph.values()) <= set(CLASSES) | EXTRA_NODES
    assert all(re.fullmatch(r'[0-9]+(?::[0-9]+)*', key) for key in graph)
    links = {}
    outputs = {}
    for key, node in graph.items():
        name, inputs = node['class_type'], node['inputs']
        assert name in schema and isinstance(inputs, dict)
        fields = schema[name]['input']
        definitions = fields.get('required', {}) | fields.get('optional', {})
        links[key] = set()
        for field, value in inputs.items():
            assert field in definitions or name == 'SaveVideo' and field in {'format.codec', 'format.codec.encoding'}
            if isinstance(value, list):
                assert len(value) == 2 and value[0] in graph and type(value[1]) is int
                source_types = schema[graph[value[0]]['class_type']]['output']
                assert 0 <= value[1] < len(source_types)
                source_type = source_types[value[1]]
                assert source_type in definitions[field][0].split(','), (key, field, source_type)
                links[key].add(value[0])
            else:
                assert isinstance(value, (str, int, float, bool))
                if isinstance(value, str):
                    assert len(value) <= 3500
                if field in ('width', 'height'):
                    assert isinstance(value, int) and 1 <= value <= (256 if stage == 'video' else 512)
                if field in ('frames_number', 'length'):
                    assert value == 17 and stage == 'video'
                if field == 'batch_size':
                    assert value == 1
                if field == 'steps':
                    assert type(value) is int and 1 <= value <= 16
                if field == 'sigmas':
                    sigmas = [float(item.strip()) for item in value.split(',')]
                    assert 2 <= len(sigmas) <= 12 and 0 <= min(sigmas) <= max(sigmas) <= 1.0
                if field == 'format.codec.encoding':
                    assert value == 'auto'
        if name == 'UNETLoader':
            assert inputs['unet_name'] == FILES['diffusion_models'][stage == 'video']
        if name == 'CLIPLoader':
            assert inputs['clip_name'] == FILES['text_encoders'][stage == 'video']
            assert inputs['type'] == ('ltxv' if stage == 'video' else 'lumina2')
        if name == 'VAELoader':
            assert inputs['vae_name'] in (FILES['vae'][1:] if stage == 'video' else FILES['vae'][:1])
        if name == 'LoadImage':
            assert stage == 'video' and inputs['image'] == reference['basename']
        if schema[name]['output_node']:
            assert name == ('SaveVideo' if stage == 'video' else 'SaveImage')
            role = 'video' if stage == 'video' else STILLS[inputs['filename_prefix']]
            assert role not in outputs
            outputs[role] = key
            inputs['filename_prefix'] = f'intel_{route}_{role}'

    def ancestors(key, parents=frozenset()):
        assert key not in parents, 'Graph cycle'
        return {key} | {ancestor for parent in links[key] for ancestor in ancestors(parent, parents | {key})}

    assert set(outputs) == ({'video'} if stage == 'video' else set(STILLS.values()))
    assert set(graph) == set().union(*(ancestors(key) for key in outputs.values()))
    if stage == 'video':
        loader, = [key for key, node in graph.items() if node['class_type'] == 'LoadImage']
        conditioning, = [key for key, node in graph.items() if node['class_type'] in ('LTXVImgToVideo', 'LTXVImgToVideoInplace')]
        sampler, = [key for key, node in graph.items() if node['class_type'] in ('KSampler', 'SamplerCustomAdvanced')]
        image_source = graph[conditioning]['inputs']['image'][0]
        latent = graph[sampler]['inputs']['latent_image'][0]
        assert loader in ancestors(image_source) and conditioning in ancestors(latent)
        encoder, = [node for node in graph.values() if node['class_type'] == 'CreateVideo']
        assert encoder['inputs']['fps'] == 24
        seeds = [node['inputs'][field] for node in graph.values() for field in ('seed', 'noise_seed') if field in node['inputs']]
        assert seeds == [63102]
        return outputs, [loader, conditioning, sampler]
    return outputs, list(outputs.values())


def video_check(path, graph, loader, reference):
    with av.open(str(path)) as video:
        stream, = video.streams.video
        assert (stream.width, stream.height) == (256, 256) and stream.average_rate == 24
        embedded = json.loads(video.metadata['prompt'])
        reference_digest, = embedded[loader].pop('is_changed')
        assert reference_digest == reference['sha256_png'] and clean(embedded) == graph
        frames = [frame.to_image() for frame in video.decode(stream)]
    assert len(frames) == 17 and len({sha256(frame.tobytes()).hexdigest() for frame in frames}) > 1
    motion_mae = sum(ImageStat.Stat(ImageChops.difference(frames[0], frames[-1])).mean)/3
    return {'width': 256, 'height': 256, 'fps': 24, 'frames': len(frames), 'duration_seconds': len(frames)/24,
            'first_last_mae_rgb': motion_mae, 'embedded_reference_sha256_png': reference_digest}


def run(route, stage):
    assert route in ROUTES and stage in ('still', 'video')
    handoff = official.WORK / 'intel-fixture' / 'arms' / route
    server = server_for(route)
    input_dir = server / 'input'
    output_dir = server / 'output'
    output = HERE / route / stage
    output.mkdir(parents=True, exist_ok=True)
    filename = 'image.json' if stage == 'still' else 'video.json'
    source = handoff / f'{stage}.prompt.json'
    original_still = route == 'official' and (handoff / 'still-initial.workflow.json').is_file()
    if stage == 'still' and original_still:
        candidate = handoff / 'still-initial.prompt.json'
        assert candidate.read_bytes() == source.read_bytes(), 'Retry changed the executable still graph'
        source = candidate
    assert source.resolve().parent == handoff.resolve()
    meter_start = load(handoff / f'{stage}-start.json')
    meter_end = load(handoff / f'{stage}-end.json')
    assert meter_start['thread_digest'] == meter_end['thread_digest']
    assert meter_start['event_utc'] == meter_end['baseline_event_utc']
    workflow = handoff / ('still-initial.workflow.json' if stage == 'still' and original_still else f'{stage}.workflow.json')
    assert workflow.resolve().parent == handoff.resolve()
    frontend = load(workflow)
    raw = source.read_bytes()
    original = json.loads(raw)
    if stage == 'still':
        _, assessment = assess(frontend, original)
        write(output / 'workflow-assessment.json', assessment)
    else:
        still_receipt = load(HERE / route / 'still/render.json')
        prior_workflow = handoff / still_receipt['original_workflow_file']
        assert sha256(prior_workflow.read_bytes()).hexdigest() == still_receipt['authored_workflow_sha256'], 'Still workflow changed during video authoring'
    graph = clean(deepcopy(original))
    reference = load(HERE / route / 'reference.json') if stage == 'video' else None
    if reference:
        recorded = HERE / route / 'still' / 'hero.png'
        assert sha256(recorded.read_bytes()).hexdigest() == reference['sha256_png']
        assert (input_dir / reference['basename']).read_bytes() == recorded.read_bytes()
    with lock():
        assert not (output / 'render.json').exists()
        before = get('history')
        earlier = load(HERE / 'history-artokun.json') if route == 'official' else {}
        if route == 'official':
            assert load(HERE / 'shutdown-artokun.json')['service_stopped']
        prior = [load(path) for path in HERE.glob('*/*/render.json')]
        assert not set(before) & set(earlier)
        assert set(before) | set(earlier) == {row['prompt_id'] for row in prior} and not any(get('queue').values())
        assert len(prior) in ([0, 2] if stage == 'still' else [1, 3])
        if stage == 'video':
            assert any(row['route'] == route and row['stage'] == 'still' for row in prior)
        args = get('system_stats')['system']['argv']
        assert args[args.index('--base-directory') + 1] == str(server)
        assert {'--offline', '--disable-all-custom-nodes', '--disable-assets', '--disable-product-tips', '--disable-auto-launch'}.issubset(args)
        outputs, fresh = prepare(graph, route, stage, get('object_info'), reference)
        execution_folder = official.WORK / 'intel-dispatch'
        execution_folder.mkdir(exist_ok=True)
        candidate = execution_folder / filename
        write(candidate, graph)
        write(output / 'dispatched.json', graph)
        tick = perf_counter()
        with patch.object(official, 'GRAPHS', execution_folder), official.session(dispatch=True) as (_, native):
            setup = ms(tick)
            tick = perf_counter()
            verdict = native('validate_workflow', {'workflow_path': filename})
            write(output / 'native-validation.json', verdict)
            assert valid(verdict), verdict
            validation = ms(tick)
            assert get('history') == before and not any(get('queue').values())
            submitted = now()
            tick = perf_counter()
            result = native('run_workflow', {'workflow_path': filename})
            waited = ms(tick)
        after = get('history')
        assert not set(earlier) & set(after)
        write(HERE / f'history-{route}.json', after)
        write(HERE / 'history.json', earlier | after)
        assert not any(get('queue').values())
        added = set(after) - set(before)
        assert len(added) == 1 and not result.get('isError')
        prompt_id, = added
        job = after[prompt_id]
        write(output / 'history.json', {prompt_id: job})
        assert job['status']['completed'] and job['status']['status_str'] == 'success' and clean(job['prompt'][2]) == graph
        events = dict(job['status']['messages'])
        cached = events['execution_cached']['nodes']
        assert not set(fresh) & set(cached)
        queued, start, end = job['prompt'][3]['create_time'], events['execution_start']['timestamp'], events['execution_success']['timestamp']
        assert queued <= start < end
        assert datetime.fromisoformat(meter_end['observed_utc']) <= datetime.fromisoformat(stamp(queued))
        assert not prior or max(datetime.fromisoformat(row['ended_utc']) for row in prior) <= datetime.fromisoformat(stamp(queued))
        files = {}
        for role, node_id in outputs.items():
            listed = [item for items in job['outputs'][node_id].values() if isinstance(items, list) for item in items if isinstance(item, dict) and 'filename' in item]
            artifact, = listed
            saved = artifact['filename']
            assert saved == Path(saved).name and saved.startswith(f'intel_{route}_{role}_')
            assert artifact['type'] == 'output' and not artifact['subfolder']
            server_path = output_dir / saved
            if stage == 'video':
                assert server_path.suffix == '.mp4'
                detail = video_check(server_path, graph, fresh[0], reference)
                stable = 'video.mp4'
            else:
                with Image.open(server_path) as image:
                    size = 256 if role == 'catalog-thumb' else 512
                    assert image.size == (size, size) and image.mode == 'RGB' and image.format == 'PNG'
                    assert clean(json.loads(image.info['prompt'])) == graph
                    detail = {'width': size, 'height': size, 'sha256_rgb': sha256(image.tobytes()).hexdigest()}
                stable = f'{role}.png'
            data = server_path.read_bytes()
            (output / stable).write_bytes(data)
            files[role] = {'file': stable, 'sha256_file': sha256(data).hexdigest(), **detail}

        if stage == 'still':
            name = f'intel_{route}_hero.png'
            path = input_dir / name
            assert path.resolve().parent == input_dir.resolve()
            tick = perf_counter()
            data = (output / 'hero.png').read_bytes()
            with path.open('xb') as stream:
                stream.write(data)
            reference = {'basename': name, 'sha256_png': files['hero']['sha256_file'], 'sha256_rgb': files['hero']['sha256_rgb'],
                         'prepared_utc': now(), 'file_stage_ms': ms(tick)}
            assert sha256(path.read_bytes()).hexdigest() == reference['sha256_png']
            write(HERE / route / 'reference.json', reference)
        (output / 'authored.workflow.json').write_bytes(workflow.read_bytes())
        (output / 'authored.prompt.json').write_bytes(raw)
        write(output / 'meter-start.json', meter_start)
        write(output / 'meter-end.json', meter_end)
        handoff_notes = handoff / ('still-initial.handoff.md' if stage == 'still' and original_still else f'{stage}-handoff.md')
        if handoff_notes.is_file():
            assert handoff_notes.resolve().parent == handoff.resolve()
            notes = handoff_notes.read_text(encoding='utf-8')
            for rooted in (str(official.WORK.parents[1]), official.WORK.parents[1].as_posix()):
                notes = notes.replace(rooted, '<workspace>')
            (output / 'handoff.md').write_text(notes, encoding='utf-8')
        write(output / 'render.json', {'route': route, 'stage': stage, 'prompt_id': prompt_id, 'dispatch_route': 'official MCP 0.11.0 (common)',
              'authored_prompt_sha256': sha256(raw).hexdigest(), 'authored_workflow_sha256': sha256(workflow.read_bytes()).hexdigest(),
              'original_workflow_file': workflow.name,
              'submitted_utc': submitted, 'queued_utc': stamp(queued),
              'started_utc': stamp(start), 'ended_utc': stamp(end), 'server_ms': end-start, 'waited_ms': waited,
              'setup_ms': setup, 'native_validation_ms': validation, 'cached_nodes': cached, 'reference': reference, 'files': files})
        print(route, stage, end-start, waited, reference['basename'], flush=True)


if __name__ == '__main__':
    run(*sys.argv[1:])
