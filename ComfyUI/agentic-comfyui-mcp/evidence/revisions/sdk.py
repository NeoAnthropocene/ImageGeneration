"""Constrained declarative authoring over the pinned native comfy-ts builder."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess


HERE = Path(__file__).resolve().parent
FOLDER = HERE.parents[1] / 'work' / 'revisions-ts'
CATALOGUE = {
    'build_sdk': ('Arguments calls (array of {id,node,inputs}), and seed_binding (string NODE_ID.INPUT). Each call '
                  'invokes one native TypeScript builder node by exact class name, with id a positive decimal string. '
                  'Links are ["earlierId",outputIndex]. Supply the first seed in your authored inputs. '
                  'The actual SDK builds and validates the graph and exports its native API representation.'),
    'run_sdk': 'Arguments seed (integer). Rebuild and run the accepted native SDK program for this one seed.',
}


@contextmanager
def session():
    pinned = subprocess.check_output(['git','-C',str(FOLDER/'source'),'rev-parse','FETCH_HEAD'], text=True).strip()
    if pinned!='84b4f869ce8d387e8ecaef74230fb1a1780e94d7':
        raise RuntimeError('Unexpected comfy-ts Git source')
    shutil.copyfile(HERE/'sdk_worker.mjs',FOLDER/'sdk_worker.mjs')
    env = {key:os.environ[key] for key in ('PATH','SystemRoot','TEMP','TMP') if key in os.environ}
    env['COMFY_TS_QUIET'] = '1'
    command = ['node','--experimental-transform-types','--permission','--allow-fs-read=.','--allow-fs-write=.comfy-ts','sdk_worker.mjs']
    with subprocess.Popen(command,cwd=FOLDER,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        def read():
            for line in proc.stdout:
                if line.startswith(b'SDK_RESULT '):
                    return json.loads(line[11:])
            raise RuntimeError('Native SDK worker exited')
        def transact(action,**args):
            proc.stdin.write(json.dumps({'action':action,**args},ensure_ascii=False).encode()+b'\n')
            proc.stdin.flush()
            result = read()
            if result.get('error'):
                raise ValueError(f'Native SDK: {result["error"]}')
            return result
        def call(name,args):
            if name=='build_sdk':
                if set(args)!={'calls','seed_binding'}:
                    raise ValueError('Provide only calls and seed_binding')
                return transact('build',calls=args['calls'],binding=args['seed_binding'])
            if name=='run_sdk':
                return transact('run',**args)
            raise ValueError(name)
        try:
            if not read()['ready']:
                raise RuntimeError('Native SDK not ready')
            yield CATALOGUE,call
        finally:
            proc.stdin.close()
