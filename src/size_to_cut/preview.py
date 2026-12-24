"""Perspective projection of hinged, rigid paper panels and the flat cutting layout."""
from math import ceil, cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPen,
                           QPolygonF, QTransform)
from PySide6.QtWidgets import QWidget

from .cards import Card, FOIL, LETTER, STOCK_SIZES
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


SHADOW_PIXELS_PER_MM = 3


def cut_shadow(painter, art):
    painter.save()
    painter.setClipPath(art)
    painter.strokePath(art.translated(.18, .28), QPen(QColor(0, 0, 0, 45), .54))
    painter.restore()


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
    resolution = SHADOW_PIXELS_PER_MM
    if painter.deviceTransform().m22() > resolution:
        # Clip only the soft inner shadow at 3 px/mm. Both paper and foil
        # outlines are still painted as vectors at the full display scale.
        shadow = QImage(ceil(rect.width()*resolution), ceil(rect.height()*resolution),
                        QImage.Format.Format_ARGB32_Premultiplied)
        shadow.fill(Qt.GlobalColor.transparent)
        with QPainter(shadow) as brush:
            brush.setRenderHint(QPainter.RenderHint.Antialiasing)
            brush.scale(resolution, resolution)
            cut_shadow(brush, leaf.art)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(QRectF(0, 0, shadow.width()/resolution, shadow.height()/resolution), shadow)
        painter.restore()
    else:
        cut_shadow(painter, leaf.art)
    painter.strokePath(leaf.slits, QPen(QColor(50, 45, 32, 130), .22))
    if card.slots:
        tips = insert_path(leaf.width, card, False).subtracted(insert_path(leaf.width, card, True))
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


def draw_shadow(p, panels, bounds):
    # Only the diffuse shadow needs a soft edge. Composite its translucent
    # strokes at one pixel per mm, then scale once beneath the sharp artwork.
    area = bounds.adjusted(-6, -6, 6, 6).translated(1.3, 2.4)
    shadow = QImage(ceil(area.width()), ceil(area.height()), QImage.Format.Format_ARGB32_Premultiplied)
    shadow.fill(Qt.GlobalColor.transparent)
    with QPainter(shadow) as brush:
        brush.setRenderHint(QPainter.RenderHint.Antialiasing)
        brush.translate(6 - bounds.left(), 6 - bounds.top())
        for n in range(1, 12):
            brush.setPen(QPen(QColor(0, 0, 0, 4), n*.85, Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            for _, _, points in panels:
                brush.drawPolygon(points)
    p.drawImage(area.topLeft(), shadow)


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
    draw_shadow(p, panels, bounds)
    for key, width, points in panels:
        matrix = QTransform()
        if not QTransform.quadToQuad(quad(width, card.height), points, matrix):
            continue
        p.save()
        p.setTransform(matrix, True)
        rect = QRectF(0, 0, width, card.height)
        if key == "base":
            surface(p, rect, card.paper, .96)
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
                inset = insert_path(width, card, card.slots)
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
    draw_pages(p, area, list(sheets(design, preview=True)))


def draw_pages(p, area, pages):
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
            else:
                if filled:
                    p.fillPath(path, QColor(color))
                p.strokePath(path, QPen(QColor("#354c49"), .75/scale))
        p.strokePath(page.slits, QPen(QColor("#354c49"), .75/scale))
        p.restore()


class PairPreview(QWidget):
    """Both fronts in their final positions on the full, unfolded sheet."""
    halfSelected = Signal(int)

    def __init__(self):
        super().__init__()
        self.job = None
        self.backing = False
        self.active = 0
        self.lighting = [(50, 70, 0)] * 2
        self.setMinimumSize(230, 195)
        self.setAccessibleName("Letter sheet preview")

    def sheet_rect(self):
        width, height = STOCK_SIZES[LETTER]
        scale = min((self.width()-18)/width, (self.height()-18)/height)
        return QRectF((self.width()-width*scale)/2, (self.height()-height*scale)/2,
                      width*scale, height*scale)

    def mousePressEvent(self, event):
        if (not self.backing and event.button() == Qt.MouseButton.LeftButton
                and self.sheet_rect().contains(event.position())):
            self.halfSelected.emit(int(event.position().y() >= self.height()/2))
            return
        super().mousePressEvent(event)

    def paintEvent(self, event):
        if self.job is None:
            return
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            area = QRectF(self.rect()).adjusted(8, 8, -8, -8)
            if self.backing:
                draw_pages(p, area, self.job.inserts())
                return
            width, height = STOCK_SIZES[LETTER]
            rect = self.sheet_rect()
            scale = rect.width()/width
            p.translate(rect.topLeft())
            p.scale(scale, scale)
            p.fillRect(QRectF(1.5, 2, width, height), QColor(0, 0, 0, 18))
            p.fillRect(QRectF(0, 0, width, height), QColor("white"))
            for i, card in enumerate(self.job.cards):
                p.save()
                p.translate(card.width, i*card.height)
                light, grain, _ = self.lighting[i]
                cover(p, pattern(card).front, card, light=light/100, grain=grain/100)
                p.restore()
            p.setPen(QPen(QColor("#166451"), 3/scale))
            p.drawLine(QPointF(-3/scale, self.active*height/2),
                       QPointF(-3/scale, (self.active+1)*height/2))
            p.setPen(QPen(QColor("#3485df"), 1.5/scale, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(width/2, 0), QPointF(width/2, height))
            p.setPen(QPen(QColor("#c35732"), 1.8/scale))
            p.drawLine(QPointF(0, height/2), QPointF(width, height/2))
        finally:
            p.end()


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
