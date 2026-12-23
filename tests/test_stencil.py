"""Blade-cut lettering and the physical paper test."""
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from tests import support
from PySide6.QtGui import QPainterPath, QTransform
from size_to_cut.app import create_application
from size_to_cut.cards import BORDERS, Card, FONTS, SIZES
from size_to_cut.export import export
from size_to_cut.geometry import Panel, pattern
from size_to_cut.paper import one_piece
from size_to_cut.sampler import coupon, export_sample
from size_to_cut.stencil import GLYPHS, glyph
from size_to_cut.window import MainWindow


class StencilTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application()

    def test_letter_centers_are_connected(self):
        for ch in [*GLYPHS, *"9ÉÈËÇÎ"]:
            with self.subTest(letter=ch):
                shape = QTransform().translate(5, 5).scale(.65, .65).map(glyph(ch))
                self.assertTrue(one_piece(Panel(20, shape, shape, QPainterPath(), 0, True), 20))
                self.assertEqual(len(glyph(ch).simplified().toSubpathPolygons()),
                                 len(glyph(ch).toSubpathPolygons()))

    def test_greetings_clear_border_and_graphics(self):
        for size in SIZES:
            for style in FONTS:
                for text in ("OAB", "Joyeux Noël!", "Merry Christmas"):
                    card = Card(size=size, border=BORDERS[1], font=style, greeting=text)
                    leaf = pattern(card).front
                    with self.subTest(size=size, style=style, text=text):
                        self.assertFalse(leaf.error)
                        self.assertFalse(leaf.letters.isEmpty())
                        self.assertTrue(one_piece(leaf, card.height))

    def test_stencil_is_in_basic_cut(self):
        with tempfile.TemporaryDirectory() as folder:
            card = Card(design="fir", greeting="O", slots=False)
            target = export(card, Path(folder))
            svg = ET.parse(target/"cut-only.svg").getroot()
            self.assertEqual(len(svg), 1)
            self.assertEqual(svg[0].get("d").count("Z"), 4)
            self.assertFalse((target/"message.pdf").exists())
            for text in ("W"*40, "😃"):
                with self.assertRaises(ValueError):
                    export(Card(greeting=text), Path(folder))

    def test_paper_check(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        editor.greeting.setText("OAB")
        card = editor.card
        editor.gallery.setCurrentRow(0)
        self.assertEqual(editor.export_button.text(), "Export test cut")
        editor.load(card)
        self.assertEqual(editor.greeting.text(), "OAB")
        with tempfile.TemporaryDirectory() as folder:
            target = export_sample(Path(folder))
            svg = ET.parse(target/"test-cut.svg").getroot()
            self.assertEqual(svg.get("width"), "95.000mm")
            self.assertEqual(svg.get("height"), "56.000mm")
            self.assertEqual(svg[0].get("d").count("Z"), len(coupon().toSubpathPolygons()))
