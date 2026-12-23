"""Exercise package installation and update verification without contacting GitHub."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests import support
from manager.package import package
from size_to_cut import updates, __version__
from size_to_cut.cards import COLLECTIONS
from commonUtils.runtime.updates import transaction
from commonUtils.runtime.updates.github import extract_archive


class ReleaseTests(unittest.TestCase):
    def test_update_ui_checks_in_background(self):
        from size_to_cut.app import create_application
        from PySide6.QtWidgets import QWidget
        app = create_application()
        parent = QWidget()
        with patch.object(updates, "available", return_value=None), \
                patch.object(updates.QMessageBox, "information") as info:
            updates.check_updates(parent)
            info.assert_called_once()
        app.processEvents()

    def test_only_newer_versions(self):
        for tag, expected in [(None, False), ("v0.0.1", False), ("v"+__version__, False), ("v99.0.1", True)]:
            with patch.object(updates.SOURCE, "latest_release", return_value={"tag": tag} if tag else None):
                self.assertEqual(bool(updates.available()), expected)

    def test_zip_and_verified_upgrade(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            archive = base / "release.zip"
            installation = base / "app"
            revision = "b"*40
            package(support.PROJECT_ROOT, archive, revision)
            extract_archive(archive, installation)
            marker = installation / transaction.MARKER
            manifest = json.loads(marker.read_text("utf-8"))
            self.assertEqual(manifest["revision"], revision)
            for name in ("vendor/commonUtils/runtime/updates/transaction.py",
                         *(f"templates/cards/{name}" for name in COLLECTIONS.values()),
                         "templates/cards/complex.json", "src/size_to_cut/details.py",
                         "src/launch.py", "LaunchSizeToCut_MAC.command", "uv.lock"):
                self.assertEqual(transaction.digest(installation/name), manifest["files"][name])
            for name in manifest["files"]:
                self.assertNotIn(name.split("/")[0], ("tests", "manager", ".venv", "local", "tmp", ".git"))
            self.assertIn(b"\r\n", (installation / "LaunchSizeToCut_WIN.bat").read_bytes())
            user = installation / "local" / "card.svg"
            user.parent.mkdir()
            user.write_text("personal")
            readme = installation / "README.md"
            readme.write_text("local edits")
            release = {"commit": revision, "sha256": transaction.digest(archive),
                       "url": "https://github.com/ispaure/size-to-cut/releases/download/v1.0/release.zip"}

            def stage(label, metadata):
                workspace = base / label
                workspace.mkdir()
                with patch("commonUtils.runtime.updates.github.urlopen", return_value=BytesIO(archive.read_bytes())):
                    return updates.prepare(installation, metadata, workspace)

            with self.assertRaisesRegex(ValueError, "checksum"):
                stage("invalid", dict(release, sha256="0"*64))
            with self.assertRaisesRegex(ValueError, "manifest"):
                stage("wrong", dict(release, commit="a"*40))
            with self.assertRaisesRegex(ValueError, "Locally modified"):
                stage("edited", release)
            manifest["files"]["README.md"] = transaction.digest(readme)
            manifest["revision"] = "a"*40
            marker.write_text(json.dumps(manifest))
            plan = stage("valid", release)
            transaction.apply_archive(plan, base / "valid")
            self.assertEqual(readme.read_bytes(), (support.PROJECT_ROOT / "README.md").read_bytes())
            self.assertEqual(user.read_text(), "personal")
            self.assertEqual(json.loads(marker.read_text())["revision"], revision)
