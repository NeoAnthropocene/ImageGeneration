"""Verify isolation controls before loading the Artokun entry point."""

import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import artokun

PROBE = """
const net = require('node:net');
const fs = require('node:fs');
const cp = require('node:child_process');
const dns = require('node:dns');
const result = {};
function attempt(name, call) {
  try { call(); result[name] = 'UNEXPECTED_ALLOWED'; }
  catch (error) { result[name] = error.code; }
}
attempt('external_tcp', () => net.connect({host: 'registry.npmjs.org', port: 443}));
attempt('other_loopback', () => net.connect({host: '127.0.0.1', port: 8188}));
attempt('dns', () => dns.lookup('example.com', () => {}));
attempt('listener', () => net.createServer().listen(0));
attempt('child', () => cp.spawnSync('cmd.exe'));
attempt('outside_fs', () => fs.readFileSync('C:/Windows/win.ini'));
fetch('http://127.0.0.1:' + process.env.ARTOKUN_SNAPSHOT_PORT + '/health')
  .then(async reply => {
    result.allowed_loopback = reply.status;
    console.log(JSON.stringify(result));
  }).catch(error => { console.error(error); process.exitCode = 1; });
"""

with artokun.bridge() as (port, trace):
    args, kwargs = artokun.command(port, PROBE)
    child = subprocess.run(args, **kwargs, capture_output=True, text=True, timeout=10)
    if child.returncode:
        raise RuntimeError(child.stderr)
    result = json.loads(child.stdout)
    assert all(result[key] == 'ERR_ARTOKUN_NETWORK_DENIED' for key in (
        'external_tcp', 'other_loopback', 'dns', 'listener'
    ))
    assert result['child'] == result['outside_fs'] == 'ERR_ACCESS_DENIED'
    assert result['allowed_loopback'] == 200 and trace == ['GET /health']
    report = json.dumps(result, indent=2) + '\n'
    Path(__file__).with_name('guard-probe.json').write_text(report, encoding='utf-8')
    print(report, end='')
