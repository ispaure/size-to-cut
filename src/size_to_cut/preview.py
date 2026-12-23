"""Perspective projection of hinged, rigid paper panels and the flat cutting layout."""
from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPolygonF, QTransform)
from PySide6.QtWidgets import QWidget

from .cards import Card, INSET
from .geometry import pattern


def surface(painter, rect, color, shade=1.):
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    for stop, light in ((0, 1.04), (.55, 1), (1, .94)):
        gradient.setColorAt(stop, QColor(color).darker(round(100/(shade*light))))
    painter.setPen(QPen(QColor(46, 39, 25, 52), .22))
    painter.setBrush(gradient)
    painter.drawRect(rect)


def cover(painter, leaf, card, shade=1.):
    rect = QRectF(0, 0, leaf.width, card.height)
    surface(painter, rect, card.paper, shade)
    # Recess the backing slightly below the cut paper.
    painter.fillPath(leaf.art.translated(0, .24), QColor(255, 255, 255, 155))
    painter.fillPath(leaf.art, QColor(card.insert).darker(round(100/shade)))
    painter.save()
    painter.setClipPath(leaf.art)
    painter.strokePath(leaf.art.translated(.18, .28), QPen(QColor(0, 0, 0, 45), .54))
    painter.restore()
    painter.fillPath(leaf.pen, QColor(card.insert))
    painter.strokePath(leaf.slits, QPen(QColor(50, 45, 32, 130), .22))
    if card.slots:
        for x, dx in ((0, 1), (leaf.width, -1)):
            for y, dy in ((0, 1), (card.height, -1)):
                tip = QPainterPath()
                tip.moveTo(x+5*dx, y+5*dy)
                tip.lineTo(x+11*dx, y+5*dy)
                tip.lineTo(x+5*dx, y+11*dy)
                tip.closeSubpath()
                painter.fillPath(tip, QColor(card.insert))


def quad(width, height):
    return QPolygonF([QPointF(x, y) for x, y in ((0, 0), (width, 0), (width, height), (0, height))])


def project(card, fraction):
    """Open the front, then the tucked leaf. Positive depth points at the viewer."""
    w, h = card.width, card.height
    front = pi * min(1., fraction * (2 if card.trifold else 1))
    extra = pi * max(0., 2*fraction-1)
    yaw, elevation = .29 * (1-fraction*1.5), .27
    distance = 5*h

    def corners(origin, width, angle):
        result = QPolygonF()
        for corner in quad(width, h):
            x = origin + corner.x()*cos(angle) - w/2
            z = corner.x()*sin(angle)
            y = corner.y() - h/2
            depth = z*cos(yaw) - x*sin(yaw)
            k = distance / (distance - depth*cos(elevation) + y*sin(elevation))
            result.append(QPointF(k*(x*cos(yaw) + z*sin(yaw)),
                                  k*(y*cos(elevation) + depth*sin(elevation))))
        return result

    panels = [("base", w, corners(0, w, 0))]
    if card.trifold:
        panels.append(("extra", card.flap, corners(w, card.flap, pi-extra)))
    panels.append(("front", w, corners(0, w, front)))
    return panels


def draw_card(p, area, design, fraction):
    card = design.card
    panels = project(card, fraction)
    bounds = panels[0][2].boundingRect()
    for _, _, points in panels:
        bounds = bounds.united(points.boundingRect())
    scale = min(area.width()/bounds.width(), area.height()/bounds.height())
    p.translate(area.center())
    p.scale(scale, scale)
    p.translate(-bounds.center())
    p.setBrush(Qt.BrushStyle.NoBrush)
    for _, _, points in panels:
        for n in range(1, 12):
            p.setPen(QPen(QColor(0, 0, 0, 4), n*.85, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolygon(points.translated(1.3, 2.4))
    for key, width, points in panels:
        matrix = QTransform()
        if not QTransform.quadToQuad(quad(width, card.height), points, matrix):
            continue
        p.save()
        p.setTransform(matrix, True)
        rect = QRectF(0, 0, width, card.height)
        if key == "base":
            surface(p, rect, card.paper, .96)
            if not design.inside.isEmpty():
                surface(p, rect.adjusted(INSET, INSET, -INSET, -INSET), "#ffffff")
                p.fillPath(design.inside, QColor("#233531"))
        else:
            leaf = getattr(design, key)
            reverse = points[1].x() < points[0].x()
            shade = .85 + .15 * abs(cos(fraction*pi*(2 if card.trifold else 1)))
            if reverse == (key == "extra"):
                if reverse:
                    p.translate(width, 0)
                    p.scale(-1, 1)
                cover(p, leaf, card, shade)
            else:
                surface(p, rect, card.paper, shade)
                surface(p, rect.adjusted(INSET, INSET, -INSET, -INSET), card.insert, shade)
        p.restore()


def draw_layout(p, area, design):
    w, h = design.card.blank
    scale = min(area.width()/w, area.height()/(h*2+10))
    p.translate(area.center())
    p.scale(scale, scale)
    p.translate(-w/2, -h-5)
    p.fillPath(design.cut, QColor(design.card.paper))
    cut = QPen(QColor("#354c49"), .9/scale)
    p.strokePath(design.cut, cut)
    p.strokePath(design.slits, cut)
    p.fillPath(design.pen, QColor("#bb4664"))
    p.strokePath(design.score, QPen(QColor("#3485df"), 1.6/scale, Qt.PenStyle.DashLine))
    x = (w - sum(width for width, _ in design.inserts) - (len(design.inserts)-1)*8)/2
    for width, height in design.inserts:
        p.setPen(cut)
        p.setBrush(QColor(design.card.insert))
        p.drawRect(QRectF(x, h+10, width, height))
        x += width+8


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.card = Card()
        self.opening = 0
        self.flat = False
        self.setMinimumSize(230, 215)
        self.setAccessibleName("Christmas card preview")

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            area = QRectF(self.rect()).adjusted(35, 30, -35, -34)
            if self.flat:
                draw_layout(p, area, pattern(self.card))
            else:
                draw_card(p, area, pattern(self.card), self.opening/100)
        finally:
            p.end()
