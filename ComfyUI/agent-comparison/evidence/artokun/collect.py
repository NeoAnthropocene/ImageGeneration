"""Preserve a completed editor window and its compact operation receipts."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from preflight import HERE, ROOT, WORK, write


def portable_text(data):
    text = data.decode('utf-8-sig')
    for root, replacement in ((ROOT, '<workspace>'), (Path.home(), '<user-home>')):
        prefix = r'[\\/]+'.join(map(re.escape, (root.drive, *root.parts[1:])))
        text = re.sub(prefix, lambda _: replacement, text, flags=re.IGNORECASE)
    text = re.sub(r'(?i)C:[\\/]+Users[\\/]+[^\\/"\r\n]+', '<user-home>', text)
    text = re.sub(r'(?i)C:[\\/]+AI[\\/]+[^\\/"\r\n]+', '<local-model-root>', text)
    assert not re.search(r'(?i)C:[\\/]+(?:Users|AI)[\\/]+|\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16})\b', text)
    return text


def collect(series, step=None):
    assert series in ('brief', 'revisions', 'reference')
    source = WORK / 'fill-suite' / series
    output = HERE / series
    if step is not None:
        assert series != 'brief' and re.fullmatch(r'[0-4]', step)
        source /= f'round-{step}'
        output /= f'round-{step}'
    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    for path in sorted(source.iterdir()):
        if not path.is_file() or path.suffix not in ('.json', '.jsonl', '.py', '.md', '.txt'):
            continue
        assert path.resolve().parent == source.resolve()
        data = path.read_bytes()
        text = portable_text(data)
        if path.suffix == '.json':
            json.loads(text)
        target = output / path.name
        clean = text.encode('utf-8')
        if target.is_file():
            assert target.read_bytes() == clean, f'Existing evidence changed: {target.name}'
        else:
            target.write_bytes(clean)
        manifest.append({'filename': path.name, 'original_sha256': sha256(data).hexdigest(),
                         'archived_sha256': sha256(clean).hexdigest(), 'normalized_host_paths': data != clean})
    write(output / 'editor-files.json', manifest)
    print(series, step, len(manifest), 'editor files archived', flush=True)


if __name__ == '__main__':
    collect(*sys.argv[1:])
