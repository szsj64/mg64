# -*- coding: utf-8 -*-
"""What the cross-reference loaders take out of their inputs, field by field.

These loaders are the narrowest part of the whole pipeline and were the least
watched.  Each one is a single loop that copies a parsed dictionary into the
canonical record, and a field it does not name is simply gone -- not empty in
the source, not reported as missing, just never asked for.  Three of Romano's
fields were lost that way, and none of them showed up as a failure anywhere
downstream: the matcher compared what it was given and reported a rate, the
audits measured what the matcher did, and every number was internally
consistent about a source that had been quietly stripped.

So what is pinned here is the mapping itself.  Not that the loader runs, and
not what the resulting linkage rate is -- what each printed field is called on
the way in and what it is called on the way out, because that correspondence is
the only place the loss was visible.

The one field Romano prints that is deliberately withheld -- ``approx_age`` --
is pinned too, and for the opposite reason: it must stay withheld.  A test that
only ever says "carry this field across" would be satisfied by a loader that
carried all of them, including the one that would manufacture a birth year the
register never printed.

Fixtures are written here rather than read from a build, so the tests run on a
checkout with no data.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from sources import crossref


def _romano(**overrides):
    """One parsed Romano entry, with every field the register can print.

    The values are the shape of the real ones -- a person from one town born in
    another, an age and a year both present -- because the defects being pinned
    were all about telling two similar fields apart.
    """
    row = {
        "surname": "Fleiš",
        "given_name": "Oto",
        "father_name": "Davida",
        "birth_year": 1916,
        "birth_place": "Be\u010d",
        "origin_place": "Zagreb",
        "death_year": "1942",
        "death_place": "Jasenovac",
        "death_type": "ubijen",
        "occupation": "student",
        "approx_age": "",
        "status": "\u017eRTVA",
        "name_raw": "Fleiš (Davida) Oto, student iz Zagreba",
    }
    row.update(overrides)
    return row


def _load(rows):
    handle, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(handle, "w", encoding="utf8") as fh:
            json.dump(rows, fh)
        return crossref.load_romano(path)
    finally:
        os.unlink(path)


class RomanoStatesABirthYear(unittest.TestCase):
    """The register prints one for 3,720 of its 4,435 entries.

    It reached the matcher on none of them.  Birth year is one of the three
    fields that can corroborate a link, so this was not a cosmetic loss: every
    Romano link the study published was corroborated by father's name or birth
    place alone.
    """

    def test_the_printed_year_reaches_the_record(self):
        (rec,) = _load([_romano()])
        self.assertEqual(rec["birth_year"], "1916")

    def test_an_entry_without_one_stays_empty_rather_than_guessing(self):
        (rec,) = _load([_romano(birth_year="", approx_age="24")])
        self.assertEqual(rec["birth_year"], "")

    def test_an_age_is_never_turned_into_a_year(self):
        """Romano prints an age for some entries and a year for others.

        Subtracting the age from the death year would produce a birth year the
        register does not state, and it would then be compared against real
        ones.  The age is carried where a reader can see it and nowhere the
        matcher can reach.
        """
        (rec,) = _load([_romano(birth_year="", death_year="1942",
                                approx_age="24")])
        self.assertEqual(rec["birth_year"], "")
        self.assertEqual(rec["extra"]["approx_age"], "24")


class WhereTheyCameFromIsNotWhereTheyWereBorn(unittest.TestCase):
    """``birth_place`` no longer falls back to ``origin_place``.

    The register distinguishes the two and prints both for a third of its
    entries.  The fallback filled the birth place with a residence on 2,783
    records, and the comparison configuration compares birth places -- so a
    residence was being weighed as though it were a birth.
    """

    def test_a_stated_birth_place_is_the_birth_place(self):
        (rec,) = _load([_romano()])
        self.assertEqual(rec["birth_place"], "Be\u010d")

    def test_a_residence_does_not_become_a_birth_place(self):
        (rec,) = _load([_romano(birth_place="")])
        self.assertEqual(rec["birth_place"], "")

    def test_the_residence_is_kept_where_it_belongs(self):
        """Removing the fallback loses nothing: the field was already carried
        in ``extra`` and is still carried there."""
        (rec,) = _load([_romano(birth_place="")])
        self.assertEqual(rec["extra"]["origin_place"], "Zagreb")


class RomanoNamesAPlaceOfDeath(unittest.TestCase):
    """922 entries state one, and the loader must keep every one.

    Dropping them keeps the source out of the death-place comparison that is
    this study's principal result -- a cross-reference that states a place and
    is not asked for it is a check the study declined to make.
    """

    def test_the_stated_place_reaches_the_record(self):
        (rec,) = _load([_romano()])
        self.assertEqual(rec["death_place"], "Jasenovac")

    def test_an_entry_without_one_is_left_empty(self):
        """Not filled from the fate, the occupation or anything else.  An empty
        death place means the register named none, which is what the
        comparison needs it to mean."""
        (rec,) = _load([_romano(death_place="")])
        self.assertEqual(rec["death_place"], "")


class TheYearIsTakenOutOfWhateverTheEntryPrints(unittest.TestCase):
    """:func:`sources.crossref._year`, which every loader here uses."""

    def test_a_year_inside_a_phrase_is_found(self):
        self.assertEqual(crossref._year("krajem 1942. godine"), "1942")

    def test_a_number_that_is_not_a_year_is_not_one(self):
        """Register numbers and ages sit in the same fields as years in some of
        these sources; only an 18xx or 19xx is read as a year."""
        self.assertEqual(crossref._year("24"), "")
        self.assertEqual(crossref._year("2041"), "")

    def test_an_integer_is_accepted_as_readily_as_a_string(self):
        """Romano's parse stores the birth year as a JSON number, not text."""
        self.assertEqual(crossref._year(1918), "1918")


class EveryRecordIsCanonical(unittest.TestCase):
    """The loaders build records through :func:`linkkit.records.make_record`.

    That function raises on a field name it does not know, so this is what
    stops a future fix from adding a field under a name nothing reads.
    """

    def test_a_romano_record_carries_a_source_and_a_stable_id(self):
        recs = _load([_romano(), _romano(surname="Deutsch")])
        self.assertEqual([r["source"] for r in recs], ["romano", "romano"])
        self.assertEqual([r["record_id"] for r in recs],
                         ["romano/00000", "romano/00001"])


if __name__ == "__main__":
    unittest.main()
