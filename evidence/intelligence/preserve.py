"""Preserve reviewable author operations while removing host path prefixes."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import official


PRIVATE_PATH = re.compile(r'(?i)C:[\\/]+(?:Users|AI)[\\/]+')
CREDENTIAL = re.compile(r'\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16})\b')


def sanitize(text):
    roots = ((official.WORK.parents[1], '<workspace>'), (Path.home(), '<user-home>'))
    for path, replacement in roots:
        parts = [path.drive, *path.parts[1:]]
        text = re.sub(r'[\\/]+'.join(map(re.escape, parts)), lambda _: replacement, text, flags=re.IGNORECASE)
    text = re.sub(r'(?i)C:[\\/]+Users[\\/]+[^\\/"\r\n]+', '<user-home>', text)
    text = re.sub(r'(?i)C:[\\/]+AI[\\/]+[^\\/"\r\n]+', '<local-model-root>', text)
    assert not PRIVATE_PATH.search(text) and not CREDENTIAL.search(text)
    return text


def main(route):
    assert route in ('artokun', 'official')
    arm = official.WORK / 'intel-fixture' / 'arms' / route
    output = official.HERE / route / 'operations'
    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    main_files = ['workflow.json', 'still-brief.md']
    main_files.extend(f'{stage}{suffix}' for stage in ('still', 'video') for suffix in
                      ('.workflow.json', '.prompt.json', '-start.json', '-end.json', '-handoff.md'))
    for source in sorted(arm.iterdir()):
        if not source.is_file() or source.name in main_files or source.suffix not in ('.json', '.jsonl', '.txt', '.py', '.md'):
            continue
        assert source.resolve().parent == arm.resolve()
        data = source.read_bytes()
        try:
            text = sanitize(data.decode('utf-8-sig'))
        except AssertionError as error:
            raise ValueError(f'Portable path or secret check failed for {source.name}') from error
        if source.suffix == '.json':
            json.loads(text)
        elif source.suffix == '.jsonl':
            for line in text.splitlines():
                if line.strip():
                    json.loads(line)
        archived = output / source.name
        archived.write_bytes(text.encode('utf-8'))
        manifest.append({'file': source.name, 'sha256_original': sha256(data).hexdigest(),
                         'sha256_archived': sha256(archived.read_bytes()).hexdigest(), 'host_prefix_sanitized': text.encode('utf-8') != data})
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'{route}: preserved {len(manifest)} portable operation files')


if __name__ == '__main__':
    main(sys.argv[1])
