"""Original stencil capitals. Each M starts one closed blade opening.

The cap height is 10 units. Counters have explicit paper bridges, so glyphs
don't depend on the fonts installed on the computer or font substitution.
"""
from functools import lru_cache
import unicodedata

from PySide6.QtGui import QPainterPath, QTransform

from .motifs import line_art

# The open top and bottom of a round letter leave two links to the sheet.
ROUND = ("M 3 0 L 3 2 Q 2 2 2 4 L 2 6 Q 2 8 3 8 L 3 10 Q 0 10 0 6 L 0 4 Q 0 0 3 0 "
         "M 5 0 Q 8 0 8 4 L 8 6 Q 8 10 5 10 L 5 8 Q 6 8 6 6 L 6 4 Q 6 2 5 2")
BOWL = "M 4 0 Q 7.5 0 7.5 3 Q 7.5 6 4 6 L 4 4.1 Q 5.5 4.1 5.5 3 Q 5.5 1.9 4 1.9"
STEM = "M 0 0 L 2 0 L 2 10 L 0 10"
GLYPHS = {
    "A": "M 0 10 L 1.6 4.5 L 3.7 4.5 L 3.2 6.3 L 5.6 6.3 L 4.4 1.9 L 4.2 2.6 L 2.1 2.6 L 2.9 0 L 5.9 0 L 8.8 10 L 6.6 10 L 6.1 8.1 L 2.7 8.1 L 2.2 10",
    "B": STEM + " M 4 0 Q 9 0 6.4 4.8 Q 9.7 10 4 10 L 4 8.2 Q 7 7.2 4 5.8 L 4 4 Q 6.6 3 4 1.8",
    "C": "M 7.3 2.7 L 5.4 3.2 C 4 0.4 2 2 2 5 C 2 8 4 9.6 5.4 6.8 L 7.3 7.3 C 5.7 12 0 11 0 5 C 0 -1 5.7 -2 7.3 2.7",
    "D": STEM + " M 4 0 C 9 0 9 10 4 10 L 4 8 C 6.3 8 6.3 2 4 2",
    "E": "M 0 0 L 6.5 0 L 6.5 2 L 2 2 L 2 4 L 5.6 4 L 5.6 6 L 2 6 L 2 8 L 6.5 8 L 6.5 10 L 0 10",
    "F": "M 0 0 L 6.5 0 L 6.5 2 L 2 2 L 2 4 L 5.6 4 L 5.6 6 L 2 6 L 2 10 L 0 10",
    "G": "M 7.6 2 L 5.8 3 C 4 0.3 2 2.2 2 5 Q 2 8.6 5.7 8 L 5.7 6 L 4 6 L 4 4 L 7.7 4 L 7.7 9.4 Q 0 12 0 5 C 0 -0.4 5 -1.6 7.6 2",
    "H": "M 0 0 L 2 0 L 2 4 L 5.5 4 L 5.5 0 L 7.5 0 L 7.5 10 L 5.5 10 L 5.5 6 L 2 6 L 2 10 L 0 10",
    "I": STEM,
    "J": "M 4.4 0 L 6.4 0 L 6.4 6.5 C 6.4 11.3 0 11.3 0 7 L 2 6.7 C 2 8.6 4.4 8.6 4.4 6.5",
    "K": "M 0 0 L 2 0 L 2 4.3 L 5.3 0 L 7.8 0 L 4.3 4.5 L 8 10 L 5.5 10 L 3 6.2 L 2 7.4 L 2 10 L 0 10",
    "L": "M 0 0 L 2 0 L 2 8 L 6 8 L 6 10 L 0 10",
    "M": "M 0 10 L 0 0 L 2.3 0 L 4.8 5.2 L 7.3 0 L 9.6 0 L 9.6 10 L 7.6 10 L 7.6 4 L 5.5 8.4 L 4.1 8.4 L 2 4 L 2 10",
    "N": "M 0 10 L 0 0 L 2 0 L 5.6 6 L 5.6 0 L 7.6 0 L 7.6 10 L 5.6 10 L 2 4 L 2 10",
    "O": ROUND,
    "P": STEM + " " + BOWL,
    "Q": "M 3 0 L 3 2 Q 2 2 2 4 L 2 6 Q 2 8 3 8 L 3 10 Q 0 10 0 6 L 0 4 Q 0 0 3 0 M 5 0 Q 8 0 8 4 L 8 6 Q 8 7.4 7.5 8.1 L 9.2 9.8 L 7.7 11.2 L 6 9.7 L 5 10 L 5 8 Q 6 8 6 6 L 6 4 Q 6 2 5 2",
    "R": "M 0 0 L 2 0 L 2 10 L 0 10 M 4 0 C 8 0 8.6 4 6 5.5 L 8.6 10 L 6.1 10 L 4 6 L 4 4 Q 6.9 3 4 2",
    "S": "M 7 1.4 L 5.7 3 C 3.1 0.5 0 2.8 3.8 4 C 11.3 6.1 6 13 0 8.7 L 1.3 7 C 4 9.5 7.4 7.1 3.3 6 C -4 3.9 1 -3 7 1.4",
    "T": "M 0 0 L 7.6 0 L 7.6 2 L 4.8 2 L 4.8 10 L 2.8 10 L 2.8 2 L 0 2",
    "U": "M 0 0 L 2 0 L 2 6.3 C 2 8.8 5.6 8.8 5.6 6.3 L 5.6 0 L 7.6 0 L 7.6 6.3 C 7.6 11.4 0 11.4 0 6.3",
    "V": "M 0 0 L 2.2 0 L 4.2 7.5 L 6.2 0 L 8.4 0 L 5.6 10 L 2.8 10",
    "W": "M 0 0 L 2 0 L 3.2 7 L 4.9 0 L 6.9 0 L 8.6 7 L 9.8 0 L 11.8 0 L 9.8 10 L 7.5 10 L 5.9 3.5 L 4.3 10 L 2 10",
    "X": "M 0 0 L 2.5 0 L 4 3.1 L 5.7 0 L 8.1 0 L 5.3 4.9 L 8.2 10 L 5.7 10 L 4 6.7 L 2.3 10 L 0 10 L 2.8 5",
    "Y": "M 0 0 L 2.3 0 L 4 3.8 L 5.7 0 L 8 0 L 5 6 L 5 10 L 3 10 L 3 6",
    "Z": "M 0 0 L 7.2 0 L 7.2 1.7 L 2.6 8 L 7.2 8 L 7.2 10 L 0 10 L 0 8.3 L 4.6 2 L 0 2",
    "0": ROUND,
    "1": "M 0 1.6 L 2.7 0 L 4 0 L 4 10 L 2 10 L 2 2.7 L .9 3.3",
    "2": "M 0 2 C 2 -2 9 0 6.4 4.6 L 3 8 L 7 8 L 7 10 L 0 10 L 0 8.3 L 4.5 3.7 C 6 1.6 3 1 1.6 3.3",
    "3": "M 0 0 L 6.6 0 L 6.6 1.8 L 4 4 C 10 4 7 13 0 9 L 1 7.3 C 5 10 7 5 2 5.7 L 1.5 4 L 4 2 L 0 2",
    "4": "M 4.6 0 L 6.6 0 L 6.6 6 L 8 6 L 8 8 L 6.6 8 L 6.6 10 L 4.6 10 L 4.6 8 L 0 8 L 0 6 L 2.6 1.5 L 2.6 5 L 2 6 L 4.6 6",
    "5": "M .7 0 L 6.7 0 L 6.7 2 L 2.5 2 L 2.4 3.7 C 9 2 9 13 0 9 L 1 7.3 C 6.5 10 6 3.7 .3 6",
    "6": "M 6.8 1 L 5.5 2.6 Q 3 1 2 5 C 1 9 6.1 9 5 6 Q 4.7 5.4 4 5.5 L 4 3.6 C 8 3.4 8.5 10 3.7 10 C -2.5 10 0 -4 6.8 1",
    "7": "M 0 0 L 7 0 L 7 1.8 L 3.4 10 L 1 10 L 4.8 2 L 0 2",
    "8": "M 3 0 L 3 2 Q 1 3 3 4 L 3 6 Q .7 7 3 8 L 3 10 Q -1.8 9 1 5 Q -1.5 1 3 0 M 5 0 Q 9.5 1 7 5 Q 9.8 9 5 10 L 5 8 Q 7.3 7 5 6 L 5 4 Q 7 3 5 2",
    "!": "M 0 0 L 2 0 L 2 6 L 0 6 M 0 8 L 2 8 L 2 10 L 0 10",
    ".": "M 0 8 L 2 8 L 2 10 L 0 10",
    ",": "M 0 8 L 2 8 L 2 10 L .5 11 L 0 10",
    "'": "M 0 0 L 2 0 L 1.6 3 L 0 3",
    "-": "M 0 4 L 4 4 L 4 6 L 0 6",
    "&": "M 6.6 2.9 Q 2.3 .2 3.3 3.1 L 9.6 10 L 6.9 10 L 1.7 4.6 Q -1.6 -1.7 7.4 .8 M .6 6.4 Q 1.3 9 3.2 8 L 4.4 9.6 Q -.7 11.2 -1 7.7 M 8.6 3.8 L 10.2 5 L 8.9 6.5 L 7.6 5",
}

