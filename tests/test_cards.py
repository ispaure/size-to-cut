"""Physical cut constraints, the design catalogue and portable files."""
import csv
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from tests import support
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter, QPainterPathStroker, QTransform
from PySide6.QtSvg import QSvgRenderer
from size_to_cut.app import create_application
from size_to_cut.cards import Card, DESIGNS, FOIL, INSET, LEVELS, SIZES, TEMPLATES, load_presets, write_presets
from size_to_cut.export import export, path_data
from size_to_cut.geometry import pattern
from size_to_cut.motifs import contours, motif
from size_to_cut.preview import project


class CardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application()

    def test_distinct_templates(self):
        self.assertGreaterEqual(len(DESIGNS), 119)
        self.assertEqual(len(DESIGNS), len(TEMPLATES))
        self.assertEqual({d["level"] for d in TEMPLATES}, set(LEVELS))
        self.assertEqual(len({path_data(motif(key), True) for key in DESIGNS}), len(DESIGNS))

    def test_easy_to_weed_shapes_have_room_to_lift(self):
        # A long, skinny cut can have a large bounding box. Inset each opening
        # by 2 mm and check there is still material to pick up at default R20.
        stroke = QPainterPathStroker()
        zoom = QTransform.fromScale(10, 10)
        items = [t for t in TEMPLATES if t["collection"] == "Easy to weed"]
        self.assertGreaterEqual(len(items), 13)
        for item in items:
            key = item["id"]
            self.assertNotIn("rows", item)
            for variant, limit in (("Simple", 7), ("Complex", 15)):
                with self.subTest(key=key, variant=variant):
                    card = Card(design=key, variant=variant)
                    front = pattern(card).front
                    self.assertLessEqual(front.openings, limit)
                    scale = front.art.boundingRect().width() / motif(key, variant).boundingRect().width()
                    stroke.setWidth(10 * 4 / scale)
                    for i, path in enumerate(contours(key, variant)):
                        hole = zoom.map(path)
                        self.assertFalse(hole.subtracted(stroke.createStroke(hole)).isEmpty(), i)

    def test_no_overlapping_cuts_or_fragile_bridges(self):
        stroke = QPainterPathStroker()
        stroke.setWidth(3)
        for key in DESIGNS:
            paths = contours(key)
            for i, path in enumerate(paths):
                with self.subTest(key=key, outline=i):
                    enlarged = QTransform.fromScale(10, 10).map(path)
                    self.assertEqual(len(enlarged.simplified().toSubpathPolygons()), 1)
                border = stroke.createStroke(path)
                self.assertEqual(path.currentPosition(), path.pointAtPercent(0))
                for j, other in enumerate(paths[:i]):
                    with self.subTest(key=key, i=i, j=j):
                        self.assertFalse(path.intersects(other) or border.intersects(other))

    def test_clearance_at_all_sizes(self):
        for key in DESIGNS:
            for size in SIZES:
                for greeting in ("", "Merry Christmas"):
                    card = Card(design=key, size=size, scale=100, greeting=greeting)
                    front = pattern(card).front
                    with self.subTest(key=key, size=size, greeting=greeting):
                        self.assertTrue(QRectF(INSET, card.window_top+INSET, *pattern(card).inserts[0])
                                        .contains(front.art.boundingRect()))
                        self.assertFalse(front.art.intersects(front.slits))
                        self.assertFalse(front.error)

    def test_sheet_rotation_and_folds(self):
        card = Card(sheet="Letter · 8.5 × 11 in")
        self.assertTrue(card.fits)
        self.assertFalse(replace(card, trifold=True).fits)
        for size in SIZES:
            card = Card(size=size, trifold=True, insert_stock=FOIL, sheet="12 × 24 in")
            self.assertTrue(card.fits)
            self.assertLess(card.flap, card.width)
            self.assertAlmostEqual(card.folds[-1]+card.width, card.blank[0])
            for tick in range(101):
                base, extra, front = project(card, tick/100)
                self.assertEqual(base[2][0], front[2][0])
                self.assertEqual(base[2][1], extra[2][0])

    def test_svg_and_materials(self):
        card = Card(trifold=True, insert_stock=FOIL, sheet="12 × 24 in", greeting="Joyeux Noël!", score=True)
        with tempfile.TemporaryDirectory() as tmp:
            folder = export(card, Path(tmp))
            self.assertNotEqual(folder, export(card, Path(tmp)))
            with (folder / "materials.csv").open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 2)
            for row in rows[:2]:
                file = folder / row["file"]
                self.assertTrue(QSvgRenderer(str(file)).isValid())
                root = ET.parse(file).getroot()
                for dim in ("width", "height"):
                    self.assertAlmostEqual(float(root.get(dim).removesuffix("mm")), float(row[dim+"_mm"]))
            root = ET.parse(folder / "card.svg").getroot()
            self.assertFalse((folder / "cut-only.svg").exists())
            self.assertEqual(rows[1]["pieces_per_sheet"], "2")
            paths = {child.get("id"): child.get("d") for child in root}
            self.assertEqual(paths["Fold-Score"].count("M"), 2)
            self.assertEqual(set(paths), {"Card-Basic-Cut", "Fold-Score"})
            self.assertEqual(paths["Card-Basic-Cut"].rsplit("Z", 1)[1].split()[::2], ["M", "L"]*8)
            self.assertNotIn("Z", paths["Fold-Score"])
            self.assertNotIn("Greeting-Pen", paths)
            self.assertEqual(paths["Card-Basic-Cut"].count("Z"), pattern(card).openings+1)
            self.assertFalse((folder/"message.pdf").exists())

    def test_minimal_card_without_text(self):
        card = Card(design="fir", slots=False, greeting="")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                export(replace(card, trifold=True), Path(tmp))
            folder = export(card, Path(tmp))
            self.assertFalse((folder / "message.pdf").exists())
            root = ET.parse(folder / "cut-only.svg").getroot()
            self.assertEqual([path.get("id") for path in root], ["Card-Basic-Cut"])
            self.assertEqual(root[0].get("d").count("Z"), 2)
            self.assertTrue(root[0].get("d").endswith("Z"))

    def test_rendered_cut_file_has_four_visible_slits_on_the_front(self):
        # Letter stock rotates the R20 blank. The design is on its lower half.
        card = Card(size="R20", design="fir")
        with tempfile.TemporaryDirectory() as tmp:
            file = export(card, Path(tmp)) / "cut-only.svg"
            renderer = QSvgRenderer(str(file))
            image = QImage(round(10*card.height), round(20*card.width), QImage.Format.Format_RGB32)
            image.fill(0xffffffff)
            painter = QPainter(image)
            try:
                renderer.render(painter, QRectF(0, 0, image.width(), image.height()))
            finally:
                painter.end()

        def ink(x, y):
            return min(image.pixelColor(round(10*x)+dx, round(10*y)+dy).red()
                       for dx in (-1, 0, 1) for dy in (-1, 0, 1)) < 160

        for x in (8, card.height-8):
            for y in (8, card.width-8):
                self.assertTrue(ink(x, card.width+y))
                self.assertFalse(ink(x, y))
                self.assertFalse(ink(x, card.width+y+2))

    def test_one_cut_layer_per_card_sheet_in_batch(self):
        card = Card(design="fir", size="R10", copies=5, sheet="12 × 12 in")
        with tempfile.TemporaryDirectory() as tmp:
            folder = export(card, Path(tmp))
            for name, pieces in (("cut-only.svg", 2), ("cut-only-2.svg", 1)):
                file = folder / name
                self.assertTrue(QSvgRenderer(str(file)).isValid())
                root = ET.parse(file).getroot()
                self.assertEqual(len(root), 1)
                self.assertEqual(root[0].get("id"), "Card-Basic-Cut")
                self.assertEqual(root[0].get("fill"), "none")
                self.assertEqual(root[0].get("stroke"), "#333333")
                data = root[0].get("d")
                self.assertEqual(data.count("Z"), pieces*2)
                lines = data.rsplit("Z", 1)[1].split()
                self.assertEqual(lines[::2], ["M", "L"]*4*pieces)
                self.assertEqual(len(set(lines[1::2])), 8*pieces)
            insert = ET.parse(folder / "insert.svg").getroot()
            self.assertEqual(len(insert), 1)
            self.assertEqual(insert[0].get("d").count("M"), 1)
            self.assertTrue(insert[0].get("d").endswith("Z"))

    def test_preset_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "presets.json"
            cards = {"Noël": Card(trifold=True, insert="#989898", greeting="Joyeux Noël", size="S40")}
            write_presets(cards, path)
            self.assertEqual(load_presets(path), cards)
            path.write_text(json.dumps({"version": 1, "cards": {"bad": {"design": "../"}}}))
            with self.assertRaises(ValueError):
                load_presets(path)
