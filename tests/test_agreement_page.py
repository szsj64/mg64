# -*- coding: utf-8 -*-
"""The page over every pair of the ten sources: what it must show, and what it
must never turn a missing figure into.

:mod:`export.agreement_page` is a view of one published analysis and computes
nothing.  That makes its failure modes narrow and worth pinning individually.

**Turning "not measured" into a number.**  The analysis leaves a figure
undefined in two situations -- there was nothing to compare, and chance alone
would have produced complete agreement -- and both are findings.  Printed as
``0.00%`` the first would read as two sources agreeing about nothing and the
second as a source contradicting itself.  Every undefined figure must reach the
page as words.

**Dropping a pair silently.**  Ten sources make forty-five pairs and the
analysis publishes forty-two: three name nobody in common.  A table of
forty-two rows with no account of the other three is a table a reader cannot
check, so the page must name them.

**Ranking the sources.**  :mod:`analysis.triangulate` says in its own docstring
that it is not a ranking, and the obvious sort -- worst agreement first -- would
make this page one.  The order must be the analysis's own.

**Emptying a table with a filter that has nothing to do with it.**  The search
box and the filters act on every ``table.rows`` on a page.  The two small
tables here carry none of the filters' attributes, so if they were
``table.rows`` a reader selecting "not linked by this study" would empty the
participation table as well.  They must not be.

**Saying "linked by this study" of a pair the study does not link.**  That
column is the page's reason for existing, and its answer has to come from
:func:`analysis.link_all.linkages` rather than from a second opinion about what
the study links -- including the re-sorting, because a linkage is oriented and
the analysis's matrix is alphabetical.
"""

from __future__ import annotations

import os
import re
import tempfile
import unittest

from analysis import corpus as corpus_module
from analysis import link_all

from export import agreement_page, i18n

#: A stats document shaped like the real one and small enough to reason about.
#: Four pairs: one the study links, one it does not, one with nothing to
#: compare, and one where chance alone gives complete agreement.
STATS = {
    "participation": {
        "jms": {"records": 100, "usable_here": 90, "usable_here_pct": 90.0},
        "mg64": {"records": 200, "usable_here": 150, "usable_here_pct": 75.0},
        "zbl": {"records": 30, "usable_here": 20, "usable_here_pct": 66.67},
        "hbl": {"records": 40, "usable_here": 4, "usable_here_pct": 10.0},
    },
    "per_dataset_pair": {
        "jms__mg64": {
            "people_named_by_both": 50,
            "place_comparable": 40, "place_agree": 38,
            "place_agreement_pct": 95.0,
            "place_agree_on_the_locality": 36,
            "place_agreement_on_the_locality_pct": 90.0,
            "place_agree_on_the_folded_string": 30,
            "place_agreement_on_the_folded_string_pct": 75.0,
            "place_chance_corrected": {"expected_by_chance_pct": 60.0,
                                       "kappa": 0.875},
            "fate_comparable": 10, "fate_agree": 10,
            "fate_agreement_pct": 100.0,
            "fate_chance_corrected": {"expected_by_chance_pct": 100.0,
                                      "kappa": None},
        },
        "hbl__zbl": {
            "people_named_by_both": 12,
            "place_comparable": 9, "place_agree": 3,
            "place_agreement_pct": 33.33,
            "place_agree_on_the_locality": 3,
            "place_agreement_on_the_locality_pct": 33.33,
            "place_agree_on_the_folded_string": 2,
            "place_agreement_on_the_folded_string_pct": 22.22,
            "place_chance_corrected": {"expected_by_chance_pct": 11.11,
                                       "kappa": 0.25},
            "fate_comparable": 0, "fate_agree": 0,
            "fate_agreement_pct": None,
            "fate_chance_corrected": {"expected_by_chance_pct": None,
                                      "kappa": None},
        },
        "hbl__mg64": {
            "people_named_by_both": 3,
            "place_comparable": 0, "place_agree": 0,
            "place_agreement_pct": None,
            "place_agree_on_the_locality": 0,
            "place_agreement_on_the_locality_pct": None,
            "place_agree_on_the_folded_string": 0,
            "place_agreement_on_the_folded_string_pct": None,
            "place_chance_corrected": {"expected_by_chance_pct": None,
                                       "kappa": None},
            "fate_comparable": 0, "fate_agree": 0,
            "fate_agreement_pct": None,
            "fate_chance_corrected": {"expected_by_chance_pct": None,
                                      "kappa": None},
        },
        "jms__zbl": {
            "people_named_by_both": 7,
            "place_comparable": 5, "place_agree": 5,
            "place_agreement_pct": 100.0,
            "place_agree_on_the_locality": 5,
            "place_agreement_on_the_locality_pct": 100.0,
            "place_agree_on_the_folded_string": 5,
            "place_agreement_on_the_folded_string_pct": 100.0,
            "place_chance_corrected": {"expected_by_chance_pct": 100.0,
                                       "kappa": None},
            "fate_comparable": 2, "fate_agree": 1,
            "fate_agreement_pct": 50.0,
            "fate_chance_corrected": {"expected_by_chance_pct": 50.0,
                                      "kappa": 0.0},
        },
    },
    "pooled_chance_corrected": {
        "place": {"comparisons": 54, "observed_agreement_pct": 86.37,
                  "expected_by_chance_pct": 60.09, "kappa": 0.6586},
        "fate": {"comparisons": 12, "observed_agreement_pct": 99.85,
                 "expected_by_chance_pct": 99.85, "kappa": 0.0},
    },
    "excluding_the_two_principal_lists": {
        "place": {"comparisons": 9, "agree": 3, "agreement_pct": 33.33,
                  "agree_on_the_locality": 3,
                  "agreement_on_the_locality_pct": 33.33},
        "fate": {"comparisons": 0, "agree": 0, "agreement_pct": None},
    },
}


