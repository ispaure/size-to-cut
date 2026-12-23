"""A separate SVG per piece keeps paper colours on separate mats."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen

from .cards import INCH, INSET
from .geometry import pattern


def path_data(path, closed):
    """Serialize Qt cubic paths. Keep open score lines and slots open."""
    parts = []
    i = 0
    while i < path.elementCount():
        point = path.elementAt(i)
        if point.isMoveTo() and parts and closed:
            parts.append("Z")
        command = "M" if point.isMoveTo() else "C" if point.isCurveTo() else "L"
        parts.append(command)
        for _ in range(3 if command == "C" else 1):
            point = path.elementAt(i)
            parts.append(f"{point.x:.4f},{point.y:.4f}")
            i += 1
    if parts and closed:
        parts.append("Z")
    return " ".join(parts)


def svg(size, layers):
    w, h = size
    root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg",
                      width=f"{w:.3f}mm", height=f"{h:.3f}mm", viewBox=f"0 0 {w:.3f} {h:.3f}")
    for label, path, color, filled in layers:
        if path.isEmpty():
            continue
        style = {"fill": color, "fill-rule": "evenodd"} if filled else {
            "fill": "none", "stroke": color, "stroke-width": "0.15"}
        ET.SubElement(root, "path", id=label, d=path_data(path, filled), **style)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def message_pdf(file, design):
    """Print a white insert at actual size, using the preview's glyph outlines."""
    doc = QPdfWriter(str(file))
    doc.setResolution(254)
    doc.setPageSize(QPageSize(QPageSize.PageSizeId.A4 if design.card.sheet.startswith("A4")
                              else QPageSize.PageSizeId.Letter))
    doc.setPageMargins(QMarginsF(0, 0, 0, 0))
    painter = QPainter(doc)
    if not painter.isActive():
        raise OSError("Could not open the printable message file")
    try:
        painter.scale(10, 10)
        painter.translate(15, 15)
        w, h = design.card.width, design.card.height
        painter.setPen(QPen(QColor("#888888"), .15, Qt.PenStyle.DashLine))
        painter.drawRect(QRectF(INSET, INSET, w - 2*INSET, h - 2*INSET))
        painter.fillPath(design.inside, QColor("#233531"))
    finally:
        painter.end()


def guide(design):
    card = design.card
    w, h = card.blank
    lines = [
        card.template["title"], "",
        f"Use flat cardstock on a standard machine mat. Allow one sheet per piece ({card.sheet}).",
        "Choose ONE card file. For a blade only, use cut-only.svg and crease by hand.",
        "For scoring or a pen greeting, use card.svg with the operation changes below.",
        f"Check the blank in Design Space is {w:.2f} × {h:.2f} mm "
        f"({w/INCH:.3f} × {h/INCH:.3f} in). Rotate to fit if needed.",
        "Ungroup once if needed. Keep the outline, windows and corner slits on Basic Cut.",
        "In card.svg, change the vertical blue line(s) to Score or delete and crease by hand.",
        "Fold positions from the left edge in mm: " + ", ".join(f"{x:.2f}" for x in card.folds),
    ]
    if not design.pen.isEmpty():
        lines.append("Set the greeting to Pen (outlined letters) or delete it. Do not cut the letters.")
    lines += ["Select all remaining card layers and Attach before Make.",
              "Upload each insert SVG separately. Cut in the contrasting stock. Try a scrap first.",
              "Turn the card over. The front window should now be on the left.",
              ("Slide the insert corners into the diagonal slots behind each window." if card.slots else
               "Centre and tape each insert behind its window, away from the cut edges.")]
    if card.trifold:
        lines.append("The narrower insert goes behind the star. Fold the star panel inward first.")
    if not design.inside.isEmpty():
        lines.append("Print message.pdf at 100% on white paper. Trim along the dashed border and "
                     "glue inside on the uncut panel.")
    lines.append("Close the front cover last.")
    return "\n".join(lines) + "\n"


def write_files(folder, design):
    card = design.card
    cuts = [
        ("Card-Basic-Cut", design.cut, card.paper, True),
        ("Slots-Basic-Cut", design.slits, "#333333", False),
    ]
    (folder / "cut-only.svg").write_bytes(svg(card.blank, cuts))
    layers = cuts + [
        ("Fold-Score", design.score, "#0074ff", False),
        ("Greeting-Pen", design.pen, card.insert, True),
    ]
    (folder / "card.svg").write_bytes(svg(card.blank, layers))
    rows = [("card.svg", "Cardstock", card.paper, *card.blank)]
    for i, size in enumerate(design.inserts):
        file = "star-insert.svg" if i else "insert.svg"
        outline = QPainterPath()
        outline.addRect(0, 0, *size)
        (folder / file).write_bytes(svg(size, [("Insert-Cut", outline, card.insert, True)]))
        rows.append((file, "Backing", card.insert, *size))
    if not design.inside.isEmpty():
        message_pdf(folder / "message.pdf", design)
        rows.append(("message.pdf", "Print and trim", "#ffffff", *design.inserts[0]))
    with (folder / "materials.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["file", "material", "color", "width_mm", "height_mm", "quantity"])
        for file, part, color, w, h in rows:
            writer.writerow([file, part, color, round(w, 3), round(h, 3), 1])
    (folder / "Instructions.txt").write_text(guide(design), encoding="utf-8")


def export(card, destination: Path):
    if not card.fits:
        raise ValueError("The unfolded card exceeds the usable sheet. Choose a larger sheet.")
    with TemporaryDirectory(dir=destination) as staging:
        folder = Path(staging) / card.design
        folder.mkdir()
        write_files(folder, pattern(card))
        target = destination / card.design
        index = 1
        while target.exists():
            index += 1
            target = destination / f"{card.design}-{index}"
        folder.rename(target)
        return target
