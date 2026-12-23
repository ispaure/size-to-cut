"""build-project.json, build-tests.json and the checkout's layout, with the Manager's own helpers."""

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import support
from manager import manager_helpers

manager_helpers.load()
from build_manager import command_project, reporting, step_names  # noqa: E402  (found by the bootstrap)

ROOT = support.PROJECT_ROOT
PROJECT = json.loads((ROOT / "build-project.json").read_text(encoding="utf-8"))
TESTS = json.loads((ROOT / "build-tests.json").read_text(encoding="utf-8"))
SOURCE = PROJECT["commands"]["source"]
# Everything a checkout may hold at its root (docs/development.md#layout). Add an entry here and to
# the README's Layout table together.
ROOT_ENTRIES = {
    ".gitattributes", ".gitignore", ".gitmodules", ".python-version",
    "AGENTS.md", "README.md", "build-project.json", "build-tests.json",
    "pyproject.toml", "uv.lock", "launch_config.ini",
    "LaunchSizeToCut_MAC.command", "LaunchSizeToCut_WIN.bat", "LaunchSizeToCut_LINUX_UV.sh",
    "docs", "manager", "src", "templates", "tests", "vendor",
}
PYTHON_FOLDERS = ("src", "manager", "tests")


def captured(path):
    return any(path == entry or path.startswith(entry + "/") for entry in SOURCE)


class DescriptorTests(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(PROJECT["project_id"], "io.github.ispaure.sizetocut")
        self.assertEqual(PROJECT["name"], "Size to Cut")
        self.assertEqual(PROJECT["buildkit_api"], manager_helpers.MINIMUM)

    def test_local_only(self):
        for key in ("journey", "apple_signing", "android"):
            with self.subTest(key):
                self.assertNotIn(key, PROJECT)
        self.assertEqual(PROJECT["layout"], {"upstream": []})

    def test_results_and_evidence_stay_in_tmp(self):
        self.assertEqual(PROJECT["results"], "tmp/build-manager/runs")
        self.assertEqual(PROJECT["test_evidence"], ["tmp/evidence"])

    def test_captured_paths_exist_and_never_hold_git(self):
        for path in SOURCE:
            with self.subTest(path):
                self.assertTrue((ROOT / path).exists())
                self.assertNotIn(".git", path.split("/"))
                self.assertNotIn(path, {"vendor", "vendor/commonUtils"}, "a submodule root holds .git")

    def test_what_the_app_and_its_tests_run_is_captured(self):
        # build-project.json is never captured unless listed: these tests read it.
        for path in ("build-project.json", "build-tests.json", "src/launch.py", "src/size_to_cut", "templates/cards/christmas.json", "tests/run_tests.py", "manager/manager_helpers.py",
                     "launch_config.ini", "pyproject.toml", "uv.lock", ".python-version",
                     "vendor/commonUtils/__init__.py", "vendor/commonUtils/launchers/LaunchPythonProject_MAC.command"):
            with self.subTest(path):
                self.assertTrue(captured(path))

    def test_operations_run_the_project_interpreter_without_bytecode(self):
        for name, steps in PROJECT["commands"]["operations"].items():
            for step in steps:
                with self.subTest(name):
                    self.assertEqual(step["argv"][:2], ["{project}/.venv/bin/python", "-B"])
                    self.assertTrue(captured(step["argv"][2]), step["argv"][2])
                    self.assertEqual(step["environment"]["PYTHONDONTWRITEBYTECODE"], "1")

    def test_run_smoke_keeps_the_per_user_folder_in_its_workspace(self):
        (step,) = PROJECT["commands"]["operations"]["Run Smoke"]
        self.assertEqual(step["argv"][2:], ["src/launch.py", "--smoke"])
        folder = step["environment"]["SIZETOCUT_USER_FOLDER"]
        self.assertEqual(folder, "{source}/../smoke-user", "never the person's real folder")
        self.assertEqual(PROJECT["command_storage"]["generated"], {"Run Smoke": ["smoke-user"]})

    def test_test_route(self):
        route = PROJECT["test_route"]
        self.assertEqual(route["runner"], ["-B", "tests/run_tests.py", "{directory}"])
        self.assertTrue(captured(route["runner"][1]))
        self.assertEqual(route["interpreters"]["project"], {"darwin": "{project}/.venv/bin/python",
                                                           "linux": "{project}/.venv/bin/python",
                                                           "win32": "{project}/.venv/Scripts/python.exe"})
        self.assertEqual(route["environment"]["QT_QPA_PLATFORM"], "offscreen")
        self.assertEqual(route["environment"]["PYTHONDONTWRITEBYTECODE"], "1")
        self.assertEqual(route["skipped_tests"], "fail")
        self.assertTrue(any(re.fullmatch(skip, support.NOT_A_CHECKOUT) for skip in route["expected_skips"]))

    def test_suites_match_build_tests(self):
        suites = {suite["id"]: suite for suite in TESTS["suites"]}
        group = PROJECT["test_route"]["group"]
        for declared in PROJECT["test_suites"]:
            with self.subTest(declared["id"]):
                suite = suites[declared["id"]]
                self.assertIn(group, suite["groups"])
                self.assertIn(declared["id"], suite["groups"], "a selectable suite lists its own ID")
                self.assertTrue((ROOT / suite["directory"]).is_dir())
                self.assertIn(suite["interpreter"], PROJECT["test_route"]["interpreters"])


class NoUndefinedNamesTests(unittest.TestCase):
    """The Manager's check-project check, run on every Python file here, not only step scripts."""

    def test_the_check_finds_a_misspelled_name(self):
        source = "def build(kind, output):\n    return f'build-info-{knd}.json'\n"
        self.assertEqual([name for _, _, name in step_names.undefined_names(source, "<source>")], ["knd"])

    def test_project_python_reads_only_defined_names(self):
        files = sorted(path for folder in PYTHON_FOLDERS for path in (ROOT / folder).rglob("*.py")
                       if "__pycache__" not in path.parts)
        self.assertIn(ROOT / "src" / "launch.py", files)
        for path in files:
            with self.subTest(path.relative_to(ROOT).as_posix()):
                self.assertEqual(step_names.undefined_names(path.read_text(encoding="utf-8"), path.name), [])


class SuiteRunnerTests(unittest.TestCase):
    """The Manager's run_suite, which tests/run_tests.py uses, fails a suite with skips on request."""

    @staticmethod
    def run_case(case, fail_on_skip):
        class Case(unittest.TestCase):
            def test_case(self):
                case(self)

        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Case)
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "junit.xml"
            with open(Path(folder) / "log", "w") as log, mock.patch("sys.stderr", log):
                result = reporting.run_suite(suite, report, "probe", fail_on_skip=fail_on_skip)
            result["junit"] = report.read_text(encoding="utf-8")
        return result

    def test_a_skip_fails_with_fail_on_skip(self):
        result = self.run_case(lambda case: case.skipTest("no tool"), fail_on_skip=True)
        self.assertEqual((result["status"], result["skipped"]), ("failed", 1))
        self.assertIn("no tool", result["junit"])

    def test_a_skip_passes_without_it(self):
        result = self.run_case(lambda case: case.skipTest("no tool"), fail_on_skip=False)
        self.assertEqual(result["status"], "passed")

    def test_a_pass_passes_with_fail_on_skip(self):
        result = self.run_case(lambda case: None, fail_on_skip=True)
        self.assertEqual((result["status"], result["tests_run"]), ("passed", 1))