class TheRows(unittest.TestCase):

    def setUp(self):
        self.rows = agreement_page.rows(STATS)

    def test_one_row_per_published_pair_in_the_analysis_order(self):
        self.assertEqual([row.key for row in self.rows],
                         list(STATS["per_dataset_pair"]))

    def test_the_order_is_not_a_ranking(self):
        """Not sorted by agreement, in either direction.

        Worst-first is the sort a reader would expect and the one
        :mod:`analysis.triangulate` refuses, because it would publish an
        ordering of the sources by how much they disagree with the others.
        """
        rates = [row.place_pct for row in self.rows if row.place_pct]
        self.assertNotEqual(rates, sorted(rates))
        self.assertNotEqual(rates, sorted(rates, reverse=True))

    def test_the_linked_column_comes_from_the_configured_linkages(self):
        linked = {row.key: row.linked for row in self.rows}
        self.assertTrue(linked["jms__mg64"])
        self.assertTrue(linked["hbl__mg64"])
        self.assertFalse(linked["hbl__zbl"])

    def test_an_oriented_linkage_is_matched_to_the_alphabetical_pair(self):
        """``miletic__jms`` is a linkage; ``jms__miletic`` is the pair.

        The sparser source goes on the left of a linkage, so the seventeen
        names are not alphabetical, while the analysis keys its matrix
        alphabetically.  Matching them by string would find nothing.
        """
        keys = agreement_page.configured()
        self.assertIn("jms__miletic", keys)
        self.assertNotIn("miletic__jms", keys)
        self.assertEqual(len(keys), len(link_all.linkages()))

    def test_every_pair_of_the_fifteen_sources_is_either_a_row_or_named(self):
        every = {"__".join(sorted((left, right)))
                 for index, left in enumerate(corpus_module.ALL_SOURCES)
                 for right in corpus_module.ALL_SOURCES[index + 1:]}
        self.assertEqual(len(every), 105)
        accounted = {row.key for row in self.rows} | set(
            agreement_page.absent(STATS))
        self.assertEqual(accounted, every)


