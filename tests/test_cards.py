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
from PySide6.QtGui import QPainterPathStroker, QTransform
from PySide6.QtPdf import QPdfDocument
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
        self.assertGreaterEqual(len(DESIGNS), 96)
        self.assertEqual(len(DESIGNS), len(TEMPLATES))
        self.assertEqual({d["level"] for d in TEMPLATES}, set(LEVELS))
        self.assertEqual(len({path_data(motif(key), True) for key in DESIGNS}), len(DESIGNS))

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
                        self.assertTrue(QRectF(INSET, INSET, *pattern(card).inserts[0])
                                        .contains(front.art.boundingRect()))
                        self.assertFalse(front.art.intersects(front.slits))
                        self.assertFalse(front.art.intersects(front.pen))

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
        card = Card(trifold=True, insert_stock=FOIL, sheet="12 × 24 in", greeting="Joyeux Noël!", handwrite=False, score=True, name="Élodie")
        with tempfile.TemporaryDirectory() as tmp:
            folder = export(card, Path(tmp))
            self.assertNotEqual(folder, export(card, Path(tmp)))
            with (folder / "materials.csv").open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 3)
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
            self.assertEqual(paths["Slots-Basic-Cut"].count("M"), 8)
            self.assertNotIn("Z", paths["Fold-Score"])
            self.assertIn("C", paths["Greeting-Pen"])
            self.assertEqual(paths["Card-Basic-Cut"].count("Z"), len(contours(card.design))+2)
            pdf = QPdfDocument(None)
            self.assertEqual(pdf.load(str(folder / "message.pdf")), QPdfDocument.Error.None_)
            self.assertEqual(pdf.pageCount(), 1)
            pdf.close()

    def test_minimal_card_without_text(self):
        card = Card(design="fir", slots=False, greeting="", message="")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                export(replace(card, trifold=True), Path(tmp))
            folder = export(card, Path(tmp))
            self.assertFalse((folder / "message.pdf").exists())
            root = ET.parse(folder / "cut-only.svg").getroot()
            self.assertEqual([path.get("id") for path in root], ["Card-Basic-Cut"])
            self.assertEqual(root[0].get("d").count("Z"), 2)

    def test_preset_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "presets.json"
            cards = {"Noël": Card(trifold=True, insert="#989898", message="a\nb", size="S40")}
            write_presets(cards, path)
            self.assertEqual(load_presets(path), cards)
            path.write_text(json.dumps({"version": 1, "cards": {"bad": {"design": "../"}}}))
            with self.assertRaises(ValueError):
                load_presets(path)