class CheckoutTests(unittest.TestCase):
    """What only a Git checkout can tell. A Manager capture skips these (test_route.expected_skips)."""

    def setUp(self):
        self.checkout = support.git_checkout()
        if self.checkout is None:
            self.skipTest(support.NOT_A_CHECKOUT)

    def test_the_root_holds_only_expected_entries(self):
        listed = subprocess.run(["git", "ls-files", "-z"], cwd=self.checkout, capture_output=True, check=True,
                                timeout=60).stdout.decode("utf-8").split("\0")
        entries = {path.split("/", 1)[0] for path in listed if path}
        self.assertEqual(entries - ROOT_ENTRIES, set(), "add it to ROOT_ENTRIES and the README's Layout table")
        self.assertEqual(ROOT_ENTRIES - entries, set(), "listed but not tracked")

    def test_commonutils_is_the_only_submodule(self):
        listed = subprocess.run(["git", "ls-files", "--stage"], cwd=self.checkout, capture_output=True, text=True,
                                check=True, timeout=60).stdout.splitlines()
        links = [line.split("\t", 1)[1] for line in listed if line.startswith("160000 ")]
        self.assertEqual(links, ["vendor/commonUtils"])

    def test_every_tracked_file_is_captured_or_excluded(self):
        # The same answer as `build-manager check-project --strict`, submodule files included.
        coverage = command_project.source_coverage(self.checkout, PROJECT)
        self.assertIsNotNone(coverage)
        self.assertGreater(coverage["tracked"], 0)
        self.assertEqual(coverage["uncovered"], [], "add them to commands.source or commands.excluded")

    def test_gitattributes_keeps_batch_files_crlf(self):
        # Git's own .git* files never reach a capture.
        rules = (self.checkout / ".gitattributes").read_text(encoding="utf-8").splitlines()
        self.assertIn("*.bat text eol=crlf", rules)
        listed = subprocess.run(["git", "ls-files", "--eol", "LaunchSizeToCut_WIN.bat"], cwd=self.checkout,
                                capture_output=True, text=True, check=True, timeout=60).stdout
        self.assertIn("attr/text eol=crlf", listed)

    def test_ignore_rules(self):
        rules = (self.checkout / ".gitignore").read_text(encoding="utf-8").splitlines()
        for rule in ("/tmp/", "/local/", ".venv/", "__pycache__/", ".DS_Store"):
            with self.subTest(rule):
                self.assertIn(rule, rules)


if __name__ == "__main__":
    unittest.main()
