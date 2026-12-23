"""The app starts: the main window in this process, and src/launch.py --smoke as the launchers run it."""

from dataclasses import replace
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from tests import support
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from size_to_cut import APP_NAME
from size_to_cut.app import create_application
from size_to_cut.window import MainWindow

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

    def test_gallery_drag_restore_and_reset(self):
        with tempfile.TemporaryDirectory() as folder, patch("size_to_cut.window.user_folder", return_value=Path(folder)):
            def open_editor():
                editor = MainWindow()
                self.addCleanup(editor.close)
                editor.resize(1440, 850)
                editor.show()
                self.app.processEvents()
                return editor

            editor = open_editor()
            gallery = editor.gallery
            self.assertGreater(gallery.visualItemRect(gallery.item(2)).top(), 0)
            editor.splitter.moveSplitter(540, 1)
            self.app.processEvents()
            self.assertEqual(gallery.visualItemRect(gallery.item(3)).top(), 0)
            self.assertFalse(editor.preview.isHidden())
            width = editor.splitter.sizes()[0]
            editor.close()
            restored = open_editor()
            self.assertEqual(restored.splitter.sizes()[0], width)
            QTest.mouseDClick(restored.splitter.handle(1), Qt.MouseButton.LeftButton)
            self.app.processEvents()
            self.assertEqual(restored.splitter.sizes()[0], 284)
            restored.close()

    def test_card_editor(self):
        self.assertGreaterEqual(self.window.gallery.count(), 20)
        self.assertTrue(self.window.export_button.isEnabled())
        self.window.fold.setCurrentIndex(1)
        self.assertFalse(self.window.export_button.isEnabled())
        self.window.sheet.setCurrentIndex(1)
        self.assertTrue(self.window.export_button.isEnabled())
        self.window.view_inside()
        self.assertEqual(self.window.preview.opening, 100)

    def test_select_edit_filter_and_restore(self):
        editor = self.window
        editor.search.setText("evergreen")
        self.assertEqual(editor.count.text(), "1 design")
        editor.gallery.setCurrentItem(editor.gallery.findItems("Evergreen", Qt.MatchFlag.MatchExactly)[0])
        editor.greeting.setText("Alice")
        editor.scale.setValue(68)
        editor.color("insert", "#482043")
        saved = editor.card
        self.assertEqual(saved.design, "fir")
        editor.level.setCurrentIndex(3)
        self.assertEqual(editor.count.text(), "0 designs")
        editor.reset()
        editor.load(saved)
        self.assertEqual(editor.card, saved)
        self.assertEqual(editor.greeting.text(), "Alice")
        self.assertEqual(editor.scale.value(), 68)
        self.assertEqual(editor.preview.card, saved)
        self.assertFalse(editor.gallery.isRowHidden(editor.gallery.currentRow()))

    def test_version_switch_preserves_edits_and_restores_with_preset(self):
        editor = self.window
        editor.greeting.setText("OH JOY")
        editor.scale.setValue(81)
        editor.color("insert", "#447788")
        original = editor.card
        count = editor.gallery.count()
        editor.versions.button(1).click()
        saved = editor.card
        self.assertEqual(saved, replace(original, variant="Complex"))
        self.assertEqual(editor.preview.card, saved)
        self.assertEqual(editor.gallery.variant, saved.variant)
        self.assertEqual(editor.gallery.count(), count)
        editor.gallery.setCurrentRow(2)
        self.assertEqual(editor.card.variant, "Complex")
        editor.versions.button(0).click()
        self.assertEqual(editor.card.variant, "Simple")
        editor.load(saved)
        self.assertTrue(editor.versions.button(1).isChecked())
        self.assertEqual(editor.card, saved)
        self.assertEqual(editor.title.text(), saved.title)

    def test_preview_renders_both_folds_and_layout(self):
        self.window.show()
        self.window.fold.setCurrentIndex(1)
        views = []
        for position in (0, 23, 50, 77, 100):
            self.window.opening.setValue(position)
            views.append(self.window.preview.grab().toImage())
        self.window.switch(True)
        views.append(self.window.preview.grab().toImage())
        for before, after in zip(views, views[1:]):
            self.assertFalse(before.isNull())
            self.assertNotEqual(before, after)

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
