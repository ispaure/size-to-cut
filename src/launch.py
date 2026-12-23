"""Entry script the launchers run (launch_config.ini: ``launch_file = src/launch``).

    python src/launch.py            open the app
    python src/launch.py --smoke    build the main window offscreen and exit 0
"""

import sys

# Keep compiled bytecode out of the checkout: the Build Manager refuses source captures that
# contain __pycache__. Nothing is written until the prefix, in the per-user folder, is set.
write_bytecode, sys.dont_write_bytecode = not sys.dont_write_bytecode, True
from size_to_cut import environment  # noqa: E402  (src/, this script's folder, is on sys.path)

sys.pycache_prefix = str(environment.prepare() / "pycache")
sys.dont_write_bytecode = not write_bytecode

from size_to_cut.app import main  # noqa: E402  (needs the prepared import path)

if __name__ == "__main__":
    raise SystemExit(main())
