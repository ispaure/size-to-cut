"""Run a test folder and write JUnit and JSON reports. The Build Manager's test route calls this.

    python -B tests/run_tests.py tests [--suite ID] [--junit FILE] [--json FILE] [--fail-on-skip]

The Manager's ``reporting.run_suite`` runs the tests and writes the JUnit report. Under the
Manager the test route's ``expected_skips`` decide which skips pass. ``--fail-on-skip`` fails
on any skip, for a run in a checkout, where nothing should skip.
"""

import argparse
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    parser.add_argument("--suite", default="sizetocut")
    parser.add_argument("--junit")
    parser.add_argument("--json")
    parser.add_argument("--fail-on-skip", action="store_true")
    options = parser.parse_args(argv)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    # Bytecode outside the source tree: the Build Manager refuses captures that contain __pycache__.
    sys.pycache_prefix = os.environ.get("PYTHONPYCACHEPREFIX") or str(
        Path(tempfile.gettempdir()) / "size-to-cut-pycache")
    if str(PROJECT_ROOT) not in sys.path:  # tests and manager
        sys.path.insert(0, str(PROJECT_ROOT))
    from tests import support  # noqa: F401  (src/ and vendor/ on the import path: our commonUtils)
    from manager import manager_helpers

    manager_helpers.load()
    from build_manager import reporting

    directory = Path(options.directory)
    if not directory.is_absolute():
        directory = (Path.cwd() / directory).resolve()
    suite = unittest.TestLoader().discover(str(directory), pattern="test*.py", top_level_dir=str(PROJECT_ROOT))
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as scratch:
        report = options.junit or str(Path(scratch) / "junit.xml")
        result = reporting.run_suite(suite, report, options.suite, fail_on_skip=options.fail_on_skip)
    if options.json:
        Path(options.json).parent.mkdir(parents=True, exist_ok=True)
        Path(options.json).write_text(json.dumps({
            "schema": 1, "suite": options.suite, "passed": result["status"] == "passed",
            "duration": round(time.perf_counter() - start, 3), **result,
        }, indent=1), encoding="utf-8")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
