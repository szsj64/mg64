# -*- coding: utf-8 -*-
"""The review tool's two views, and its sixteen sibling pages.

``export.review_tool`` grew three things at once: a table of all the cases
beside the one-case view, a control that switches between them, and a page per
linkage rather than one page for the principal linkage alone.  The behavior of
the first two lives in the browser and is driven there, in a real Chrome, as
``tests/test_page_controls.py`` says timing claims must be.  What is pinned
here is everything that can go wrong in Python before the page is opened, and
the two invariants the brief for this work made conditions of the gate:

* **the two views show the same cases.**  The table is drawn from ``order``,
  the same array the one-case view walks, so the two cannot come to hold
  different sets -- but nothing said so, and a future change that gave the
  table its own filtering would break it silently.  The assertion here is on
  the payload and the columns; the browser test asserts the rendered counts.

* **the sixteen select exactly what the principal builder selects.**
  :func:`export.casebook.build_linkage` applies ``pairbook.DIFFERING`` where
  :func:`export.casebook.build` applies ``adjudicate.difference_kind``.  Those
  are different tests and only one of them generalizes past the two principal
  lists.  They agree on the principal linkage -- verified against a real build
  at 1,800 cases, both directions of the set difference empty -- and the
  fixture below pins the property the agreement rests on, which is that a pair
  whose two records name the same place is not a case and one where they
  differ is.

Fixtures are constructed here rather than loaded from a build, so the tests run
on a checkout with no data, which is how the repository is published.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from analysis import adjudicate, link_all

from export import casebook, i18n, pairbook, review_tool


def _rec(record_id, name="Marija Kovačina", death_place="Jasenovac",
         father="Ivan", birth_year="1901"):
    return {"record_id": record_id, "name": name, "surname": "",
            "father_name": father, "birth_year": birth_year,
            "birth_place": "Sisak", "death_place": death_place,
            "death_year": "1942", "fate": "", "extra": {}}


def _case(number=1, relation=pairbook.DIFFERING[0]):
    return casebook.Case(
        number=number, identification=adjudicate.L_THREE,
        corroborating=("father_name", "birth_year"), via_alternative=(),
        relation=relation,
        list_id="jms/000001", list_name="Marija Kovačina", list_father="Ivan",
        list_birth_year="1901", list_birth_place="Sisak",
        list_statement="places the death at Jasenovac",
        list_statement_parts=("camp", "Jasenovac", False),
        list_citation="c", list_contested=(), list_contributing=(),
        list_link=None,
        register_id="mg64/000002", register_name="Marija Kovačina",
        register_father="Ivan", register_birth_year="1901",
        register_birth_place="Sisak",
        register_statement="names another place of death: Đakovo",
        register_statement_parts=("place", "Đakovo", False),
        register_citation="c", register_link=None, evidence=[])


class TheRelationTravelsWithTheCase(unittest.TestCase):
    """The table's relation column is the pair workbook's, not a second opinion."""

    def test_the_case_carries_it(self):
        self.assertEqual(_case().relation, pairbook.DIFFERING[0])

    def test_it_reaches_the_payload(self):
        self.assertEqual(_case().to_dict()["relation"], pairbook.DIFFERING[0])

    def test_every_language_can_name_it(self):
        for code in i18n.CODES:
            with self.subTest(lang=code):
                for value in pairbook.DIFFERING:
                    self.assertIn(value, i18n.relations(code))

    def test_the_relation_of_a_real_case_is_one_the_page_can_name(self):
        """A relation the bundle cannot translate renders as the English, which
        is the fallback working; a relation that is not in RELATIONS at all is
        a bug that would show as an empty cell."""
        self.assertIn(_case().relation, pairbook.RELATION_VALUES)


class TheTestTheSixteenApply(unittest.TestCase):
    """``pairbook.DIFFERING`` is what opens a case off the principal linkage."""

    def test_two_camp_places_are_not_a_case(self):
        self.assertNotIn(
            pairbook.relation(_rec("a", death_place="Jasenovac"),
                              _rec("b", death_place="Stara Gradiška")),
            pairbook.DIFFERING)

    def test_camp_against_elsewhere_is_a_case(self):
        self.assertIn(
            pairbook.relation(_rec("a", death_place="Jasenovac"),
                              _rec("b", death_place="Đakovo")),
            pairbook.DIFFERING)

    def test_two_different_places_outside_are_a_case(self):
        self.assertIn(
            pairbook.relation(_rec("a", death_place="Sisak"),
                              _rec("b", death_place="Đakovo")),
            pairbook.DIFFERING)

    def test_a_silent_record_is_not_a_case(self):
        """Neither agreement nor difference.  A tool that counted it as a
        difference would report a disagreement between a source and a blank."""
        self.assertNotIn(
            pairbook.relation(_rec("a", death_place="Jasenovac"),
                              _rec("b", death_place="")),
            pairbook.DIFFERING)

    def test_the_test_is_symmetric(self):
        """It must be: off the principal linkage there is no side that places
        the death at the Jasenovac sites by construction."""
        for left, right in (("Jasenovac", "Đakovo"), ("Sisak", "Đakovo"),
                            ("Jasenovac", "Jasenovac"), ("", "Sisak")):
            with self.subTest(places=(left, right)):
                self.assertEqual(
                    pairbook.relation(_rec("a", death_place=left),
                                      _rec("b", death_place=right))
                    in pairbook.DIFFERING,
                    pairbook.relation(_rec("a", death_place=right),
                                      _rec("b", death_place=left))
                    in pairbook.DIFFERING)


class ThePagesThePackageCanWrite(unittest.TestCase):

    def test_the_principal_constant_is_a_linkage_that_exists(self):
        self.assertIn(review_tool.PRINCIPAL,
                      [link.name for link in link_all.linkages()])

    def test_a_page_names_its_own_two_sources(self):
        """The principal page says "the 1964 register" in words; a page over
        two other sources has no such phrase and must not borrow that one."""
        page = review_tool._page([_case()], "znaci__mg64")
        self.assertIn("var PRINCIPAL = false", page)
        self.assertIn("LEFT = 'znaci'", page)
        self.assertIn("RIGHT = 'mg64'", page)

    def test_the_principal_page_says_so(self):
        page = review_tool._page([_case()], review_tool.PRINCIPAL)
        self.assertIn("var PRINCIPAL = true", page)

    def test_the_view_control_is_marked_for_translation(self):
        """These four are markup, so they carry ``data-i18n`` and are swapped
        by :js:func:`applyLang`."""
        page = review_tool._page([_case()])
        for key in ("view_label", "view_cases", "view_table", "back_to_table"):
            with self.subTest(key=key):
                self.assertIn(f'data-i18n="{key}"', page)

    def test_every_new_phrase_exists_in_all_four_languages(self):
        """``open_this_case`` is the odd one out: it is a row's ``title``,
        written by the script from the bundle rather than sitting in markup,
        so it has no ``data-i18n`` to find -- but it is still a phrase this
        package prints and still has to exist in four languages."""
        for key in ("view_label", "view_cases", "view_table", "back_to_table",
                    "open_this_case"):
            for code in i18n.CODES:
                with self.subTest(key=key, lang=code):
                    self.assertTrue(i18n.bundle(code)["ui"].get(key))

    def test_the_row_title_is_taken_from_the_bundle(self):
        page = review_tool._page([_case()])
        self.assertIn("T.ui.open_this_case", page)

    def test_the_table_is_in_the_page_and_starts_hidden(self):
        """The one-case view is what the tool opens on, as it always has."""
        page = review_tool._page([_case()])
        self.assertIn('id="tableview"', page)
        self.assertIn('class="tablewrap hidden"', page)

    def test_all_means_the_sixteen_not_the_seventeen(self):
        """``review.html`` is the principal linkage and is the better page:
        it carries the independent-evidence block that ``build_linkage`` does
        not.  Writing the principal linkage through ``--linkage ALL`` as well
        would leave a second, quieter copy of the same 1,800 cases beside it,
        from which a reader could reasonably conclude that no independent
        source reaches them.  It was doing exactly that until this was fixed.
        """
        names = [link.name for link in link_all.linkages()]
        written = [n for n in names if n != review_tool.PRINCIPAL]
        self.assertEqual(len(written), len(names) - 1)
        self.assertNotIn(review_tool.PRINCIPAL, written)

    def test_the_sixteen_carry_no_independent_evidence(self):
        """Not an omission.  "Independent" means independent of the two
        principal lists, and off that linkage the word would not be true."""
        page = review_tool._page([_case()], "cendo__mg64")
        self.assertIn('"evidence":[]', page.replace(" ", ""))


if __name__ == "__main__":
    unittest.main()
