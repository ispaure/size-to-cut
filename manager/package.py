"""Build release.zip from a Manager capture and verify its extracted entry point."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
sys.path.insert(0, str(ROOT / "src"))

from commonUtils.runtime.updates.github import extract_archive
from commonUtils.runtime.updates.transaction import MARKER
from size_to_cut import __version__


def inputs(root):
    sources = json.loads((root / "build-project.json").read_text("utf-8"))["commands"]["source"]
    for item in sources:
        if item in ("build-project.json", "build-tests.json", "tests", "manager"):
            continue
        path = root / item
        for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if file.is_symlink():
                raise ValueError(f"Unexpected link {file}")
            if file.is_file():
                yield file.relative_to(root).as_posix()


def package(root, target, revision):
    files = {}
    with ZipFile(target, "x") as archive:
        def add(name, data, executable=False):
            info = ZipInfo(f"SizeToCut/{name}")
            info.create_system = 3
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)

        for name in inputs(root):
            data = (root / name).read_bytes()
            if name.endswith(".bat"):
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            add(name, data, name.endswith((".command", ".sh")))
            files[name] = hashlib.sha256(data).hexdigest()
        manifest = {"format": 1, "revision": revision, "files": files}
        add(MARKER, json.dumps(manifest, sort_keys=True, indent=2).encode())


def git(project, *args):
    return subprocess.check_output(["git", "-C", project, *args], text=True).strip()


def verify_source(project):
    revision = git(project, "rev-parse", "HEAD")
    if git(project, "status", "--porcelain", "--ignore-submodules=none"):
        raise ValueError("Commit the release files and use a clean checkout")
    tracked = set(git(project, "ls-files", "--recurse-submodules").splitlines())
    for name in inputs(ROOT):
        source = project / name
        if (ROOT / name).read_bytes() != source.read_bytes():
            raise ValueError(f"Capture differs from the checkout: {name}")
        if name not in tracked:
            raise ValueError(f"Untracked package input: {name}")
    for file in ("pyproject.toml", "uv.lock"):
        data = tomllib.loads((ROOT / file).read_text("utf-8"))
        entry = data["project"] if "project" in data else next(
            item for item in data["package"] if item["name"] == "size-to-cut")
        if entry["version"] != __version__:
            raise ValueError(f"Version mismatch in {file}")
    return revision


def smoke(archive):
    with tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
        installation = Path(tmp) / "SizeToCut"
        extract_archive(archive, installation)
        subprocess.run([sys.executable, "-B", "src/launch.py", "--smoke"], cwd=installation,
                       env={**os.environ, "SIZETOCUT_USER_FOLDER": str(Path(tmp) / "user")},
                       timeout=120, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project", type=Path)
    parser.add_argument("target", type=Path)
    options = parser.parse_args()
    commit = verify_source(options.project)
    package(ROOT, options.target, commit)
    smoke(options.target)
    print(f"Size to Cut v{__version__} · {commit} · {hashlib.sha256(options.target.read_bytes()).hexdigest()}")
