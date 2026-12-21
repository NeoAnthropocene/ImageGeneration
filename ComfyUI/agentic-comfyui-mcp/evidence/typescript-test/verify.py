from pathlib import Path
from hashlib import sha256
from PIL import Image

files = sorted(Path('../server/output').glob('agent_ts_*.png'))
assert len(files) == 4, files
for path, color in zip(files, ['669933', '993366', '336699', 'cc6633']):
    with Image.open(path) as image:
        rgb = tuple(bytes.fromhex(color))
        assert image.size == (128, 128)
        assert image.convert('RGB').getcolors() == [(128 * 128, rgb)]
        print(path.name, image.size, rgb, sha256(path.read_bytes()).hexdigest())
