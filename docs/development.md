# Developing Size to Cut

## Set up a Mac, PC or Linux machine

1. Clone with the submodule, beside the Build Manager:

   ```sh
   cd ~/GIT
   git clone --recurse-submodules https://github.com/ispaure/size-to-cut.git
   git clone https://github.com/ispaure/build-deployment-manager.git   # if it isn't there yet
   ```

   In an existing clone, run `git submodule update --init --recursive`.
2. Run the launcher once (`./LaunchSizeToCut_MAC.command --smoke` on macOS). It installs uv if
   needed, then Python 3.12.2 and `uv.lock` into `.venv` at the root, and exits after the
   offscreen check.
3. Register the checkout with the Manager and check it:

   ```sh
   BM=~/GIT/build-deployment-manager/.venv/bin/build-manager
   env -u CLAUDE_CODE_MESSAGING_TOKEN PYTHONDONTWRITEBYTECODE=1 "$BM" add ~/GIT/size-to-cut
   env -u CLAUDE_CODE_MESSAGING_TOKEN PYTHONDONTWRITEBYTECODE=1 "$BM" check-project --project io.github.ispaure.sizetocut --strict
   ```

4. Save a Test preset once (`{"operation": "Test", "platform": "host", "backend": "Local"}` in a
   file under `tmp/scratch/`, then `"$BM" save-preset Test --project io.github.ispaure.sizetocut
   --file <it>`), or pick **Test** in the Manager's app.

## How it fits together

### Launching

`LaunchSizeToCut_MAC.command`, `LaunchSizeToCut_WIN.bat` and `LaunchSizeToCut_LINUX_UV.sh` are
thin wrappers. Each reads `commonutils_root` from `launch_config.ini`, points
`COMMONUTILS_PERSONAL_CONFIG_FILE` at `configuration/launch_config.ini` in the per-user folder
(where personal overrides of the `[Launch]` keys go) and calls the matching shared launcher in
`vendor/commonUtils/launchers/`, passing its own arguments on. The shared launcher:

- changes to `source_dir` (`.`, the checkout's root, where `pyproject.toml`, `uv.lock` and
  `.python-version` are);
- installs uv 0.13.4 if no working uv is found, and Python 3.12.2 if uv finds none;
- runs `uv sync --locked --no-python-downloads` into `.venv` at the root;
- runs `launch_file` (`src/launch`, without `.py`) with `uv run`.

The Windows wrapper must keep CRLF line endings; `.gitattributes` enforces them. See commonUtils'
[launcher guide](../vendor/commonUtils/docs/development/reference/launchers/launchers.md).

### The app

`src/launch.py` sets the bytecode prefix to `pycache/` in the per-user folder before anything
else is imported, so the checkout never gets a `__pycache__/` (a Manager capture must not hold
one). `size_to_cut.environment.prepare()` puts `vendor/` on `sys.path`, so `import commonUtils`
finds the submodule, creates the per-user folder and points commonUtils' own storage
(`COMMONUTILS_STORAGE_ROOT`) inside it. Then `size_to_cut.app.main` starts Qt.

| Module | Role |
| --- | --- |
| `size_to_cut/__init__.py` | Name, Manager project ID and version. |
| `size_to_cut/environment.py` | Checkout paths, the import path and the per-user folder (`SIZETOCUT_USER_FOLDER` replaces it in tests). |
| `size_to_cut/app.py` | `main()`: the `QApplication`, the main window and `--smoke`. |
| `size_to_cut/window.py` | The main window, for now a placeholder. |

Dependencies are pinned in `pyproject.toml` (Python `==3.12.2`, `PySide6==6.12.0`, as the other
apps) and locked in `uv.lock`. After changing them, run `uv lock` and commit both files.

### Tests and the Manager

`build-project.json` makes this a Manager command project:

- `test_route` lets the Manager run the `build-tests.json` suite as the **Test** operation. It
  copies `commands.source` into a fresh capture under `tmp/build-manager/runs/`, then runs
  `tests/run_tests.py` with the project's `.venv` interpreter, offscreen Qt and no bytecode.
  `skipped_tests: fail` fails any skip except those in `expected_skips`: tests that need Git skip
  in a capture, which has no `.git`.
- **Run Smoke** runs `src/launch.py --smoke` with the same interpreter, with a throwaway
  per-user folder, `smoke-user/`, beside the capture instead of yours. `command_storage`
  declares that folder, so the Manager's storage maintenance removes old run workspaces.
- `commands.source` is what captures hold (`build-project.json` too, since the tests read it); `commands.excluded` is what they leave out on purpose.
  Only the commonUtils folders the app, launchers and tests use are captured.
- There is no `journey`: nothing is delivered. `layout.upstream` is empty: every folder is the
  project's own.

`tests/run_tests.py` runs a test folder with the Manager's `reporting.run_suite` and writes the
JUnit and JSON reports the Manager reads. `manager/manager_helpers.py` is the Manager's
documented bootstrap that finds those helpers: the running Manager's inside a run, else
`../build-deployment-manager`. Outside the Manager, in a checkout where nothing should skip:

```sh
.venv/bin/python -B tests/run_tests.py tests --fail-on-skip
```

| Test module | Checks |
| --- | --- |
| `test_app.py` | The main window offscreen; `src/launch.py --smoke` exits 0; bytecode goes to the per-user folder. |
| `test_environment.py` | The per-user folder on each system; `commonUtils` is the vendored copy. |
| `test_launchers.py` | `launch_config.ini` against the shared launchers; the wrappers; CRLF in the `.bat`; `bash -n`. |
| `test_project.py` | The descriptor; no undefined names in any Python file (`step_names`); `run_suite`'s skip policy; and, in a checkout only, the root's entries, the submodule and `source_coverage`. |

## Not covered yet

- The Windows and Linux launchers have only been checked statically (CRLF, `bash -n`, the same
  structure as the other apps' launchers), not run on those systems.
- There is no packaging or release operation, and no license has been chosen yet.
