"""Where the checkout, its vendored libraries and the per-user folder are.

The per-user folder holds this app's own files (settings, caches, the launcher's bytecode):

- macOS: ``~/Library/Application Support/SizeToCut``
- Windows: ``%APPDATA%\\SizeToCut``
- Linux: ``${XDG_CONFIG_HOME:-~/.config}/size-to-cut``

``SIZETOCUT_USER_FOLDER`` replaces it, for tests.
"""

import os
import sys
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[1]  # src/
PROJECT_ROOT = SOURCE_ROOT.parent
VENDOR_ROOT = PROJECT_ROOT / "vendor"  # vendor/commonUtils imports as ``commonUtils``
USER_FOLDER_ENVIRONMENT = "SIZETOCUT_USER_FOLDER"


def prepare_imports():
    """Make ``import commonUtils`` work. Idempotent."""
    if not (VENDOR_ROOT / "commonUtils" / "__init__.py").is_file():
        raise SystemExit("commonUtils is missing from vendor/commonUtils. Run:\n"
                         "  git submodule update --init --recursive")
    if str(VENDOR_ROOT) not in sys.path:
        sys.path.append(str(VENDOR_ROOT))


def user_folder():
    """This app's per-user folder (not created)."""
    configured = os.environ.get(USER_FOLDER_ENVIRONMENT, "").strip()
    if configured:
        return Path(configured)
    prepare_imports()
    from commonUtils.runtime.platform import get_os_path

    home = Path.home()
    linux_base = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    if not linux_base.is_absolute():  # the XDG spec ignores relative values
        linux_base = home / ".config"
    return get_os_path(
        path_win=Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming") / "SizeToCut",
        path_mac=home / "Library" / "Application Support" / "SizeToCut",
        path_linux=linux_base / "size-to-cut",
    )


def prepare():
    """Import path, per-user folder, and commonUtils' storage inside it. Returns the folder."""
    prepare_imports()
    folder = user_folder()
    folder.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("COMMONUTILS_STORAGE_ROOT", str(folder.resolve()))
    return folder
