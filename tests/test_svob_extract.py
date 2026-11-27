# -*- coding: utf-8 -*-
"""The CENDO extractor's per-page column re-anchoring.

Reading every continuation page of a community's table with the column
positions of the page that printed the header is wrong: the Zagreb table
changes layout at printed page 358, and 6,565 records came out with the birth
year glued to the death place ("1888 Jankomir") and no birth year.  These tests
pin the repair on synthetic spans, so they need neither the PDF nor PyMuPDF's
layout engine.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from acquire.crossref.svob import extract as E

#: The Zagreb header's columns: name, father, birth place, birth year,
#: death place, death year, fate.
HEADER = [60, 135, 197, 258, 288, 340, 385]


def span(x, text, y=100.0):
    return {"bbox": (x, y, x + 20, y + 8), "text": text}


def page(by_x, dy_x, fate_x, rows=6):
    out = []
    for i in range(rows):
        y = 100.0 + 10 * i
        out += [span(60, "Kraus Leo", y), span(by_x, "1898", y),
                span(dy_x, "1942", y), span(fate_x, "žrtva", y)]
    return out


class Anchors(unittest.TestCase):

    def test_the_header_page_measures_its_own_anchors(self):
        self.assertEqual(E.page_anchors(page(261, 350, 386), HEADER),
                         [261, 350, 386])

    def test_too_few_spans_leave_an_anchor_unmeasured(self):
        self.assertEqual(E.page_anchors(page(261, 350, 386, rows=2), HEADER),
                         [None, None, None])


class Reanchor(unittest.TestCase):

    REF = [261, 350, 386]            # the header page, before the change

    def test_an_unmoved_page_keeps_the_header_columns_exactly(self):
        self.assertIs(E.reanchor(HEADER, self.REF, [262, 351, 386]), HEADER)

    def test_the_wider_layout_moves_the_birth_year_column_onto_its_years(self):
        cols = E.reanchor(HEADER, self.REF, [279, 359, 386])
        self.assertEqual(round(cols[0]), 60)                 # name pinned
        self.assertEqual(round(cols[3]), 258 + 18)           # birth year
        self.assertEqual(round(cols[5]), 340 + 9)            # death year
        # a birth year printed at x=279 now falls in the birth-year column,
        # where before the change it fell in the death-place column
        self.assertEqual(E.assign_column(279, HEADER), 4)
        self.assertEqual(E.assign_column(279, cols), 3)

    def test_an_unmeasurable_page_asks_for_the_previous_columns(self):
        self.assertIsNone(E.reanchor(HEADER, self.REF, [279, None, 386]))

    def test_rows_on_the_moved_page_parse_into_the_right_fields(self):
        spans = page(279, 359, 386)
        cols = E.reanchor(HEADER, self.REF, E.page_anchors(spans, HEADER))
        row = E.parse_rows(spans, cols)[0]
        self.assertEqual(row[3], "1898")
        self.assertEqual(row[4], "")
        self.assertEqual(row[5], "1942")
        self.assertEqual(row[6], "žrtva")


if __name__ == "__main__":
    unittest.main()
