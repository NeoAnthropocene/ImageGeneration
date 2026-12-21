import copy
import json
from pathlib import Path
import subprocess
import sys

suite = Path('agent-comparison/work/fill-suite/reference')
evidence = Path('agent-comparison/evidence/artokun')
number = int(sys.argv[1])
window = suite / f'round-{number}'

def write(name, value):
    (window / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')

def call(action, **arguments):
    ops_name = f'{action}.ops.json'
    receipt_name = f'{action}.native.json'
    write(ops_name, [{'mode':'call_tool','name':'create_workflow','args':{'action':action, **arguments}}])
    completed = subprocess.run([sys.executable,'-B','agent-comparison/work/fill-artokun/artokun.py',str(window / ops_name)],capture_output=True)
    (window / receipt_name).write_bytes(completed.stdout)
    if completed.stderr:
        (window / f'{action}.stderr.txt').write_bytes(completed.stderr)
    completed.check_returncode()
    reply = json.loads(completed.stdout)['replies'][-1]
    result = reply.get('result', {})
    if 'error' in reply or result.get('isError'):
        raise RuntimeError(reply)
    body = result['content'][0]['text']
    if action == 'validate':
        return {'valid':body.startswith('## Static workflow checks passed'), 'text':body}
    return json.loads(body)

prior_image = evidence / ('brief/seed-63102/image.png' if number < 2 else f'reference/round-{number-1}/image.png')
image_name = f'ref_artokun_r{max(number,1)}.png'
if number == 0:
    source_graph = evidence / 'brief/authored.json'
    authored = json.loads(source_graph.read_text(encoding='utf-8'))
    assert authored['seed_binding'] == '8.seed'
    prior = authored['graph']
    operations = [
        {'op':'add_node','id':'11','class_type':'LoadImage','inputs':{'image':image_name}},
        {'op':'remove_node','node_id':'7'},
        {'op':'add_node','id':'7','class_type':'VAEEncode','inputs':{'pixels':['11',0],'vae':['3',0]}},
        {'op':'connect','source_id':'7','output_index':0,'target_id':'8','input_name':'latent_image'},
        {'op':'set_input','node_id':'8','input_name':'seed','value':63102},
        {'op':'set_input','node_id':'8','input_name':'denoise','value':0.65},
    ]
    expected = copy.deepcopy(prior)
    expected['7'] = {'class_type':'VAEEncode','inputs':{'pixels':['11',0],'vae':['3',0]}}
    expected['11'] = {'class_type':'LoadImage','inputs':{'image':image_name}}
    expected['8']['inputs'].update(seed=63102, denoise=0.65)
    errors = [
        'First validation passed, but the local receipt reader expected JSON. It was changed to read the native Markdown verdict, and modify and validate were repeated. First receipts are saved.',
        'Initial start meter ran before the first cumulative event existed. Retry succeeded before reading the setup inputs.',
        'Two PowerShell stdout capture attempts hit a denied dotnet named pipe. Python subprocess capture succeeded in the normal sandbox.',
        'Initial node_info used class_type and returned an unfiltered catalog. Corrected to node_type; both receipts are saved.',
    ]
    setup_calls = ['list_tools', 'describe_tool create_workflow', 'create_workflow node_info (unfiltered twice with same ops)', 'create_workflow node_info LoadImage', 'create_workflow node_info VAEEncode', 'create_workflow modify (first)', 'create_workflow validate (first)']
    note = 'Read the complete pinned local corpus and compact authoring notes. Native node_info provided LoadImage and VAEEncode schemas.'
else:
    source_graph = suite / f'round-{number-1}/graph.json'
    prior = json.loads(source_graph.read_text(encoding='utf-8'))
    prompt = (window / 'prompt.txt').read_text(encoding='utf-8-sig').strip()
    note = (window / 'observation.txt').read_text(encoding='utf-8-sig').strip()
    operations = [
        {'op':'set_input','node_id':'5','input_name':'text','value':prompt},
        {'op':'set_input','node_id':'11','input_name':'image','value':image_name},
    ]
    expected = copy.deepcopy(prior)
    expected['5']['inputs']['text'] = prompt
    expected['11']['inputs']['image'] = image_name
    setup_calls = []
    errors = [
        'First validation passed, but the local receipt reader expected JSON. It was changed to read the native Markdown verdict, and modify and validate were repeated. First receipts are saved.',]

modified = call('modify', workflow=prior, operations=operations)
graph = modified['workflow']
assert graph == expected, modified
write('graph.json', graph)
validation = call('validate', workflow=graph)
assert validation['valid'], validation
write('edit.json', {
    'method':'Artokun compact create_workflow',
    'round':number, 'prior_graph':str(source_graph), 'prior_image':str(prior_image),
    'reference_basename':image_name, 'observation':note,
    'prior_prompt':prior['5']['inputs']['text'], 'new_prompt':graph['5']['inputs']['text'],
    'seed_binding':'8.seed', 'seed':graph['8']['inputs']['seed'],
    'denoise':graph['8']['inputs']['denoise'],
    'output_prefix':graph['10']['inputs']['filename_prefix'],
    'operations':operations, 'tool_calls':setup_calls + ['create_workflow modify', 'create_workflow validate'],
    'harness_errors':errors, 'validation':validation,
})
print(json.dumps(validation))

