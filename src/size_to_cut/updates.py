"""User-initiated stable updates using commonUtils' verified GitHub release flow."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PySide6.QtCore import QThread, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox, QVBoxLayout

from commonUtils.runtime.updates import transaction
from commonUtils.runtime.updates.github import GitHubSource, release_version

from . import __version__
from .environment import PROJECT_ROOT

REPOSITORY = "ispaure/size-to-cut"
SOURCE = GitHubSource(REPOSITORY)
PROTECTED = (".git", ".venv", "tmp", "local", "__pycache__", "*.pyc")
STATUS = PROJECT_ROOT / "tmp" / "update-result.json"


def available():
    release = SOURCE.latest_release("main")
    if release and release_version(release["tag"]) > release_version(f"v{__version__}"):
        return release
    return None


def prepare(root, release, workspace):
    commit = release["commit"]
    if (root / ".git").exists():
        plan = transaction.prepare_git(root, commit, PROTECTED, f"https://github.com/{REPOSITORY}.git")
        transaction.git(root, "merge-base", "--is-ancestor", "HEAD", commit)
        return plan
    if not (root / transaction.MARKER).is_file():
        raise ValueError("Download release.zip from GitHub Releases and extract it to a new folder first.")
    snapshot = SOURCE.release_snapshot(release, workspace)
    return transaction.prepare_archive(root, snapshot, commit, PROTECTED)


def restart_command():
    if os.name == "nt":
        return ["cmd.exe", "/d", "/c", "LaunchSizeToCut_WIN.bat"]
    launcher = "LaunchSizeToCut_MAC.command" if sys.platform == "darwin" else "LaunchSizeToCut_LINUX_UV.sh"
    return ["/bin/bash", launcher]


def install(release):
    STATUS.parent.mkdir(exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix="update-", dir=STATUS.parent))
    try:
        plan = prepare(PROJECT_ROOT, release, workspace)
        request = workspace / "request.json"
        request.write_text(json.dumps({"plan": plan, "pid": os.getpid(), "status": str(STATUS),
                                       "restart": restart_command()}), encoding="utf-8")
        helper = shutil.copyfile(transaction.__file__, workspace / "install.py")
        subprocess.Popen([sys.executable, "-B", str(helper), str(request)], cwd=workspace,
                         start_new_session=os.name != "nt", stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    except Exception:
        shutil.rmtree(workspace, ignore_errors=True)
        raise


class Task(QThread):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.operation()
        except Exception as error:
            self.error = error


class Busy(QDialog):
    def reject(self):
        # Do not destroy the worker while it owns a download or prepares a restart.
        pass


def working(parent, message, operation):
    dialog = Busy(parent)
    dialog.setWindowTitle("Software update")
    QVBoxLayout(dialog).addWidget(QLabel(message))
    task = Task(operation)
    task.finished.connect(dialog.accept)
    QTimer.singleShot(0, task.start)
    dialog.exec()
    task.wait()
    dialog.deleteLater()
    if task.error:
        raise task.error
    return task.result


def check_updates(parent):
    try:
        release = working(parent, "Checking GitHub Releases…", available)
        if not release:
            QMessageBox.information(parent, "Software update", f"No newer release found. Installed v{__version__}.")
            return
        prompt = f"Install {release['tag']} and restart? Save your card as a preset before continuing."
        if (PROJECT_ROOT / ".git").exists():
            prompt += "\n\nThis checkout will switch to the release commit in detached HEAD mode."
        if QMessageBox.question(parent, "Update Size to Cut", prompt,
                                defaultButton=QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            working(parent, "Preparing and verifying the update…", lambda: install(release))
            QApplication.quit()
    except Exception as error:
        QMessageBox.warning(parent, "Update unavailable", str(error))


def show_result(parent):
    if STATUS.is_file():
        try:
            outcome = json.loads(STATUS.read_text(encoding="utf-8"))
            STATUS.unlink()
            if outcome["success"]:
                QMessageBox.information(parent, "Software update", f"Installed v{__version__}.")
            else:
                QMessageBox.warning(parent, "Update failed", outcome["message"] +
                                    "\nRecovery files: " + outcome["recovery"])
        except (OSError, ValueError, KeyError, TypeError) as error:
            QMessageBox.warning(parent, "Cannot read update result", str(error))
