"""Start the Qt application. ``src/launch.py`` prepares the import path first."""

import argparse
import os
import sys

from . import APP_ID, APP_NAME, __version__


def create_application(argv=()):
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([sys.argv[0] if sys.argv else APP_NAME, *argv])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("ispaure")
    app.setDesktopFileName(APP_ID)
    return app


def smoke():
    """Build the main window offscreen, show it once and close it. Returns 0 when it worked."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = create_application()
    from .window import MainWindow

    window = MainWindow()
    window.show()
    app.processEvents()
    ok = window.isVisible() and window.windowTitle() == APP_NAME
    window.close()
    print(f"{APP_NAME} {__version__}: smoke {'passed' if ok else 'failed'}")
    return 0 if ok else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="launch.py", description=f"{APP_NAME} {__version__}")
    parser.add_argument("--smoke", action="store_true",
                        help="build the main window offscreen and exit (0 when it worked)")
    options, qt_arguments = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    if options.smoke:
        return smoke()
    app = create_application(qt_arguments)
    from .window import MainWindow

    window = MainWindow()
    window.show()
    from .updates import show_result
    show_result(window)
    return app.exec()
