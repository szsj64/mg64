# -*- coding: utf-8 -*-
"""The nationality column, and the repeat marks that were being stored in it.

Every nationality value in the whole Mileti\u0107 corpus -- 439 of them before this
was fixed -- comes from a single document, volume III's Prilog 12, the Daruvar
municipality's list of its own dead.  That list sets the word once at the head
of each village and dittoes it down the rest, and the scan renders the repeat
mark as ``\u00bbj``, ``>J``, ``5\u00bb``, ``i\u00bb``, ``' \u201e``, ``li``, ``J>`` and about a dozen
further one-offs, none of them frequent enough for ``tables.ditto_vocabulary``
to learn.  A column is voted "nationality" by majority, so every one of those
cells was being filed as somebody's ethnicity: **168 of the 439 values were
scanning debris**, and a further 23 were two columns the scan had run together
(``Srbin ubijen``).  Only 248 were nationalities.

Worse than the debris itself was where it went next.  The resolver makes every
value it stores the thing the dittos below it inherit, so one mangled mark did
not fabricate one nationality -- it fabricated every nationality under it until
the next village.  That is why fixing this both *removed* values and *added*
them: with the debris refused, the real word stays in force and the genuine
repeat marks beneath it inherit it correctly.  Afterward there are 421 values
and **nine distinct ones, every one a nationality**: Srbin, Jevrej, Rom, Hrvat,
Rom-Hrvat, \u010ceh, Slovak, Srbi, Ma\u0111ar.

The fate column beside it has carried this guard since it was written (see
``listparse._FATE_WORD``); the nationality column had simply been left out of
it.  The four things that had to be right have a class each below.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse, tables


#: Prilog 12's Katinac and Vukovije blocks, quoted exactly as the OCR renders
#: them, down to the wrapped date lines and the em dash standing in for a
#: missing year.  Two whole villages rather than a handful of rows because the
#: column anchors are resolved from the density of the page: at fourteen lines
#: this block types as ``serial, year, date`` and has no nationality column at
#: all, and only at about thirty does the geometry separate.  Cutting it down
#: would produce a test that passes while proving nothing.
KATINAC = [
    "K A T I N A C:",
    "",
    " 1. Vukelja Pere Pero            1911. g.   Srbin   ubijen   1943.",
    " 2. Bjelas Sime Stevan           1876. g.                    1943.",
    " 3. Radoji\u010di\u0107 Gavre Dragan       1921. g.    >>       >>     1942.",
    " 4. Radoji\u010di\u0107 Gavre Ranko        1926. g.                    1942.",
    " 5. Vukelja Pavla Jokan          1914. g.                    1942.",
    " 6. Vukelja Gaje Pavo            1871. g.                    1942.",
    " 7. Vukelja Laze Stanoje         1905. g.                    1942.",
    " 8. \u017divkovi\u0107 Lazara Rade         1901. g.                    1942.",
    " 9. Vukelja \u0110ure \u0110uro            1920. g.                    1942.",
    "10. Bjela\u0161 Jovana Mirko          1894. g.             5\xbb     1944.",
    "11. Bjela\u0161 Mirka Jovo            1933. g.                    1945.",
    "12. Puja Steve Dimitrije         1902. g.             >>     1942.",
    "13. Bjela\u0161 Vasilja Branko        1908. g.             >>     1942.",
    "14. Bjela\u0161 Pere Joko             1890. g.             J>     1942.",
    "15. Bjela\u0161 Pere Simo             1899. g.     \xbb\xbb",
    "                                                             1942.",
    "16. Bjela\u0161 Milutina Mile         1906. g.                    1942.",
    "17. Grubor Vasilja Lazar         1903. g.                    1942.",
    "18. Grubor Vasiija Mitar         1909. g.             >>     1942.",
    "19. \u017divkovi\u0107 Lazara Mara          \u2014           >>",
    "                                                             1942.",
    "20. Radakovi\u0107 \u0110oko               1907. g.     >>      >>     1942.",
    "",
    "V U K O V I J E:",
    "",
    "1. Pavlek Josipa Mato            1918. g.   Hrvat   ubijen   1942.",
    "2. Pavlek Zlatko                 1924. g.                    1942.",
]


def _parse(lines=KATINAC):
    """Run the real parser over the block and return its people.

    Whole-parser rather than a unit call, because the thing under test is the
    ditto resolver, and what it does depends on the column typing that happens
    several steps earlier.  ``book`` and ``segment`` are stood in for; the
    parser copies labels off them and reads nothing else.
    """
    book = SimpleNamespace(id="knjiga3", volume="III")
    seg = SimpleNamespace(key="test", number="12", series="prilog", chapter="",
                          title="Spisak \u017ertava", printed_page=666,
                          signature="", start_pdf_page=1)
    recs, _report = listparse.parse_document(book, seg, lines, [len(lines)])
    return recs


def _by_serial(recs, serial, surname):
    return next(r for r in recs if r.serial == serial and r.surname == surname)


class AMangledRepeatMarkIsNotANationality(unittest.TestCase):
    """A cell the vocabulary does not recognize states nothing, and is dropped."""

    def test_the_debris_is_not_stored(self):
        rec = _by_serial(_parse(), 10, "Bjela\u0161")
        self.assertIsNone(rec.nationality)

    def test_it_is_not_made_to_inherit_either(self):
        """Refusing is not the same as resolving, and the difference matters.

        ``5\u00bb`` almost certainly *is* the repeat mark for ``Srbin`` -- every row
        around it says so.  Reading it that way would nonetheless be the parser
        guessing an ethnicity for a named person on the strength of a scanning
        artifact, which is the one thing it must never do.  The row above this
        one holds ``Srbin`` and the row below inherits ``Srbin``; this row is
        left empty on purpose.
        """
        recs = _parse()
        self.assertIsNone(_by_serial(recs, 10, "Bjela\u0161").nationality)
        self.assertEqual(_by_serial(recs, 3, "Radoji\u010di\u0107").nationality, "Srbin")

    def test_the_rest_of_the_row_is_still_read(self):
        """Dropping the cell drops the cell, not the record."""
        rec = _by_serial(_parse(), 10, "Bjela\u0161")
        self.assertEqual(rec.given_name, "Mirko")
        self.assertEqual(rec.birth_year, "1894")
        self.assertEqual(rec.entry_date, "1944")


class TheDittoInheritsTheWordAndNotTheDebris(unittest.TestCase):
    """Refusing the debris is what lets the genuine repeat marks work."""

    def test_a_canonical_repeat_mark_takes_the_village_word(self):
        recs = _parse()
        self.assertEqual(_by_serial(recs, 3, "Radoji\u010di\u0107").nationality, "Srbin")
        self.assertEqual(_by_serial(recs, 15, "Bjela\u0161").nationality, "Srbin")
        self.assertEqual(_by_serial(recs, 20, "Radakovi\u0107").nationality, "Srbin")

    def test_the_next_village_starts_again(self):
        """The word in force is whatever the column last actually printed.

        Vukovije opens with ``Hrvat`` and nothing from Katinac carries into it.
        """
        recs = _parse()
        self.assertEqual(_by_serial(recs, 1, "Pavlek").nationality, "Hrvat")

    def test_a_blank_cell_inherits_nothing(self):
        """These lists leave rows empty, and an empty row states nothing.

        Filling a blank from the row above would be resolving a ditto that is
        not printed.  Row 2 of Katinac has no mark of any kind beside it.
        """
        rec = _by_serial(_parse(), 2, "Bjelas")
        self.assertIsNone(rec.nationality)


class TwoColumnsTheScanRanTogether(unittest.TestCase):
    """``Srbin ubijen`` is one cell holding a nationality and a fate."""

    def test_both_halves_are_read(self):
        rec = _by_serial(_parse(), 1, "Vukelja")
        self.assertEqual(rec.nationality, "Srbin")
        self.assertEqual(rec.fate, "ubijen")

    def test_the_date_then_routes_to_the_death_and_not_to_an_entry(self):
        """Recovering the fate moves the date with it, which is the point.

        Before the split this row said nothing about how the man died and filed
        1943 as the date he entered the camp.  The rows around it, whose fate
        column the scan did not merge, file the same year as the year of death.
        """
        rec = _by_serial(_parse(), 1, "Vukelja")
        self.assertEqual(rec.fate_date, "1943")
        self.assertIsNone(rec.entry_date)

    def test_the_other_village_splits_the_same_way(self):
        rec = _by_serial(_parse(), 1, "Pavlek")
        self.assertEqual(rec.nationality, "Hrvat")
        self.assertEqual(rec.fate, "ubijen")

    def test_the_remainder_has_to_be_a_fate_word(self):
        """The cut is offered to the fate column; the fate column still checks.

        The remainder of a joined cell is as often a page number or a stray
        initial as a fate, and ``_FATE_WORD`` is what decides.
        """
        self.assertEqual(tables.read_nationality("Srbin 118"), ("Srbin", "118"))
        self.assertFalse(listparse._FATE_WORD.match("118"))


class TheNationalityColumnIsAClosedVocabulary(unittest.TestCase):
    """What :func:`tables.read_nationality` will and will not accept."""

    def test_the_words_the_lists_print(self):
        for word in ("Srbin", "Hrvat", "Jevrej", "Rom", "\u010ceh", "Slovak",
                     "Ma\u0111ar", "Srbi", "Musliman", "Slovenac"):
            with self.subTest(word=word):
                self.assertEqual(tables.read_nationality(word), (word, ""))

    def test_a_hyphenated_compound_is_one_if_both_halves_are(self):
        """Prilog 12 sets ``Rom-Hrvat`` for a family of seven at Kon\u010danica."""
        self.assertEqual(tables.read_nationality("Rom-Hrvat"), ("Rom-Hrvat", ""))

    def test_but_only_if_both_halves_are(self):
        self.assertEqual(tables.read_nationality("Rom-\u00bbj"), (None, ""))
        self.assertEqual(tables.read_nationality("-Hrvat"), (None, ""))
        self.assertEqual(tables.read_nationality("Hrvat-"), (None, ""))

    def test_every_mark_this_document_actually_produced(self):
        """The fifteen values the scan invented, all refused.

        Listed one by one rather than as a pattern because they are the
        measurement: these are exactly the strings that were being exported as
        the ethnicity of a named person, and a reader should be able to see
        them.
        """
        for junk in (",", "' \u201e", "\u00bbj", ">J", "li", "i\u00bb", "5\u00bb", ">5", ">t",
                     "J>", "\u00bb5", "n", "J5", "a", "ti"):
            with self.subTest(junk=junk):
                self.assertEqual(tables.read_nationality(junk), (None, ""))

    def test_an_empty_cell_states_nothing(self):
        self.assertEqual(tables.read_nationality(""), (None, ""))
        self.assertEqual(tables.read_nationality("   "), (None, ""))
        self.assertEqual(tables.read_nationality(None), (None, ""))

    def test_the_trailing_stop_the_printer_sets_is_not_part_of_the_word(self):
        self.assertEqual(tables.read_nationality("Srbin."), ("Srbin", ""))

    def test_the_vocabulary_is_not_an_inventory_of_this_corpus(self):
        """Words no Mileti\u0107 document prints, which must still parse.

        A closed vocabulary assembled from one corpus is a lookup table for
        that corpus: it passes its own tests and fails on the next document
        added.  These are census categories of interwar Yugoslavia that this
        particular municipality had no occasion to use.
        """
        for word in ("Poljak", "Rusin", "Talijan", "Bugarin", "Makedonac",
                     "Albanac", "Ukrajinac", "Tur\u010din", "Austrijanac"):
            with self.subTest(word=word):
                self.assertEqual(tables.read_nationality(word), (word, ""))

    def test_one_vocabulary_serves_both_jobs(self):
        """`cell_type` votes the column with the same pattern that guards it.

        Two vocabularies for one field drift apart -- the head of ``fate.py``
        records what that cost the last time it happened -- so a word this
        function accepts must be a word that can vote a column, and the way to
        be sure of that is that there is only one pattern.
        """
        for word in ("Srbin", "\u010ceh", "Poljak", "Ma\u0111ar"):
            with self.subTest(word=word):
                self.assertEqual(tables.cell_type(word), "nationality")


if __name__ == "__main__":
    unittest.main()
