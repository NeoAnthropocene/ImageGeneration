"""Stage the audited Node dependency tree by reading registry archives as data."""

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import ssl
import tarfile
import urllib.request


WORK = Path(__file__).resolve().parents[3] / "work" / "intel-artokun"
RUNTIME = WORK / "runtime"
PROJECT_SRI = "sha512-lRaXA4uEw73tsv5zrZJq5x8OY3ztwo+lLoUwTxa31z4WtfMz0LuRfURH6dPh07wiDaaithQyiqWsAGvMrFrAHQ=="
LOCK_SHA256 = "823987833372d8e13fd4ec18ae78ccee0cf1e30d2fa0613deee694a60216184c"
REGISTRY = "https://registry.npmjs.org/"


def stage(archive_bytes, integrity, dest):
    actual = "sha512-" + base64.b64encode(hashlib.sha512(archive_bytes).digest()).decode()
    if actual != integrity:
        raise ValueError(f"Integrity failure: {dest.name}")
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        paths = set()
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            if not member.isfile() or len(path.parts) < 2 or ".." in path.parts or path.is_absolute():
                raise ValueError(f"Unexpected archive entry in {dest.name}: {member.name}")
            parts = path.parts[1:]
            if any(not part or part.endswith((".", " ")) or ":" in part or "\\" in part for part in parts):
                raise ValueError(f"Unsafe Windows archive entry in {dest.name}: {member.name}")
            target = dest.joinpath(*parts).resolve()
            if not target.is_relative_to(dest.resolve()) or target in paths:
                raise ValueError(f"Overlapping archive entry in {dest.name}: {member.name}")
            paths.add(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as content:
                target.write_bytes(content.read())
    return len(paths)


def stage_dependency(item):
    name, spec = item
    target = (RUNTIME / name).resolve()
    url = spec['resolved']
    if not target.is_relative_to(RUNTIME.resolve()) or not url.startswith(REGISTRY):
        raise ValueError(f"Unexpected dependency source: {name}")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ssl.create_default_context())
    )
    with opener.open(url, timeout=18) as response:
        if not response.url.startswith(REGISTRY):
            raise ValueError(f"Unexpected redirect: {name}")
        return stage(response.read(25 * 1024 * 1024), spec['integrity'], target)


def main():
    lock_bytes = (WORK / "upstream-package-lock.json").read_bytes()
    if hashlib.sha256(lock_bytes).hexdigest() != LOCK_SHA256:
        raise ValueError("Pinned upstream lock integrity failed")
    project = (WORK / "comfyui-mcp-0.52.214.tgz").read_bytes()
    project_files = stage(project, PROJECT_SRI, RUNTIME / "node_modules" / "comfyui-mcp")
    dependencies = [
        (name, spec) for name, spec in json.loads(lock_bytes)['packages'].items()
        if name and not spec.get('dev') and not spec.get('optional')
    ]
    with ThreadPoolExecutor(max_workers=8) as pool:
        dependency_files = sum(pool.map(stage_dependency, dependencies))
    print(json.dumps({"project_files": project_files, "runtime_packages": len(dependencies),
                      "runtime_files": dependency_files, "scripts_executed": False}))


if __name__ == '__main__':
    main()
