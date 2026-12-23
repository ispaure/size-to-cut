"""A separate SVG per layout keeps paper colours on separate mats."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from PySide6.QtCore import QMarginsF, QRectF, Qt
from PySide6.QtGui import QColor, QPageSize, QPainter, QPdfWriter, QPen

from .cards import INSET, REFERENCES
from .guide import guide, illustrated
from .sheets import sheets
from .stock import color_name
from .geometry import inside, pattern
from .paper import one_piece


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


def print_grid(card):
    """Leave 7 mm print margins and 3 mm between trimmed inserts."""
    page = (210, 297) if card.printer == "A4" else (215.9, 279.4)
    w, h = card.width-2*INSET, card.height-2*INSET
    choices = []
    for rotated, (width, height) in enumerate(((w, h), (h, w))):
        cols = int((page[0]-11) / (width+3))
        rows = int((page[1]-11) / (height+3))
        choices.append((cols, rows, bool(rotated)))
    return max(choices, key=lambda item: item[0]*item[1])


def message_pdf(file, design):
    """Pack one actual-size message panel per recipient without shrinking the type."""
    card = design.card
    doc = QPdfWriter(str(file))
    doc.setResolution(254)
    doc.setPageSize(QPageSize(QPageSize.PageSizeId.A4 if card.printer == "A4"
                              else QPageSize.PageSizeId.Letter))
    doc.setPageMargins(QMarginsF(0, 0, 0, 0))
    painter = QPainter(doc)
    if not painter.isActive():
        raise OSError("Could not open the printable message file")
    cols, rows, rotated = print_grid(card)
    w, h = design.inserts[0]
    dx, dy = (h+3, w+3) if rotated else (w+3, h+3)
    try:
        painter.scale(10, 10)
        painter.setPen(QPen(QColor("#888888"), .15, Qt.PenStyle.DashLine))
        for index, name in enumerate(card.recipients * card.copies):
            slot = index % (cols*rows)
            if index and not slot and not doc.newPage():
                raise OSError("Cannot write the next page of message.pdf")
            painter.save()
            painter.translate(7 + slot%cols*dx, 7 + slot//cols*dy)
            if rotated:
                painter.translate(h, 0)
                painter.rotate(90)
            painter.drawRect(QRectF(0, 0, w, h))
            painter.translate(-INSET, -INSET)
            painter.fillPath(inside(card, name), QColor("#233531"))
            painter.restore()
    finally:
        painter.end()


def write_files(folder, design):
    card = design.card
    pages = list(sheets(design))
    with (folder / "materials.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["file", "material", "color", "width_mm", "height_mm", "quantity",
                         "sheets", "pieces_per_sheet", "color_name", "stock_name", "sheet", "pack_reference"])
        for page in pages:
            (folder / page.filename).write_bytes(svg(page.size, page.layers))
            writer.writerow([page.filename, page.material, page.color, *[round(n, 3) for n in page.size],
                             page.pieces*page.repeats, page.repeats, page.pieces, color_name(page.color),
                             page.stock, page.sheet, REFERENCES.get(page.stock, "")])
        if not design.inside.isEmpty():
            message_pdf(folder / "message.pdf", design)
            cols, rows, _ = print_grid(card)
            capacity = cols*rows
            writer.writerow(["message.pdf", "Print and trim", "#ffffff",
                             *[round(n, 3) for n in design.inserts[0]], card.quantity,
                             (card.quantity+capacity-1)//capacity, capacity, "White", "Printer paper", card.printer, ""])
    (folder / "Instructions.txt").write_text(guide(design), encoding="utf-8")
    (folder / "Start here.html").write_text(illustrated(design, pages), encoding="utf-8")


def export(card, destination: Path):
    if not card.fits:
        raise ValueError(card.fit_error)
    design = pattern(card)
    for side, leaf in (("Front", design.front), ("Inner panel", design.extra)):
        if leaf and not one_piece(leaf, card.height):
            raise ValueError(f"{side} may contain a loose piece. Increase the design size "
                             "or use a larger card and check the cut layout.")
    with TemporaryDirectory(dir=destination) as staging:
        folder = Path(staging) / card.design
        folder.mkdir()
        write_files(folder, design)
        target = destination / card.design
        index = 1
        while target.exists():
            index += 1
            target = destination / f"{card.design}-{index}"
        folder.rename(target)
        return target
