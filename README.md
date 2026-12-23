# Size to Cut

Make Christmas cards from flat cardstock and a contrasting insert. Browse 24 designs by difficulty,
edit the colors and greeting, then drag the slider to see a single fold or a two-stage tri-fold.
The app runs locally on macOS, Windows and Linux.

## Get started

Download [release.zip](https://github.com/ispaure/size-to-cut/releases/latest/download/release.zip)
and extract the entire **SizeToCut** folder somewhere writable. Use the named asset because GitHub's
automatic source archives omit commonUtils. The first launch needs internet access for Python and Qt.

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

## Make your first card

1. Choose **Simple → Evergreen**, White card and Pine insert. Use **Corner slots** to hold the
   backing without glue. Clear the front greeting to skip pen work. Clear the recipient and
   message to skip the printed panel.
2. Choose a finished size and the actual flat sheet. Start with R20 on a 12 × 12 inch sheet.
   **Cut layout** shows the outside of the blank and the separate backing pieces. The editor
   reserves a quarter inch per edge and allows rotating the blank. Some tri-fold cards need
   the long mat. The templates use flat stock on a regular mat, even for the
   [standard Cricut card sizes](https://help.cricut.com/hc/en-us/articles/360009373414-Which-mats-can-I-use-with-my-Cricut-machine).
3. **Save preset** stores the complete design in `presets.json` in your per-user folder.
   Recall it from **Presets**. **Export files** creates a new folder without overwriting earlier
   exports. Each includes assembly instructions and a materials CSV for shopping or planning.
4. Upload **cut-only.svg** for a blade-only cut and crease by hand, or **card.svg** for scoring
   and pen work. Use one of these files. Check the physical size against Instructions.txt.
   **Change blue fold lines to Score or delete them and crease by hand.** Set any greeting to
   **Pen** for outlined lettering or delete it. Leave the windows, perimeter and slots on
   **Basic Cut**. [Attach the card layers](https://help.cricut.com/hc/en-us/articles/360009380514-How-to-use-Attach-in-Design-Space)
   before Make. Upload each insert SVG separately. Test fine details on scrap.
5. Turn over the blank and slip the insert corners through the slots or use tape. Print the
   optional **message.pdf** at actual size on Letter paper (A4 if selected), trim and glue to
   the uncut panel. For a tri-fold, tuck the short star panel in first.

## Updates

Save your work, then use **••• → Check for updates**. The app checks public stable GitHub releases
on request. Confirm to install and restart. ZIP installations verify the download checksum and
file manifest and refuse to replace edited files. Keep the hidden `.app-install.json` in place.
A clean Git checkout can switch to the tagged commit in detached HEAD mode. Use Git directly
if you want to stay on a development branch. Presets live outside the installation.

## Develop and test

Clone with `git clone --recurse-submodules https://github.com/ispaure/size-to-cut.git`.
For development, install [Build Deployment Manager](https://github.com/ispaure/build-deployment-manager)
beside the checkout. See [development and release instructions](https://github.com/ispaure/size-to-cut/blob/main/docs/development.md).
The ZIP contains only the files needed to run the app.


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
| `templates/cards/` | Christmas designs with color suggestions, difficulty and cut shapes. |
| `manager/` | What Build Manager steps and the test runner call; `manager_helpers.py` finds the Manager's build helpers. |
| `tests/` | The tests and their runner, `run_tests.py`, which the Manager's Test operation calls. |
| `docs/` | [The development notes](https://github.com/ispaure/size-to-cut/blob/main/docs/development.md). |
| `vendor/` | commonUtils (`vendor/commonUtils/`, a pinned submodule): the shared launchers, and the library the app imports as `commonUtils`. |
| `local/` | Ignored, this machine's own inputs. Nothing goes there yet. |
| `tmp/` | Ignored, safe to delete: Manager runs, evidence, caches and scratch. |

At the root: the launchers (`LaunchSizeToCut_*`, `launch_config.ini`), the uv project
(`pyproject.toml`, `uv.lock`, `.python-version`), and `build-project.json` and
`build-tests.json`, which the Build Manager reads.
