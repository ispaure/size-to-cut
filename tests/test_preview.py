"""Compare the projected card faces with the physical position of the inserts."""
import unittest

from tests import support
from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QImage, QPainter, QTransform

from size_to_cut.app import create_application
from size_to_cut.cards import Card, INSET
from size_to_cut.geometry import pattern
from size_to_cut.preview import draw_card, project, quad


class CornerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_application()

    def check_face(self, card, opening, key, outside):
        design = pattern(card)
        panels = project(card, opening)
        _, width, points = next(panel for panel in panels if panel[0] == key)
        target = QTransform()
        self.assertTrue(QTransform.quadToQuad(quad(width, card.height), points, target))
        image = QImage(1440, 720, QImage.Format.Format_RGB32)
        painter = QPainter(image)
        try:
            draw_card(painter, QRectF(20, 20, 1400, 680), design, opening)
            transform = painter.transform()
        finally:
            painter.end()

        for right in (False, True):
            for bottom in (False, True):
                def shows_insert(distance):
                    x = width-distance if right else distance
                    y = card.height-distance-card.window_top if bottom else distance+card.window_top
                    pixel = transform.map(target.map(QPointF(x, y))).toPoint()
                    return image.pixelColor(pixel).red() < 150

                with self.subTest(opening=opening, key=key, slots=card.slots, right=right, bottom=bottom):
                    # A point just inside the rectangle is in the tip. Farther in,
                    # beyond the slit, the same sheet is visible from inside only.
                    self.assertEqual(shows_insert(INSET+1.4), outside == card.slots)
                    self.assertEqual(shows_insert(INSET+5), not outside)

    def test_short_insert_on_tall_white_card(self):
        card = Card(size="5 × 7", design="fir", insert="#105040")
        self.assertAlmostEqual(card.window_top, 14.05)
        self.check_face(card, 0, "front", True)
        self.check_face(card, 1, "front", False)

    def test_tips_change_faces_without_changing_insert_cuts(self):
        for slots in (True, False):
            card = Card(size="R10", trifold=True, slots=slots, insert="#105040", design="fir")
            self.check_face(card, 0, "front", True)
            self.check_face(card, .5, "extra", True)
            self.check_face(card, 1, "front", False)
            self.check_face(card, 1, "extra", False)
            self.assertEqual(pattern(card).inserts, [(w-2*INSET, card.height-2*INSET)
                                                     for w in (card.width, card.flap)])
