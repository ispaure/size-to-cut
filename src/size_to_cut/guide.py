"""Shared assembly instructions for the editor and both offline guides."""
from html import escape

from .cards import FOIL, INCH
from .sheets import sheets
from .stock import color_name, stock_label


def dimensions(size):
    w, h = size
    return f"{w:.2f} × {h:.2f} mm ({w/INCH:.3f} × {h/INCH:.3f} in)"


def steps(design):
    card = design.card
    tools = (f"Use flat cardstock on a regular machine mat. Card — {stock_label(card.front_stock)}, "
             f"{card.sheet}. Insert — {stock_label(card.insert_stock)}, {card.insert_sheet}. "
             "Match the color by eye. Screen colors are approximate.")
    if design.inside.isEmpty():
        tools += " No printer needed."
    if card.spare:
        tools += " One spare insert is included. Save it for another card."
    yield "Gather your paper", tools
    setup = ("In Design Space, start a new project. Upload the first card SVG as a vector and add it "
             "to the canvas. Check the overall width and height against the file list. Each file "
             "already contains the pieces for one sheet. Keep the layout together.")
    yield "Upload one SVG at a time", setup
    operations = "Keep the outer edge, decorative openings and any corner slots on Basic Cut."
    if card.score:
        operations += (" Change the blue fold lines to Score before cutting. Use a compatible scoring tool "
                       "or delete these lines and crease by hand. Never cut through a fold.")
    if not design.pen.isEmpty():
        operations += " Set the front greeting to Pen for outline lettering or delete it. Never cut the letters."
    if not card.score and design.pen.isEmpty():
        operations += " This job needs only a blade. There are no fold lines or letters to cut."
    operations += (" Select all layers of this sheet and use Attach if there are multiple layers. "
                   "Choose Make, check the mat preview, choose the material that matches the paper, "
                   "load the mat and cut. Repeat only as indicated in the file list.")
    if design.fine:
        operations += " Fine openings on this design deserve a test cut on scrap first."
    yield "Cut the card", operations
    sizes = " and ".join(dimensions(size) for size in design.inserts)
    stock = (" Use the blade on the foil cardstock. "
             "No foil transfer tool is involved." if card.insert_stock == FOIL else "")
    yield "Cut the colored rectangles", (
        f"Start a fresh canvas for each insert SVG. Use {color_name(card.insert)} cardstock.{stock} "
        f"Keep all rectangles on Basic Cut. Attach if needed and cut. Each card uses {sizes}. "
        "Keep the solid rectangles. The loose shapes from the front window are waste.")
    marks = " and ".join(f"{x:.2f} mm ({x/INCH:.3f} in)" for x in card.folds)
    yield "Crease the blank", (
        f"Separate any blanks. Rotate each blank as needed. Place one with the design on the right and the outside facing up. "
        f"Each unfolded card measures {dimensions(card.blank)}. The finished width is {card.width:.2f} mm. "
        f"Measure from the left edge of this blank at {marks}. "
        "Use a ruler to crease from top to bottom here if you did not machine-score it.")
    mount = "Turn the blank over from left to right. The front window is now on your left. "
    if card.slots:
        mount += ("With its best side toward the window, slide two corners of the colored sheet into the "
                  "diagonal slots from the inside. Gently bow the insert to tuck in the other two. "
                  "Flatten it. The four tips show through on the front and disappear under the card "
                  "on the inside. Keep the insert rectangular. No trimming or glue required.")
    else:
        mount += "Center the insert behind the window, good side facing out. Tape the edges clear of the openings."
    if card.trifold:
        mount += " Use the wider insert on the left and the narrower one on the right."
    yield "Fit the backing", mount
    finish = ""
    if not design.inside.isEmpty():
        finish = (f"Print message.pdf once on {card.printer} at 100% or Actual Size. "
                  "Cut along the dashed borders and glue one message to each blank center or back panel. ")
    elif card.handwrite:
        finish = "Write by hand on the blank panel inside. "
    if card.trifold:
        finish += "Fold the shorter right panel inward first. "
    yield "Finish your card", finish + "Fold the left cover over the top. The design faces out."


def summary(page):
    return (f"{page.filename}  ·  {page.stock}  ·  {color_name(page.color)}  ·  {page.pieces} per sheet  ·  "
            f"Cut {page.repeats} sheet{'s' if page.repeats > 1 else ''}  ·  {dimensions(page.size)}")


def guide(design):
    pages = list(sheets(design))
    lines = [design.card.template["title"], *(summary(page) for page in pages)]
    for n, (heading, body) in enumerate(steps(design), 1):
        lines += ["", f"{n}. {heading}", body]
    return "\n".join(lines) + "\n"


def illustrated(design, pages):
    card = design.card
    figures = "".join(f'<figure><img src="{page.filename}" alt="{page.material} layout">'
                      f'<figcaption>{escape(summary(page))}</figcaption></figure>' for page in pages)
    sections = []
    for number, (heading, body) in enumerate(steps(design), 1):
        sections.append(f"<h2>{number}. {escape(heading)}</h2><p>{escape(body)}</p>")
        if number == 1:
            sections.append(f"<div>{figures}</div>")
        if number == 6 and card.slots:
            sections.append(f"""<svg width="340" height="115" viewBox="0 0 340 115">
            <path d="M5 105V5H115V105Z" fill="{card.paper}" stroke="#999"/>
            <path d="M25 90V45L45 25H100V90Z" fill="{card.insert}" stroke="#888"/>
            <path d="M25 25L45 25L25 45Z" fill="{card.paper}" stroke="#888" stroke-dasharray="3 3"/>
            <path d="M14 56L56 14 M76 65L38 37L42 49 M38 37L51 37" fill="none" stroke="#e36232" stroke-width="3"/>
            <text x="128" y="45">Inside view</text><text x="128" y="70">Tip hidden under card</text></svg>""")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Size to Cut · Start here</title>
    <style>body{{font:16px/1.55 system-ui;color:#193831;max-width:820px;margin:35px auto;padding:0 20px}}
    h2{{font-size:19px;margin-bottom:4px}}p{{margin-top:0}}div{{display:flex;flex-wrap:wrap;gap:14px}}
    figure{{flex:1;min-width:230px;background:#eff1ec;padding:18px;margin:0;break-inside:avoid}}
    img{{width:100%;height:145px;object-fit:contain;filter:drop-shadow(0 1px 2px #bbb)}}
    figcaption{{font-size:14px;margin-top:12px}}</style>
    <body><h1>{escape(card.template["title"])} · {card.quantity} card{'s' if card.quantity > 1 else ''}</h1>
    <p>Use only the SVG files in Design Space. The illustrations below are previews.</p>
    {''.join(sections)}</body></html>"""
