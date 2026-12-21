"""Stage exact bytes of the prior sample inside the isolated file boundary."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter

from PIL import Image

from stage import AUTHOR_SEED, HERE, ROUTES, kit, load, official, write


SERVER = official.WORK / 'ref-server'
INPUT = SERVER / 'input'
DENOISE = 0.65


def round_folder(route, step, control=False):
    scope = HERE / 'control' if control else HERE
    return scope / route / f'round-{step}'


def baseline_image(route):
    source = 'brief-warm' if route == 'official' else 'brief'
    return HERE.parent / source / 'images' / f'{route}-{AUTHOR_SEED}.png'


def get_graph(route):
    base = load(HERE / route / 'baseline.json')
    source = HERE.parent / base['source']
    assert sha256(source.read_bytes()).hexdigest() == base['source_sha256']
    return load(source)['graph'], base


def graph_bindings(graph, base):
    sampler, _ = base['seed_binding'].split('.')
    encode, slot = graph[sampler]['inputs']['latent_image']
    assert slot == 0 and graph[encode]['class_type'].startswith('Empty')
    vae, = [key for key, node in graph.items() if node['class_type'] == 'VAELoader']
    image = str(max(map(int, graph)) + 1)
    save, = [key for key, node in graph.items() if node['class_type'] == 'SaveImage']
    return sampler, encode, vae, image, save


def stage_input(route, step, control=False):
    assert route in ROUTES and 1 <= step <= 4
    started = perf_counter()
    source = baseline_image(route) if step == 1 else round_folder(route, step - 1, control) / 'image.png'
    destination_base = round_folder(route, step, control)
    destination_base.mkdir(parents=True, exist_ok=True)
    suffix = f'control_{route}' if control else route
    name = f'ref_{suffix}_r{step}.png'
    destination = INPUT / name
    assert destination.resolve().parent == INPUT.resolve() == SERVER.resolve() / 'input'
    data = source.read_bytes()
    with Image.open(source) as image:
        assert image.size == (512, 512) and image.format == 'PNG' and image.mode == 'RGB'
        rgb_sha256 = sha256(image.tobytes()).hexdigest()
    if step > 1:
        preceding = load(source.with_name('render.json'))
        assert preceding['sha256_png'] == sha256(data).hexdigest() and preceding['sha256_rgb'] == rgb_sha256
    if destination.exists():
        assert destination.read_bytes() == data
    else:
        with destination.open('xb') as stream:
            stream.write(data)
    result = {'source': source.relative_to(HERE.parent).as_posix(), 'basename': name, 'sha256_png': sha256(data).hexdigest(),
              'sha256_rgb': rgb_sha256, 'bytes': len(data), 'prepared_utc': datetime.now(timezone.utc).isoformat(timespec='milliseconds')}
    if route == 'kit':
        local = kit.FOLDER / 'reference-inputs' / name
        local.parent.mkdir(exist_ok=True)
        assert local.resolve().parent == kit.FOLDER.resolve() / 'reference-inputs'
        if local.exists():
            assert local.read_bytes() == data
        else:
            with local.open('xb') as stream:
                stream.write(data)
        result['kit_setting'] = local.relative_to(kit.FOLDER).as_posix()
    result['input_stage_ms'] = round((perf_counter() - started) * 1000, 2)
    receipt = destination_base / 'reference.json'
    if receipt.exists():
        previous = load(receipt)
        assert all(previous[key] == result[key] for key in ('source', 'basename', 'sha256_png', 'sha256_rgb'))
    else:
        write(receipt, result)
    print(route, step, result['basename'], result['sha256_png'], flush=True)


if __name__ == '__main__':
    stage_input(sys.argv[1], int(sys.argv[2]))
