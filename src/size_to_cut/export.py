"""A separate SVG per layout keeps paper colours on separate mats."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from .cards import REFERENCES
from .guide import guide, illustrated
from .sheets import sheets
from .stock import color_name
from .geometry import insert_path, pattern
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


def svg(size, layers, slits=None):
    w, h = size
    root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg",
                      width=f"{w:.3f}mm", height=f"{h:.3f}mm", viewBox=f"0 0 {w:.3f} {h:.3f}")
    for label, path, color, filled in layers:
        if path.isEmpty():
            continue
        data = path_data(path, filled)
        if label == "Card-Basic-Cut" and slits is not None and not slits.isEmpty():
            # A second path can become a separate mat. Use one centerline path
            # so the open slits stay visible and do not get a return cut (Z).
            data += " " + path_data(slits, False)
            style = {"fill": "none", "stroke": "#333333", "stroke-width": "0.15"}
        elif filled:
            style = {"fill": color, "fill-rule": "evenodd"}
        else:
            style = {"fill": "none", "stroke": color, "stroke-width": "0.15"}
        ET.SubElement(root, "path", id=label, d=data, **style)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def write_files(folder, pages, instructions, html):
    with (folder / "materials.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["file", "material", "color", "width_mm", "height_mm", "quantity",
                         "sheets", "pieces_per_sheet", "color_name", "stock_name", "sheet", "pack_reference"])
        for page in pages:
            (folder / page.filename).write_bytes(svg(page.size, page.layers, page.slits))
            writer.writerow([page.filename, page.material, page.color, *[round(n, 3) for n in page.size],
                             page.pieces*page.repeats, page.repeats, page.pieces, color_name(page.color),
                             page.stock, page.sheet, REFERENCES.get(page.stock, "")])
    (folder / "Instructions.txt").write_text(instructions, encoding="utf-8")
    (folder / "Start here.html").write_text(html, encoding="utf-8")


def checked_pattern(card):
    if not card.fits:
        raise ValueError(card.fit_error)
    design = pattern(card)
    if design.front.error:
        raise ValueError(design.front.error)
    for side, leaf in (("Front", design.front), ("Inner panel", design.extra)):
        if leaf and not insert_path(leaf.width, card, card.slots).contains(leaf.art):
            raise ValueError(f"{side} has openings outside the colored insert.")
        if leaf and not one_piece(leaf, card.height):
            raise ValueError(f"{side} may contain a loose piece. Increase the design size "
                             "or use a larger card and check the cut layout.")
    return design


def export(card, destination: Path):
    design = checked_pattern(card)
    stem = card.design + ("-complex" if card.variant == "Complex" else "")
    pages = list(sheets(design))
    return save_job(destination, stem, pages, guide(design), illustrated(design, pages))


def save_job(destination, stem, pages, instructions, html):
    with TemporaryDirectory(dir=destination) as staging:
        folder = Path(staging) / stem
        folder.mkdir()
        write_files(folder, pages, instructions, html)
        target = destination / stem
        index = 1
        while target.exists():
            index += 1
            target = destination / f"{stem}-{index}"
        folder.rename(target)
        return target