MARKS = {
    "\u0301": "M -1.8 -1.9 L .2 -4 L 2.5 -4 L .5 -1.9",
    "\u0300": "M 1.8 -1.9 L -.2 -4 L -2.5 -4 L -.5 -1.9",
    "\u0302": "M -3 -1.9 L -1 -4.5 L 1 -4.5 L 3 -1.9 L 1 -1.9 L 0 -3 L -1 -1.9",
    "\u0308": "M -3 -4 L -1 -4 L -1 -2 L -3 -2 M 1 -4 L 3 -4 L 3 -2 L 1 -2",
    "\u0327": "M -.5 12 L 1.5 12 L 1.1 14.2 L -1.6 14.2",
}
MIN_CAP_MM = 6.5
MAX_CAP_MM = 13


def openings(commands):
    result = QPainterPath()
    for part in commands.split("M ")[1:]:
        result.addPath(line_art("M " + part))
    return result


@lru_cache(maxsize=128)
def glyph(letter):
    base, *marks = unicodedata.normalize("NFD", letter)
    if base == "9":
        path = QTransform().translate(0, 10).rotate(180).map(openings(GLYPHS["6"]))
    else:
        path = openings(GLYPHS[base])
    for mark in marks:
        path.addPath(openings(MARKS[mark]).translated(path.boundingRect().center().x(), 0))
    return path


