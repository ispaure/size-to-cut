"""Preflight the paper left by a cut, without the colored insert or pen layers."""
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

# Allow for a little extra paper lost along either side of every cut. This is
# a geometric check, not a prediction of the blade kerf on a particular stock.
PIXELS_PER_MM = 10
CUT_WIDTH_MM = .3
RUN = re.compile(b"\xff+")


def connected(image):
    """Join overlapping horizontal paper runs on consecutive scanlines.

    A component that ends before merging into the rest of the paper is an
    island. Only edge contact counts, never a single diagonal pixel.
    """
    pixels = image.constBits()
    stride = image.bytesPerLine()
    previous = []
    parents = []
    areas = []

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for y in range(image.height()):
        current = []
        start = 0
        for match in RUN.finditer(pixels[y*stride:y*stride+image.width()]):
            left, right = match.span()
            while start < len(previous) and previous[start][1] <= left:
                start += 1
            label = None
            for j in range(start, len(previous)):
                x, _, group = previous[j]
                if x >= right:
                    break
                if label is None:
                    label = root(group)
                else:
                    parents[root(group)] = label
            if label is None:
                label = len(parents)
                parents.append(label)
                areas.append(0)
            areas[label] += right-left
            current.append((left, right, label))
        previous = current
    # A sharp concave tip can end in isolated subpixel specks on the raster
    # grid. The vector test separately rejects nested and intersecting paths.
    for i in range(len(parents)):
        if i != root(i):
            areas[root(i)] += areas[i]
    return sum(i == parent and areas[i] > 5 for i, parent in enumerate(parents)) == 1


def one_piece(leaf, height):
    """Check one cover panel with the window holes, border and corner cuts removed."""
    mask = QImage(round(leaf.width*PIXELS_PER_MM), round(height*PIXELS_PER_MM),
                  QImage.Format.Format_Grayscale8)
    mask.fill(255)
    painter = QPainter(mask)
    try:
        painter.scale(PIXELS_PER_MM, PIXELS_PER_MM)
        ink = QColor("black")
        painter.setPen(QPen(ink, CUT_WIDTH_MM, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(ink)
        painter.drawPath(leaf.art)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(leaf.slits)
    finally:
        painter.end()
    return connected(mask)
