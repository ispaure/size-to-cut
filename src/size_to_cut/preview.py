"""Perspective projection of hinged, rigid paper panels and the flat cutting layout."""
from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPen,
                           QPolygonF, QTransform)
from PySide6.QtWidgets import QWidget

from .cards import Card, FOIL, INSET, STOCK_SIZES
from .sheets import sheets
from .foil import foil_finish
from .geometry import insert_path, pattern


def paper_gradient(rect, color, shade):
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    for stop, light in ((0, 1.04), (.55, 1), (1, .94)):
        gradient.setColorAt(stop, QColor(color).darker(round(100/(shade*light))))
    return gradient


def surface(painter, rect, color, shade=1.):
    painter.setPen(QPen(QColor(46, 39, 25, 52), .22))
    painter.setBrush(paper_gradient(rect, color, shade))
    painter.drawRect(rect)


def cover(painter, leaf, card, shade=1., angle=0., light=.5, grain=.7):
    rect = QRectF(0, 0, leaf.width, card.height)
    surface(painter, rect, card.paper, shade)
    # Recess the backing slightly below the cut paper.
    painter.fillPath(leaf.art.translated(0, .24), QColor(255, 255, 255, 155))
    if card.insert_stock == FOIL:
        ink = foil_finish(leaf.width, card.height, card.insert, shade, angle, light, grain)
    else:
        ink = QColor(card.insert).darker(round(100/shade))
    painter.fillPath(leaf.art, ink)
    painter.save()
    painter.setClipPath(leaf.art)
    painter.strokePath(leaf.art.translated(.18, .28), QPen(QColor(0, 0, 0, 45), .54))
    painter.restore()
    painter.strokePath(leaf.pen, QPen(QColor(card.insert), .4))
    painter.strokePath(leaf.slits, QPen(QColor(50, 45, 32, 130), .22))
    if card.slots:
        tips = insert_path(leaf.width, card.height, False).subtracted(insert_path(leaf.width, card.height, True))
        painter.fillPath(tips, ink)


def quad(width, height):
    return QPolygonF([QPointF(x, y) for x, y in ((0, 0), (width, 0), (width, height), (0, height))])


def angles(card, fraction):
    front = pi * min(1., fraction * (2 if card.trifold else 1))
    extra = pi * max(0., 2*fraction-1)
    return front, extra, .29 * (1-fraction*1.5)


def project(card, fraction):
    """Open the front, then the tucked leaf. Positive depth points at the viewer."""
    front, extra, yaw = angles(card, fraction)
    w, h = card.width, card.height
    elevation = .27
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


def draw_card(p, area, design, fraction, light=.5, white_reverse=False, grain=.7):
    card = design.card
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    panels = project(card, fraction)
    front, extra, yaw = angles(card, fraction)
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
            # Test the projected winding. A slanted top edge can still point
            # right when perspective has already brought the back into view.
            across, down = points[1]-points[0], points[3]-points[0]
            reverse = across.x()*down.y() < across.y()*down.x()
            hinge = front if key == "front" else -extra
            shade = .85 + .15 * abs(cos(hinge - yaw))
            # Include the small camera yaw change as the view follows the card.
            incidence = hinge + .29 - yaw
            if reverse == (key == "extra"):
                if reverse:
                    p.translate(width, 0)
                    p.scale(-1, 1)
                cover(p, leaf, card, shade, incidence, light, grain)
            else:
                surface(p, rect, card.paper, shade)
                inset = insert_path(width, card.height, card.slots)
                if card.insert_stock == FOIL and not white_reverse:
                    p.setBrush(foil_finish(width, card.height, card.insert, shade, -incidence, light, grain))
                else:
                    color = "#faf9f6" if card.insert_stock == FOIL else card.insert
                    p.setBrush(paper_gradient(inset.boundingRect(), color, shade))
                p.drawPath(inset)
                if card.slots:
                    p.strokePath(leaf.slits, QPen(QColor(50, 45, 32, 130), .22))
        p.restore()


def draw_layout(p, area, design):
    if not design.card.fits:
        p.setPen(QColor("#943928"))
        p.drawText(area, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, design.card.fit_error)
        return
    pages = list(sheets(design, preview=True))
    sizes = [STOCK_SIZES[page.sheet] for page in pages]
    width, height = map(max, zip(*sizes))
    # Keep all sheets at a common scale, including small square insert stock.
    choices = []
    for cols in range(1, len(pages)+1):
        rows = (len(pages)+cols-1)//cols
        dx, dy = area.width()/cols, area.height()/rows
        choices.append((min((dx-12)/width, (dy-32)/height), cols, dx, dy))
    scale, cols, dx, dy = max(choices)
    for i, page in enumerate(pages):
        w, h = sizes[i]
        x, y = area.left() + i%cols * dx, area.top() + i//cols * dy
        p.setPen(QColor("#425e56"))
        p.drawText(QRectF(x, y, dx, 24), Qt.AlignmentFlag.AlignCenter,
                   f"{page.filename}  × {page.repeats}")
        p.save()
        p.translate(x+(dx-w*scale)/2, y+12+(dy-h*scale)/2)
        p.scale(scale, scale)
        p.setPen(QPen(QColor("#b9bbb4"), 1/scale))
        p.setBrush(QColor("#dadbd5"))
        p.drawRect(QRectF(0, 0, w, h))
        p.translate((w-page.size[0])/2, (h-page.size[1])/2)
        for name, path, color, filled in page.layers:
            if name == "Fold-Score":
                p.strokePath(path, QPen(QColor("#3485df"), 1.5/scale, Qt.PenStyle.DashLine))
            elif name == "Greeting-Pen":
                p.strokePath(path, QPen(QColor("#bb4664"), .4))
            else:
                if filled:
                    p.fillPath(path, QColor(color))
                p.strokePath(path, QPen(QColor("#354c49"), .75/scale))
        p.restore()


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.card = Card()
        self.opening = 0
        self.light = .5
        self.grain = .7
        self.white_reverse = False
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
                draw_card(p, area, pattern(self.card), self.opening/100, self.light, self.white_reverse, self.grain)
        finally:
            p.end()
