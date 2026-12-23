"""Resizable design picker with scaled thumbnails using the actual cover geometry."""

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QListView, QListWidget, QListWidgetItem, QStyledItemDelegate

from .cards import Card, LEVELS, SWATCHES, TEMPLATES
from .geometry import pattern
from .preview import cover
from .style import GREEN
from .sampler import SAMPLE, coupon

ENTRIES = [SAMPLE, *TEMPLATES]

ROLE = Qt.ItemDataRole.UserRole


def sample(template, variant="Simple"):
    first, second = template["colors"]
    ink = next((color for color in (first, second) if color in ("Berry", "Pine", "Midnight", "Gold")), "Pine")
    return Card(design=template["id"], variant=variant, insert=SWATCHES[ink])


class Tile(QStyledItemDelegate):
    def paint(self, p, option, index):
        item = ENTRIES[index.row()]
        selected = index == self.parent().currentIndex()
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(option.rect.topLeft())
        p.setBrush(QColor("#e3eee7" if selected else "#f3f2ee"))
        p.setPen(QPen(QColor(GREEN), 2) if selected else Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(4, 4, 113, 118), 9, 9)
        p.save()
        detail = item["level"]
        if item is SAMPLE:
            p.translate(13, 35)
            p.fillPath(coupon(), QColor(GREEN))
        else:
            card = sample(item, self.parent().variant)
            scale = 96/card.height
            p.translate((121-card.width*scale)/2, 15)
            p.scale(scale, scale)
            p.fillRect(QRectF(2, 3, card.width, card.height), QColor(0, 0, 0, 24))
            design = pattern(card)
            cover(p, design.front, card)
            if card.variant == "Complex":
                detail = f"{design.openings} openings"
        p.restore()
        font = p.font()
        font.setPixelSize(12)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(GREEN if selected else "#213b35"))
        p.drawText(QRectF(1, 125, 119, 18), Qt.AlignmentFlag.AlignCenter, item["title"])
        font.setPixelSize(11)
        font.setBold(False)
        p.setFont(font)
        p.setPen(QColor("#60726d"))
        p.drawText(QRectF(1, 143, 119, 15), Qt.AlignmentFlag.AlignCenter, detail)
        p.restore()


class Gallery(QListWidget):
    def __init__(self):
        super().__init__()
        self.variant = "Simple"
        self.setAccessibleName("Christmas designs")
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setGridSize(QSize(121, 168))
        self.setItemDelegate(Tile(self))
        for template in ENTRIES:
            item = QListWidgetItem(template["title"], self)
            item.setSizeHint(self.gridSize())
            item.setData(ROLE, template["id"])
            item.setToolTip(template["level"] + " · " + template["title"])
        self.setCurrentRow(1)

    def filter(self, query, level, collection="All"):
        count = 0
        for i, template in enumerate(ENTRIES):
            keywords = " ".join((template["title"], template["id"], template["collection"], template.get("tags", "")))
            visible = (query.casefold().strip() in keywords.casefold()
                       and (level == 0 or template["level"] == LEVELS[level-1])
                       and collection in ("All", template["collection"]))
            self.setRowHidden(i, not visible)
            count += visible
        return count
