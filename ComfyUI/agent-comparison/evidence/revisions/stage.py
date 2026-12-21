"""Stage and check the three prior native workflows without rendering."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import kit
import official
import sdk


HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'brief'
ROUTES = ('ts', 'official', 'kit')
AUTHOR_SEED = 63102


def load(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def stage(route):
    start = perf_counter()
    path = HERE.parent / 'brief-warm' / 'official-authored.json' if route == 'official' else OLD / f'{route}-authored.json'
    authored = load(path)
    graph, binding = authored['graph'], authored['seed_binding']
    node, field = binding.split('.')
    graph[node]['inputs'][field] = AUTHOR_SEED
    encoders = [key for key, node in graph.items() if node['class_type'] == 'CLIPTextEncode']
    assert len(encoders) == 1, (route, encoders)
    encoder, = encoders
    stage_dirs = {'ts': sdk.FOLDER, 'official': official.GRAPHS, 'kit': kit.FOLDER}
    folder = stage_dirs[route]
    folder.mkdir(exist_ok=True)
    write(folder / 'baseline-graph.json', graph)
    source_verification = load(OLD / 'source-verification.json')
    if route == 'ts':
        source = load(OLD / 'ts-builder-source.json')
        call, = [item for item in source['calls'] if item['id'] == node]
        call['inputs'][field] = AUTHOR_SEED
        write(folder / 'baseline-source.json', source)
        expected = source_verification['sdk']['package_lock_sha256']
        assert sha256((folder / 'package-lock.json').read_bytes()).hexdigest() == expected
        lock = load(folder / 'package-lock.json')['packages']
        upstream = (folder / 'source/bun.lock').read_text(encoding='utf-8')
        for package, meta in lock.items():
            if package:
                assert meta['integrity'] in upstream and f'{package.removeprefix("node_modules/")}@{meta["version"]}' in upstream
        assert len(lock) - 1 == source_verification['sdk']['verified_runtime_packages']
        with sdk.session() as (_, native):
            result = native('build_sdk', source)
            assert result['graph'] == graph
        details = {'pinned_commit': source_verification['sdk']['commit'], 'native_baseline_matches': True, 'runtime_lock_sha256': expected,
                   'npm_lifecycle_disabled': True, 'runtime_integrities_match_bun_lock': len(lock) - 1}
    elif route == 'official':
        expected = source_verification['official_mcp']['server_py_sha256']
        assert sha256((official.MCP / 'vendor/comfy_mcp/server.py').read_bytes()).hexdigest() == expected
        inventory = official.inventory()
        assert inventory == load(OLD / 'official-skills-inventory.json')['files']
        (official.WORK / 'revisions-skills/core-documents.txt').write_bytes(official.core_documents(inventory).encode('utf-8'))
        write(folder / 'authored.json', graph)
        with official.session() as (_, native):
            result = native('validate_workflow', {'workflow_path': 'authored.json'})
        assert native_valid(result)
        details = {'mcp_source_sha256': expected, 'skill_files': len(inventory), 'native_baseline_valid': True}
    else:
        prefix = f'revisions_{route}'
        save, = [key for key, node in graph.items() if node['class_type'] == 'SaveImage']
        graph[save]['inputs']['filename_prefix'] = prefix
        write(folder / 'authored.json', graph)
        add_dir = folder / 'recipes/brief'
        with kit.session() as (_, native):
            if not add_dir.is_dir():
                result = native('add_recipe', {})
                assert result['returncode'] == 0, result
            native_prompt = load(add_dir / 'prompt.json')
            assert native_prompt == graph
            card = load(OLD / 'sol-kit-generated-card.json')
            assert card['inputs']['prompt']['set'] == f'{encoder}.text'
            assert card['inputs']['seed']['set'] in (binding, [binding])
            assert all(model['url'] is None for model in card['needs']['models']) and not card['needs']['nodes']
            write(add_dir / 'card.json', card)
            result = native('show_recipe', {})
            assert not result.get('isError') and 'prompt:' in result['content'][0]['text']
        details = {'script_sha256': sha256(kit.SCRIPT.read_bytes()).hexdigest(), 'native_import_matches': True,
                   'native_card_restored_from': 'brief/sol-kit-generated-card.json'}
    write(HERE / route / 'baseline.json', {
        'route': route, 'source': path.relative_to(HERE.parent).as_posix(), 'source_sha256': sha256(path.read_bytes()).hexdigest(),
        'seed_binding': binding, 'prompt_binding': f'{encoder}.text', 'seed': AUTHOR_SEED, 'stage_ms': round(1000 * (perf_counter() - start), 2),
        **details,
    })
    print(f'{route}: native baseline ready', flush=True)


def native_valid(result):
    if result.get('isError'):
        return False
    if (result.get('structuredContent') or {}).get('valid') is True:
        return True
    return any(item['type'] == 'text' and item['text'].lstrip().startswith('{') and json.loads(item['text']).get('valid') is True
               for item in result.get('content', []))


if __name__ == '__main__':
    for route in sys.argv[1:] or ROUTES:
        stage(route)
