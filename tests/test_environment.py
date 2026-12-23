"""The per-user folder, per OS, and the import path for the vendored commonUtils."""

import os
import unittest
from pathlib import Path
from unittest import mock

from tests import support
from size_to_cut import environment

import commonUtils
from commonUtils.runtime import platform as cu_platform


class UserFolderTests(unittest.TestCase):
    def folder(self, system, **variables):
        values = {"HOME": "/home/someone", "USERPROFILE": "/home/someone", **variables}
        values = {key: value for key, value in values.items() if value is not None}
        cleared = {key: "" for key in ("SIZETOCUT_USER_FOLDER", "APPDATA", "XDG_CONFIG_HOME") if key not in values}
        with mock.patch.dict(os.environ, {**cleared, **values}), \
                mock.patch.object(cu_platform, "get_os", return_value=system):
            return environment.user_folder()

    def test_macos(self):
        self.assertEqual(self.folder(cu_platform.OS.MAC),
                         Path("/home/someone/Library/Application Support/SizeToCut"))

    def test_windows(self):
        self.assertEqual(self.folder(cu_platform.OS.WIN, APPDATA="/roaming"), Path("/roaming/SizeToCut"))
        self.assertEqual(self.folder(cu_platform.OS.WIN), Path("/home/someone/AppData/Roaming/SizeToCut"))

    def test_linux(self):
        self.assertEqual(self.folder(cu_platform.OS.LINUX, XDG_CONFIG_HOME="/xdg"), Path("/xdg/size-to-cut"))
        self.assertEqual(self.folder(cu_platform.OS.LINUX), Path("/home/someone/.config/size-to-cut"))
        self.assertEqual(self.folder(cu_platform.OS.LINUX, XDG_CONFIG_HOME="relative"),
                         Path("/home/someone/.config/size-to-cut"))

    def test_override_for_tests(self):
        self.assertEqual(self.folder(cu_platform.OS.MAC, SIZETOCUT_USER_FOLDER="/elsewhere"), Path("/elsewhere"))

    def test_tests_never_use_the_real_folder(self):
        self.assertTrue(os.environ["SIZETOCUT_USER_FOLDER"])
        self.assertEqual(environment.user_folder(), Path(os.environ["SIZETOCUT_USER_FOLDER"]))

    def test_commonutils_storage_goes_inside_it(self):
        self.assertEqual(Path(os.environ["COMMONUTILS_STORAGE_ROOT"]), environment.user_folder().resolve())


class ImportPathTests(unittest.TestCase):
    def test_commonutils_is_the_vendored_copy(self):
        self.assertEqual(Path(commonUtils.__file__).resolve().parent,
                         (support.PROJECT_ROOT / "vendor" / "commonUtils").resolve())


if __name__ == "__main__":
    unittest.main()
