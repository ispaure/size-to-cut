"""The three launchers and launch_config.ini agree with the shared commonUtils launchers."""

import configparser
import os
import shutil
import subprocess
import sys
import unittest

from tests import support

ROOT = support.PROJECT_ROOT
CONFIG = ROOT / "launch_config.ini"
# Root wrapper -> the shared launcher it calls, and where its personal overrides live.
LAUNCHERS = {
    "LaunchSizeToCut_MAC.command": ("LaunchPythonProject_MAC.command",
                                    "Library/Application Support/SizeToCut/configuration/launch_config.ini"),
    "LaunchSizeToCut_LINUX_UV.sh": ("LaunchPythonProject_LINUX_UV.sh",
                                    "/size-to-cut/configuration/launch_config.ini"),
    "LaunchSizeToCut_WIN.bat": ("LaunchPythonProject_WIN.bat",
                                "\\SizeToCut\\configuration\\launch_config.ini"),
}
SHELL_LAUNCHERS = ("LaunchSizeToCut_MAC.command", "LaunchSizeToCut_LINUX_UV.sh")


def launch_values():
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(CONFIG, encoding="utf-8")
    return dict(parser["Launch"])


class LaunchConfigTests(unittest.TestCase):
    def setUp(self):
        self.values = launch_values()
        self.source = ROOT / self.values["source_dir"]

    def test_the_shared_launchers_exist(self):
        launchers = ROOT / self.values["commonutils_root"] / "launchers"
        for shared, _ in LAUNCHERS.values():
            with self.subTest(shared):
                self.assertTrue((launchers / shared).is_file(), launchers / shared)

    def test_source_dir_is_the_root_and_holds_the_uv_project(self):
        self.assertEqual(self.values["source_dir"], ".")
        for name in ("pyproject.toml", "uv.lock", ".python-version"):
            with self.subTest(name):
                self.assertTrue((self.source / name).is_file())

    def test_launch_file_exists_without_py(self):
        launch_file = self.values["launch_file"]
        self.assertFalse(launch_file.endswith(".py"), "the shared launchers add .py themselves")
        self.assertEqual(launch_file, "src/launch")
        self.assertTrue((self.source / f"{launch_file}.py").is_file())

    def test_paths_are_relative_and_stay_inside(self):
        for key in ("commonutils_root", "source_dir", "launch_file"):
            value = self.values[key]
            with self.subTest(key):
                self.assertFalse(value.startswith(("/", "\\")) or value[1:2] == ":", value)
                self.assertNotIn("..", value.replace("\\", "/").split("/"))

    def test_no_pause_by_default(self):
        self.assertEqual(self.values["pause_after_completed"], "false")


class WrapperTests(unittest.TestCase):
    def test_each_wrapper_calls_its_shared_launcher_with_its_arguments(self):
        for wrapper, (shared, personal) in LAUNCHERS.items():
            text = (ROOT / wrapper).read_text(encoding="utf-8")
            with self.subTest(wrapper):
                self.assertIn("launch_config.ini", text)
                self.assertIn(f"\\launchers\\{shared}" if wrapper.endswith(".bat") else f"/launchers/{shared}", text)
                self.assertIn(personal, text)
                self.assertIn(" %*" if wrapper.endswith(".bat") else ' "$@"', text, "forwards --smoke and the like")

    def test_batch_file_is_crlf(self):
        data = (ROOT / "LaunchSizeToCut_WIN.bat").read_bytes()
        self.assertTrue(data.startswith(b"@echo off\r\n"))
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), "a line ends in LF alone")
        self.assertTrue(data.endswith(b"\r\n"))
        # .gitattributes keeps it so in every checkout: tests.test_project.CheckoutTests.

    def test_shell_launchers_are_lf(self):
        for wrapper in SHELL_LAUNCHERS:
            with self.subTest(wrapper):
                self.assertNotIn(b"\r", (ROOT / wrapper).read_bytes())

    @unittest.skipIf(sys.platform == "win32", "Windows has no executable bit")
    def test_shell_launchers_are_executable(self):
        for wrapper in SHELL_LAUNCHERS:
            with self.subTest(wrapper):
                self.assertTrue(os.access(ROOT / wrapper, os.X_OK))

    @unittest.skipIf(shutil.which("bash") is None, "bash is not installed")
    def test_shell_launchers_parse(self):
        for wrapper in SHELL_LAUNCHERS:
            with self.subTest(wrapper):
                done = subprocess.run(["bash", "-n", str(ROOT / wrapper)], capture_output=True, text=True, timeout=60)
                self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
