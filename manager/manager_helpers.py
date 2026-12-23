"""Find the Manager's build helpers: the running Manager's, else the checkout beside this project."""
import importlib.util
import os
from pathlib import Path
import sys

MINIMUM = '1.0'  # The build helper API this project was written against.


def load():
    home = os.environ.get('BUILD_MANAGER_HOME', '').strip()
    if not home:
        checkout = next((folder for folder in Path(__file__).resolve().parents
                         if (folder / 'build-project.json').is_file()), None)
        if checkout is None:
            raise SystemExit('Run this from inside the project checkout, or set BUILD_MANAGER_HOME.')
        home = checkout.parent / 'build-deployment-manager'
    # src/ is the Manager's layout; Python/ is where checkouts before it kept the package.
    source = next((Path(home) / name for name in ('src', 'Python')
                   if (Path(home) / name / 'build_manager' / 'buildkit' / '__init__.py').is_file()),
                  Path(home) / 'src')
    if not (source / 'build_manager' / 'buildkit' / '__init__.py').is_file():
        raise SystemExit(f'The Manager build helpers are missing at {source}. Clone '
                         'build-deployment-manager beside this checkout, or set BUILD_MANAGER_HOME.')
    # A project with its own commonUtils keeps it; otherwise the Manager uses its pinned one.
    own = importlib.util.find_spec('commonUtils') is not None
    # Only this import reads the choice; commands this script starts must not inherit it.
    previous = os.environ.get('BUILD_MANAGER_DEPENDENCIES')
    os.environ['BUILD_MANAGER_DEPENDENCIES'] = previous or ('project' if own else 'manager')
    sys.path.insert(0, str(source))
    try:
        from build_manager import buildkit
    finally:
        sys.path.remove(str(source))  # The package is loaded; the project's own imports stay its own.
        if previous is None:
            os.environ.pop('BUILD_MANAGER_DEPENDENCIES', None)
    buildkit.require(MINIMUM)
    return buildkit