class TheCells(unittest.TestCase):

    def test_an_undefined_percentage_is_words_and_never_a_zero(self):
        for value in (None,):
            with self.subTest(value=value):
                cell = agreement_page._pct(value)
                self.assertIn("agreement_not_computed", cell)
                self.assertNotIn("0.00", cell)

    def test_an_undefined_kappa_is_words_and_never_a_zero(self):
        cell = agreement_page._kappa(None)
        self.assertIn("agreement_not_computed", cell)
        self.assertNotIn("0.0000", cell)

    def test_a_kappa_of_zero_is_printed_as_zero(self):
        """Chance-level agreement is a measurement, not a missing value."""
        self.assertEqual(agreement_page._kappa(0.0), "0.0000")

    def test_a_percentage_of_zero_is_printed_as_zero(self):
        self.assertEqual(agreement_page._pct(0.0), "0.00%")

    def test_the_filter_attributes_are_not_the_translated_ones(self):
        """A ``<tr>`` must not carry an attribute the translator fills.

        ``data-i18n``, ``data-label``, ``data-rel`` and ``data-col`` are
        filled by rewriting the element's ``innerHTML``, so a row carrying one
        would have every cell in it replaced by a phrase.
        """
        attrs = agreement_page._pair_attrs(agreement_page.rows(STATS)[0])
        for forbidden in ("data-i18n", "data-label", "data-rel", "data-col",
                          "data-kind"):
            self.assertNotIn(forbidden, attrs)


