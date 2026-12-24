"""Two full-size R20 blanks share one crosscut and use the four factory edges."""
from dataclasses import asdict, dataclass, replace
import json

from PySide6.QtGui import QPainterPath

from .cards import Card, LETTER, STOCK_SIZES, write_preset_file
from .environment import user_folder
from .export import checked_pattern, save_job
from .geometry import pattern
from .guide import illustrated_steps, summary
from .sheets import Sheet, sheets
from .stock import color_name, stock_label

TITLE = "Two R20 cards on Letter"
HALVES = ("Top", "Bottom")


@dataclass(frozen=True)
class LetterPair:
    top: Card
    bottom: Card
    sets: int = 1
    fill: bool = True
    score: bool = False

    def __post_init__(self):
        if type(self.sets) is not int or not 1 <= self.sets <= 50:
            raise ValueError("Choose between 1 and 50 sheets.")
        if type(self.fill) is not bool or type(self.score) is not bool:
            raise ValueError("Invalid insert packing or fold setting.")

    def with_card(self, half, card):
        return replace(self, top=card) if half == 0 else replace(self, bottom=card)

    @property
    def cards(self):
        # Normalize copies for this job only. Both original presets stay intact.
        return tuple(replace(source, size="R20", trifold=False, sheet=LETTER, paper="#ffffff",
                             score=self.score, copies=1, pair_inserts=False, four_inserts=False)
                     for source in (self.top, self.bottom))

    def card_sheet(self):
        width, height = STOCK_SIZES[LETTER]
        art, lines = QPainterPath(), QPainterPath()
        for i, card in enumerate(self.cards):
            leaf = pattern(card).front
            art.addPath(leaf.art.translated(card.width, i*card.height))
            lines.addPath(leaf.slits.translated(card.width, i*card.height))

        # Keep full sheet bounds even when the importer discards SVG whitespace.
        # Two small fold starts anchor the height for hand-creased cards.
        if not self.score:
            for y, dy in ((0, 1), (height, -1)):
                lines.moveTo(width/2, y)
                lines.lineTo(width/2, y+dy)
        lines.moveTo(0, height/2)
        lines.lineTo(width, height/2)
        layers = [("Card-Basic-Cut", art, "#ffffff", True)]
        if self.score:
            crease = QPainterPath()
            crease.moveTo(width/2, 0)
            crease.lineTo(width/2, height)
            layers.append(("Fold-Score", crease, "#0074ff", False))
        return Sheet("two-cards.svg", "Card", "White Dove", LETTER, "#ffffff",
                     (width, height), layers, 2, self.sets, lines)

    def inserts(self):
        groups = {}
        for card in self.cards:
            groups.setdefault((card.insert_stock, card.insert.lower()), []).append(card)
        pages = []
        for group in groups.values():
            # R20 inserts are interchangeable even for different designs or mount types.
            stock = group[0]
            batch = replace(stock, copies=len(group)*self.sets,
                            four_inserts=self.fill and stock.can_cut_four)
            for page in sheets(pattern(batch), inserts_only=True):
                pages.append(replace(page, filename=f"insert-{len(pages)+1}.svg"))
        return pages


@dataclass(frozen=True)
class SheetPreset:
    """Keep snapshots of both fronts, independent of the individual card library."""
    job: LetterPair
    names: tuple[str, str]
    lighting: tuple[tuple[int, int, int], tuple[int, int, int]]
    half: int
    view: int
    opening: int
    keep_colors: bool

    def __post_init__(self):
        if type(self.keep_colors) is not bool:
            raise ValueError("Invalid palette preference.")
        if len(self.names) != 2 or not all(isinstance(n, str) for n in self.names):
            raise ValueError("Invalid sheet card names.")
        if len(self.lighting) != 2 or any(len(values) != 3 for values in self.lighting):
            raise ValueError("Invalid foil settings.")
        for values, limits in ((self.lighting[0], (100, 100, 1)), (self.lighting[1], (100, 100, 1)),
                               ((self.half, self.view, self.opening), (1, 2, 100))):
            if any(type(n) is not int or not 0 <= n <= limit for n, limit in zip(values, limits)):
                raise ValueError("Invalid sheet preview settings.")

    @classmethod
    def from_dict(cls, fields):
        try:
            job = fields["job"]
            if any("design" not in job[side] for side in ("top", "bottom")):
                raise ValueError("Missing card design.")
            pair = LetterPair(Card(**job["top"]), Card(**job["bottom"]),
                              job["sets"], job["fill"], job["score"])
            if not isinstance(fields["names"], list):
                raise ValueError("Invalid sheet card names.")
            return cls(pair, tuple(fields["names"]), tuple(map(tuple, fields["lighting"])),
                       fields["half"], fields["view"], fields["opening"], fields["keep_colors"])
        except (KeyError, TypeError) as error:
            raise ValueError("Incomplete sheet preset.") from error


