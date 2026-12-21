"""Verify the final serial history, stop the isolated service, and retain loading evidence."""
import json
import re
from urllib.error import URLError

import psutil

from audit import audit
from render import HERE, HTTP, ORDER, OUT, PRE_RESTART, SERVER, load, now, result_path, write


def get(endpoint):
    with HTTP.open(f'http://127.0.0.1:18765/{endpoint}', timeout=5) as response:
        return json.load(response)


def model_logs(path):
    jobs = []
    events = []
    for raw in path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = re.sub(r'\x1b\[[0-9;]*m', '', raw)
        if line.startswith('[INFO] got prompt'):
            events = []
        if line.startswith('[INFO]') and any(part in line for part in ('Requested to load', 'prepared for dynamic VRAM loading', 'Prompt executed')):
            events.append(line.removeprefix('[INFO] '))
        if line.startswith('[INFO] Prompt executed'):
            jobs.append(events)
    return jobs


def main():
    audit()
    report = load(HERE / 'render-audit.json')
    assert report['complete'] and report['scored_jobs'] == 12
    assert len(list(OUT.glob('*.png'))) == len(ORDER)
    saved = load(HERE / 'history.json')
    live = get('history')
    if PRE_RESTART.is_file():
        assert live == load(HERE / 'history-after-restart.json')
        earlier = load(PRE_RESTART)
        assert not set(earlier) & set(live)
        assert saved == earlier | live
    else:
        assert live == saved
    assert not any(get('queue').values())
    args = get('system_stats')['system']['argv']
    assert args[args.index('--base-directory') + 1] == str(SERVER)
    assert args[args.index('--output-directory') + 1] == str(OUT)
    name = 'resume-pid.txt' if PRE_RESTART.is_file() else 'pid.txt'
    launcher = psutil.Process(int((SERVER / name).read_text()))
    assert launcher.cmdline()[-len(args):] == args
    child, = [proc for proc in launcher.children() if proc.cmdline()[-len(args):] == args]
    for proc in (child, launcher):
        try:
            proc.terminate()
            proc.wait(10)
        except psutil.NoSuchProcess:
            pass
    try:
        get('queue')
    except URLError:
        pass
    else:
        raise RuntimeError('Isolated ComfyUI server still reachable')
    write(HERE / 'shutdown.json', {'checked_utc': now(), 'queue_empty': True, 'total_jobs': len(saved), 'live_jobs': len(live),
                                   'service_stopped': True, 'stopped_isolated_pids': [launcher.pid, child.pid]})

    logs = [(1, items) for items in model_logs(SERVER / 'stderr.log')]
    if PRE_RESTART.is_file():
        logs.extend((2, items) for items in model_logs(SERVER / 'resume-stderr.log'))
    assert len(logs) == len(ORDER)
    runs = []
    for (route, step), (epoch, events) in zip(ORDER, logs):
        receipt = load(result_path(route, step))
        model_requests = [event.removeprefix('Requested to load ') for event in events if event.startswith('Requested to load ')]
        runs.append({'route': route, 'round': step, 'unscored': not step, 'server_epoch': epoch, 'server_ms': receipt['server_ms'],
                     'model_load_requests': model_requests, 'events': events, 'cached_nodes': receipt['cached_nodes']})
    write(HERE / 'server-warmth.json', {'log_source': 'isolated ComfyUI stderr grouped by completed job', 'runs': runs})
    print(f'Isolated server stopped. Preserved history and model loading evidence for all {len(saved)} jobs.')


if __name__ == '__main__':
    main()
