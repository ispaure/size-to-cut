"""Shop-floor checks for the full Letter sheet, half-sheet fronts and stock totals."""
import csv
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from tests import support
from PySide6.QtSvg import QSvgRenderer
from size_to_cut.app import create_application
from size_to_cut.cards import Card, DESIGNS, ESSENTIALS, FOIL, LETTER, SMALL, load_presets, write_presets
from size_to_cut.export import export, path_data
from size_to_cut.geometry import pattern
from size_to_cut.letter import LetterPair, export_pair
from size_to_cut.stock import PACKS
from size_to_cut.window import MainWindow, PairDialog


class LetterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.first = Card(design="fir", greeting="NOEL", insert_stock=FOIL,
                          insert=PACKS[FOIL]["Red"], variant="Complex")
        self.second = replace(self.first, design="globe", greeting="JOY", border="Laurel")
        self.pair = LetterPair(self.first, self.second)

    def test_two_fronts_one_crosscut_no_perimeter(self):
        folder = export_pair(self.pair, self.folder)
        file = folder / "two-cards.svg"
        self.assertTrue(QSvgRenderer(str(file)).isValid())
        svg = ET.parse(file).getroot()
        self.assertEqual(svg.get("viewBox"), "0 0 215.900 279.400")
        self.assertEqual([p.get("id") for p in svg], ["Card-Basic-Cut"])
        data = svg[0].get("d")
        top = pattern(self.first).front.art.translated(107.95, 0)
        bottom = pattern(self.second).front.art.translated(107.95, 139.7)
        self.assertTrue(data.startswith(path_data(top, True)+" "+path_data(bottom, True)))
        self.assertEqual(data.count("Z"), pattern(self.first).openings+pattern(self.second).openings)
        self.assertEqual(data.rsplit("Z", 1)[1].split()[::2], ["M", "L"]*11)
        split = "M 0.0000,139.7000 L 215.9000,139.7000"
        self.assertEqual(data.count(split), 1)
        self.assertTrue(data.endswith(split))
        self.assertIn("M 107.9500,0.0000 L 107.9500,1.0000", data)
        self.assertIn("M 107.9500,279.4000 L 107.9500,278.4000", data)
        for name in ("Instructions.txt", "Start here.html"):
            text = (folder/name).read_text("utf-8")
            for phrase in ("12 × 12", "5½ in", "4¼ in", "two-cards.svg", "Top half", "Bottom half"):
                self.assertIn(phrase, text)

    def test_score_and_tape_keep_fold_off_the_blade(self):
        card = replace(self.first, slots=False)
        folder = export_pair(LetterPair(card, card, score=True), self.folder)
        svg = ET.parse(folder/"two-cards.svg").getroot()
        self.assertEqual([p.get("id") for p in svg], ["Card-Basic-Cut", "Fold-Score"])
        self.assertEqual(svg[0].get("d").rsplit("Z", 1)[1].split()[::2], ["M", "L"])
        self.assertEqual(svg[1].get("d"), "M 107.9500,0.0000 L 107.9500,279.4000")
        self.assertIn("Attach", (folder/"Instructions.txt").read_text("utf-8"))

    def test_four_inserts_on_one_letter_foil_sheet(self):
        job = replace(self.pair, sets=2)
        folder = export_pair(job, self.folder)
        with (folder/"materials.csv").open(encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual([(r["quantity"], r["sheets"], r["pieces_per_sheet"]) for r in rows],
                         [("4", "2", "2"), ("4", "1", "4")])
        self.assertEqual(rows[1]["pack_reference"], "9515852593")
        insert = ET.parse(folder/"insert-1.svg").getroot()
        self.assertEqual(insert.get("viewBox"), "0 0 198.900 262.400")
        self.assertEqual(len(insert), 1)
        self.assertEqual(insert[0].get("d").count("Z"), 4)
        paths = job.inserts()[0].layers[0][1].toSubpathPolygons()
        boxes = [path.boundingRect() for path in paths]
        self.assertEqual(len(boxes), 4)
        for i, box in enumerate(boxes):
            self.assertAlmostEqual(box.width(), 97.95)
            self.assertAlmostEqual(box.height(), 129.7)
            self.assertLessEqual(box.right(), 203.2)
            self.assertLessEqual(box.bottom(), 266.7)
            self.assertFalse(any(box.intersects(other) for other in boxes[:i]))

    def test_partial_sheets_different_colors_and_six_inch_stock(self):
        def counts(job):
            return [(p.sheet, p.pieces, p.repeats) for p in job.inserts()]
        self.assertEqual(counts(self.pair), [(LETTER, 4, 1)])
        self.assertEqual(counts(replace(self.pair, fill=False)), [(LETTER, 2, 1)])
        self.assertEqual(counts(replace(self.pair, sets=3, fill=False)), [(LETTER, 4, 1), (LETTER, 2, 1)])
        blue = replace(self.first, insert=PACKS[FOIL]["Blue"])
        two_colors = LetterPair(self.first, blue)
        self.assertEqual(counts(two_colors), [(LETTER, 4, 1), (LETTER, 4, 1)])
        self.assertEqual([p.color for p in two_colors.inserts()], [self.first.insert, blue.insert])
        solid = replace(self.first, insert_stock=ESSENTIALS)
        self.assertEqual(counts(LetterPair(solid, solid)), [(SMALL, 1, 2)])
        self.assertEqual(counts(LetterPair(solid, self.first)), [(SMALL, 1, 1), (LETTER, 4, 1)])
        self.assertEqual(counts(replace(self.pair, sets=50)), [(LETTER, 4, 25)])

    def test_christian_collection_and_both_versions_on_letter(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        editor.search.setText("christian")
        christian = [key for key, item in DESIGNS.items() if item["collection"] == "Christian"]
        self.assertGreaterEqual(len(christian), 10)
        self.assertEqual(editor.count.text(), f"{len(christian)} designs")
        editor.search.clear()
        editor.collection.setCurrentText("Christian")
        self.assertEqual(editor.count.text(), f"{len(christian)} designs")
        for key in christian:
            with self.subTest(key=key):
                card = Card(design=key, greeting="NOEL")
                pair = LetterPair(card, replace(card, variant="Complex"))
                target = export_pair(pair, self.folder)
                file = target / "two-cards.svg"
                self.assertTrue(QSvgRenderer(str(file)).isValid())
                layer = ET.parse(file).getroot()[0]
                count = sum(pattern(c).openings for c in pair.cards)
                self.assertEqual(layer.get("d").count("Z"), count)

    def test_invalid_second_front_stops_job(self):
        bad = replace(self.second, greeting="W"*40)
        with self.assertRaisesRegex(ValueError, "Bottom card"):
            export_pair(LetterPair(self.first, bad), self.folder)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_pair_dialog_saved_presets_and_foil_override(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        original = editor.card
        saved = {"Alice": replace(self.first, size="5 × 7", trifold=True, copies=10),
                 "Bob": replace(self.second, insert_stock=ESSENTIALS)}
        dialog = PairDialog(original, saved, editor)
        self.addCleanup(dialog.close)
        dialog.show()
        self.app.processEvents()
        self.assertEqual(dialog.job.top, saved["Alice"])
        self.assertEqual(dialog.job.bottom, saved["Bob"])
        dialog.paper.setCurrentIndex(1)
        dialog.sets.setValue(2)
        self.assertIn("4 cards", dialog.totals.text())
        self.assertIn("1 insert sheet", dialog.hint.text())
        for card in dialog.job.cards:
            self.assertEqual((card.size, card.trifold, card.copies), ("R20", False, 1))
        dialog.tabs.button(1).click()
        self.assertTrue(dialog.preview.backing)
        self.assertFalse(dialog.grab().isNull())
        self.assertEqual(editor.card, original)
        self.assertTrue(saved["Alice"].trifold)
        self.assertEqual(saved["Bob"].insert_stock, ESSENTIALS)
        with patch("size_to_cut.window.QFileDialog.getExistingDirectory", return_value=str(self.folder)), \
                patch("size_to_cut.window.QDesktopServices.openUrl"):
            dialog.submit.click()
        self.assertTrue((self.folder/"two-r20"/"two-cards.svg").exists())

    def test_single_editor_can_save_four_up_foil(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        editor.load(self.first)
        editor.pairs.setCurrentIndex(2)
        self.assertEqual(editor.card.insert_count, 4)
        self.assertIn("3 spares", editor.quantity.text())
        path = self.folder/"presets.json"
        write_presets({"Red":editor.card}, path)
        editor.load(load_presets(path)["Red"])
        self.assertEqual(editor.pairs.currentIndex(), 2)
        svg = ET.parse(export(editor.card, self.folder)/"insert.svg").getroot()
        self.assertEqual(svg[0].get("d").count("Z"), 4)
        editor.size.setCurrentIndex(2)
        self.assertEqual(editor.card.insert_count, 2)
        self.assertFalse(editor.pairs.model().item(2).isEnabled())
