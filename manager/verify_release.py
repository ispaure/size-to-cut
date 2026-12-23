"""Check the stable GitHub asset with the app's own updater, then run its launcher."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "vendor"))

from size_to_cut import __version__
from size_to_cut.updates import SOURCE, restart_command

if __name__ == "__main__":
    release = SOURCE.latest_release("main")
    if not release or release["tag"] != "v" + __version__:
        raise ValueError(f"Expected published release v{__version__}, found {release}")
    project = Path(sys.argv[1])
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project, text=True).strip()
    if release["commit"] != commit:
        raise ValueError("Release does not match this checkout")
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
        workspace = Path(tmp)
        app = SOURCE.release_snapshot(release, workspace)
        subprocess.run([*restart_command(), "--smoke"], cwd=app, timeout=420, check=True,
                       env={**os.environ, "SIZETOCUT_USER_FOLDER": str(workspace/"user")})
        print(f"Verified {release['tag']} at {commit}, SHA-256 {release['sha256']}")
