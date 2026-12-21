"""Reconcile portable still and I2V outputs with their common dispatch receipts."""
from datetime import datetime
from hashlib import sha256
import json

from PIL import Image

from dispatch import HERE, ROUTES, clean, load, stamp, video_check, write


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def audit():
    history = load(HERE / 'history.json')
    files = [path for route in ROUTES for path in (HERE / route).glob('*/render.json')]
    rows = sorted((load(path) for path in files), key=lambda row: row['queued_utc'])
    assert 1 <= len(rows) <= 4 and len(history) == len(rows)
    assert set(history) == {row['prompt_id'] for row in rows}
    recent = None
    stages = {}
    for row in rows:
        route, stage = row['route'], row['stage']
        prior = stages.setdefault(route, [])
        prior.append(stage)
        assert prior in (['still'], ['still', 'video'])
        folder = HERE / route / stage
        job = history[row['prompt_id']]
        assert load(folder / 'history.json') == {row['prompt_id']: job}
        assert job['status']['completed'] and job['status']['status_str'] == 'success'
        graph = load(folder / 'dispatched.json')
        assert clean(job['prompt'][2]) == graph
        events = dict(job['status']['messages'])
        queued, start, end = job['prompt'][3]['create_time'], events['execution_start']['timestamp'], events['execution_success']['timestamp']
        assert queued <= start < end and (recent is None or recent <= queued)
        assert stamp(queued) == row['queued_utc'] and stamp(end) == row['ended_utc'] and end-start == row['server_ms']
        recent = end
        assert sha(folder / 'authored.workflow.json') == row['authored_workflow_sha256']
        assert sha(folder / 'authored.prompt.json') == row['authored_prompt_sha256']
        meter_start, meter_end = (load(folder / name) for name in ('meter-start.json', 'meter-end.json'))
        assert meter_start['thread_digest'] == meter_end['thread_digest']
        assert meter_start['event_utc'] == meter_end['baseline_event_utc']
        assert datetime.fromisoformat(meter_end['observed_utc']) <= datetime.fromisoformat(row['queued_utc'])
        reference = load(HERE / route / 'reference.json')
        assert reference == row['reference'] and sha(HERE / route / 'still/hero.png') == reference['sha256_png']
        for role, item in row['files'].items():
            path = folder / item['file']
            assert path.parent == folder and sha(path) == item['sha256_file']
            if role == 'video':
                loader, = [key for key, node in graph.items() if node['class_type'] == 'LoadImage']
                assert graph[loader]['inputs']['image'] == reference['basename']
                checked = video_check(path, graph, loader, reference)
                assert checked == {key: item[key] for key in checked}
                assert datetime.fromisoformat(reference['prepared_utc']) <= datetime.fromisoformat(meter_start['observed_utc'])
            else:
                with Image.open(path) as image:
                    assert clean(json.loads(image.info['prompt'])) == graph
                    assert image.size == (item['width'], item['height']) and image.mode == 'RGB'
                    assert sha256(image.tobytes()).hexdigest() == item['sha256_rgb']
    write(HERE / 'render-audit.json', {'complete': len(rows) == 4, 'serial_jobs': len(rows), 'rows': rows})
    print(f'Verified {len(rows)} serial render receipts and all available portable media.')


if __name__ == '__main__':
    audit()
