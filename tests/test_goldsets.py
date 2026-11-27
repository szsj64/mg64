# -*- coding: utf-8 -*-
"""Agreement with the two independent second readings, frozen as a floor.

Two of the books this project parses were also parsed, separately,
by an independent earlier extraction: Romano's register (``jr``) and the roll of the 1st
Proletarian Brigade (``1pb``).  Each of those directories carries a
``ground_truth.json``, and copies of the two files are kept under
``reference/predecessor/`` so that this module does not depend on a path
outside the working tree.

**They are not ground truth and this module does not treat them as such.**  The
Romano set was assembled by re-reading each entry against the printed text; the
1pb set was produced by a script that imports the reference extraction's own parser
tables, so on the fields those tables cover it is closer to a restatement than
to an independent check.  Neither was made by reading the book without a parser
in hand.  What they are is *a second reading of the same page by somebody else*,
which is worth a great deal and is worth exactly nothing as a target: fitting to
them would erase the disagreements, and the disagreements are the only thing in
either set that can teach this pipeline something.

So the figures below are floors, not equalities.  A change that raises them is
welcome and passes silently.  A change that lowers one fails, and the failure is
the message -- go and look at what stopped agreeing, because one of the two
readings has changed its mind about a printed page and it may not be the other
one that is wrong.

The floors are set a little under what was
measured, because the last decimal of an agreement rate is not a finding.

The reference extraction's files are not redistributable and are therefore not shipped
with ``code/``, so everything here skips without them.  That is a real weakness
-- on any other machine this module is silent -- and it is why the numbers are
also written down in ``znaci_merge_inventory.md``, where a reader can see them
without being able to run them.

What this module found when it was written
------------------------------------------
Two things, and neither is a rounding difference.

  * Romano was yielding 4,447 records where the register prints 4,435.  That is
    fixed; see :mod:`acquire.crossref.romano.parse` and
    ``tests/test_romano_parse.py``.
  * ``1pb`` states a place of death for about a third of its entries and this
    pipeline reads none of them.  That is **not** fixed here, deliberately:
    death place is this study's principal comparison and 1pb is its second
    largest roster, so adding four thousand of them is a change to a headline
    result and wants a gate of its own rather than a side effect of a testing
    task.  :func:`acquire.znaci.persons.death_place` refuses to anchor on a
    year that a fate verb found, which is right for the prose rosters it was
    measured on and wrong for 1pb's comma-delimited grammar.  The refusal is
    pinned below so that the gap is a stated fact rather than an oversight.
"""

from __future__ import annotations

import csv
import json
import os
import re
import unicodedata
import unittest

ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

#: Where the reference extraction's parses live.  The two files this module reads
#: are kept under ``reference/predecessor/`` beside this checkout, so the test
#: runs without reaching outside the working tree; they stay outside ``code/``
#: because they are somebody else's data and are not redistributable with it.
#: Overridable so that a reader who has them somewhere else can still run this.
PREDECESSOR = os.environ.get("JRL_PREDECESSOR_DIR",
                             os.path.join(ROOT, "reference", "predecessor"))

BUILD = os.path.join(ROOT, "build")

ROMANO_GOLD = os.path.join(PREDECESSOR, "jr", "ground_truth_full.json")
ROMANO_OURS = os.path.join(BUILD, "crossref", "romano", "jr_parsed.json")
PB1_GOLD = os.path.join(PREDECESSOR, "1pb", "ground_truth.json")
PB1_OURS = os.path.join(BUILD, "znaci", "persons", "1pb.csv")


def flat(value):
    """Whitespace, case and Unicode composition are not disagreements."""
    text = unicodedata.normalize("NFC", str(value or "").strip())
    return re.sub(r"\s+", " ", text).lower()


def agreement(gold, ours, field, our_field=None):
    """How often the two readings agree where *both* of them state something.

    Silence is not counted as disagreement in either direction, because the two
    parses read different sets of fields and a field one of them never reads
    would otherwise drag its rate to zero and say nothing about either.  The
    count of pairs compared is returned with the rate for that reason: a rate
    over eleven pairs is not evidence.
    """
    our_field = our_field or field
    both = agree = 0
    for key, mine in ours.items():
        theirs = gold.get(key)
        if theirs is None:
            continue
        a, b = flat(theirs.get(field)), flat(mine.get(our_field))
        if a and b:
            both += 1
            agree += a == b
    return both, agree


@unittest.skipUnless(os.path.isfile(ROMANO_GOLD) and os.path.isfile(ROMANO_OURS),
                     "needs the reference extraction's jr/ground_truth_full.json and a "
                     "built build/crossref/romano/jr_parsed.json")
