"""The main window."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMainWindow

from . import APP_NAME

PLACEHOLDER = ("Size to Cut will help you craft Cricut templates for your projects.\n"
               "Nothing to do here yet: the template tools come next.")


class MainWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(APP_NAME)
        self.resize(960, 640)
        placeholder = QLabel(PLACEHOLDER)
        placeholder.setObjectName("placeholder")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setWordWrap(True)
        self.setCentralWidget(placeholder)
