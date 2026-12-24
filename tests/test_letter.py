"""Shop-floor checks for the full Letter sheet, half-sheet fronts and stock totals."""
import csv
import json
import os
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from tests import support
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QMenu
from size_to_cut.app import create_application
from size_to_cut.cards import Card, DESIGNS, ESSENTIALS, FOIL, LETTER, SMALL, load_presets, write_presets
from size_to_cut.export import export, path_data
from size_to_cut.gallery import ENTRIES
from size_to_cut.geometry import pattern
from size_to_cut.letter import LetterPair, export_pair, load_sheet_presets
from size_to_cut.stock import PACKS
from size_to_cut.window import MainWindow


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

    def test_easy_to_weed_gallery_and_paired_exports(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        editor.collection.setCurrentText("Easy to weed")
        items = [t for t in DESIGNS.values() if t["collection"] == "Easy to weed"]
        self.assertEqual(editor.count.text(), f"{len(items)} designs")
        for query, minimum in (("hearts", 3), ("music", 2), ("western", 2), ("Thai pop", 2),
                               ("rabbit", 1), ("animals", 5), ("turtle", 1), ("tortue", 1)):
            editor.search.setText(query)
            self.assertGreaterEqual(int(editor.count.text().split()[0]), minimum, query)
        for item in items:
            with self.subTest(design=item["id"]):
                front = Card(design=item["id"])
                job = LetterPair(front, replace(front, variant="Complex"))
                for card in job.cards:
                    _, caption = editor.gallery.itemDelegate().front(ENTRIES.index(item), card.variant, 1.)
                    self.assertEqual(caption, f"{pattern(card).openings} openings")
                path = export_pair(job, self.folder) / "two-cards.svg"
                self.assertTrue(QSvgRenderer(str(path)).isValid())
                self.assertEqual(ET.parse(path).getroot()[0].get("d").count("Z"),
                                 sum(pattern(c).openings for c in job.cards))

    def test_sea_turtle_search_and_both_fronts_on_letter(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        editor.search.setText("Sea Turtle")
        visible = [item["id"] for i, item in enumerate(ENTRIES) if not editor.gallery.isRowHidden(i)]
        self.assertEqual(visible, ["filigree-turtle"])
        card = Card(design=visible[0])
        pair = LetterPair(card, replace(card, variant="Complex"))
        self.assertEqual([pattern(c).openings for c in pair.cards], [52, 144])
        file = export_pair(pair, self.folder) / "two-cards.svg"
        self.assertTrue(QSvgRenderer(str(file)).isValid())
        layer = ET.parse(file).getroot()[0]
        self.assertEqual(layer.get("d").count("Z"), 52 + 144)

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

    def editor(self):
        editor = MainWindow()
        self.addCleanup(editor.close)
        editor.show()
        editor.load(self.first)
        editor.pair_button.click()
        self.app.processEvents()
        return editor

    def test_pair_edits_are_independent_and_modes_keep_drafts(self):
        editor = self.editor()
        self.assertTrue(editor.paired)
        self.assertTrue(editor.controls.isVisible())
        self.assertTrue(editor.gallery.isVisible())
        self.assertTrue(editor.sheet_preview.isVisible())
        self.assertTrue(editor.tab_bar.isVisible())
        editor.load(replace(self.second, size="5 × 7", trifold=True, copies=10))
        editor.greeting.setText("ALICE")
        editor.scale.setValue(78)
        editor.versions.button(0).click()
        editor.mount.setCurrentIndex(1)
        editor.font.setCurrentIndex(1)
        editor.grain.setValue(15)
        top = editor.card
        self.assertEqual((top.size, top.trifold, top.copies), ("R20", False, 1))
        self.assertEqual(top.variant, "Simple")
        editor.halves.button(1).click()
        self.assertEqual(editor.grain.value(), 70)
        editor.gallery.setCurrentRow(3)
        editor.greeting.setText("BOB")
        editor.border.setCurrentIndex(1)
        editor.grain.setValue(42)
        editor.choose_stock(3)
        bottom = editor.card
        self.assertEqual(bottom.variant, "Complex")
        self.assertNotEqual(top.design, bottom.design)
        self.assertEqual(editor.job.cards, (top, bottom))
        editor.halves.button(0).click()
        self.assertEqual(editor.card, top)
        self.assertEqual(editor.greeting.text(), "ALICE")
        self.assertEqual(editor.scale.value(), 78)
        self.assertEqual(editor.grain.value(), 15)
        editor.swap.click()
        self.assertEqual(editor.job.cards, (bottom, top))
        self.assertEqual(editor.half, 1)
        editor.single_button.click()
        self.assertEqual(editor.card, self.first)
        self.assertFalse(editor.shared.isVisible())
        editor.greeting.setText("SINGLE")
        editor.pair_button.click()
        self.assertEqual(editor.job.cards, (bottom, top))
        self.assertEqual(editor.card, top)
        editor.reset()
        self.assertEqual(editor.job.cards[0], bottom)
        editor.single_button.click()
        self.assertEqual(editor.greeting.text(), "SINGLE")

    def test_preset_actions_follow_selected_tab(self):
        editor = self.editor()
        top = editor.job.cards[0]
        editor.halves.button(1).click()

        class SelectPreset(QMenu):
            def exec(self, position):
                return next(action for action in self.actions() if action.data() == "Joy")

        with patch("size_to_cut.window.load_presets", return_value={"Joy": self.second}), \
                patch("size_to_cut.window.QMenu", SelectPreset):
            editor.presets.click()
        self.assertEqual(editor.card.design, self.second.design)
        self.assertEqual(editor.halves.button(1).preset, "Joy")
        editor.greeting.setText("PEACE")
        with patch.object(editor, "read_presets", return_value={}), \
                patch("size_to_cut.window.QInputDialog") as dialog, \
                patch("size_to_cut.window.write_presets") as save:
            dialog.getText.return_value = ("For Sam", True)
            editor.save_card.click()
        save.assert_called_once_with({"For Sam": editor.job.cards[1]})
        editor.swap.click()
        self.assertEqual(editor.halves.button(0).preset, "For Sam")
        self.assertEqual(editor.job.cards[1], top)
        self.assertEqual(editor.halves.button(1).preset, "")

    def test_sheet_preset_reopens_both_cards_and_controls_from_single_mode(self):
        with patch.dict(os.environ, SIZETOCUT_USER_FOLDER=str(self.folder)):
            name = "Noël & Friends"
            editor = self.editor()
            editor.load(self.first, "Tree")
            editor.light.setValue(27)
            editor.grain.setValue(31)
            editor.halves.button(1).click()
            editor.load(replace(self.second, variant="Simple", slots=False, scale=78,
                                insert=PACKS[FOIL]["Blue"]), "Globe")
            editor.sets.setValue(3)
            editor.sheet_fold.setCurrentIndex(1)
            editor.fill.setCurrentIndex(1)
            editor.reverse.setCurrentIndex(1)
            editor.light.setValue(86)
            editor.show_preview.click()
            editor.opening.setValue(65)
            editor.keep_colors.setChecked(False)
            expected = editor.sheet_snapshot()
            with patch("size_to_cut.window.QInputDialog") as dialog:
                dialog.getText.return_value = (name, True)
                editor.save_button.click()
            self.assertEqual(load_sheet_presets(), {name: expected})
            before = export_pair(editor.job, self.folder)
            editor.close()

            # A card with the same name and a changed source preset must not affect the pair.
            write_presets({name: self.first, "Tree": self.second})
            reopened = MainWindow()
            self.addCleanup(reopened.close)
            reopened.show()
            single = reopened.card
            reopened.search.setText("angel")

            class ChooseSheet(QMenu):
                def exec(self, position):
                    return next(a for a in self.actions() if a.text() == "Noël && Friends"
                                and a.data() is None)

            with patch("size_to_cut.window.QMenu", ChooseSheet):
                reopened.presets.click()
            self.assertTrue(reopened.pair_button.isChecked())
            self.assertEqual(reopened.sheet_snapshot(), expected)
            self.assertEqual(reopened.sheet_name, name)
            self.assertEqual(reopened.sheet_fold.currentIndex(), 1)
            self.assertEqual(reopened.sets.value(), 3)
            self.assertEqual(reopened.fill.currentIndex(), 1)
            self.assertEqual(reopened.card, expected.job.bottom)
            self.assertEqual(reopened.export_button.text(), "Export 6 cards")
            self.assertEqual([p.pieces for p in reopened.job.inserts()], [3, 3])
            self.assertTrue(reopened.preview.white_reverse)
            self.assertEqual(reopened.preview.opening, 65)
            self.assertFalse(reopened.keep_colors.isChecked())
            after = export_pair(reopened.job, self.folder)
            for svg in ("two-cards.svg", "insert-1.svg", "insert-2.svg"):
                self.assertEqual((before / svg).read_bytes(), (after / svg).read_bytes())
            reopened.halves.button(0).click()
            self.assertEqual(reopened.card, expected.job.top)
            self.assertEqual(reopened.grain.value(), 31)
            reopened.single_button.click()
            self.assertEqual(reopened.card, single)
            self.assertEqual(load_presets()[name], self.first)

    def test_sheet_replace_cancel_and_restore_over_edited_pair(self):
        with patch.dict(os.environ, SIZETOCUT_USER_FOLDER=str(self.folder)), \
                patch("size_to_cut.window.QInputDialog") as dialog:
            editor = self.editor()
            editor.view_buttons.button(2).click()
            dialog.getText.return_value = ("Red", True)
            editor.save_button.click()
            original = editor.sheet_snapshot()
            editor.sets.setValue(5)
            editor.sheet_fold.setCurrentIndex(1)
            editor.fill.setCurrentIndex(1)
            editor.halves.button(1).click()
            editor.load(self.second)
            with patch("size_to_cut.window.QMessageBox") as box:
                box.question.return_value = box.StandardButton.No
                editor.save_button.click()
                box.question.assert_called_once()
            self.assertEqual(load_sheet_presets()["Red"], original)
            editor.load_sheet(original, "Red")
            self.assertEqual(editor.sheet_snapshot(), original)
            self.assertEqual(editor.fill.currentIndex(), 0)
            self.assertTrue(editor.sheet_preview.backing)
            self.assertEqual([p.pieces for p in editor.job.inserts()], [4])
            editor.sets.setValue(2)
            with patch("size_to_cut.window.QMessageBox") as box:
                box.question.return_value = box.StandardButton.Yes
                editor.save_button.click()
            self.assertEqual(load_sheet_presets()["Red"].job.sets, 2)

    def test_invalid_sheet_file_does_not_overwrite_either_library(self):
        with patch.dict(os.environ, SIZETOCUT_USER_FOLDER=str(self.folder)), \
                patch("size_to_cut.window.QInputDialog") as dialog:
            editor = self.editor()
            write_presets({"Tree": self.first})
            dialog.getText.return_value = ("Winter", True)
            editor.save_button.click()
            file = self.folder / "sheet-presets.json"
            data = json.loads(file.read_text("utf-8"))
            entry = data["sheets"]["Winter"]
            for fields, key, bad in ((entry, "half", 3), (entry, "lighting", []),
                                     (entry["job"], "score", "no"), (entry["job"], "sets", 0),
                                     (entry["job"], "bottom", None), (entry["job"], "top", {})):
                with self.subTest(key=key):
                    good = fields[key]
                    fields[key] = bad
                    text = json.dumps(data)
                    file.write_text(text, "utf-8")
                    with patch("size_to_cut.window.QMessageBox") as box:
                        editor.save_button.click()
                        box.warning.assert_called_once()
                    self.assertEqual(file.read_text("utf-8"), text)
                    fields[key] = good
            self.assertEqual(load_presets(), {"Tree": self.first})

    def test_narrow_window_keeps_tabs_and_sheet_controls_readable(self):
        editor = self.editor()
        editor.resize(920, 630)
        self.app.processEvents()
        for tab in editor.halves.buttons():
            self.assertGreaterEqual(tab.height(), 50)
        self.assertEqual(editor.controls.horizontalScrollBar().maximum(), 0)

    def test_sheet_click_preset_and_export(self):
        editor = self.editor()
        rect = editor.sheet_preview.sheet_rect()
        QTest.mouseClick(editor.sheet_preview, Qt.MouseButton.LeftButton,
                         pos=QPoint(round(rect.center().x()), round(rect.bottom()-20)))
        self.assertEqual(editor.half, 1)
        editor.load(replace(self.second, insert_stock=ESSENTIALS, greeting="MERRY"))
        self.assertEqual(editor.job.cards[0].design, self.first.design)
        editor.halves.button(0).click()
        editor.match.click()
        editor.sets.setValue(2)
        self.assertEqual(editor.job.cards[1].insert, self.first.insert)
        self.assertEqual(editor.job.cards[1].insert_stock, FOIL)
        self.assertEqual(editor.job.cards[1].greeting, "MERRY")
        self.assertIn("4 cards", editor.totals.text())
        self.assertIn("1 insert sheet", editor.sheet_hint.text())
        editor.view_buttons.button(2).click()
        self.assertTrue(editor.sheet_preview.backing)
        self.assertFalse(editor.sheet_preview.grab().isNull())
        editor.view_inside()
        self.assertFalse(editor.preview.flat)
        self.assertTrue(editor.preview.isVisible())
        self.assertEqual(editor.preview.opening, 100)
        with patch("size_to_cut.window.QFileDialog.getExistingDirectory", return_value=str(self.folder)), \
                patch("size_to_cut.window.QDesktopServices.openUrl"):
            editor.export_button.click()
        folder = self.folder / "two-r20"
        self.assertTrue((folder / "two-cards.svg").exists())
        self.assertEqual(ET.parse(folder / "insert-1.svg").getroot()[0].get("d").count("Z"), 4)

    def test_packing_defaults_and_shared_choices_survive_card_changes(self):
        editor = self.editor()
        self.assertEqual(editor.fill.currentIndex(), 0)
        self.assertEqual([p.pieces for p in editor.job.inserts()], [4])
        self.assertIn("2 spares", editor.totals.text())
        editor.choose_stock(4)
        self.assertEqual([p.pieces for p in editor.job.inserts()], [4, 4])
        editor.fill.setCurrentIndex(1)
        editor.sheet_fold.setCurrentIndex(1)
        editor.sets.setValue(3)
        editor.halves.button(1).click()
        editor.load(self.second)
        self.assertFalse(editor.job.fill)
        self.assertTrue(editor.job.score)
        self.assertTrue(editor.card.score)
        self.assertEqual(editor.job.sets, 3)
        self.assertEqual([p.pieces for p in editor.job.inserts()], [3, 3])
        editor.pack.setCurrentIndex(0)
        editor.match.click()
        self.assertFalse(editor.fill.isEnabled())
        self.assertEqual([p.pieces for p in editor.job.inserts()], [1])
        editor.pack.setCurrentIndex(1)
        self.assertTrue(editor.fill.isEnabled())
        self.assertEqual(editor.fill.currentIndex(), 1)
        self.assertFalse(editor.job.fill)

    def test_invalid_stencil_on_other_tab_blocks_export(self):
        editor = self.editor()
        editor.greeting.setText("W"*40)
        editor.halves.button(1).click()
        self.assertFalse(editor.export_button.isEnabled())
        self.assertIn("Top card", editor.description.text())
        editor.halves.button(0).click()
        editor.greeting.clear()
        self.assertTrue(editor.export_button.isEnabled())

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
