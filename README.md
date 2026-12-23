# Size to Cut

GUI to craft Cricut templates for various projects.

> **Requires [Build Deployment Manager](https://github.com/ispaure/build-deployment-manager)**, checked out next to this repository as `../build-deployment-manager`. Building, testing and delivering run through it, and the build scripts use its shared tools and helpers.
>
> **`local/`:** nothing: the build needs no local files.

A PySide6 desktop app for macOS, Windows and Linux. It runs locally from a checkout; there is
no package, device or store delivery yet. For now it opens a placeholder window. Setup and how
the pieces fit together: [docs/development.md](docs/development.md).

## Run it

```sh
git clone --recurse-submodules https://github.com/ispaure/size-to-cut.git
```

Then run the launcher for your system from the checkout's root:

| System | Launcher |
| --- | --- |
| macOS | `./LaunchSizeToCut_MAC.command` (or double-click it in Finder) |
| Windows | `LaunchSizeToCut_WIN.bat` (or double-click it in Explorer) |
| Linux | `bash LaunchSizeToCut_LINUX_UV.sh` |

Each one reads `launch_config.ini` and hands it to commonUtils' shared launcher, which
installs uv if needed, then Python 3.12.2 and the locked dependencies into `.venv`, and runs
`src/launch.py`. Arguments are passed on: `--smoke` builds the main window offscreen and
exits 0, a quick check that the app starts.

The app keeps its own files in a per-user folder: `~/Library/Application Support/SizeToCut`
on macOS, `%APPDATA%\SizeToCut` on Windows and `${XDG_CONFIG_HOME:-~/.config}/size-to-cut` on
Linux. Personal launcher overrides go in `configuration/launch_config.ini` inside it.

## Test it

Tests run through the Build Manager's **Test** operation, from its app or its CLI:

```sh
build-manager start --project io.github.ispaure.sizetocut --preset Test
```

**Run Smoke** runs `src/launch.py --smoke` with the project's `.venv`. Run a launcher once
first: it creates `.venv`, which both operations use.

## Layout

| Folder | Contents |
| --- | --- |
| `src/` | The app: its package `size_to_cut/` and `launch.py`, the script the launchers run. |
| `manager/` | What Build Manager steps and the test runner call; `manager_helpers.py` finds the Manager's build helpers. |
| `tests/` | The tests and their runner, `run_tests.py`, which the Manager's Test operation calls. |
| `docs/` | [The development notes](docs/development.md). |
| `vendor/` | commonUtils (`vendor/commonUtils/`, a pinned submodule): the shared launchers, and the library the app imports as `commonUtils`. |
| `local/` | Ignored, this machine's own inputs. Nothing goes there yet. |
| `tmp/` | Ignored, safe to delete: Manager runs, evidence, caches and scratch. |

At the root: the launchers (`LaunchSizeToCut_*`, `launch_config.ini`), the uv project
(`pyproject.toml`, `uv.lock`, `.python-version`), and `build-project.json` and
`build-tests.json`, which the Build Manager reads.
