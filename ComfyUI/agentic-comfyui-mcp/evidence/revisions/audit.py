"""Reconcile completed revision jobs with native handoffs and embedded PNG graphs."""
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
import json

from PIL import Image, ImageChops, ImageStat

from render import ORDER, RESUME_WARMUP_TEXT, WARMUP_TEXT, replace_field, result_path, stamp, text_at
from stage import AUTHOR_SEED, HERE, load, write


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def baseline_image(route):
    source = 'brief-warm' if route == 'official' else 'brief'
    return HERE.parent / source / 'images' / f'{route}-{AUTHOR_SEED}.png'


def pixel_delta(before, after):
    with Image.open(before) as a, Image.open(after) as b:
        diff = ImageChops.difference(a, b)
        pixel = ImageChops.lighter(ImageChops.lighter(diff.getchannel(0), diff.getchannel(1)), diff.getchannel(2))
        return {'mae_rgb': sum(ImageStat.Stat(diff).mean) / 3,
                'different_pixels': a.width * a.height - pixel.histogram()[0]}


def audit():
    history = load(HERE / 'history.json')
    assert 1 <= len(history) <= len(ORDER)
    jobs = []
    previous_end = None
    previous_prompt = {}
    for route, step in ORDER[:len(history)]:
        folder = HERE / route / f'round-{step}'
        receipt = load(result_path(route, step))
        assert receipt['route'] == route and receipt['round'] == step and receipt['unscored'] == (not step)
        assert receipt['seed'] == (AUTHOR_SEED if step else 63100)
        job = history[receipt['prompt_id']]
        assert job['status']['completed'] and job['status']['status_str'] == 'success'
        events = dict(job['status']['messages'])
        queued = job['prompt'][3]['create_time']
        start = events['execution_start']['timestamp']
        end = events['execution_success']['timestamp']
        assert queued <= start < end and (previous_end is None or previous_end <= queued)
        assert stamp(queued) == receipt['queued_utc'] and stamp(end) == receipt['ended_utc']
        assert sorted(events['execution_cached']['nodes']) == receipt['cached_nodes'] and end-start == receipt['server_ms']

        route_base = load(HERE / route / 'baseline.json')
        source = HERE.parent / route_base['source']
        assert sha(source) == route_base['source_sha256']
        baseline = load(source)['graph']
        seed_binding = route_base['seed_binding']
        text_binding = route_base['prompt_binding']
        save, = [key for key, node in baseline.items() if node['class_type'] == 'SaveImage']
        seed_node, _ = seed_binding.split('.')
        encoder, _ = text_binding.split('.')
        assert not {seed_node, encoder, save} & set(receipt['cached_nodes'])

        actual = {node: {'class_type': values['class_type'], 'inputs': values['inputs']} for node, values in job['prompt'][2].items()}
        expected = deepcopy(baseline)
        prompt = receipt['prompt']
        replace_field(expected, text_binding, prompt)
        replace_field(expected, seed_binding, AUTHOR_SEED if step else 63100)
        if step:
            assert load(folder / 'history.json') == {receipt['prompt_id']: job}
            if route == 'kit':
                assert load(folder / 'settings.json') == {'prompt': prompt, 'seed': AUTHOR_SEED}
                assert sha(folder / 'settings.json') == receipt['handoff_sha256']
            else:
                assert load(folder / 'graph.json') == expected
                assert sha(folder / 'graph.json') == receipt['handoff_sha256']
            before_text = previous_prompt.get(route, text_at(baseline, text_binding))
            assert before_text == receipt['previous_prompt'] != prompt
            previous_prompt[route] = prompt
            meter_start = load(folder / 'meter-start.json')
            meter_end = load(folder / 'meter-end.json')
            started_meter = datetime.fromisoformat(meter_start['observed_utc'])
            ended_meter = datetime.fromisoformat(meter_end['observed_utc'])
            assert started_meter < ended_meter <= datetime.fromisoformat(stamp(queued))
            if step > 1:
                assert datetime.fromisoformat(stamp(previous_end)) <= started_meter
            assert meter_start['thread_digest'] == meter_end['thread_digest']
            assert meter_start['event_utc'] == meter_end['baseline_event_utc']
            before_image = HERE / route / f'round-{step-1}' / 'image.png' if step > 1 else baseline_image(route)
            image = folder / 'image.png'
            assert sha(image) == receipt['sha256_png']
            with Image.open(image) as png:
                assert png.mode == 'RGB' and png.format == 'PNG' and png.size == (512, 512)
                assert sha256(png.tobytes()).hexdigest() == receipt['sha256_rgb']
                assert json.loads(png.info['prompt']) == job['prompt'][2]
            comparing = pixel_delta(before_image, image)
            comparing.update(previous_image_sha256=sha(before_image), baseline_image_sha256=sha(baseline_image(route)))
            prefix = f'revisions_{route}'
        else:
            assert prompt == (WARMUP_TEXT if route == 'ts' else RESUME_WARMUP_TEXT) and prompt != text_at(baseline, text_binding)
            comparing = None
            prefix = 'revisions_unscored'
        replace_field(expected, f'{save}.filename_prefix', prefix)
        assert expected == actual
        if route == 'ts':
            posts = [call for call in receipt['receipt']['http'] if call['method'] == 'POST']
            assert len(posts) == 1 and posts[0]['path'] == '/api/prompt' and posts[0]['status'] == 200
        else:
            assert not receipt['receipt']['error']
        jobs.append({'route': route, 'round': step, 'seed': receipt['seed'], 'prompt_id': receipt['prompt_id'],
                     'queued_utc': stamp(queued), 'ended_utc': stamp(end), 'server_ms': end-start,
                     'native_tool_ms': receipt['native_tool_ms'], 'native_setup_ms': receipt['setup_ms'],
                     'native_preflight_ms': receipt['preflight_tool_ms'], 'driver_read_calls': len(receipt['guards']),
                     'png_sha256': receipt['sha256_png'], 'comparison_with_previous': comparing})
        previous_end = end

    assert len({job['prompt_id'] for job in jobs}) == len(history)
    complete = len(jobs) == len(ORDER)
    unscored = sum(job['round'] == 0 for job in jobs)
    write(HERE / 'render-audit.json', {'complete': complete, 'serial_jobs': len(jobs), 'unscored_jobs': unscored,
                                     'scored_jobs': len(jobs)-unscored, 'jobs': jobs})
    print(f'Verified {len(jobs)} serial jobs, including {len(jobs)-unscored} scored PNGs with embedded prompts.')


if __name__ == '__main__':
    audit()
