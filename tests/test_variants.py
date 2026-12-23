"""Both versions must yield usable cut paths, connected paper and repeatable jobs."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from tests import support
from PySide6.QtGui import QPainterPathStroker, QTransform
from PySide6.QtSvg import QSvgRenderer
from size_to_cut.app import create_application
from size_to_cut.cards import Card, DESIGNS, load_presets, write_presets
from size_to_cut.details import RECIPES
from size_to_cut.export import export, path_data
from size_to_cut.geometry import insert_path, panel, pattern
from size_to_cut.motifs import contours, motif
from size_to_cut.paper import one_piece


class VariantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application()

    def test_two_distinct_versions_per_design(self):
        self.assertEqual(set(RECIPES), set(DESIGNS))
        versions = set()
        for key in DESIGNS:
            with self.subTest(key=key):
                self.assertGreater(len(contours(key, "Complex")), len(contours(key)))
                for version in ("Simple", "Complex"):
                    versions.add(path_data(motif(key, version), True))
        self.assertEqual(len(versions), len(DESIGNS)*2)

    def test_complex_cuts_are_closed_and_separate(self):
        stroke = QPainterPathStroker()
        stroke.setWidth(3)
        zoom = QTransform.fromScale(10, 10)
        for key in DESIGNS:
            with self.subTest(key=key):
                paths = contours(key, "Complex")
                for i, path in enumerate(paths):
                    self.assertEqual(path.currentPosition(), path.pointAtPercent(0), i)
                    self.assertEqual(len(zoom.map(path).simplified().toSubpathPolygons()), 1, i)
                    guard = stroke.createStroke(path)
                    adjacent = [j for j, other in enumerate(paths[:i])
                                if path.intersects(other) or guard.intersects(other)]
                    self.assertFalse(adjacent, (i, adjacent))

    def test_complex_paper_with_slots_stencil_and_small_flap(self):
        for key in DESIGNS:
            with self.subTest(key=key):
                card = Card(design=key, variant="Complex")
                self.assertTrue(one_piece(panel(card), card.height))
                small = replace(card, size="R10", trifold=True, flap_design=key, scale=60,
                                greeting="JOY", border="Laurel")
                for flap in (True, False):
                    leaf = panel(small, flap)
                    self.assertFalse(leaf.error)
                    self.assertTrue(one_piece(leaf, small.height), flap)

    def test_version_round_trip_and_existing_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "presets.json"
            file.write_text(json.dumps({"version": 2, "cards": {"Tree": {"design": "fir"}}}))
            cards = load_presets(file)
            self.assertEqual(cards["Tree"], Card(design="fir", variant="Simple"))
            cards["Winter"] = replace(cards["Tree"], variant="Complex", greeting="NOEL")
            write_presets(cards, file)
            self.assertEqual(load_presets(file), cards)
            with self.assertRaises(ValueError):
                replace(cards["Tree"], variant="unknown")

    def test_svg_matches_complex_preview_on_both_panels(self):
        card = Card(design="fir", flap_design="cap", variant="Complex",
                    greeting="OH JOY", trifold=True, sheet="12 × 24 in")
        design = pattern(card)
        for leaf, key in [(design.front, card.design), (design.extra, card.flap_design)]:
            self.assertEqual(leaf.openings, len(contours(key, "Complex"))
                             + len(leaf.letters.toSubpathPolygons()))
        with tempfile.TemporaryDirectory() as tmp:
            folder = export(card, Path(tmp))
            self.assertEqual(folder.name, "fir-complex")
            svg = folder / "cut-only.svg"
            self.assertTrue(QSvgRenderer(str(svg)).isValid())
            layer = ET.parse(svg).find(".//*[@id='Card-Basic-Cut']")
            self.assertEqual(len(ET.parse(svg).getroot()), 1)
            self.assertEqual(layer.attrib["d"].count("Z"), 1 + design.openings)
            self.assertEqual(layer.attrib["d"].count("M"), 1 + design.openings + 8)
            for name in ("Start here.html", "Instructions.txt"):
                self.assertIn(card.title, (folder / name).read_text("utf-8"))

    def test_all_openings_stay_over_the_short_insert(self):
        for key in DESIGNS:
            for version in ("Simple", "Complex"):
                card = Card(size="5 × 7", design=key, flap_design=key, trifold=True,
                            sheet="12 × 24 in", scale=100, variant=version,
                            greeting="MERRY CHRISTMAS", border="Starlight")
                with self.subTest(key=key, version=version):
                    for leaf in (pattern(card).front, pattern(card).extra):
                        backing = insert_path(leaf.width, card, True)
                        self.assertTrue(backing.contains(leaf.art))
                        self.assertFalse(leaf.art.intersects(leaf.slits))
                        self.assertFalse(leaf.error)
