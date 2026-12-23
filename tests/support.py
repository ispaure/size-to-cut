"""Import path and an isolated per-user folder, for every test module (import it first)."""

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Never the person's real SizeToCut folder.
os.environ.setdefault("SIZETOCUT_USER_FOLDER", tempfile.mkdtemp(prefix="size-to-cut-tests-"))

from size_to_cut import environment  # noqa: E402

environment.prepare()

# Why a test that needs Git skips: a Manager capture is a copy of commands.source, with no .git.
NOT_A_CHECKOUT = "not a Git checkout (a Build Manager source capture)"


def git_checkout():
    """The project root when it is a Git work tree's top level, else None."""
    import subprocess
    try:
        found = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=PROJECT_ROOT,
                               capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if found.returncode != 0 or Path(found.stdout.strip()).resolve() != PROJECT_ROOT.resolve():
        return None
    return PROJECT_ROOT
