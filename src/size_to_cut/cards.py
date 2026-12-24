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
LETTER = "Letter · 8.5 × 11 in"
SMALL = "6 × 6 in"
ESSENTIALS = "Essentials"
FOIL = "Primary Foil"
OTHER = "Other"
INSERT_STOCKS = {ESSENTIALS: SMALL, FOIL: LETTER, OTHER: None}
REFERENCES = {"White Dove": "9515852562", ESSENTIALS: "9515812596", FOIL: "9515852593"}
SHEETS = {
    "12 × 12 in": (304.8, 304.8),
    "12 × 24 in": (304.8, 609.6),
    LETTER: (215.9, 279.4),
    "A4 · 210 × 297 mm": (210, 297),
}
STOCK_SIZES = {**SHEETS, SMALL: (152.4, 152.4)}


def fits_sheet(size, sheet):
    # Reserve a quarter inch at each edge and allow turning the stock.
    return all(part <= side - INCH / 2 + 1e-6
               for part, side in zip(sorted(size), sorted(STOCK_SIZES[sheet])))


LEVELS = ("Simple", "Detailed", "Intricate")
SWATCHES = {
    "Ivory": "#fffaf0", "White": "#ffffff", "Pine": "#145447", "Berry": "#a12e42",
    "Gold": "#c69848", "Midnight": "#213751", "Sage": "#9bb4a4", "Blush": "#ebbdad",
}
CATALOGUE = PROJECT_ROOT / "templates/cards"
COLLECTIONS = {
    "Papercuts": "papercuts.json", "Classics": "christmas.json",
    "Folk art": "folk.json", "Lace": "lace.json", "Stitches": "stitches.json",
    "Christian": "christian.json", "Easy to weed": "bold.json",
}


def catalogue():
    for collection, file in COLLECTIONS.items():
        for item in json.loads((CATALOGUE / file).read_text("utf-8")):
            yield {"collection": collection, "level": "Intricate", **item}


TEMPLATES = list(catalogue())
DESIGNS = {item["id"]: item for item in TEMPLATES}
BORDERS = ("No border", "Starlight", "Laurel", "Stitched")
VARIANTS = ("Simple", "Complex")
FONTS = ("Classic", "Italic", "Modern")
INSET = 5  # Clearance around each insert
TUCK = 3   # Shorten the inner leaf so it clears the spine


@dataclass(frozen=True)
class Card:
    design: str = "alpine"
    size: str = "R20"
    sheet: str = LETTER
    insert_stock: str = ESSENTIALS
    trifold: bool = False
    slots: bool = True
    scale: int = 94
    paper: str = SWATCHES["White"]
    insert: str = SWATCHES["Pine"]
    greeting: str = ""
    score: bool = False
    pair_inserts: bool = True
    copies: int = 1
    border: str = BORDERS[0]
    flap_design: str = "north"
    font: str = FONTS[0]
    variant: str = VARIANTS[0]
    four_inserts: bool = False

    def __post_init__(self):
        for field, options in ((self.design, DESIGNS), (self.flap_design, DESIGNS),
                               (self.insert_stock, INSERT_STOCKS), (self.size, SIZES), (self.sheet, SHEETS), (self.font, FONTS),
                               (self.border, BORDERS), (self.variant, VARIANTS)):
            if not isinstance(field, str) or field not in options:
                raise ValueError("Unknown card setting")
        for color in (self.paper, self.insert):
            if not isinstance(color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", color):
                raise ValueError("Invalid paper color")
        if type(self.scale) is not int or not 60 <= self.scale <= 100:
            raise ValueError("Invalid motif size")
        if type(self.copies) is not int or not 1 <= self.copies <= 100:
            raise ValueError("Invalid card quantity")
        if any(type(flag) is not bool for flag in (self.trifold, self.slots,
                                                    self.score, self.pair_inserts, self.four_inserts)):
            raise ValueError("Invalid construction")
        if not isinstance(self.greeting, str) or len(self.greeting) > 40 or "\0" in self.greeting:
            raise ValueError("Invalid greeting")

    @property
    def title(self):
        return self.template["title"] + (" · Complex" if self.variant == "Complex" else "")

    @property
    def quantity(self):
        return self.copies

    @property
    def can_cut_four(self):
        return self.insert_sheet == LETTER and self.size in ("R10", "R20") and not self.trifold

    @property
    def spares(self):
        if self.four_inserts and self.can_cut_four:
            return -self.quantity % 4
        if self.insert_stock == FOIL and self.pair_inserts and not self.trifold:
            return self.quantity % 2
        return 0

    @property
    def spare(self):
        return self.spares > 0

    @property
    def insert_count(self):
        return self.quantity * (2 if self.trifold else 1) + self.spares

    @property
    def insert_sheet(self):
        return INSERT_STOCKS[self.insert_stock] or self.sheet

    @property
    def front_stock(self):
        return "White Dove" if self.sheet == LETTER and self.paper.lower() == "#ffffff" else OTHER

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
    def window_height(self):
        """Keep the slot and art margins around the usable part of a short insert."""
        if self.insert_stock == ESSENTIALS:
            usable = STOCK_SIZES[SMALL][1] - INCH/2
            return min(self.height, usable + 2*INSET)
        return self.height

    @property
    def window_top(self):
        return (self.height - self.window_height)/2

    def insert_size(self, width):
        return width - 2*INSET, self.window_height - 2*INSET

    @property
    def fit_error(self):
        if not fits_sheet(self.blank, self.sheet):
            return "The unfolded card needs a larger sheet or a smaller finished size."
        if not fits_sheet(self.insert_size(self.width), self.insert_sheet):
            return "Insert too large for this sheet. Choose a larger sheet or a smaller card."
        return ""

    @property
    def fits(self):
        return not self.fit_error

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
    if not isinstance(data, dict) or data.get("version") not in (1, 2) or not isinstance(data.get("cards"), dict):
        raise ValueError("Unsupported preset file")
    cards = {}
    for name, fields in data["cards"].items():
        if not isinstance(fields, dict):
            raise ValueError("Invalid preset")
        if data["version"] == 1:
            # A previously drawn greeting must never silently become a blade cut.
            for key in ("name", "message", "handwrite", "print_size", "greeting"):
                fields.pop(key, None)
            fields = {"score": True, "pair_inserts": False, "insert_stock": OTHER, **fields}
        cards[name] = Card(**fields)
    return cards


def write_presets(cards, path: Path | None = None):
    file = path or presets_path()
    data = {"version": 2, "cards": {name: asdict(card) for name, card in cards.items()}}
    if file.exists():
        old = json.loads(file.read_text("utf-8"))
        # Preserve original pen wording and private notes locally during migration.
        if old.get("version") == 1:
            data["previous_cards"] = old["cards"]
        elif "previous_cards" in old:
            data["previous_cards"] = old["previous_cards"]
    write_preset_file(file, data)


def write_preset_file(file: Path, data):
    """Replace a preset library only after the entire file has been written."""
    payload = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    file.parent.mkdir(parents=True, exist_ok=True)
    output = QSaveFile(str(file))
    if (not output.open(QIODevice.OpenModeFlag.WriteOnly)
            or output.write(payload) != len(payload) or not output.commit()):
        raise OSError(output.errorString())
