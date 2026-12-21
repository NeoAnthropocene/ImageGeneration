"""Prove compact-native nontrivial control edits after the guarded renders."""
from copy import deepcopy
from hashlib import sha256
import json
import sys
from time import perf_counter

from preflight import COLORS, FOX_SEEDS, HERE, PREPARED, WORK, load, write


def call(action, workflow, **arguments):
    return {'mode': 'call_tool', 'name': 'create_workflow', 'args': {'action': action, 'workflow': workflow, **arguments}}


def content(reply):
    assert 'error' not in reply and not reply['result'].get('isError'), reply
    return reply['result']['content'][0]['text']


def main():
    sys.path.insert(0, str(WORK / 'fill-artokun'))
    import artokun

    output = HERE / 'control-edits'
    bank = []
    operations = []
    for group, values, fields, previous in (('swatch', COLORS, ('1', 'color'), 0), ('fox', FOX_SEEDS, ('8', 'seed'), 46999)):
        node, field = fields
        for value in values:
            name = f'{group}-{value}'
            prepared = PREPARED / f'{name}.json'
            folder = HERE / 'swatches' / value if group == 'swatch' else HERE / 'fox' / ('warmup' if value == 47000 else f'seed-{value}')
            rendered = folder / 'dispatched.json'
            assert prepared.read_bytes() == rendered.read_bytes()
            target = load(rendered)
            before = deepcopy(target)
            actual = target[node]['inputs'][field]
            assert previous != actual
            before[node]['inputs'][field] = previous
            operations.append(call('modify', before, operations=[{'op': 'set_input', 'node_id': node, 'input_name': field, 'value': actual}]))
            bank.append((name, rendered, target, previous, actual))
            previous = actual
    started = perf_counter()
    edits = artokun.run(operations, None)
    edits['session_wall_ms'] = round((perf_counter()-started)*1000, 2)
    write(output / 'edits.ops.json', operations)
    write(output / 'edits.native.json', edits)
    edited = [json.loads(content(reply))['workflow'] for reply in edits['replies'][2:]]
    for (_, _, target, _, _), native in zip(bank, edited, strict=True):
        assert target == native
    validations = [call('validate', graph) for graph in edited]
    started = perf_counter()
    verified = artokun.run(validations, None)
    verified['session_wall_ms'] = round((perf_counter()-started)*1000, 2)
    write(output / 'validations.ops.json', validations)
    write(output / 'validations.native.json', verified)
    rows = []
    for (name, rendered, _, before, after), reply in zip(bank, verified['replies'][2:], strict=True):
        assert 'static workflow checks passed' in content(reply).lower()
        rows.append({'name': name, 'before': before, 'after': after, 'changed': before != after,
                     'exact_rendered_graph': True, 'rendered_graph_sha256': sha256(rendered.read_bytes()).hexdigest(),
                     'rendered_graph': rendered.relative_to(HERE.parent).as_posix(), 'native_static_validation_passed': True,
                     'rendered_again': False})
    write(output / 'manifest.json', rows)
    print(f'{len(rows)} native nontrivial controls matched the already rendered graphs; no additional jobs.')


if __name__ == '__main__':
    main()
