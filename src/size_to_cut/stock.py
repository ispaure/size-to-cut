"""Named sampler colors. RGB swatches are approximations for preview only."""
from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor

from .cards import ESSENTIALS, FOIL, REFERENCES, SWATCHES
from .environment import user_folder

# Approximate visual matches only. The codes identify the user's packs.
PACKS = {
    ESSENTIALS: {
        "Forest": "#145447", "Green": "#379549", "Lime": "#a8c944", "Yellow": "#ffdd45",
        "Ochre": "#c69848", "Orange": "#f58238", "Red": "#d73636", "Berry": "#a12e42",
        "Fuchsia": "#df4381", "Pink": "#efacc3", "Purple": "#6b418f", "Lavender": "#ad92cf",
        "Navy": "#213751", "Blue": "#2873b9", "Sky": "#82c4e9", "Turquoise": "#43c8c6",
        "Teal": "#14838a", "Brown": "#754739", "Black": "#191919", "White": "#ffffff",
    },
    FOIL: {"Red": "#ce1827", "Orange": "#ef6412", "Yellow": "#efbe0a",
           "Green": "#07964d", "Blue": "#1565ca"},
}
CRICUT = {
    "Jewel Tones": {"Burgundy": "#842445", "Orange": "#f57a28", "Bright Yellow": "#ffd635",
                    "Emerald": "#087556", "Indigo": "#35428a", "Royal Purple": "#623591"},
    "Basics": {"White": "#ffffff", "Black": "#171719", "Gray": "#909297", "Cream": "#fff2cf"},
    "Pastel": {"Pastel Green": "#b9dbbc", "Pastel Blue": "#a2cce8", "Pastel Purple": "#c9b2db",
               "Pastel Pink": "#f6b5c9", "Pastel Orange": "#ffc494", "Pastel Yellow": "#f9ec9b"},
    "Mermaid Melody": {"Lilac": "#be98d4", "Pink Sand": "#f1acaa", "Amethyst": "#8955a3",
                       "Cerulean Blue": "#2088bc", "Ice Blue": "#c5e7ef", "Blueberry": "#324073"},
}


def stock_label(stock):
    return f"Recollections {stock} ({REFERENCES[stock]})" if stock in REFERENCES else "Other cardstock"


def color_name(color):
    for colors in (*PACKS.values(), *CRICUT.values(), SWATCHES):
        for name, hex_value in colors.items():
            if color.lower() == hex_value:
                return name
    return color


class Papers:
    def __init__(self, path=None):
        self.settings = QSettings(str(path or user_folder() / "papers.ini"), QSettings.Format.IniFormat)

    def favorites(self, stock):
        colors = self.settings.value(f"favorites/{stock}", [], type=list)
        return [color for color in colors if QColor.isValidColorName(color)]

    def toggle(self, stock, color):
        colors = self.favorites(stock)
        if color in colors:
            colors.remove(color)
        else:
            colors.append(color)
        self.settings.setValue(f"favorites/{stock}", colors)
        self.settings.sync()
