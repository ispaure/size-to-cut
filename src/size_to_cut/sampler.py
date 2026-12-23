"""Actual-size test coupon, separate from all card and insert settings."""
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtGui import QPainterPath, QTransform

from .export import svg
from .motifs import star
from .stencil import row

SIZE = (95, 56)
WIDTHS = (2, 1.5, 1.25, 1, .75)
HEIGHTS = (10, 8, 6.5)
SAMPLE = {"id": "test-cut", "title": "Test cut", "level": "Paper check",
          "collection": "Tools", "tags": "sample precision stencil calibration scrap"}
NOTES = """Use a scrap of the same white cardstock and the same mat, blade and material setting as your card.

Upload test-cut.svg to Design Space. Check that the whole shape measures 95 × 56 mm and use Basic Cut. The letters go at the bottom.

Across the top, each pair of windows leaves a paper bridge. From left to right the bridges and the round holes measure 2, 1.5, 1.25, 1 and 0.75 mm. Check the stars for torn tips.

The OAB letters are 10, 8 and 6.5 mm tall. Remove the paper gently. Check the centers stay attached and the small openings clear cleanly.

Choose a size that works repeatedly. If delicate features tear, try a larger design, fewer details or a shorter greeting. These are test sizes, not a machine guarantee."""


@lru_cache(maxsize=1)
def coupon():
    cut = QPainterPath()
    cut.addRect(0, 0, *SIZE)
    for i, gap in enumerate(WIDTHS):
        x = 13.5 + 17*i
        cut.addRect(x-gap/2-5, 5, 5, 12)
        cut.addRect(x+gap/2, 5, 5, 12)
        cut.addEllipse(x-gap/2, 21-gap/2, gap, gap)
        cut.addPath(star(x, 30, 6-i*.65, 5, .5))
    letters = row("OAB", "Classic")
    for x, height in zip((6, 40, 68), HEIGHTS):
        cut.addPath(QTransform().translate(x, 50-height).scale(height/10, height/10).map(letters))
    return cut


def export_sample(destination):
    with TemporaryDirectory(dir=destination) as staging:
        folder = Path(staging) / "test-cut"
        folder.mkdir()
        (folder / "test-cut.svg").write_bytes(svg(SIZE, [("Basic-Cut", coupon(), "#165746", True)]))
        (folder / "Instructions.txt").write_text(NOTES, encoding="utf-8")
        target = destination / "test-cut"
        number = 1
        while target.exists():
            number += 1
            target = destination / f"test-cut-{number}"
        folder.rename(target)
        return target
