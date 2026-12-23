"""Preview a textured foil sheet using a reflection lookup and paper-space grain."""
from functools import lru_cache
from math import cos, pi, sin
from random import Random

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QTransform


@lru_cache(maxsize=2)
def slopes(seed):
    """A repeatable relief map at several scales, from fine pits to broad ripples."""
    rng = Random(seed)
    tile = QImage(384, 384, QImage.Format.Format_Grayscale8)
    painter = QPainter(tile)
    try:
        for width, height, weight in ((20, 24, 1.), (60, 72, .64), (160, 192, .53), (384, 384, .36)):
            samples = rng.randbytes(width*height)
            layer = QImage(samples, width, height, width, QImage.Format.Format_Grayscale8)
            painter.setOpacity(weight)
            painter.drawImage(0, 0, layer.scaled(tile.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                                 Qt.TransformationMode.SmoothTransformation))
    finally:
        painter.end()
    return tile


def reflections(color, shade, phase, span):
    """Soft surrounding light, a bright strip and weaker reflections of nearby surfaces."""
    red, green, blue, _ = QColor(color).getRgb()
    table = []
    for i in range(256):
        x = (phase + (i/255 - .5)*span) % 1
        main = 1 / (1 + ((x-.48)/.091)**2)
        side = 1 / (1 + ((x-.14)/.064)**2)
        gain = shade * (.79 + .14*cos(4*pi*x) + .44*main + .33*side)
        gloss = .04*side + .16*main + .30 / (1 + ((x-.48)/.024)**2)
        channels = [round((1-gloss)*min(255, c*gain) + gloss*255) for c in (red, green, blue)]
        table.append(QColor(*channels).rgb())
    return table


@lru_cache(maxsize=4)
def foil_finish(width, height, color, shade, angle, light, grain):
    """Shift where each dimple reflects light, keeping the dimples fixed on the paper."""
    w, h = round(width*8), round(height*8)
    field = QImage(w, h, QImage.Format.Format_Grayscale8)
    direction = .46 + .22*sin(angle)
    dx, dy = cos(direction), sin(direction)
    vector = QPointF(dx, dy) * (w*dx + h*dy)
    start = (QPointF(w, h) - vector) / 2
    ramp = QLinearGradient(start, start + vector)
    ramp.setColorAt(0, Qt.GlobalColor.black)
    ramp.setColorAt(1, Qt.GlobalColor.white)
    # Project two independent components of the grain onto the light direction.
    # Blend in reverse order to preserve their relative weights.
    strength = grain * .34
    split = .5 + .36*sin(2*angle + (light-.5)*pi)
    y = strength * split
    painter = QPainter(field)
    try:
        painter.fillRect(field.rect(), ramp)
        if strength:
            painter.setOpacity((strength-y)/(1-y))
            painter.fillRect(field.rect(), QBrush(slopes(0)))
            painter.setOpacity(y)
            painter.fillRect(field.rect(), QBrush(slopes(1)))
    finally:
        painter.end()

    # The gray field indexes the light reflected toward the eye. Convert once in
    # Qt instead of running a Python loop per pixel on every slider movement.
    phase = .48 + (light-.5)*.87 + angle/pi
    indexed = QImage(field.constBits(), w, h, field.bytesPerLine(), QImage.Format.Format_Indexed8)
    indexed.setColorTable(reflections(color, shade, phase, 1/(1-strength)))
    # Average the finest detail before perspective sampling to limit shimmer.
    texture = indexed.convertToFormat(QImage.Format.Format_RGB32).scaled(
        w*3//4, h*3//4, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    brush = QBrush(texture)
    brush.setTransform(QTransform.fromScale(width/texture.width(), height/texture.height()))
    return brush
