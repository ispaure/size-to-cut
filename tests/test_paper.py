"""A preview can hide loose islands when it shows the backing behind the front."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import support
from PySide6.QtGui import QPainterPath, QPainterPathStroker
from size_to_cut.app import create_application
from size_to_cut.cards import BORDERS, Card, DESIGNS, SIZES
from size_to_cut.export import export
from size_to_cut.geometry import Panel, border_cuts, panel, pattern
from size_to_cut.paper import one_piece


class PaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application()

    def test_disconnected_paper_stops_export(self):
        art = QPainterPath()
        art.addEllipse(10, 10, 60, 60)
        art.addEllipse(25, 25, 30, 30)
        loose = Panel(90, art, QPainterPath(), QPainterPath(), 2, False)
        self.assertFalse(one_piece(loose, 110))
        card = Card()
        with tempfile.TemporaryDirectory() as tmp, patch.object(pattern(card), "front", loose):
            with self.assertRaisesRegex(ValueError, "loose piece"):
                export(card, Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_corner_slit_can_detach_paper(self):
        card = Card()
        leaf = panel(card)
        leaf.slits = QPainterPath()
        leaf.slits.moveTo(0, 15)
        leaf.slits.lineTo(15, 0)
        self.assertFalse(one_piece(leaf, card.height))

    def test_paper_survives_smallest_cuts(self):
        for key in DESIGNS:
            for border in BORDERS:
                card = Card(size="R10", design=key, flap_design=key, trifold=True,
                            border=border, scale=60)
                with self.subTest(key=key, border=border):
                    self.assertTrue(one_piece(panel(card, True), card.height))
            card = Card(design=key)
            with self.subTest(key=key, size=card.size):
                self.assertTrue(one_piece(panel(card), card.height))

    def test_borders_clear_each_other_and_slots(self):
        stroke = QPainterPathStroker()
        stroke.setWidth(2)
        for size in SIZES:
            for border in BORDERS[1:]:
                card = Card(size=size, border=border, trifold=True, scale=100)
                for leaf in (pattern(card).front, pattern(card).extra):
                    holes = border_cuts(border, leaf.width, card.window_height)
                    with self.subTest(size=size, border=border, width=leaf.width):
                        self.assertTrue(one_piece(leaf, card.height))
                        self.assertFalse(leaf.art.intersects(leaf.slits))
                        for index, hole in enumerate(holes):
                            area = stroke.createStroke(hole)
                            self.assertFalse(any(area.intersects(other) for other in holes[:index]))

    def test_unbacked_cut_stops_export(self):
        card = Card(size="5 × 7")
        leaf = panel(card)
        leaf.art.addEllipse(40, 7, 4, 4)
        self.assertTrue(one_piece(leaf, card.height))
        with tempfile.TemporaryDirectory() as tmp, patch.object(pattern(card), "front", leaf):
            with self.assertRaisesRegex(ValueError, "outside the colored insert"):
                export(card, Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])
