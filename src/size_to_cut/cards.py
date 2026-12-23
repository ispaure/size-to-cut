"""Dimensions are millimetres throughout, including the exported paths."""
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile

from .environment import PROJECT_ROOT, user_folder

INCH = 25.4
SIZES = {
    "R10": (3.5, 4.9), "R20": (4.25, 5.5), "R30": (4.5, 6.25),
    "R40": (4.75, 6.6), "S40": (4.75, 4.75), "5 × 7": (5, 7),
}
SHEETS = {
    "12 × 12 in": (304.8, 304.8),
    "12 × 24 in": (304.8, 609.6),
    "Letter · 8.5 × 11 in": (215.9, 279.4),
    "A4 · 210 × 297 mm": (210, 297),
}
LEVELS = ("Simple", "Detailed", "Intricate")
SWATCHES = {
    "Ivory": "#fffaf0", "White": "#ffffff", "Pine": "#145447", "Berry": "#a12e42",
    "Gold": "#c69848", "Midnight": "#213751", "Sage": "#9bb4a4", "Blush": "#ebbdad",
}
TEMPLATES = json.loads((PROJECT_ROOT / "templates/cards/christmas.json").read_text("utf-8"))
DESIGNS = {item["id"]: item for item in TEMPLATES}
INSET = 5  # Clearance around each insert
TUCK = 3   # Shorten the inner leaf so it clears the spine


@dataclass(frozen=True)
class Card:
    design: str = TEMPLATES[0]["id"]
    size: str = "R20"
    sheet: str = next(iter(SHEETS))
    trifold: bool = False
    slots: bool = True
    scale: int = 94
    paper: str = SWATCHES["Ivory"]
    insert: str = SWATCHES["Pine"]
    greeting: str = "Merry Christmas"
    name: str = ""
    message: str = "Wishing you peace and joy\nthis holiday season."

    def __post_init__(self):
        for field, options in ((self.design, DESIGNS), (self.size, SIZES), (self.sheet, SHEETS)):
            if not isinstance(field, str) or field not in options:
                raise ValueError("Unknown design, size or sheet")
        for color in (self.paper, self.insert):
            if not isinstance(color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", color):
                raise ValueError("Invalid paper color")
        if type(self.scale) is not int or not 60 <= self.scale <= 100:
            raise ValueError("Invalid motif size")
        if type(self.trifold) is not bool or type(self.slots) is not bool:
            raise ValueError("Invalid construction")
        for value, limit in ((self.greeting, 40), (self.name, 32), (self.message, 400)):
            if not isinstance(value, str) or len(value) > limit or "\0" in value:
                raise ValueError("Invalid card text")

    @property
    def template(self):
        return DESIGNS[self.design]

    @property
    def width(self):
        return SIZES[self.size][0] * INCH

    @property
    def height(self):
        return SIZES[self.size][1] * INCH

    @property
    def flap(self):
        return self.width - TUCK if self.trifold else 0

    @property
    def blank(self):
        return 2 * self.width + self.flap, self.height

    @property
    def fits(self):
        # Reserve a quarter inch at each edge and allow turning the stock.
        return all(part <= side - INCH / 2 + 1e-6
                   for part, side in zip(sorted(self.blank), sorted(SHEETS[self.sheet])))

    @property
    def folds(self):
        return ([self.flap] if self.trifold else []) + [self.flap + self.width]


def presets_path():
    return user_folder() / "presets.json"


def load_presets(path: Path | None = None):
    file = path or presets_path()
    if not file.exists():
        return {}
    data = json.loads(file.read_text("utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("cards"), dict):
        raise ValueError("Unsupported preset file")
    return {name: Card(**fields) for name, fields in data["cards"].items()}


def write_presets(cards, path: Path | None = None):
    data = {"version": 1, "cards": {name: asdict(card) for name, card in cards.items()}}
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    file = path or presets_path()
    file.parent.mkdir(parents=True, exist_ok=True)
    output = QSaveFile(str(file))
    if (not output.open(QIODevice.OpenModeFlag.WriteOnly)
            or output.write(payload) != len(payload) or not output.commit()):
        raise OSError(output.errorString())
