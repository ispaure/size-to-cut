"""The preview and the cutting files share the same outlines."""
from dataclasses import dataclass
from functools import lru_cache
import textwrap

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QPainterPath, QTransform

from .cards import Card, INSET
from .motifs import motif


def fit(path, box):
    bounds = path.boundingRect()
    if bounds.isEmpty():
        return QPainterPath()
    scale = min(box.width()/bounds.width(), box.height()/bounds.height())
    center = box.center()
    return (QTransform().translate(center.x(), center.y()).scale(scale, scale)
            .translate(-bounds.center().x(), -bounds.center().y()).map(path))


def lettering(text, box, italic=False):
    font = QFont()
    font.setFamilies(["Baskerville", "Georgia", "DejaVu Serif", "Times New Roman"])
    font.setStyleHint(QFont.StyleHint.Serif)
    font.setPixelSize(120)
    font.setItalic(italic)
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.WindingFill)
    for index, line in enumerate(text.splitlines()):
        row = QPainterPath()
        row.addText(QPointF(), font, line)
        path.addPath(row.translated(-row.boundingRect().center().x(), 160*index))
    return fit(path, box)


def inside(card):
    w, h = card.width, card.height
    text = QPainterPath()
    if card.name.strip():
        text.addPath(lettering(card.name, QRectF(.12*w, .26*h, .76*w, .074*h), True))
    if card.message.strip():
        lines = [part for line in card.message.splitlines()
                 for part in textwrap.wrap(line, width=32) or [""]]
        height = min(.38, .064 * len(lines)) * h
        text.addPath(lettering("\n".join(lines), QRectF(.13*w, .55*h-height/2, .74*w, height)))
    return text


def slots(width, height):
    path = QPainterPath()
    for x, dx in ((0, 1), (width, -1)):
        for y, dy in ((0, 1), (height, -1)):
            path.moveTo(x + 3*dx, y + 13*dy)
            path.lineTo(x + 13*dx, y + 3*dy)
    return path


@dataclass
class Panel:
    width: float
    art: QPainterPath
    pen: QPainterPath
    slits: QPainterPath


def panel(card, flap=False):
    w, h = card.flap if flap else card.width, card.height
    greeting = "" if flap else card.greeting.strip()
    side = min(.81*w, (.61 if greeting else .80)*h) * card.scale/100
    center = .425*h if greeting else .5*h
    art = fit(motif("north" if flap else card.design),
              QRectF((w-side)/2, center-side/2, side, side))
    pen = lettering(greeting, QRectF(.10*w, .775*h, .80*w, .089*h))
    return Panel(w, art, pen, slots(w, h) if card.slots else QPainterPath())


class Pattern:
    def __init__(self, card: Card):
        self.card = card
        self.front = panel(card)
        self.extra = panel(card, True) if card.trifold else None
        self.inside = inside(card)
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
