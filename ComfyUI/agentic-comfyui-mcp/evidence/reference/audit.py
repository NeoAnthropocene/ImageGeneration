"""Verify native img2img receipts and their portable image inputs offline."""
from datetime import datetime
from hashlib import sha256
import json

from PIL import Image, ImageChops, ImageStat

from reference_input import DENOISE, baseline_image, get_graph, graph_bindings
from render import ORDER, adapt, folder_for, put, timestamp
from stage import AUTHOR_SEED, HERE, load, write


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def mae(a, b):
    with Image.open(a) as first, Image.open(b) as second:
        assert first.mode == second.mode == 'RGB' and first.size == second.size == (512, 512)
        return sum(ImageStat.Stat(ImageChops.difference(first, second)).mean)/3


def audit():
    history = load(HERE / 'history.json')
    assert 1 <= len(history) <= len(ORDER)
    last_end = None
    rows = []
    for mode, route, step in ORDER[:len(history)]:
        folder = folder_for(mode, route, step)
        r = load(folder / 'render.json')
        job = history[r['prompt_id']]
        assert load(folder / 'history.json') == {r['prompt_id']: job}
        assert (r['mode'], r['route'], r['round']) == (mode, route, step)
        assert r['seed'] == (63100 if mode == 'warmup' else AUTHOR_SEED) and r['denoise'] == DENOISE
        assert job['status']['completed'] and job['status']['status_str'] == 'success'
        events = dict(job['status']['messages'])
        queued = job['prompt'][3]['create_time']
        start = events['execution_start']['timestamp']
        end = events['execution_success']['timestamp']
        assert queued <= start < end and (last_end is None or last_end <= queued)
        assert timestamp(queued) == r['queued_utc'] and timestamp(end) == r['ended_utc'] and end-start == r['server_ms']
        last_end = end
        ref = load(folder / 'reference.json')
        assert ref == r['reference'] and ref['sha256_png'] == r['reference_sha256_in_png']
        graph, base = get_graph(route)
        sampler, encoder, _, loader, saver = graph_bindings(graph, base)
        cached = sorted(events['execution_cached']['nodes'])
        assert cached == r['cached_nodes'] and not {loader, encoder, sampler, saver} & set(cached)
        expected = adapt(graph, base, r['prompt'], r['reference_effective_basename'], r['seed'])
        prefix = 'reference_unscored' if mode == 'warmup' else (f'reference_control_{route}' if mode == 'control' and route != 'kit' else f'reference_{route}')
        put(expected, f'{saver}.filename_prefix', prefix)
        actual = {node: {'class_type': value['class_type'], 'inputs': value['inputs']} for node, value in job['prompt'][2].items()}
        assert expected == actual
        row = dict(mode=mode, route=route, round=step, prompt_id=r['prompt_id'], server_ms=end-start,
                   native_ms=r['native_tool_ms'], reference_file_sha256=ref['sha256_png'], png_file_sha256=r['sha256_png'])
        if mode != 'warmup':
            source = baseline_image(route) if step == 1 else folder_for(mode, route, step-1) / 'image.png'
            assert source == HERE.parent / ref['source'] and sha(source) == ref['sha256_png']
            with Image.open(source) as image:
                assert sha256(image.tobytes()).hexdigest() == ref['sha256_rgb']
            image = folder / 'image.png'
            assert sha(image) == r['sha256_png']
            with Image.open(image) as rendered:
                embedded = json.loads(rendered.info['prompt'])
                assert embedded[loader].pop('is_changed') == [ref['sha256_png']] and embedded == job['prompt'][2]
                assert sha256(rendered.tobytes()).hexdigest() == r['sha256_rgb']
            comparison = HERE.parent / 'revisions' / route / f'round-{step}'
            row.update(reference_mae_rgb=mae(source, image), prompt_only_mae_rgb=mae(comparison / 'image.png', image))
            if mode == 'control':
                assert r['prompt'] == load(comparison / 'render.json')['prompt']
                main = load(folder_for('main', route, step) / 'render.json')
                same_prompt = main['prompt'] == r['prompt']
                same_reference_bytes = main['reference']['sha256_png'] == ref['sha256_png']
                row.update(exact_reuse_eligible=same_prompt and same_reference_bytes, reused=False,
                           same_prompt_as_main=same_prompt, same_reference_bytes_as_main=same_reference_bytes)
            else:
                started = load(folder / 'meter-start.json')['observed_utc']
                ended = load(folder / 'meter-end.json')['observed_utc']
                assert ref['prepared_utc'] <= started
                assert datetime.fromisoformat(started) < datetime.fromisoformat(ended) <= datetime.fromisoformat(timestamp(queued))
        rows.append(row)
    assert len({row['prompt_id'] for row in rows}) == len(history)
    counts = {mode: sum(row['mode'] == mode for row in rows) for mode in ('warmup', 'main', 'control')}
    write(HERE / 'render-audit.json', {'complete': len(rows) == len(ORDER), 'serial_jobs': len(rows), 'counts': counts,
                                     'control_reuse_eligible': sum(row.get('exact_reuse_eligible', False) for row in rows),
                                     'control_reused': 0, 'jobs': rows})
    print(f'Verified {len(rows)} serial jobs, including {counts["main"]} main and {counts["control"]} control output PNGs.')


if __name__ == '__main__':
    audit()
