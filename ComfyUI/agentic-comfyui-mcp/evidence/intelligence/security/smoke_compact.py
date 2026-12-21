"""Exercise discovery, editing and validation without submitting a job."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import artokun

graph = {
    '1': {'class_type': 'EmptyImage', 'inputs': {'width': 64, 'height': 64, 'batch_size': 1, 'color': 0}},
    '2': {'class_type': 'SaveImage', 'inputs': {'images': ['1', 0], 'filename_prefix': 'probe'}},
}


def call(name, **args):
    return {'mode': 'call_tool', 'name': name, 'args': args}


operations = [
    {'mode': 'list_tools'},
    {'mode': 'describe_tool', 'name': 'get_workflow'},
    call('get_workflow', action='list'),
    call('get_workflow', action='query', filename='benchmark.json', upstream_of='2'),
    call('create_workflow', action='node_info', node_type='EmptyImage'),
    call('create_workflow', action='modify', workflow=graph, operations=[
        {'op': 'set_input', 'node_id': '1', 'input_name': 'width', 'value': 96}
    ]),
    call('create_workflow', action='validate', workflow=graph),
    call('get_system_stats', action='stats'),
]
result = artokun.run(operations, graph)
messages = {item['id']: item['result']['content'][0]['text'] for item in result['replies'][2:]}
assert '4 of 4 tools' in messages[3]
assert 'benchmark.json' in messages[5] and 'HTTP 403' not in messages[5]
assert '#1 EmptyImage' in messages[6] and '#2 SaveImage' in messages[6]
assert 'EmptyImage' in messages[7] and '403 Forbidden' not in messages[7]
assert json.loads(messages[8])['workflow']['1']['inputs']['width'] == 96
assert 'passed' in messages[9].lower()
assert all(method.startswith('GET ') for method in result['bridge_requests'])

policy_checks = []
for operation in [
    call('get_workflow', action='query', filename='unapproved.json'),
    call('get_workflow', action='query', path='synthetic.json'),
    call('get_system_stats', action='logs'),
    call('enqueue_workflow', action='enqueue', workflow=graph),
]:
    try:
        list(artokun.requests([operation]))
    except ValueError as error:
        policy_checks.append(str(error))
    else:
        raise AssertionError('Expected policy denial')

report = {
    'server_version': result['replies'][0]['result']['serverInfo']['version'],
    'native_compact_surface': [tool['name'] for tool in result['replies'][1]['result']['tools']],
    'smoke': {str(key): messages[key][:650] for key in range(3, 10)},
    'bridge_requests': result['bridge_requests'], 'wrapper_denials': policy_checks,
}
text = json.dumps(report, indent=2) + '\n'
Path(__file__).with_name('compact-smoke.json').write_text(text, encoding='utf-8')
print(text, end='')
