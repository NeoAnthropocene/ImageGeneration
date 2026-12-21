"""Run native Artokun edit and static validation on the fixed approved control bank."""

from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import artokun

work = Path(__file__).resolve().parents[1]
prepared = work / 'fill-dispatch' / 'prepared'
output = work.parent / 'evidence' / 'artokun' / 'control-authoring'
output.mkdir(exist_ok=True)
names = ['swatch-669933', 'swatch-993366', 'swatch-336699', 'swatch-cc6633']
names.extend(f'fox-{seed}' for seed in range(47000, 47004))


def as_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def call(action, workflow, **arguments):
    return {'mode': 'call_tool', 'name': 'create_workflow',
            'args': {'action': action, 'workflow': workflow, **arguments}}


def result_text(reply):
    result = reply.get('result', {})
    if 'error' in reply or result.get('isError'):
        raise ValueError(f'Native tool failed: {reply}')
    return result['content'][0]['text']


def run(graph, operations):
    start = perf_counter()
    result = artokun.run(operations, graph)
    result['session_wall_seconds'] = perf_counter() - start
    return result


bank = []
edits = []
for name in names:
    source = (prepared / f'{name}.json').read_bytes()
    graph = json.loads(source)
    key, value = next(iter(graph['1']['inputs'].items()))
    edit = call('modify', graph, operations=[
        {'op': 'set_input', 'node_id': '1', 'input_name': key, 'value': value},
    ])
    bank.append((name, sha256(source).hexdigest(), graph))
    edits.append(edit)

edit_receipt = run(None, edits)
as_json(output / 'edits.ops.json', edits)
as_json(output / 'edits.native.json', edit_receipt)
edited = [json.loads(result_text(reply))['workflow'] for reply in edit_receipt['replies'][2:]]
for (name, _, graph), result in zip(bank, edited, strict=True):
    if graph != result:
        raise ValueError(f'Native no-op edit changed exact control graph: {name}')

validations = [call('validate', graph) for graph in edited]
validation_receipt = run(None, validations)
as_json(output / 'validations.ops.json', validations)
as_json(output / 'validations.native.json', validation_receipt)
checks = []
for offset, ((name, graph_sha, graph), edited_graph) in enumerate(zip(bank, edited, strict=True)):
    text = result_text(validation_receipt['replies'][offset + 2])
    if 'static workflow checks passed' not in text.lower():
        raise ValueError(f'Artokun did not pass the graph statically: {name}: {text}')
    checks.append({
        'name': name, 'source_sha256': graph_sha, 'graph_equal': graph == edited_graph,
        'native_edit_reply_id': offset + 3, 'native_static_validation_reply_id': offset + 3,
        'native_static_validation_passed': True, 'node_count': len(graph),
    })
as_json(output / 'manifest.json', checks)
print(f'{len(checks)} exact control graphs passed native touch and static validation')
