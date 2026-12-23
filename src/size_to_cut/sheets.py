"""Lay out whole blanks and matching insert sets with a gap between cuts."""
from dataclasses import dataclass

from PySide6.QtGui import QPainterPath, QTransform

from .cards import ESSENTIALS, FOIL, INCH, STOCK_SIZES

GAP = 3


@dataclass
class Sheet:
    filename: str
    material: str
    stock: str
    sheet: str
    color: str
    size: tuple
    layers: list
    pieces: int
    repeats: int
    slits: QPainterPath


def grid(size, sheet, needed):
    """Choose the orientation that fits the most pieces, breaking ties upright."""
    width, height = STOCK_SIZES[sheet]
    choices = []
    for rotate, (w, h) in enumerate((size, size[::-1])):
        cols = int((width - INCH/2 + GAP + 1e-6)/(w + GAP))
        rows = int((height - INCH/2 + GAP + 1e-6)/(h + GAP))
        choices.append((min(needed, cols*rows), cols, w, h, bool(rotate)))
    return max(choices, key=lambda item: item[0])


def layouts(card, backing):
    """Reserve the larger rectangle for either backing. The tuck leaf is 3 mm shorter."""
    if backing:
        needed = card.insert_count
        sheet = card.insert_sheet
        four = card.can_cut_four and (card.four_inserts or not card.pair_inserts)
        limit = {ESSENTIALS: 1, FOIL: 4 if four else 2}.get(card.insert_stock, needed)
        size = card.insert_size(card.width)
    else:
        needed, size = card.quantity, card.blank
        sheet, limit = card.sheet, needed
    capacity, cols, w, h, rotate = grid(size, sheet, min(limit, needed))
    if not capacity:
        raise ValueError("Choose a larger sheet.")
    batches = {}
    for start in range(0, needed, capacity):
        offset = start % 2 if backing and card.trifold else 0
        key = min(capacity, needed-start), offset
        batches[key] = batches.get(key, 0) + 1
    for (count, offset), repeats in batches.items():
        yield repeats, [(QTransform().translate(i%cols*(w+GAP), i//cols*(h+GAP))
                             .translate(w if rotate else 0, 0).rotate(90 if rotate else 0),
                             (i+offset) % 2 if backing and card.trifold else 0)
                            for i in range(count)]


def sheets(design, preview=False, *, inserts_only=False):
    card = design.card
    for backing in ((True,) if inserts_only else (False, True)):
        for index, (repeats, positions) in enumerate(layouts(card, backing)):
            cut, slots, score = (QPainterPath() for _ in range(3))
            for transform, piece in positions:
                if backing:
                    rectangle = QPainterPath()
                    rectangle.addRect(0, 0, *design.inserts[piece])
                    cut.addPath(transform.map(rectangle))
                else:
                    cut.addPath(transform.map(design.cut))
                    slots.addPath(transform.map(design.slits))
                    if card.score or preview:
                        score.addPath(transform.map(design.score))
            if backing:
                stem, material, color = "insert", "Insert", card.insert
                layers = [("Insert-Cut", cut, color, True)]
            else:
                stem = "cut-only" if not card.score else "card"
                material, color = "Card", card.paper
                layers = [("Card-Basic-Cut", cut, color, True)]
                if not score.isEmpty():
                    layers.append(("Fold-Score", score, "#0074ff", False))
            filename = stem + (f"-{index+1}" if index else "") + ".svg"
            bounds = cut.boundingRect()
            stock = card.insert_stock if backing else card.front_stock
            sheet = card.insert_sheet if backing else card.sheet
            yield Sheet(filename, material, stock, sheet, color, (bounds.right(), bounds.bottom()),
                        layers, len(positions), repeats, slots)
