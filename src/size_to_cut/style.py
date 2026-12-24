"""Small painted icons and the Christmas workspace palette."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

from commonUtils.ui.appearance.icons import painted_icon

from .motifs import line_art

GREEN = "#166451"
STYLE = """
QWidget {color:#213b35; font-size:13px;}
QDialog, QMenu {background:#ffffff;}
QMenu::item:selected {background:#d7ece3;}
QWidget#root, QWidget#side, QWidget#tools, QWidget#top, QScrollArea, QListView { background:#ffffff; }
QSplitter::handle:horizontal {background:#e2e6e1; border:2px solid white;}
QSplitter::handle:horizontal:hover, QSplitter::handle:horizontal:pressed {background:#368369; border-color:#d6ebe2;}
QWidget#board {background:#edece6; border-left:1px solid #dedfd9; border-right:1px solid #dedfd9;}
QLabel { background:transparent; border:0; }
QLabel#brand {font-weight:700; font-size:18px;}
QLabel#heading {font-weight:650; font-size:17px;}
QLabel#title {font-weight:650; font-size:21px;}
QLabel#muted {color:#60726d; font-size:12px;}
QLabel#caption {font-size:12px; font-weight:550;}
QLabel#section {font-weight:650; font-size:14px;}
QFrame#divider {background:#e3e7e4; border:0;}
QPushButton, QComboBox, QLineEdit, QPlainTextEdit {
  border:1px solid #d6dfda; border-radius:7px; background:white; padding:6px 9px; min-height:19px;
  selection-background-color:#1d6a57; selection-color:white;
}
QComboBox {padding-right:20px;}
QComboBox::drop-down {border:0; width:24px;}
QComboBox QAbstractItemView {background:white; color:#183e35; selection-background-color:#d7ece3; selection-color:#153d32;}
QPushButton {font-weight:550; padding:7px 12px;}
QPushButton:hover, QComboBox:hover {background:#f1f6f2; border-color:#9ab6aa;}
QPushButton:pressed, QPushButton:checked {background:#e0efe9; color:#0d5c49; border-color:#77a99a;}
QPushButton#primary {background:#15604e; color:white; border-color:#15604e; padding:8px 16px;}
QPushButton#primary:hover {background:#0c4d3d;}
QPushButton#primary:disabled {background:#839e95; border-color:#839e95;}
QPushButton#text {background:transparent; color:#126451; border:0; padding:4px;}
QPushButton#text:hover {background:#deebe3;}
QPushButton#text:disabled {color:#668079;}
QPushButton#switch {color:#586863; border:0; background:transparent; padding:5px 11px;}
QPushButton#switch:checked {color:#124c40; background:white; border:1px solid #d8ddd7;}
QWidget#switches {background:#e1e3dd; border-radius:9px;}
QWidget#shared {background:#eef4f0; border-radius:10px;}
QPushButton#cardTab {min-height:56px; padding:0; border:1px solid #d2d9d5; border-radius:9px;}
QPushButton#cardTab:checked {background:#e5f2ec; border:2px solid #166451;}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QPushButton:focus {border-color:#238167;}
QListView {border:0; outline:0;}
QScrollBar:vertical {width:7px; background:transparent;}
QScrollBar::handle:vertical {border-radius:3px; background:#c1cec7; min-height:28px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QSlider::groove:horizontal {height:5px; background:#cbd5ce; border-radius:2px;}
QSlider::sub-page:horizontal {background:#247260; border-radius:2px;}
QSlider::handle:horizontal {background:white; border:2px solid #176352; margin:-6px 0; width:13px; border-radius:8px;}
"""


class Icon:
    def __init__(self, key):
        self.key = key

    def paint(self, p, rect, mode, state):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(rect.width()/24, rect.height()/24)
        p.setPen(QPen(QColor("white" if self.key == "export" else GREEN), 1.8,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        if self.key == "logo":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(GREEN))
            p.drawRoundedRect(QRectF(0, 0, 24, 24), 6, 6)
            p.fillPath(line_art("M 12 3 L 17 11 L 15 11 L 20 18 L 13 18 L 13 21 L 11 21 L 11 18 L 4 18 L 9 11 L 7 11"), QColor("#fffaf0"))
            p.fillPath(line_art("M 12 3 L 17 11 L 15 11 L 20 18 L 12 18"), QColor("#94c8aa"))
        elif self.key == "search":
            p.drawEllipse(QPointF(10, 10), 6.5, 6.5)
            p.drawLine(15, 15, 21, 21)
        else:
            lines = {
                "export": [[(12,3),(12,15)],[(7,10),(12,15),(17,10)],[(4,15),(4,20),(20,20),(20,15)]],
                "save": [[(5,3),(19,3),(19,21),(12,16),(5,21),(5,3)]],
                "library": [[(3,7),(3,4),(10,4),(13,7),(21,7),(21,20),(3,20),(3,7),(13,7)]],
            }
            for vertices in lines[self.key]:
                path = QPainterPath(QPointF(*vertices[0]))
                for point in vertices[1:]:
                    path.lineTo(*point)
                p.drawPath(path)


def icon(name):
    return painted_icon(Icon, name)
