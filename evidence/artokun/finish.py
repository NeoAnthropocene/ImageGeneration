"""Stop only the two verified isolated engines after the final audit."""
import re
from urllib.error import URLError

import psutil

from audit import audit
from preflight import HERE, WORK, get, load, now, write


def main():
    audit()
    summary = load(HERE / 'render-audit.json')
    assert summary['complete'] and summary['serial_jobs'] == 23
    closures = []
    loads = []
    for port, folder, device in ((18766, 'fill-cpu', 'cpu'), (18765, 'fill-server', 'cuda')):
        server = WORK / folder
        history = get(port, 'history')
        assert history == load(HERE / f'history-{device}.json') and not any(get(port, 'queue').values())
        args = get(port, 'system_stats')['system']['argv']
        assert args[args.index('--base-directory') + 1] == str(server)
        launcher = psutil.Process(int((server / 'pid.txt').read_text()))
        assert launcher.cmdline()[-len(args):] == args
        child, = [proc for proc in launcher.children() if proc.cmdline()[-len(args):] == args]
        for proc in (child, launcher):
            try:
                proc.terminate()
                proc.wait(10)
            except psutil.NoSuchProcess:
                pass
        try:
            get(port, 'queue')
        except URLError:
            pass
        else:
            raise RuntimeError(f'Isolated {device} server still reachable')
        closures.append({'checked_utc': now(), 'port': port, 'device': device, 'history_count': len(history), 'queue_empty': True,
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
        jobs = [job for job in summary['jobs'] if (job['series'] == 'swatches') == (device == 'cpu')]
        assert len(completed) == len(jobs)
        loads.extend({'series': job['series'], 'index': job['index'], 'requested_models': requests}
                     for job, requests in zip(jobs, completed))
    write(HERE / 'shutdown.json', {'isolated_servers': closures})
    write(HERE / 'server-loads.json', {'jobs': loads})
    print('Stopped only the two audited servers and preserved their model load evidence.')


if __name__ == '__main__':
    main()
