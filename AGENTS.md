# Size to Cut agent instructions

Size to Cut is a PySide6 desktop app, a GUI to craft Cricut templates for various projects. It
runs locally on macOS, Windows and Linux; nothing is delivered to devices or stores. Read
[docs/development.md](docs/development.md) before building or testing.

## Build and test through the Manager

- Build and test only through the Build Deployment Manager,
  `~/GIT/build-deployment-manager/.venv/bin/build-manager` (project ID
  `io.github.ispaure.sizetocut`): `build-manager start --project io.github.ispaure.sizetocut
  --preset "<preset>"` (presets live in the Manager, not in this repository), or
  `build-manager run <plan>` without `--output`, so runs land in `tmp/build-manager/runs/`
  where History and storage cleanup find them. If you pass `--output`, keep it under
  `tmp/build-manager/runs/`. From an agent session, launch it as
  `env -u CLAUDE_CODE_MESSAGING_TOKEN PYTHONDONTWRITEBYTECODE=1 …`, and don't commit while a run
  of this project is going.
- Run `build-manager check-project --project io.github.ispaure.sizetocut --strict` after editing
  `build-project.json`. A file the app, its tests or a step newly needs must be in
  `commands.source`, or in `commands.excluded` if captures leave it out on purpose;
  `tests/test_project.py` fails otherwise.
- Pass `-B` (or set `PYTHONDONTWRITEBYTECODE=1`) when you run Python here. `src/launch.py` puts
  bytecode in the per-user folder; never leave a `__pycache__/` in the checkout.
- Tests that need Git skip in a Manager capture with the message in `tests/support.py`; the
  test route's `expected_skips` lists it. Don't add other skips: the route fails on them.

## Layout

- App code is in `src/size_to_cut/`, its entry script `src/launch.py`. What Manager steps call is
  in `manager/`, the tests and their runner in `tests/`, docs in `docs/`, submodules in `vendor/`
  (commonUtils is `vendor/commonUtils`).
- Inputs supplied on this machine go in the ignored `local/` (none yet). Everything temporary
  goes in the ignored `tmp/`: ad-hoc evidence in a fresh `tmp/evidence/<id>/`, throwaway files in
  `tmp/scratch/`. Point tool caches there too (`ruff --cache-dir tmp/cache/ruff`).
- Add nothing else at the root. A new root entry goes in `ROOT_ENTRIES` in
  `tests/test_project.py` and the README's Layout table.
- No device lists, signing teams, keys or tokens in the repository, not even ignored: they live
  in the Manager's settings and the keychain.

## commonUtils

- `vendor/commonUtils` is the shared commonUtils library. Many projects vendor it and it names none
  of them. When you change it, keep this project, its game and every other consumer out
  of its code, comments, tests, fixtures, docs, commit messages and branch names: describe
  the behaviour instead, and keep this project's options, keys and wording here. Follow
  commonUtils' own `AGENTS.md`.
- Fix generic behaviour in commonUtils (small, tested commits), then move the submodule pin.
  When the app starts importing another commonUtils folder, add it to `commands.source` as
  `vendor/commonUtils/<folder>`, never the submodule root.
