"""The app starts: the main window in this process, and src/launch.py --smoke as the launchers run it."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests import support
from size_to_cut import APP_NAME
from size_to_cut.app import create_application
from size_to_cut.window import PLACEHOLDER, MainWindow

LAUNCH = support.SOURCE_ROOT / "launch.py"


def launch_smoke(user_folder, *, bytecode=False):
    environment = {**os.environ, "SIZETOCUT_USER_FOLDER": str(user_folder)}
    environment.pop("QT_QPA_PLATFORM", None)  # --smoke must go offscreen on its own
    environment.pop("PYTHONPYCACHEPREFIX", None)
    flags = []
    if bytecode:
        environment.pop("PYTHONDONTWRITEBYTECODE", None)
    else:
        flags.append("-B")
    return subprocess.run([sys.executable, *flags, str(LAUNCH), "--smoke"], cwd=support.PROJECT_ROOT,
                          env=environment, capture_output=True, text=True, timeout=120)


def pycache_folders():
    return {path for folder in ("src", "vendor") for path in (support.PROJECT_ROOT / folder).rglob("__pycache__")}


class MainWindowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_application()
        self.window = MainWindow()
        self.addCleanup(self.window.close)

    def test_title(self):
        self.assertEqual(self.window.windowTitle(), "Size to Cut")
        self.assertEqual(self.app.applicationName(), APP_NAME)

    def test_placeholder_says_what_the_app_is_for(self):
        placeholder = self.window.centralWidget()
        self.assertEqual(placeholder.objectName(), "placeholder")
        self.assertEqual(placeholder.text(), PLACEHOLDER)
        self.assertIn("Cricut templates", placeholder.text())

    def test_shows_offscreen(self):
        self.window.show()
        self.app.processEvents()
        self.assertTrue(self.window.isVisible())


class LaunchSmokeTests(unittest.TestCase):
    def test_smoke_exits_zero(self):
        with tempfile.TemporaryDirectory() as folder:
            done = launch_smoke(Path(folder) / "user")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn("smoke passed", done.stdout)
            self.assertTrue((Path(folder) / "user").is_dir(), "launch.py makes the per-user folder")

    def test_bytecode_goes_to_the_per_user_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            user = Path(folder) / "user"
            before = pycache_folders()
            done = launch_smoke(user, bytecode=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            compiled = [path.relative_to(user / "pycache") for path in (user / "pycache").rglob("*.pyc")]
            self.assertIn(f"app.{sys.implementation.cache_tag}.pyc", {path.name for path in compiled})
            self.assertEqual(pycache_folders() - before, set(), "__pycache__ written into the source")


if __name__ == "__main__":
    unittest.main()
