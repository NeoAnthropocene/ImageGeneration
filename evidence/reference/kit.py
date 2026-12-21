"""Isolated native Recipe Kit adapter for the brief benchmark."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parents[1] / 'work' / 'ref-kit'
SCRIPT = FOLDER / 'comfy_agent.py'
CATALOGUE = {
    'list': 'No arguments. List available Recipe Kit recipes.',
    'add_recipe': 'Arguments may be empty or {"replace": true}. Import authored.json as recipe brief, replacing only this isolated recipe when requested.',
    'show_recipe': 'No arguments. Show settings for recipe brief.',
    'generate': 'Arguments settings (object). Run recipe brief once, using its advertised settings; waits for the result.',
}

@contextmanager
def session():
    if sha256(SCRIPT.read_bytes()).hexdigest() != 'e632a57bb9f3654272cfc752efa4780c607a720786b74be01a0715da6bfd994b' or (FOLDER / 'comfy-agent.local.json').exists():
        raise RuntimeError('Unexpected Recipe Kit source or config')
    env = {k: os.environ[k] for k in ('PATH', 'SystemRoot', 'COMSPEC', 'PATHEXT', 'WINDIR', 'TEMP', 'TMP') if k in os.environ}
    env.update(COMFY_URL='http://127.0.0.1:18765', COMFY_AGENT_OUT=str(FOLDER / 'outputs'), COMFY_AGENT_MCP_WAIT='900', NO_PROXY='127.0.0.1,localhost')
    command = [sys.executable, '-IS', str(SCRIPT)]
    with subprocess.Popen(command + ['mcp'], cwd=FOLDER, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        serial = 0
        def request(method, **params):
            nonlocal serial
            serial += 1
            message = {'jsonrpc': '2.0', 'method': method, 'params': params}
            if method != 'notifications/initialized':
                message['id'] = serial
            proc.stdin.write((json.dumps(message) + '\n').encode()); proc.stdin.flush()
            if 'id' not in message:
                return None
            while True:
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError('Recipe Kit MCP closed')
                result = json.loads(line)
                if result.get('id') == serial:
                    if 'error' in result:
                        raise RuntimeError(result['error'])
                    return result['result']
        request('initialize', protocolVersion='2025-11-25', capabilities={}, clientInfo={'name': 'brief-benchmark', 'version': '1'})
        request('notifications/initialized')
        def call(name, args):
            if name == 'add_recipe':
                if args not in ({}, {'replace': True}):
                    raise ValueError('Expected empty arguments or {"replace": true}')
                add = ['add', 'authored.json', '--name', 'brief'] + (['--force'] if args else [])
                result = subprocess.run(command + add, cwd=FOLDER, env=env, capture_output=True, text=True)
                return {'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
            if name == 'list':
                return request('tools/call', name='recipes', arguments={})
            if name == 'show_recipe':
                return request('tools/call', name='recipes', arguments={'name': 'brief'})
            if name == 'generate':
                return request('tools/call', name='generate', arguments={'recipe': 'brief', 'settings': args['settings'], 'count': 1})
            raise ValueError(name)
        try:
            yield CATALOGUE, call
        finally:
            proc.stdin.close()
