"""Preserve final loading evidence and stop only the isolated ComfyUI service."""
import json
import re
from urllib.error import URLError

import psutil

from audit import audit
from render import HERE, HTTP, ORDER, OUT, SERVER, folder_for, load, now, write


def get(endpoint):
    with HTTP.open(f'http://127.0.0.1:18765/{endpoint}', timeout=5) as response:
        return json.load(response)


def main():
    audit()
    assert load(HERE / 'render-audit.json')['complete']
    history = get('history')
    assert len(history) == len(ORDER) == len(list(OUT.glob('*.png')))
    assert history == load(HERE / 'history.json') and not any(get('queue').values())
    args = get('system_stats')['system']['argv']
    assert args[args.index('--base-directory') + 1] == str(SERVER)
    assert args[args.index('--output-directory') + 1] == str(OUT)
    launcher = psutil.Process(int((SERVER / 'pid.txt').read_text()))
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
    write(HERE / 'shutdown.json', {'checked_utc': now(), 'queue_empty': True, 'total_jobs': len(history), 'service_stopped': True,
                                   'stopped_isolated_pids': [launcher.pid, child.pid]})
    completed = []
    requests = []
    for raw in (SERVER / 'stderr.log').read_text(encoding='utf-8', errors='replace').splitlines():
        line = re.sub(r'\x1b\[[0-9;]*m', '', raw)
        if line.startswith('[INFO] got prompt'):
            requests = []
        elif line.startswith('[INFO] Requested to load '):
            requests.append(line.removeprefix('[INFO] Requested to load '))
        elif line.startswith('[INFO] Prompt executed'):
            completed.append(requests)
    assert len(completed) == len(ORDER)
    events = [{'mode': mode, 'route': route, 'round': step, 'model_load_requests': requests,
               'cached_nodes': load(folder_for(mode, route, step) / 'render.json')['cached_nodes']}
              for (mode, route, step), requests in zip(ORDER, completed)]
    write(HERE / 'server-warmth.json', {'log_source': 'isolated ComfyUI stderr, verified job order', 'jobs': events})
    groups = {}
    for mode, route, step in ORDER:
        receipt = load(folder_for(mode, route, step) / 'render.json')
        groups.setdefault((mode, route), []).append(receipt)
    summary = []
    for (mode, route), jobs in groups.items():
        counts = dict(mode=mode, route=route, jobs=len(jobs), native_render_calls=len(jobs), native_validation_calls=len(jobs))
        for field in ('server_ms', 'native_tool_ms', 'setup_ms', 'validation_ms'):
            values = [job[field] for job in jobs]
            counts[field] = None if None in values else round(sum(values), 2)
        if mode != 'warmup':
            guard = [entry for job in jobs for entry in job['guards']]
            counts.update(reference_staging_ms=round(sum(job['reference']['input_stage_ms'] for job in jobs), 2),
                          read_only_guard_calls=len(guard), read_only_guard_ms=round(sum(entry['elapsed_ms'] for entry in guard), 2))
        summary.append(counts)
    write(HERE / 'execution-summary.json', {'groups': summary, 'render_times_excluded_from_authoring': True,
          'input_host_staging_excluded_from_authoring': True, 'native_recipe_upload_included_in_waited_kit_call': True,
          'control_reuse_eligible': load(HERE / 'render-audit.json')['control_reuse_eligible'], 'control_reused': 0})
    print(f'Stopped isolated service after confirming {len(history)} saved job receipts and an empty queue.')


if __name__ == '__main__':
    main()