def row(text, style):
    letters = QPainterPath()
    x = 0
    for ch in text:
        if ch == " ":
            x += 3.5
            continue
        letter = glyph(ch)
        if style == "Italic":
            letter = QTransform().shear(-.16, 0).map(letter)
        bounds = letter.boundingRect()
        letters.addPath(letter.translated(x-bounds.left(), 0))
        x += bounds.width() + (2.8 if style == "Modern" else 2)
    return letters


@lru_cache(maxsize=128)
def stencil(text, style, width, height):
    """Choose one or two centered lines, preserving at least 6.5 mm capitals."""
    text = unicodedata.normalize("NFC", text).upper().replace("’", "'").replace("–", "-")
    words = " ".join(text.split())
    if not words:
        return QPainterPath(), ""
    try:
        line = row(words, style)
    except KeyError:
        return QPainterPath(), "Unsupported stencil character. Use Latin letters, numbers or simple punctuation."
    bounds = line.boundingRect()
    if width / bounds.width() < .8 and " " in words:
        # Split at the word boundary that allows the largest type.
        options = []
        for i, char in enumerate(words):
            if char == " ":
                top, bottom = row(words[:i], style), row(words[i+1:], style)
                a, b = top.boundingRect(), bottom.boundingRect()
                top.addPath(bottom.translated(a.center().x()-b.center().x(), a.bottom()+3-b.top()))
                options.append(top)
        line = min(options, key=lambda option: option.boundingRect().width())
        bounds = line.boundingRect()
    scale = min(width/bounds.width(), height/bounds.height(), MAX_CAP_MM/10)
    if scale*10 < MIN_CAP_MM:
        return QPainterPath(), "Greeting too long for sturdy letters. Shorten it, remove the border or choose a larger card."
    return QTransform.fromScale(scale, scale).map(line), ""
