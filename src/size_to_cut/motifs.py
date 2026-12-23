"""Christmas cut patterns. Each shape is a closed aperture in a 100-unit square."""
from functools import lru_cache
from math import cos, pi, sin

from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath, QTransform

from .cards import DESIGNS


def polygon(points):
    path = QPainterPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.closeSubpath()
    return path


def star(x, y, radius, points=4, inner=.32):
    return polygon([(x + sin(i*pi/points) * radius * (inner if i % 2 else 1),
                     y - cos(i*pi/points) * radius * (inner if i % 2 else 1))
                    for i in range(2*points)])


def tree(x, y, h, width):
    half = [(0, 0), (.31, .35), (.16, .32), (.41, .61), (.23, .57),
            (.5, .87), (.08, .84), (.08, 1)]
    return polygon([(x + width * a, y + h * b)
                    for a, b in half + [(-a, b) for a, b in reversed(half[1:])]])


def line_art(commands):
    """Absolute M, L, Q and C commands with an implicit close."""
    tokens = iter(commands.split())
    path = QPainterPath()
    for op in tokens:
        method, count = {"M": (path.moveTo, 2), "L": (path.lineTo, 2),
                         "Q": (path.quadTo, 4), "C": (path.cubicTo, 6)}[op]
        method(*[float(next(tokens)) for _ in range(count)])
    path.closeSubpath()
    return path


def shape(kind, *args):
    if kind == "path":
        return line_art(*args)
    if kind == "tree":
        return tree(*args)
    if kind == "star":
        return star(*args)
    if kind == "box":
        path = QPainterPath()
        path.addRect(*args)
        return path
    if kind == "oval":
        x, y, rx, ry, *angle = args
        path = QPainterPath()
        path.addEllipse(QPointF(), rx, ry)
        return QTransform().translate(x, y).rotate(angle[0] if angle else 0).map(path)
    if kind == "moon":
        x, y, r = args
        path = line_art("M 0 -10 C -16 -10 -12 15 5 8 Q -7 6 0 -10")
        return QTransform().translate(x, y).scale(r/10, r/10).map(path)
    raise ValueError(f"Unknown shape {kind}")


@lru_cache(maxsize=None)
def contours(key):
    paths = []
    for kind, *args in DESIGNS[key]["shapes"]:
        if kind == "snow":
            for x, y, r in args:
                paths.append(shape("oval", x, y, r, r))
        elif kind == "ring":
            count, *elements = args
            for i in range(count):
                transform = QTransform().translate(50, 50).rotate(i*360/count).translate(-50, -50)
                paths.extend(transform.map(shape(*element)) for element in elements)
        else:
            paths.append(shape(kind, *args))
    return paths


@lru_cache(maxsize=None)
def motif(key):
    path = QPainterPath()
    for contour in contours(key):
        path.addPath(contour)
    return path