class RomanoAgreesWithTheSecondReading(unittest.TestCase):
    """4,435 entries, read twice by two people who did not talk to each other."""

    #: field -> (pairs compared, floor).
    FLOORS = {
        "father_name": (1900, 0.96),
        "occupation": (3750, 0.94),
        "origin_place": (3750, 0.95),
        "birth_place": (1300, 0.97),
        "birth_year": (3350, 0.94),
        "death_type": (1100, 0.97),
        "death_year": (1030, 0.97),
        "death_place": (780, 0.97),
        "approx_age": (150, 0.98),
    }

    @classmethod
    def setUpClass(cls):
        with open(ROMANO_GOLD, encoding="utf-8") as fh:
            gold = json.load(fh)
        with open(ROMANO_OURS, encoding="utf-8") as fh:
            ours = json.load(fh)
        key = lambda r: (flat(r.get("surname")), flat(r.get("given_name")))
        cls.gold = {key(r): r for r in gold}
        cls.ours = {}
        for record in ours:
            cls.ours.setdefault(key(record), record)

    def test_the_two_readings_are_about_the_same_people(self):
        """Ninety-nine names in a hundred are found on both sides.

        Which is what makes the field rates below mean anything.  If the two
        parses were cutting the register into different entries, a field rate
        would be measuring the alignment and not the reading.
        """
        shared = set(self.gold) & set(self.ours)
        self.assertGreaterEqual(len(shared) / len(self.gold), 0.99)

    def test_every_field_agrees_at_least_as_often_as_it_did(self):
        for field, (pairs, floor) in sorted(self.FLOORS.items()):
            both, agree = agreement(self.gold, self.ours, field)
            with self.subTest(field=field):
                self.assertGreaterEqual(
                    both, pairs,
                    "fewer pairs are being compared than were: the parse has "
                    "stopped stating this field somewhere")
                self.assertGreaterEqual(
                    agree / both, floor,
                    "%s agreement fell to %.2f%% over %d pairs"
                    % (field, 100 * agree / both, both))


@unittest.skipUnless(os.path.isfile(PB1_GOLD) and os.path.isfile(PB1_OURS),
                     "needs the reference extraction's 1pb/ground_truth.json and a "
                     "built build/znaci/persons/1pb.csv")
class ThePB1RollAgreesWithTheSecondReading(unittest.TestCase):
    """The corpus's second largest roster, 14,165 entries (14,190 before 25 double captures went).

    Aligned on the printed entry text rather than on the name, because both
    parses record the line they read and that is the one thing neither of them
    invented.  Around 87% of the gold's entries are matched that way; the rest
    differ by a character somewhere in a long line -- a hyphen, an OCR letter --
    and are dropped rather than fuzzily matched, because a fuzzy alignment
    would be a third reading and this is trying to compare two.
    """

    #: field -> (pairs compared, floor).
    FLOORS = {
        "surname": (12300, 0.97),
        "given_name": (12250, 0.92),
        "father_name": (8900, 0.90),
        "birth_year": (9300, 0.99),
        "birth_place": (9050, 0.97),
        "municipality": (6800, 0.95),
        "nationality": (11200, 0.99),
        "rank": (11600, 0.97),
    }

    @classmethod
    def setUpClass(cls):
        with open(PB1_GOLD, encoding="utf-8") as fh:
            gold = json.load(fh)
        with open(PB1_OURS, encoding="utf-8", newline="") as fh:
            ours = list(csv.DictReader(fh))
        key = lambda text: re.sub(r"\W+", "", flat(text))
        cls.gold = {}
        for record in gold:
            cls.gold.setdefault(key(record.get("text")), record)
        cls.ours = {}
        for record in ours:
            cls.ours.setdefault(key(record.get("row_raw")), record)
        cls.gold_total = len(gold)
        cls.our_total = len(ours)

    def test_both_readings_cut_the_book_into_the_same_entries(self):
        self.assertEqual(self.our_total, 14165)  # 25 double captures dropped
        self.assertGreaterEqual(self.our_total / self.gold_total, 0.99)

    def test_and_most_of_those_entries_are_letter_for_letter_the_same_line(self):
        shared = set(self.gold) & set(self.ours)
        self.assertGreaterEqual(len(shared) / self.gold_total, 0.86)

    def test_every_field_agrees_at_least_as_often_as_it_did(self):
        for field, (pairs, floor) in sorted(self.FLOORS.items()):
            both, agree = agreement(self.gold, self.ours, field)
            with self.subTest(field=field):
                self.assertGreaterEqual(both, pairs)
                self.assertGreaterEqual(
                    agree / both, floor,
                    "%s agreement fell to %.2f%% over %d pairs"
                    % (field, 100 * agree / both, both))

    def test_the_unit_is_not_comparable_and_is_not_compared(self):
        """Both readings read the same words; only one of them keeps all of them.

        The reference extraction records the battalion as "I", this pipeline as
        "I bataljon".  Neither is wrong and a rate over the pair would be zero,
        which is why ``unit`` is absent from the table above.  It is pinned
        here so that the absence is a decision on the record rather than a
        field somebody forgot.
        """
        both, agree = agreement(self.gold, self.ours, "unit")
        self.assertGreater(both, 8000)
        self.assertEqual(agree, 0)

    def test_the_death_place_this_roster_prints_is_not_being_read(self):
        """A stated gap, not an oversight.  See the module docstring.

        1pb prints a place of death behind the date on about a third of its
        entries and this pipeline reads none of them, because
        :func:`acquire.znaci.persons.death_place` will not anchor on a year
        that a fate verb found.  That refusal was measured on the prose
        rosters, where reading past the verb is wrong more often than right;
        1pb's grammar is a comma-delimited row and the refusal costs about four
        thousand death places in the study's principal comparison.

        When that is fixed this test fails, which is correct: the fix is a
        change to a headline result and should not be able to arrive quietly.
        """
        printed = sum(1 for r in self.gold.values() if flat(r.get("death_place")))
        self.assertGreater(printed, 3500)
        read = sum(1 for r in self.ours.values() if flat(r.get("death_place")))
        self.assertEqual(read, 0)


if __name__ == "__main__":
    unittest.main()
