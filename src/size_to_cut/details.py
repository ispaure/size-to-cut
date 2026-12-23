"""Build the second version of each motif in the template's own coordinates.

A bridge removes a strip from an existing aperture. Accents add new apertures
where enough uncut paper remains. Both operations happen before scaling.
"""
import json
from math import cos, pi, sin

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainterPath, QPainterPathStroker, QTransform

from .cards import CATALOGUE, DESIGNS
from .motifs import expand, line_art, polygon, shape, star

RECIPES = json.loads((CATALOGUE / "complex.json").read_text("utf-8"))


def separated(paths):
    """Check new cuts against each other, including both sides of a bridge."""
    stroke = QPainterPathStroker()
    stroke.setWidth(3.1)
    for i, part in enumerate(paths):
        guard = stroke.createStroke(part)
        if any(part.intersects(p) or guard.intersects(p) for p in paths[:i]):
            return False
    return True


def split(hole, mask):
    if not mask.intersects(hole):
        return [hole]
    # Do the boolean operation at higher resolution to retain curved edges.
    zoom = QTransform.fromScale(8, 8)
    result = zoom.map(hole).subtracted(zoom.map(mask))
    pieces = []
    for outline in result.toSubpathPolygons():
        points = [(p.x()/8, p.y()/8) for p in outline]
        area = abs(sum(x*v-y*u for (x,y), (u,v) in zip(points, points[1:]))) / 2
        if area < 9 or min(outline.boundingRect().size().toTuple()) < 20:
            continue
        pieces.append(polygon(points))
    if len(pieces) < 2 or not separated(pieces):
        return [hole]
    return pieces


def bridge_mask(recipe):
    """Trace open polylines as strips of solid white paper."""
    mask = QPainterPath()
    mask.setFillRule(Qt.FillRule.WindingFill)
    stroke = QPainterPathStroker()
    stroke.setWidth(recipe.get("width", 2.35))
    stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
    count, x, y = recipe.get("turn", [1, 50, 50])
    for points in recipe.get("cuts", []):
        path = QPainterPath()
        path.moveTo(*points[:2])
        for i in range(2, len(points), 2):
            path.lineTo(*points[i:i+2])
        if recipe.get("mirror"):
            path.addPath(QTransform().translate(100, 0).scale(-1, 1).map(path))
        for i in range(count):
            transform = QTransform().translate(x,y).rotate(i*360/count).translate(-x,-y)
            mask.addPath(stroke.createStroke(transform.map(path)))
    return mask


def needlework(rows, stitch):
    """Sew a pair of individual blade openings into each occupied stitch cell."""
    cuts = []
    for y, row in enumerate(rows):
        for x, mark in enumerate(row):
            if mark != "#":
                continue
            tx = QTransform().translate(8*x+4, 8*y+4)
            if stitch == "basket":
                tx.rotate(90*((x+y)%2))
            if stitch == "braid":
                tx.rotate(180*(y%2))
            if stitch == "quilt" and (x+y)%3 == 0:
                cuts.append(tx.map(polygon([(0,-3.1),(3.1,0),(0,3.1),(-3.1,0)])))
                continue
            for sign in (-1, 1):
                if stitch == "basket":
                    loop = shape("oval", 1.95, 0, 1.05, 3)
                elif stitch == "quilt":
                    loop = polygon([(3,-3),(3,3),(1,1),(1,-1)])
                else:
                    loop = line_art("M 1 3 C .8 1 .5 -1.7 3 -3 C 3.2 -1 3.5 1.7 1 3")
                cuts.append(QTransform(tx).scale(sign, 1).map(loop))
    return cuts


def polar(x, y, r, angle):
    return x + r*sin(angle), y - r*cos(angle)


def coronet(count, style, radius):
    """Extend the radial design along its existing axes of symmetry."""
    for i in range(count):
        angle = 2*pi*i/count
        matrix = QTransform().translate(50, 50).rotate(360*i/count).translate(0, -radius)
        if style == "lily":
            yield matrix.map(line_art("M 0 0 Q -8 -8 0 -16 Q 8 -8 0 0"))
            for sign in (-1, 1):
                yield matrix.map(shape("oval", sign*7, -3, 1.6, 5, 29*sign))
        elif style == "arrows":
            yield matrix.map(polygon([(-7,-4),(0,-12),(7,-4),(6,0),(0,-6),(-6,0)]))
            yield matrix.map(shape("oval",0,-1,1.75,1.75))
        elif style == "fans":
            for a in (0, -35, 35):
                yield matrix.map(QTransform().rotate(a).map(shape("oval",0,-8,1.6,4.5)))
            yield matrix.map(shape("oval",0,0,1.6,1.6))
        elif style == "spire":
            yield matrix.map(polygon([(0,-16),(3.5,-5),(0,0),(-3.5,-5)]))
            for sign in (-1, 1):
                yield matrix.map(shape("oval", sign*6, -1, 1.65, 1.65))
        else:
            yield matrix.map(star(0,-6,6,5,.52))
        between = angle + pi/count
        yield shape("oval", *polar(50,50,radius+4,between), 1.7, 1.7)
        yield shape("oval", *polar(50,50,radius-2,between), 1.5, 1.5)


