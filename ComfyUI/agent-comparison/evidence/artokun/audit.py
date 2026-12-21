"""Verify native edit artifacts, serial host receipts, and portable PNG provenance."""
from datetime import datetime
from hashlib import sha256
import json

from PIL import Image, ImageChops, ImageStat

from dispatch import ORDER, DENOISE, SEED, baseline, digest, folder_for, normalize, put, read_field, timestamp
from preflight import HERE, OLD, load, write


def compare(a, b):
    with Image.open(a) as first, Image.open(b) as second:
        assert first.mode == second.mode == 'RGB' and first.size == second.size
        diff = ImageChops.difference(first, second)
        return {'same_rgb': first.tobytes() == second.tobytes(), 'mae_rgb': sum(ImageStat.Stat(diff).mean)/3}


def audit():
    histories = {device: load(HERE / f'history-{device}.json') for device in ('cpu', 'cuda')}
    jobs = []
    prior_end = None
    native_controls = load(HERE / 'control-edits/manifest.json')
    native_by_rendered = {item['rendered_graph']: item for item in native_controls}
    assert len(native_by_rendered) == 8
    total = sum(map(len, histories.values()))
    assert 8 <= total <= len(ORDER)
    for series, index in ORDER[:total]:
        folder = folder_for(series, index)
        receipt = load(folder / 'render.json')
        assert (series, index) == (receipt['series'], receipt['index']) and receipt['native_artokun_render_calls'] == 0
        job = histories[receipt['engine']][receipt['prompt_id']]
        assert load(folder / 'history.json') == {receipt['prompt_id']: job}
        graph = load(folder / 'dispatched.json')
        assert normalize(job['prompt'][2]) == graph and job['status']['completed'] and job['status']['status_str'] == 'success'
        events = dict(job['status']['messages'])
        queued, started, ended = job['prompt'][3]['create_time'], events['execution_start']['timestamp'], events['execution_success']['timestamp']
        assert queued <= started < ended and (prior_end is None or prior_end <= queued)
        assert ended-queued == receipt['queue_to_success_ms'] and timestamp(ended) == receipt['ended_utc']
        prior_end = ended
        output = folder / 'image.png'
        assert digest(output) == receipt['sha256_png']
        notes = {}
        with Image.open(output) as image:
            assert sha256(image.tobytes()).hexdigest() == receipt['sha256_rgb']
            embedded = json.loads(image.info['prompt'])
            if series in ('reference', 'matched'):
                ref = load(folder / 'reference.json')
                source = HERE.parent / ref['source']
                expected_source = HERE / 'brief/seed-63102/image.png' if index == '1' else folder_for(series, str(int(index)-1)) / 'image.png'
                assert source == expected_source and digest(source) == ref['sha256_png']
                assert receipt['reference'] == ref and receipt['embedded_reference_sha256_png'] == ref['sha256_png']
                loader, encode, sampler = (receipt[name] for name in ('loader', 'vae_encode', 'sampler'))
                assert embedded[loader].pop('is_changed') == [ref['sha256_png']]
                assert graph[sampler]['inputs']['latent_image'] == [encode, 0] and graph[encode]['inputs']['pixels'] == [loader, 0]
                assert graph[sampler]['inputs']['denoise'] == DENOISE and not {loader, encode, sampler} & set(receipt['cached_nodes'])
                notes['change_from_prior_png'] = compare(source, output)
                notes['difference_from_prompt_only'] = compare(folder_for('revisions', index) / 'image.png', output)
                if series == 'matched':
                    assert receipt['prompt'] == load(folder_for('revisions', index) / 'render.json')['prompt']
            assert normalize(embedded) == graph
        if series in ('swatches', 'fox'):
            source = (folder / 'dispatched.json').relative_to(HERE.parent).as_posix()
            check = native_by_rendered[source]
            assert check['changed'] and check['native_static_validation_passed'] and check['exact_rendered_graph'] and not check['rendered_again']
            assert check['rendered_graph_sha256'] == digest(folder / 'dispatched.json')
            if series == 'swatches':
                old = OLD / 'swatches' / f'{index}.png'
                if not old.exists():
                    old = OLD / 'swatches' / f'{index.upper()}.png'
                notes['historical_rgb_comparison'] = compare(old, output)
                assert notes['historical_rgb_comparison']['same_rgb']
            else:
                notes['historical_rgb_comparison'] = {route: compare(OLD / f'real/images/{route}-{index}.png', output)
                    for route in (('warmup',) if index == '47000' else ('official', 'ts', 'kit'))}
        else:
            expected, seed_binding, text_binding, sampler, encode, vae, saver, loader = baseline()
            assert receipt['seed'] == read_field(graph, seed_binding) and receipt['prompt'] == read_field(graph, text_binding)
            put(expected, seed_binding, int(index) if series == 'brief' else SEED)
            put(expected, text_binding, receipt['prompt'])
            if series == 'brief':
                assert receipt['prompt'] == read_field(load(HERE / 'brief/authored.json')['graph'], text_binding)
            if series in ('reference', 'matched'):
                expected[loader] = {'class_type': 'LoadImage', 'inputs': {'image': receipt['reference']['basename']}}
                expected[encode] = {'class_type': 'VAEEncode', 'inputs': {'pixels': [loader, 0], 'vae': [vae, 0]}}
                expected[sampler]['inputs']['denoise'] = DENOISE
            if series in ('revisions', 'reference'):
                assert expected == normalize(load(folder / 'graph.json'))
            put(expected, f'{saver}.filename_prefix', f'fill_{series}')
            assert expected == graph
            if series == 'revisions':
                source = HERE / 'brief/seed-63102/image.png' if index == '1' else folder_for(series, str(int(index)-1)) / 'image.png'
                notes['change_from_prior_png'] = compare(source, output)
        jobs.append({'series': series, 'index': index, 'prompt_id': receipt['prompt_id'], 'queue_to_success_ms': ended-queued,
                     'host_wait_ms': receipt['host_wait_ms'], 'sha256_png': receipt['sha256_png'], **notes})
    assert len({item['prompt_id'] for item in jobs}) == total
    counts = {series: sum(job['series'] == series for job in jobs) for series in dict.fromkeys(series for series, _ in ORDER)}
    write(HERE / 'render-audit.json', {'complete': total == len(ORDER), 'serial_jobs': total, 'counts': counts, 'jobs': jobs})
    print(f'Verified {total} globally serial jobs, exact receipts, and portable PNGs.')


if __name__ == '__main__':
    audit()
