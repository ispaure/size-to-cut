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
| `size_to_cut/window.py`, `gallery.py`, `style.py` | Editor, picker, form and painted icons. |
| `size_to_cut/cards.py` | Card dimensions, storage and catalogue loading. |
| `size_to_cut/motifs.py`, `geometry.py` | Template primitives and physical cut and score paths. |
| `size_to_cut/stock.py`, `sheets.py` | Preview colors, favorites and shared sheet packing. |
| `size_to_cut/letter.py` | Two R20 fronts, sheet presets, one center cut, shared insert batches and assembly steps. |
| `size_to_cut/stencil.py`, `sampler.py` | Built-in vector capitals, paper bridges and the test coupon. |
| `size_to_cut/details.py` | Per-design complex variants, bridges, ornaments and stitch patterns. |
| `size_to_cut/paper.py` | Check the paper left after cutting each panel. |
| `size_to_cut/preview.py`, `foil.py`, `export.py`, `guide.py` | Projected panels, cut layout, SVG, CSV and offline guides. |
| `size_to_cut/updates.py` | On-demand update check, verified staging and launcher restart. |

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
  per-user folder, `smoke-user/`, beside the capture instead of yours. It lives in the run's
  workspace, so `command_storage`'s limits alone let the Manager's storage maintenance remove
  old run workspaces.
- `commands.source` is what captures hold (`build-project.json` too, since the tests read it); `commands.excluded` is what they leave out on purpose.
  Only the commonUtils folders the app, launchers and tests use are captured.
- There is no `journey`: nothing is delivered. `layout.upstream` is empty: every folder is the
  project's own.

`tests/run_tests.py` runs a test folder with the Manager's `reporting.run_suite` and writes the
JUnit and JSON reports the Manager reads. `manager/manager_helpers.py` is the Manager's
documented bootstrap that finds those helpers: the running Manager's inside a run, else
`../build-deployment-manager`. Use the Manager for every test run.

| Test module | Checks |
| --- | --- |
| `test_app.py` | Offscreen editor, gallery scrolling, thumbnail reuse and screen scaling, launcher smoke and per-user bytecode. |
| `test_preview.py` | Projected inside and outside corners for tucked and taped inserts. |
| `test_stock.py` | Sheet fit, insert counts, favorites, legacy presets and batch exports. |
| `test_letter.py` | Inline card tabs, sheet preset round-trips and SVG comparisons, exact Letter bounds, fold marks, scoring, four inserts and mixed papers. |
| `test_stencil.py` | Letter centers, clearance, Basic Cut paths and the scrap test. |
| `test_variants.py` | Variant coverage, cut separation, connected paper, backing coverage, presets and SVGs. |
| `test_paper.py` | Disconnected paper, slits and optional borders on the smallest designs. |
| `test_cards.py` | Cut spacing, sizes, moving hinges, SVG operations, stencil inserts and preset storage. |
| `test_release.py` | Update controls, version ordering, ZIP contents, bad assets and an isolated upgrade. |
| `test_environment.py` | The per-user folder on each system; `commonUtils` is the vendored copy. |
| `test_launchers.py` | `launch_config.ini` against the shared launchers; the wrappers; CRLF in the `.bat`; `bash -n`. |
| `test_project.py` | The descriptor; no undefined names in any Python file (`step_names`); `run_suite`'s skip policy; and, in a checkout only, the root's entries, the submodule and `source_coverage`. |

## Card templates

Add a unique ID to a collection in `templates/cards/` (registered in `cards.COLLECTIONS`) with a title, level, two palette names
and a list of closed apertures on a 100 × 100 grid. See `motifs.shape` for the vocabulary.
A path uses space-separated absolute M, L, C or Q commands. A ring rotates its shapes around
(50, 50) or an explicit center. Use `["rotate", degrees, x, y, ...shapes]` to turn
a group once clockwise about (x, y), keeping the apertures separate.
A mirror reflects across a vertical axis and a row repeats
at fixed offsets. Stitch designs use a grid of strings with `#` marking each opening.

Add a matching key in `complex.json`. Each entry can supply its own `shapes`, a
`stitch` style for the original grid, or `cuts` (open polylines of x, y pairs).
Each polyline leaves a strip of white paper across the original opening. Use
`mirror` for vertical symmetry or `turn` with a count and center to repeat it.
The `add`, `crown` and `scene` fields add individual accents, radial ornaments and
surrounding scenery where there is clearance. Keep the Simple version unchanged.

For **Easy to weed**, use broad shapes and keep the opening count at seven or fewer
in Simple and fifteen or fewer in Complex. The default R20 test checks that every
opening has room for a 4 mm circle somewhere inside, so even a curved scrap has
a spot to lift. This check excludes optional lettering and borders.

Separate all contours to leave paper bridges. The editor uniformly fits each design
and reserves space for stencil lettering. Tests check separation and insert clearance.
Use `Card.window_height` and `Card.window_top` to position all artwork, lettering,
borders and slots together above the actual insert. Use `Card.height` for the sheet
outline and folds. Export checks backing coverage and tests each cut panel for connected paper at 10 pixels/mm with a simulated
0.30 mm cut width. It ignores raster specks up to 0.05 mm². This cannot predict tearing. Trial-cut
new motifs on the intended cardstock, especially at small scales.

## Release a ZIP

The Manager presets on this Mac are **Test**, **Package** and **Verify Release**. On another
Mac, use step 4 above to save each preset with its matching operation name. The release host
uses the macOS project interpreter. No signing or device configuration is required.

1. Update the version in `src/size_to_cut/__init__.py` and `pyproject.toml`, refresh `uv.lock`,
   commit and check that the working tree and pinned submodule are clean.
2. Run these commands in order. Stop on any failure.

   ```sh
   BM=~/GIT/build-deployment-manager/.venv/bin/build-manager
   run_manager() { env -u CLAUDE_CODE_MESSAGING_TOKEN PYTHONDONTWRITEBYTECODE=1 "$BM" "$@" --project io.github.ispaure.sizetocut; }
   run_manager check-project --strict
   run_manager start --preset Test
   run_manager start --preset Package
   ```

   The Package step takes the runtime files from the Manager capture, verifies the checkout,
   creates a single-root ZIP with a commit and SHA-256 file manifest, then smoke-tests an
   extracted copy. The run's `artifacts/index.json` maps
   `release.zip` to its retained filename, currently `release-zip-0.zip`.
3. Publish the tested commit and a new stable tag (`vX.Y.Z`) to GitHub. Create a release
   for the tag with **release.zip** attached. For example with the GitHub CLI, set
   `TAG` to the new tag and `RUN` to the Package run directory, then run

   ```sh
   git tag "$TAG"
   git push --atomic origin main "$TAG"
   mkdir -p tmp/scratch
   cp "$RUN/artifacts/release-zip-0.zip" tmp/scratch/release.zip
   gh release create "$TAG" tmp/scratch/release.zip --verify-tag --generate-notes
   run_manager start --preset "Verify Release"
   ```

   Verification downloads the public asset with the updater, checks GitHub's SHA-256 and
   the embedded manifest against HEAD, and runs the platform launcher with `--smoke` in a
   temporary installation. Never replace a published tag to correct a release.

## Not covered yet

- The Windows and Linux launchers have only been checked statically (CRLF, `bash -n`, the same
  structure as the other apps' launchers), not run on those systems.
- Physical cut quality depends on blade, material and scale. No project license has been chosen yet.