def scene(style):
    """Sprays, snow, hanging ornaments and scenery in the margins of an illustration."""
    if style in ("grove", "valley"):
        for sign in (-1,1):
            for i, h in enumerate((29, 39, 24, 18)):
                x = 50 + sign*(55-i*13)
                yield shape("tree",x,94-h,h,12)
            for i in range(3):
                yield shape("oval", 50+sign*(36-5*i), 99+5*i, 22-5*i, 1.65, -sign*5)
    if style in ("laurel", "holly", "spruce"):
        for sign in (-1, 1):
            for i in range(13):
                a = pi*(.052 + .072*i)
                x, y = 50 + sign*58*sin(a), 50 + 56*cos(a)
                yield shape("oval",x,y,2.4,6.6,sign*(53-a*180/pi))
                x, y = 50 + sign*50*sin(a+.09), 50 + 49*cos(a+.09)
                if style == "spruce":
                    yield shape("oval", x,y,1.65,4,sign*(115-a*180/pi))
                else:
                    yield shape("oval", x,y,2,2)
    if style in ("chimes", "drapes"):
        for x, bottom in ((0,36),(11,19),(22,8),(33,3),(67,3),(78,8),(89,19),(100,36)):
            yield star(x,bottom,5.5,4,.47)
            for y in range(bottom-9,-12,-6):
                yield shape("oval", x,y,1.6,1.8)
    if style in ("spark", "halo", "holly"):
        for i in range(32):
            angle = i*pi/16
            x,y = polar(50,50,56,angle)
            if i%4 == 0:
                yield star(x,y,5,4,.5)
            elif style == "halo":
                yield shape("oval",x,y,1.65,5.5,360*i/32)
            else:
                yield shape("oval",x,y,1.7,1.7)
    if style == "wind":
        for sign in (-1,1):
            for i in range(3):
                path = line_art("M -8 55 Q 3 8 44 -4 Q 8 14 -8 55")
                yield QTransform().translate(50,50).rotate(90*(sign-1)).translate(-50+5*i,-50+6*i).map(path)
    if style == "frost":
        for x,y in ((4,14),(96,14),(10,86),(90,86)):
            yield star(x,y,9,6,.48)
            for i in range(6):
                yield shape("oval",*polar(x,y,12,pi*i/3),1.6,1.6)
    # Place smaller elements last so they occupy the spaces between larger ones.
    for x,y in ((2,3),(21,17),(6,38),(41,3),(27,70),(10,72),(35,92),(14,93)):
        for cx in (x, 100-x):
            yield star(cx,y,4.4,4,.48)
    for i in range(8):
        for j in range(5):
            x = 1 + 11*j + (3*i+j*7)%6
            y = 2 + i*13 + (j*7+i*5)%6
            for cx in (x, 100-x):
                yield shape("oval",cx,y,1.5,1.5)


def accents(recipe):
    yield from expand(recipe.get("add", []))
    if "crown" in recipe:
        yield from coronet(*recipe["crown"])
    if "scene" in recipe:
        yield from scene(recipe["scene"])


def elaborate(key, original):
    recipe = RECIPES[key]
    if "shapes" in recipe:
        pieces = list(expand(recipe["shapes"]))
    elif "stitch" in recipe:
        pieces = needlework(DESIGNS[key]["rows"], recipe["stitch"])
    elif "cuts" in recipe:
        mask = bridge_mask(recipe)
        pieces = [piece for path in original for piece in split(path, mask)]
    else:
        pieces = list(original)
    stroke = QPainterPathStroker()
    stroke.setWidth(3.7)
    occupied = [(p.boundingRect(), p) for p in pieces]
    for path in accents(recipe):
        guard = stroke.createStroke(path)
        box = guard.boundingRect()
        if any(box.intersects(rect) and (guard.intersects(other) or path.intersects(other))
               for rect, other in occupied):
            continue
        pieces.append(path)
        occupied.append((path.boundingRect(), path))
    return tuple(pieces)
