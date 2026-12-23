"""The preview and the cutting files share the same outlines."""
from dataclasses import dataclass
from functools import lru_cache
import textwrap

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QPainterPath, QPainterPathStroker, QTransform

from .cards import Card, INSET
from .motifs import contours, motif, shape, star


def fit(path, box):
    bounds = path.boundingRect()
    if bounds.isEmpty():
        return QPainterPath()
    scale = min(box.width()/bounds.width(), box.height()/bounds.height())
    center = box.center()
    return (QTransform().translate(center.x(), center.y()).scale(scale, scale)
            .translate(-bounds.center().x(), -bounds.center().y()).map(path))


def lettering(text, box, style="Classic"):
    font = QFont()
    if style == "Modern":
        font.setFamilies(["Avenir Next", "Segoe UI", "DejaVu Sans", "Arial"])
        font.setStyleHint(QFont.StyleHint.SansSerif)
    else:
        font.setFamilies(["Baskerville", "Georgia", "DejaVu Serif", "Times New Roman"])
        font.setStyleHint(QFont.StyleHint.Serif)
    font.setPixelSize(120)
    font.setItalic(style == "Italic")
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.WindingFill)
    for index, line in enumerate(text.splitlines()):
        row = QPainterPath()
        row.addText(QPointF(), font, line)
        path.addPath(row.translated(-row.boundingRect().center().x(), 160*index))
    return fit(path, box)


def inside(card, name):
    w, h = card.width, card.height
    text = QPainterPath()
    if card.handwrite:
        return text
    if name:
        text.addPath(lettering(name, QRectF(.12*w, .26*h, .76*w, .074*h), "Italic"))
    if card.message.strip():
        lines = [part for line in card.message.splitlines()
                 for part in textwrap.wrap(line, width=32) or [""]]
        height = min(.38, .064 * len(lines)) * h
        text.addPath(lettering("\n".join(lines), QRectF(.13*w, (.55 if name else .5)*h-height/2, .74*w, height), card.font))
    return text


SLOT_START, SLOT_END = 3, 13


@lru_cache(maxsize=48)
def insert_path(width, height, tucked):
    """Visible inside face. The rectangle stays whole when cut from the insert stock."""
    left, top, right, bottom = INSET, INSET, width-INSET, height-INSET
    # In local corner coordinates the slit lies on x+y = SLOT_START + SLOT_END.
    tip = SLOT_START + SLOT_END - 2*INSET if tucked else 0
    path = QPainterPath()
    path.moveTo(left+tip, top)
    for x, y in ((right-tip, top), (right, top+tip), (right, bottom-tip), (right-tip, bottom),
                 (left+tip, bottom), (left, bottom-tip), (left, top+tip)):
        path.lineTo(x, y)
    path.closeSubpath()
    return path


def slots(width, height):
    path = QPainterPath()
    for x, dx in ((0, 1), (width, -1)):
        for y, dy in ((0, 1), (height, -1)):
            path.moveTo(x + SLOT_START*dx, y + SLOT_END*dy)
            path.lineTo(x + SLOT_END*dx, y + SLOT_START*dy)
    return path


@lru_cache(maxsize=64)
def border_cuts(style, width, height):
    """Physical border dimensions keep small cards clear of the four corner slots."""
    if style == "No border":
        return ()
    holes = []
    for side, cross, vertical in ((width, height, False), (height, width, True)):
        count = round((side - 38) / (7 if style == "Stitched" else 11))
        for offset in (9, cross-9):
            for i in range(count+1):
                pos = 19 + (side-38)*i/count
                x, y = (offset, pos) if vertical else (pos, offset)
                if style == "Starlight":
                    hole = star(x, y, 3, 4, .43) if i % 2 == 0 else shape("oval", x, y, 1.1, 1.1)
                elif style == "Laurel":
                    angle = (32 if i % 2 else -32) + (90 if vertical else 0)
                    hole = shape("oval", x, y, 3.8, 1.3, angle)
                else:
                    hole = shape("oval", x, y, 2.3, .85, 90 if vertical else 0)
                holes.append(hole)
    return tuple(holes)


@lru_cache(maxsize=256)
def fine_detail(key, side):
    """Conservative advisory based on opening extents and 1 mm paper bridges."""
    ratio = side / max(motif(key).boundingRect().size().toTuple())
    stroke = QPainterPathStroker()
    stroke.setWidth(2 / ratio)
    paths = contours(key)
    for i, path in enumerate(paths):
        if min(path.boundingRect().size().toTuple()) * ratio < 1.5:
            return True
        border = stroke.createStroke(path)
        if any(border.intersects(other) for other in paths[:i]):
            return True
    return False


@dataclass
class Panel:
    width: float
    art: QPainterPath
    pen: QPainterPath
    slits: QPainterPath
    openings: int
    fine: bool


def panel(card, flap=False):
    w, h = card.flap if flap else card.width, card.height
    greeting = "" if flap else card.greeting.strip()
    margin = 14 if card.border != "No border" else 0
    span = min(.81*w, w-2*margin)
    side = min(span, (.61 if greeting else .80)*h, h-2*margin) * card.scale/100
    center = .425*h if greeting else .5*h
    key = card.flap_design if flap else card.design
    art = fit(motif(key),
              QRectF((w-side)/2, center-side/2, side, side))
    holes = border_cuts(card.border, w, h)
    for hole in holes:
        art.addPath(hole)
    left = max(.1*w, margin)
    pen = lettering(greeting, QRectF(left, .775*h, w-2*left, .089*h), card.font)
    return Panel(w, art, pen, slots(w, h) if card.slots else QPainterPath(),
                 len(contours(key)) + len(holes), fine_detail(key, side))


class Pattern:
    def __init__(self, card: Card):
        self.card = card
        self.front = panel(card)
        self.extra = panel(card, True) if card.trifold else None
        self.inside = inside(card, card.recipients[0])
        self.openings = self.front.openings + (self.extra.openings if self.extra else 0)
        self.fine = self.front.fine or bool(self.extra and self.extra.fine)
        self.cut = QPainterPath()
        self.cut.addRect(0, 0, *card.blank)
        self.slits = QPainterPath()
        self.score = QPainterPath()
        self.pen = self.front.pen.translated(card.folds[-1], 0)
        self.inserts = []
        for x, leaf in ((card.folds[-1], self.front), (0, self.extra)):
            if leaf:
                self.cut.addPath(leaf.art.translated(x, 0))
                self.slits.addPath(leaf.slits.translated(x, 0))
                self.inserts.append((leaf.width - 2*INSET, card.height - 2*INSET))
        for x in card.folds:
            self.score.moveTo(x, 0)
            self.score.lineTo(x, card.height)


@lru_cache(maxsize=32)
def pattern(card):
    return Pattern(card)
