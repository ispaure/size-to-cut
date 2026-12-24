"""Resizable design picker with scaled thumbnails using the actual cover geometry."""

from math import ceil

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QListView, QListWidget, QListWidgetItem, QStyledItemDelegate

from .cards import Card, LEVELS, SWATCHES, TEMPLATES
from .geometry import panel
from .preview import cover
from .style import GREEN
from .sampler import SAMPLE, coupon

ENTRIES = [SAMPLE, *TEMPLATES]

ROLE = Qt.ItemDataRole.UserRole


def sample(template, variant="Simple"):
    first, second = template["colors"]
    ink = next((color for color in (first, second) if color in ("Berry", "Pine", "Midnight", "Gold")), "Pine")
    return Card(design=template["id"], variant=variant, insert=SWATCHES[ink])


def thumbnail(item, variant, ratio):
    """Render the fixed-size front once, at the current screen's native resolution."""
    card = sample(item, variant)
    leaf = panel(card, thumbnail=True)
    scale = 96 / card.height
    image = QPixmap(ceil(81 * ratio), ceil(102 * ratio))
    image.setDevicePixelRatio(ratio)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate((81 - card.width * scale) / 2, 3)
        painter.scale(scale, scale)
        painter.fillRect(QRectF(2, 3, card.width, card.height), QColor(0, 0, 0, 24))
        cover(painter, leaf, card)
    count_pieces = variant == "Complex" or item["collection"] == "Easy to weed"
    detail = f"{leaf.openings} openings" if count_pieces else item["level"]
    return image, detail


class Tile(QStyledItemDelegate):
    def __init__(self, parent):
        super().__init__(parent)
        self.fronts = {}
        self.ratio = None
        self.next_row = 1
        self.prefetch = QTimer(self)
        self.prefetch.setInterval(16)
        self.prefetch.timeout.connect(self.prepare_next)

    def front(self, row, variant, ratio):
        # The fixed catalogue bounds this cache to two images per design. Drop
        # the previous resolution when the window moves between displays.
        if ratio != self.ratio:
            self.fronts.clear()
            self.ratio = ratio
        key = row, variant
        if key not in self.fronts:
            self.fronts[key] = thumbnail(ENTRIES[row], variant, ratio)
            self.next_row = row + 1
            self.prefetch.start()
        return self.fronts[key]

    def prepare_next(self):
        # Spread the cost of generating complex motifs over separate event
        # turns. A jump down the list prioritizes the new location.
        gallery = self.parent()
        if gallery.isVisible():
            for row in range(self.next_row, len(ENTRIES)):
                if (row, gallery.variant) not in self.fronts and not gallery.isRowHidden(row):
                    self.front(row, gallery.variant, self.ratio)
                    return
        self.prefetch.stop()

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
            image, detail = self.front(index.row(), self.parent().variant, p.device().devicePixelRatioF())
            p.drawPixmap(20, 12, image)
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
        self.setAccessibleName("Card designs")
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setMovement(QListView.Movement.Static)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setGridSize(QSize(121, 168))
        self.setItemDelegate(Tile(self))
        for template in ENTRIES:
            item = QListWidgetItem(template["title"], self)
            item.setSizeHint(self.gridSize())
            item.setData(ROLE, template["id"])
            item.setToolTip(template["level"] + " · " + template["title"])
        self.setCurrentRow(1)

    def paintEvent(self, event):
        # An opaque viewport lets Qt move existing pixels and repaint only the
        # strip exposed by scrolling, even with a styled parent widget.
        with QPainter(self.viewport()) as painter:
            painter.fillRect(event.rect(), Qt.GlobalColor.white)
        super().paintEvent(event)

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