def load_sheet_presets():
    file = user_folder() / "sheet-presets.json"
    if not file.exists():
        return {}
    data = json.loads(file.read_text("utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("sheets"), dict):
        raise ValueError("Unsupported sheet preset file.")
    return {name: SheetPreset.from_dict(fields) for name, fields in data["sheets"].items()}


def write_sheet_presets(presets):
    # Separate files also keep sheets safe when an older app saves a card.
    write_preset_file(user_folder() / "sheet-presets.json",
                      {"version": 1, "sheets": {name: asdict(preset) for name, preset in presets.items()}})


def instructions(job, inserts):
    spares = sum(page.pieces*page.repeats for page in inserts) - 2*job.sets
    extra = ""
    if spares:
        extra = f" Save {spares} extra insert{'s' if spares > 1 else ''}."
    yield "Set up the white sheet", (
        "Use one portrait 8½ × 11 in White Dove sheet per pair on a regular 12 × 12 in mat. "
        "Upload two-cards.svg by itself. Keep it at 8½ × 11 in (215.9 × 279.4 mm). "
        "The two fronts are on the right. The paper edges form the outside of both cards."
        f" This job makes {job.sets*2} cards.{extra}")
    fold = ("Change the blue vertical line to Score and Attach it to the card. Never cut this line."
            if job.score else "Two 1 mm cuts at the top and bottom mark where to crease by hand.")
    yield "Check the mat before cutting", (
        f"Keep the artwork, slots and horizontal center cut on Basic Cut. {fold} "
        "Choose On Mat and a 12 × 12 in work area. Match the upper-left corner of the actual "
        "Letter sheet to the upper-left corner of the full layout on the mat grid. "
        "Check that the crosscut runs edge to edge exactly 5½ in from the top. "
        "Do not shrink, rearrange or rotate the design. Test on scrap first.")
    yield "Separate and fold", (
        f"Cut {job.sets} white sheet{'s' if job.sets > 1 else ''}. Each makes two 8½ × 5½ in blanks. "
        "If a tiny tab remains at an edge, finish the center cut by hand. "
        "With the design on the right, fold vertically at 4¼ in (107.95 mm). "
        "Each folded card is 4¼ × 5½ in.")
    for page in inserts:
        yield f"Cut {page.filename}", (
            f"Use a fresh canvas and upload only {page.filename}. Choose Basic Cut on "
            f"{color_name(page.color)} {stock_label(page.stock)}, {page.sheet}. "
            f"Cut {page.repeats} sheet{'s' if page.repeats > 1 else ''} with "
            f"{page.pieces} insert{'s' if page.pieces > 1 else ''} per sheet. "
            "Keep the 97.95 × 129.70 mm rectangles intact. Save any extras.")
    for half, card in zip(HALVES, job.cards):
        mount = ("Tuck all four corners through the diagonal slits from inside."
                 if card.slots else "Center the insert and tape the edges clear of all openings.")
        yield f"{half} half · {card.title}", (
            f"Use one {color_name(card.insert)} {card.insert_stock} insert with its good side "
            f"facing the design. {mount} Write your message by hand.")


def export_pair(job, destination):
    for half, card in zip(HALVES, job.cards):
        try:
            checked_pattern(card)
        except ValueError as error:
            raise ValueError(f"{half} card — {error}") from error
    inserts = job.inserts()
    pages = [job.card_sheet(), *inserts]
    steps = list(instructions(job, inserts))
    lines = [TITLE, *(summary(page) for page in pages)]
    for n, (heading, body) in enumerate(steps, 1):
        lines.extend(("", f"{n}. {heading}", body))
    return save_job(destination, "two-r20", pages, "\n".join(lines)+"\n",
                    illustrated_steps(TITLE, pages, steps))
