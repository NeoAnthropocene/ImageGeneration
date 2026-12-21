"""Prepare baseline controls and verify both isolated engines without submission."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import build_opener, ProxyHandler


HERE = Path(__file__).resolve().parent
OLD = HERE.parent
WORK = HERE.parents[1] / 'work'
ROOT = WORK.parents[1]
HTTP = build_opener(ProxyHandler({}))
SKILL_PIN = '919ca17db5f3782353118bf2b96ddeb93ca70c0a'
SKILLS = WORK / 'fill-skills'
PREPARED = WORK / 'fill-dispatch/prepared'
COLORS = ('669933', '993366', '336699', 'cc6633')
FOX_SEEDS = (47000, 47001, 47002, 47003)


def get(port, endpoint, data=None):
    with HTTP.open(f'http://127.0.0.1:{port}/{endpoint}', data=data, timeout=15) as result:
        return json.load(result)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def load(path):
    return json.loads(path.read_bytes())


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def main():
    original_inventory = load(OLD / 'brief/official-skills-inventory.json')
    assert original_inventory['pin'] == SKILL_PIN
    skills_root = SKILLS / f'comfy-skills-{SKILL_PIN}'
    docs = []
    for path, meta in original_inventory['files'].items():
        data = (skills_root / path).read_bytes()
        assert sha256(data).hexdigest() == meta['sha256']
        if meta['scope'] in {'local-command', 'cloud-skill', 'cloud-openclaw', 'sdk-skill'}:
            docs.append(f'=== {path} ({meta["scope"]}) ===\n{data.decode("utf-8")}')
    core = '\n\n'.join(docs).encode()
    assert len(docs) == 21 and len(core) == 78956 and len(original_inventory['files']) == 48
    (SKILLS / 'core-documents.txt').write_bytes(core)
    systems = {}
    for port, folder, device in ((18765, 'fill-server', 'cuda'), (18766, 'fill-cpu', 'cpu')):
        assert not get(port, 'history') and not any(get(port, 'queue').values())
        info = get(port, 'system_stats')
        assert info['devices'][0]['type'] == device
        flags = info['system']['argv']
        assert flags[flags.index('--base-directory') + 1] == str(WORK / folder)
        assert {'--offline', '--disable-all-custom-nodes', '--disable-assets', '--disable-product-tips', '--disable-auto-launch'}.issubset(flags)
        for i, value in enumerate(flags):
            if value.startswith(str(ROOT) + '\\'):
                flags[i] = '<workspace>/' + Path(value).relative_to(ROOT).as_posix()
        systems[device] = info
    for node in ('EmptyImage', 'SaveImage'):
        assert get(18765, f'object_info/{node}') == get(18766, f'object_info/{node}')
    controls = []
    for color in COLORS:
        graph = {'1': {'class_type': 'EmptyImage', 'inputs': {'width': 128, 'height': 128, 'batch_size': 1, 'color': int(color, 16)}},
                 '2': {'class_type': 'SaveImage', 'inputs': {'images': ['1', 0], 'filename_prefix': 'fill_swatch'}}}
        name = f'swatch-{color}.json'
        write(PREPARED / name, graph)
        controls.append({'filename': name, 'port': 18766, 'sha256': sha256((PREPARED / name).read_bytes()).hexdigest()})
    source = OLD / 'real/workflow.json'
    historical = load(OLD / 'real/audit.json')
    assert sha256(source.read_bytes()).hexdigest() == historical['workflow_sha256']
    for seed in FOX_SEEDS:
        graph = load(source)
        graph['8']['inputs']['seed'] = seed
        graph['10']['inputs']['filename_prefix'] = 'fill_fox'
        name = f'fox-{seed}.json'
        write(PREPARED / name, graph)
        controls.append({'filename': name, 'port': 18765, 'sha256': sha256((PREPARED / name).read_bytes()).hexdigest()})
    write(HERE / 'preflight.json', {'checked_utc': now(), 'systems': systems, 'skill_files': len(original_inventory['files']),
          'official_skills_pin': SKILL_PIN, 'core_files': len(docs), 'core_bytes': len(core), 'core_sha256': sha256(core).hexdigest(),
          'swatch_node_schema_cpu_cuda_match': True, 'queue_empty_both': True, 'history_count_both': 0, 'prepared': controls})
    print('Both isolated engines ready; swatch schemas match, skill corpus verified, and eight control graphs staged.')


if __name__ == '__main__':
    main()