class ThePage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.html = agreement_page.render(STATS)

    def test_one_filtered_table_and_two_that_are_not(self):
        """The participation and aggregate tables must not be ``table.rows``.

        Both filters are page-wide and neither small table carries their
        attributes, so as ``table.rows`` they would empty the moment a filter
        was set -- which is the pizzuti defect over again, in a table that has
        nothing to do with the selection.
        """
        self.assertEqual(len(re.findall(r'<table class="rows"', self.html)), 1)
        # Three unfiltered tables: the two this page builds and the
        # abbreviation table :func:`export.htmlkit.sources_html` puts in the
        # notice.  Either quote style, because that one is written with
        # single quotes and this test is about the class and not the source.
        self.assertEqual(
            len(re.findall(r"""<table class=['"]sources['"]""", self.html)), 3)

    def test_every_row_carries_both_filter_attributes(self):
        body = self.html.split('<table class="rows"')[1]
        rows = re.findall(r"<tr [^>]*>", body)
        self.assertEqual(len(rows), len(STATS["per_dataset_pair"]))
        for row in rows:
            self.assertIn(agreement_page.LINKED_ATTR, row)
            self.assertIn(agreement_page.COMPARED_ATTR, row)

    def test_the_missing_pairs_are_named_in_every_language(self):
        for pair in agreement_page.absent(STATS):
            with self.subTest(pair=pair):
                shown = pair.replace("__", " \u00b7 ")
                self.assertEqual(self.html.count(shown), len(i18n.CODES))

    def test_the_denominator_sentence_states_the_counted_facts(self):
        """Counted off the rows, not written into the four wordings.

        One pair here has nothing to compare and two have fewer than the
        floor, and all four translations must arrive carrying those numbers.
        """
        rows = agreement_page.rows(STATS)
        nothing = sum(1 for row in rows if not row.place_comparable)
        small = sum(1 for row in rows
                    if 0 < row.place_comparable < agreement_page.SMALL)
        self.assertEqual((len(rows), nothing, small), (4, 1, 3))
        for code in i18n.CODES:
            with self.subTest(code=code):
                sentence = i18n.t("agreement_small", code).format(
                    total=i18n.group(len(rows), code),
                    nothing=i18n.group(nothing, code),
                    small=i18n.group(small, code),
                    floor=i18n.group(agreement_page.SMALL, code))
                self.assertIn(sentence, self.html)

    def test_no_placeholder_survives_into_the_prose(self):
        """The notice is four blocks of prose, and none may show a brace.

        The translation payload further down the page is JSON and does carry
        the unfilled templates, which is why this looks at the notice only.
        """
        notice = self.html[:self.html.index("<h2>")]
        for block in re.findall(r'data-lang="\w\w">(.*?)</div>', notice):
            self.assertNotIn("{", block)

    def test_the_two_aggregates_say_what_each_is_counted_over(self):
        """Four rows on two different denominators, each labeled.

        The pooled rows count a person once per pair of sources naming them;
        the other two count each person once.  A reader who took the four for
        one series would subtract two numbers that do not belong to one.
        """
        for _block, _field, label in agreement_page.SUMMARY_ROWS:
            with self.subTest(label=label):
                self.assertIn(f'data-i18n="{label}"', self.html)

    def test_the_aggregate_rows_without_a_kappa_say_so(self):
        """Every figure the analysis leaves out gets the words, not a blank.

        Counted off the fixture rather than written down: the cross-reference
        block publishes no chance rate and no kappa, and a scope it made no
        comparisons in has no agreement rate either, so the number of gaps
        depends on the build.  The slice has to stop at the closing tag --
        the translation payload further down the page is JSON and carries the
        same key.
        """
        table = self.html.split(
            'data-i18n="agreement_summary_heading"')[1].split("</table>")[0]
        gaps = 0
        for block, field, _label in agreement_page.SUMMARY_ROWS:
            one = STATS[block][field]
            gaps += sum(one.get(name) is None for name in
                        ("expected_by_chance_pct", "kappa"))
            gaps += (one.get("observed_agreement_pct",
                             one.get("agreement_pct")) is None)
        self.assertEqual((gaps, table.count("agreement_not_computed")),
                         (5, 5))

    def test_the_page_names_nobody(self):
        """The one export with no personal data on it.

        Nothing here is read from a record, so the check is on the shape of
        every cell rather than on a list of permitted words: each ``<td>`` is
        either a pair of source tags, a translated span the script rewrites,
        or a number.  A word allowlist would pass any name that happened to
        be spelled like a word already on it; this passes nothing that is not
        one of those three things.
        """
        rows = self.html.split('<table class="rows"')[1]
        body = rows.split("<tbody>")[1].split("</tbody>")[0]
        tags = "|".join(re.escape(name)
                        for name in sorted(corpus_module.ALL_SOURCES))
        shapes = (
            # the pair of source abbreviations, and nothing but those ten
            rf'<span class="tag">(?:{tags})</span> &middot; '
            rf'<span class="tag">(?:{tags})</span>',
            # a span the language switch fills, carrying only its own key
            r'<span(?: class="none")? data-i18n="[a-z_]+">[^<>{}]*</span>',
            # a grouped count, a percentage or a kappa
            r'[\d,]+', r'[\d,]+\.\d\d%', r'-?\d+\.\d{4}',
        )
        allowed = re.compile("|".join(f"(?:{shape})" for shape in shapes))
        cells = re.findall(r"<td[^>]*>(.*?)</td>", body)
        self.assertEqual(len(cells),
                         len(agreement_page.rows(STATS))
                         * len(agreement_page.PAIR_COLUMNS))
        for cell in cells:
            with self.subTest(cell=cell):
                self.assertRegex(cell, rf"\A(?:{allowed.pattern})\Z")

    def test_every_heading_key_it_uses_exists_in_every_language(self):
        keys = [key for _column, key in
                agreement_page.PAIR_COLUMNS + agreement_page.SOURCE_COLUMNS
                + agreement_page.SUMMARY_COLUMNS]
        keys += [label for _b, _f, label in agreement_page.SUMMARY_ROWS]
        keys += ["title_agreement", "agreement_note", "agreement_unlinked",
                 "agreement_small", "agreement_absent",
                 "agreement_not_computed", "agreement_not_linked",
                 "agreement_sources_heading", "agreement_pairs_heading",
                 "agreement_summary_heading", "narrow_linkage",
                 "narrow_linkage_any", "narrow_linkage_yes",
                 "narrow_linkage_no", "narrow_comparisons",
                 "narrow_comparisons_any", "narrow_comparisons_some",
                 "narrow_comparisons_none"]
        for key in keys:
            with self.subTest(key=key):
                self.assertIn(key, i18n.UI)
                for code in i18n.CODES:
                    self.assertTrue(i18n.UI[key][code].strip())


class WritingIt(unittest.TestCase):

    def test_it_makes_its_own_directory_and_records_itself(self):
        """A stage that cannot make its own folder fails on a fresh build.

        That is exactly how ``predecessor_compare.py`` broke after a purge,
        and it is cheap to pin here rather than find again.
        """
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nested", "agreement.html")
            agreement_page.write(path, STATS)
            self.assertTrue(os.path.exists(path))
            from export import manifest
            entries = {one.file: one for one in manifest.read(
                os.path.dirname(path))}
            self.assertIn("agreement.html", entries)
            self.assertEqual(entries["agreement.html"].rows,
                             len(STATS["per_dataset_pair"]))


if __name__ == "__main__":
    unittest.main()
