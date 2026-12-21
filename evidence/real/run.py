"""Run the warmup or one benchmark arm and save the complete history checkpoint."""
import json
import shutil
import sys
import time

from agent import arm, ensure_idle, here, output, post, work


order = ('warmup', 'kit', 'official', 'ts')
route = sys.argv[1]
resume = sys.argv[2:] == ['--resume']
index = order.index(route)
graphs_before = 0 if index == 0 else 1 + (index - 1) * 3
if resume:
    assert route == 'official'
    graphs_before += 1
ensure_idle()
before = post(18765, 'history')
assert len(before) == graphs_before, f'Expected {graphs_before} prior jobs, found {len(before)}'
assert len(list(output.glob('*.png'))) == graphs_before

if route == 'warmup':
    graph = json.loads((here / 'workflow.json').read_bytes())
    assert graph['8']['inputs']['seed'] == 47000
    assert graph['10']['inputs']['filename_prefix'] == 'real_warmup'
    job = post(18765, 'prompt', {'prompt': graph})['prompt_id']
    print('Warmup submitted', job, flush=True)
    deadline = time.monotonic() + 600
    while True:
        history = post(18765, f'history/{job}')
        if job in history:
            assert history[job]['status']['status_str'] == 'success', history
            queue = post(18765, 'queue')
            if not queue['queue_running'] and not queue['queue_pending']:
                break
        if time.monotonic() >= deadline:
            raise TimeoutError('Warmup did not complete')
        time.sleep(0.25)
else:
    arm(route, resume)
    shutil.copyfile(work / 'real-ts' / f'{route}.jsonl', here / f'{route}.jsonl')
    if route in ('kit', 'official'):
        folder = 'real-recipe' if route == 'kit' else 'real-mcp'
        shutil.copyfile(work / folder / 'setup.json', here / f'{route}-setup.json')

ensure_idle()
after = post(18765, 'history')
assert len(after) == graphs_before + (1 if index == 0 else 2 if resume else 3)
assert all(after[key] == run for key, run in before.items())
assert all(run['status']['status_str'] == 'success' for run in after.values())
assert len(list(output.glob('*.png'))) == len(after)
(here / f'history-after-{route}.json').write_text(json.dumps(after, indent=2) + '\n', encoding='utf-8')
print(route, len(after), 'total successful history records', flush=True)
