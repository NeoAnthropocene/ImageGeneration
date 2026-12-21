"""Verify pinned official tools and local image/video capabilities without inference."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack
import sys
from urllib.request import build_opener, ProxyHandler

import official


HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'brief'
ROOT = official.WORK.parents[1]
SERVER = official.WORK / 'intel-server'
HTTP = build_opener(ProxyHandler({}))
FILES = {
    'diffusion_models': ('z_image_turbo_int8_convrot.safetensors', 'ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors'),
    'text_encoders': ('qwen_3_4b.safetensors', 'gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors'),
    'vae': ('ae.safetensors', 'ltx-2.5-video-vae-bf16.safetensors', 'ltx-2.5-audio-vae-bf16.safetensors'),
}
CLASSES = ('UNETLoader', 'CLIPLoader', 'VAELoader', 'CLIPTextEncode', 'ConditioningZeroOut', 'EmptySD3LatentImage',
           'KSampler', 'ModelSamplingAuraFlow', 'VAEDecode', 'VAEDecodeTiled', 'SaveImage', 'LoadImage',
           'LTXVConditioning', 'LTXVImgToVideo', 'LTXVImgToVideoInplace', 'LTXVPreprocess', 'EmptyLTXVLatentVideo',
           'LTXVEmptyLatentAudio', 'LTXVConcatAVLatent', 'LTXVSeparateAVLatent', 'LTXVDualCFGGuider', 'LTXVAudioVAEDecode',
           'SamplerCustomAdvanced', 'ManualSigmas', 'RandomNoise', 'KSamplerSelect', 'CreateVideo', 'SaveVideo')


def get(endpoint):
    with HTTP.open(f'http://127.0.0.1:18765/{endpoint}', timeout=10) as response:
        return json.load(response)


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def main(route='artokun'):
    assert route in ('artokun', 'official')
    server = SERVER if route == 'artokun' else official.WORK / 'intel-server-official'
    source = json.loads((OLD / 'source-verification.json').read_bytes())
    expected = source['official_mcp']['server_py_sha256']
    digest = sha256((official.MCP / 'vendor/comfy_mcp/server.py').read_bytes()).hexdigest()
    assert digest == expected
    skills = official.inventory()
    assert skills == json.loads((OLD / 'official-skills-inventory.json').read_bytes())['files']
    core = official.core_documents(skills).encode('utf-8')
    assert len(core) == 78956
    (official.WORK / 'intel-skills/core-documents.txt').write_bytes(core)
    assert not get('history') and not any(get('queue').values())
    info = get('system_stats')
    flags = info['system']['argv']
    assert info['devices'][0]['type'] == 'cuda'
    assert flags[flags.index('--base-directory') + 1] == str(server)
    assert {'--offline', '--disable-all-custom-nodes', '--disable-assets', '--disable-product-tips', '--disable-auto-launch'}.issubset(flags)
    schema = get('object_info')
    assert set(CLASSES) <= schema.keys()
    assets = []
    for folder, files in FILES.items():
        for name in files:
            path = ROOT / 'models' / folder / name
            with path.open('rb') as stream:
                length, = unpack('<Q', stream.read(8))
                assert 0 < length < 50_000_000
                header = json.loads(stream.read(length))
            keys = [k for k in header if k != '__metadata__']
            signatures = [k for k in keys if '.aggregate_embed.' in k or '_aggregate_embed.' in k or 'audio_patchify_proj' in k or '.patchify_proj' in k]
            assets.append({'folder': folder, 'name': name, 'bytes': path.stat().st_size, 'tensor_entries': len(keys),
                           'signature_keys': signatures})
    assert all(name in schema['UNETLoader']['input']['required']['unet_name'][0] for name in FILES['diffusion_models'])
    assert all(name in schema['CLIPLoader']['input']['required']['clip_name'][0] for name in FILES['text_encoders'])
    assert all(name in schema['VAELoader']['input']['required']['vae_name'][0] for name in FILES['vae'])
    assert 'ltxv' in schema['CLIPLoader']['input']['required']['type'][0]
    with official.session() as (_, call):
        live_skills = call('skill_index', {})
        assert live_skills == skills
        result = call('nodes', {'action': 'get', 'name': 'LTXVImgToVideoInplace'})
        assert not result.get('isError') and 'LTXVImgToVideoInplace' in json.dumps(result)
    for index, value in enumerate(flags):
        if value.startswith(str(ROOT) + '\\'):
            flags[index] = '<workspace>/' + Path(value).relative_to(ROOT).as_posix()
    if route == 'official':
        prior = json.loads((HERE / 'preflight.json').read_bytes())['system']['system']['argv']
        assert [value.replace('/intel-server-official', '/intel-server') for value in flags] == prior
    name = 'preflight.json' if route == 'artokun' else 'preflight-official.json'
    write(HERE / name, {'checked_utc': datetime.now(timezone.utc).isoformat(timespec='milliseconds'), 'system': info,
          'official_mcp_source_sha256': digest, 'skill_files': len(skills), 'core_bytes': len(core),
          'core_sha256': sha256(core).hexdigest(), 'native_node_lookup_passed': True,
          'local_video_asset_headers': assets, 'available_native_classes': CLASSES, 'queue_empty': True, 'history_count': 0})
    print('Offline CUDA, pinned official tools, all 48 exact skill files, and local video interfaces verified without a render.')


if __name__ == '__main__':
    main(*sys.argv[1:])
