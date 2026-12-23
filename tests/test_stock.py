"""Sheet counts, physical fit, and the files supplied to someone at the cutter."""
import csv
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

from tests import support
from PySide6.QtPdf import QPdfDocument
from size_to_cut.app import create_application
from size_to_cut.cards import (Card, ESSENTIALS, FOIL, INCH, LETTER, OTHER, SHEETS, SIZES,
                               SMALL, STOCK_SIZES, load_presets)
from size_to_cut.export import export
from size_to_cut.geometry import pattern
from size_to_cut.sheets import sheets
from size_to_cut.stock import PACKS, Papers
from size_to_cut.window import MainWindow


class StockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)

    def test_default_handwritten(self):
        card = Card(name="Jane\nAlex", message="Private note")
        self.assertEqual((card.front_stock, card.sheet), ("White Dove", LETTER))
        self.assertEqual((card.insert_stock, card.insert_sheet), (ESSENTIALS, SMALL))
        folder = export(card, self.base)
        self.assertEqual({p.name for p in folder.iterdir()}, {
            "cut-only.svg", "insert.svg", "materials.csv", "Instructions.txt", "Start here.html"})
        self.assertEqual([p.get("id") for p in ET.parse(folder/"cut-only.svg").getroot()],
                         ["Card-Basic-Cut", "Slots-Basic-Cut"])
        for file in folder.iterdir():
            content = file.read_text("utf-8")
            self.assertNotIn("Private note", content)
            self.assertNotIn("Jane", content)
        with (folder/"materials.csv").open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r["pack_reference"] for r in rows], ["9515852562", "9515812596"])
        self.assertEqual([r["quantity"] for r in rows], ["1", "1"])
        for file in ("Start here.html", "Instructions.txt"):
            content = (folder/file).read_text("utf-8")
            for phrase in ("cut-only.svg", "insert.svg", "No printer needed", "Attach", "Write by hand"):
                self.assertIn(phrase, content)

    def test_foil_spare_and_partial_sheet(self):
        card = Card(insert_stock=FOIL, insert=PACKS[FOIL]["Blue"])
        folder = export(card, self.base)
        insert = ET.parse(folder/"insert.svg").getroot()
        self.assertEqual(insert[0].get("d").count("Z"), 2)
        self.assertEqual(insert[0].get("fill"), card.insert)
        self.assertIn("One spare insert", (folder/"Start here.html").read_text("utf-8"))
        self.assertIn("9515852593", (folder/"materials.csv").read_text("utf-8"))
        for pair, expected in ((True, [(2, 2)]), (False, [(2, 1), (1, 1)])):
            batch = replace(card, copies=3, pair_inserts=pair)
            self.assertEqual([(p.pieces, p.repeats) for p in sheets(pattern(batch))
                              if p.material == "Insert"], expected)

    def test_fits_and_sheet_totals(self):
        for size in SIZES:
            with self.subTest(size=size):
                self.assertEqual(Card(size=size).fits, size in ("R10", "R20", "S40"))
                self.assertTrue(Card(size=size, insert_stock=FOIL).fits)
                self.assertEqual(Card(size=size, trifold=True, insert_stock=FOIL).fits, size == "R10")
            for stock in (ESSENTIALS, FOIL, OTHER):
                for sheet in SHEETS:
                    for tri in (False, True):
                        card = Card(size=size, insert_stock=stock, sheet=sheet, copies=5, trifold=tri)
                        if not card.fits:
                            continue
                        with self.subTest(size=size, stock=stock, sheet=sheet, tri=tri):
                            counts = {"Card": 0, "Insert": 0}
                            for page in sheets(pattern(card)):
                                counts[page.material] += page.pieces * page.repeats
                                for extent, side in zip(page.size, STOCK_SIZES[page.sheet]):
                                    self.assertLessEqual(extent, side - INCH/2 + 1e-6)
                                if page.material == "Insert" and stock != OTHER:
                                    self.assertEqual(page.pieces, 2 if stock == FOIL else 1)
                            self.assertEqual(counts, {"Card": 5, "Insert": 10 if tri else 6 if stock == FOIL else 5})
        with self.assertRaisesRegex(ValueError, "Insert too large"):
            export(Card(size="R30"), self.base)

    def test_batch_print(self):
        card = Card(handwrite=False, name="A\nB\nC", copies=2)
        folder = export(card, self.base)
        pdf = QPdfDocument(None)
        self.assertEqual(pdf.load(str(folder / "message.pdf")), QPdfDocument.Error.None_)
        self.assertEqual(pdf.pageCount(), 2)
        pdf.close()
        plain = export(replace(card, handwrite=True, copies=1), self.base)
        self.assertEqual((plain/"cut-only.svg").read_bytes(), (folder/"cut-only.svg").read_bytes())

    def test_legacy_presets(self):
        path = self.base/"presets.json"
        path.write_text('{"version":1,"cards":{"Old":{"sheet":"12 × 12 in","size":"R40"}}}', encoding="utf-8")
        old = load_presets(path)["Old"]
        self.assertTrue(old.fits and old.score)
        self.assertFalse(old.handwrite or old.pair_inserts)
        self.assertEqual(old.insert_stock, OTHER)

    def test_foil_preview_only(self):
        self.assertEqual(list(PACKS[FOIL]), ["Red", "Orange", "Yellow", "Green", "Blue"])
        editor = MainWindow()
        self.addCleanup(editor.close)
        editor.show()
        self.app.processEvents()
        self.assertFalse(editor.light_bar.isVisible())
        editor.pack.setCurrentIndex(1)
        self.app.processEvents()
        self.assertTrue(editor.light_bar.isVisible())
        def frame():
            return editor.preview.grab().toImage()
        saved = editor.card
        front = frame()
        editor.grain.setValue(0)
        self.assertNotEqual(front, frame())
        editor.grain.setValue(70)
        self.assertEqual(front, frame())
        editor.light.setValue(70)
        self.assertNotEqual(front, frame())
        editor.opening.setValue(100)
        back = frame()
        editor.reverse.setCurrentIndex(1)
        self.assertNotEqual(back, frame())
        editor.switch(True)
        self.app.processEvents()
        self.assertFalse(editor.light_bar.isVisible())
        flat = frame()
        editor.light.setValue(0)
        editor.grain.setValue(100)
        self.assertEqual(flat, frame())
        self.assertEqual(saved, editor.card)

    def test_switch_papers_and_favorite(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        settings = self.base/"colors.ini"
        editor.papers = Papers(settings)
        editor.size.setCurrentIndex(2)
        self.assertFalse(editor.export_button.isEnabled())
        editor.pack.setCurrentIndex(1)
        self.assertTrue(editor.export_button.isEnabled())
        self.assertEqual(editor.stock.count(), 5)
        editor.choose_stock(2)
        saved = editor.card
        editor.favorite.click()
        self.assertIn(saved.insert, Papers(settings).favorites(FOIL))
        self.assertEqual(Papers(settings).favorites(ESSENTIALS), [])
        editor.gallery.setCurrentRow(4)
        self.assertEqual(editor.card.insert, saved.insert)
        self.assertTrue(editor.card.spare)
        editor.favorite.click()
        self.assertEqual(Papers(settings).favorites(FOIL), [])
        editor.reset()
        editor.load(saved)
        self.assertEqual(editor.card, saved)
        self.assertEqual(editor.preview.card, saved)
