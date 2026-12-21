"""Stop only the verified isolated service after saving all expected receipts."""
import re
import sys
from urllib.error import URLError

import psutil

from audit import audit
from dispatch import HERE, ROUTES, get, load, now, server_for, write


def main(route):
    assert route in ROUTES
    server = server_for(route)
    audit()
    summary = load(HERE / 'render-audit.json')
    records = [row for row in summary['rows'] if row['route'] == route]
    assert len(records) == 2
    assert summary['serial_jobs'] == (2 if route == 'artokun' else 4)
    native = get('history')
    assert native == load(HERE / f'history-{route}.json') and not any(get('queue').values())
    args = get('system_stats')['system']['argv']
    assert args[args.index('--base-directory') + 1] == str(server)
    launcher = psutil.Process(int((server / 'pid.txt').read_text()))
    assert launcher.cmdline()[-len(args):] == args
    child, = [p for p in launcher.children() if p.cmdline()[-len(args):] == args]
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
    write(HERE / f'shutdown-{route}.json', {'checked_utc': now(), 'queue_empty': True, 'total_jobs': len(native),
                                            'service_stopped': True, 'stopped_isolated_pids': [launcher.pid, child.pid]})
    completed = []
    requests = []
    for raw in (server / 'stderr.log').read_text(encoding='utf-8', errors='replace').splitlines():
        line = re.sub(r'\x1b\[[0-9;]*m', '', raw)
        if line.startswith('[INFO] got prompt'):
            requests = []
        elif line.startswith('[INFO] Requested to load '):
            requests.append(line.removeprefix('[INFO] Requested to load '))
        elif line.startswith('[INFO] Prompt executed'):
            completed.append(requests)
    assert len(completed) == len(records)
    events = [{'route': row['route'], 'stage': row['stage'], 'model_load_requests': requests,
               'cached_nodes': row['cached_nodes']} for row, requests in zip(records, completed)]
    write(HERE / f'server-loads-{route}.json', {'source': 'isolated ComfyUI stderr grouped by audited completion order', 'jobs': events})
    print(f'{route} isolated service stopped. Verified both jobs and preserved model loading evidence.')


if __name__ == '__main__':
    main(sys.argv[1])
