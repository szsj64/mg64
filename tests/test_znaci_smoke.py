# -*- coding: utf-8 -*-
"""One frozen count per roster, so that no book can stop working quietly.

Every other test in this package asks whether a rule is right.  This one asks
only whether the answer has changed, and it asks it of all forty-four books at
once, including the twenty-odd that no published figure depends on.

That is the point of it.  The run selection (see
:data:`sources.znaci.DEFAULT_ROSTERS`) is a subset, and the decision is
that support for every roster is permanent; but a roster nobody runs and nobody
tests is not supported, it is dead code with a comment beside it, and it will
have broken by the time someone needs it.  A change to the segmenter that costs
roster 835 half its entries moves no number in the manuscript and would
otherwise be found by nobody.

WHY COUNTS AND NOT FIXTURES
---------------------------
The obvious form of this test is a page of each book checked in beside it.  It
is not the form used, for two reasons.  The first is that forty-four fixtures
cut by hand are forty-four chances to enshrine the segmenter's current mistake
as the expected answer -- a fixture is only as good as the reading that produced
it, and these fixtures would be produced by the thing they test.  The second is
that a count is a fact about the whole book rather than about the page someone
happened to choose, so it catches a regression on page 300 as readily as one on
page 1.

Two numbers are frozen per roster, and they fail differently on purpose.
``entries`` is the segmenter's answer and moves when a page range, an entry test
or a column cut changes.  ``named`` is this stage's answer over the same entries
and moves when the name grammar changes.  A change that moves both is a change
to the pipeline; one that moves only the second is a change to the parser, and
knowing which before opening anything is most of the diagnosis.

WHY IT IS SKIPPED RATHER THAN PASSED WITHOUT A BUILD
----------------------------------------------------
The counts are read from ``build/znaci/persons``, which is not distributed: the
scans belong to their publishers and the records name identifiable people.  A
checkout without a build therefore has nothing to compare against, and a test
that quietly passes because it found nothing to check is worse than no test.

WHEN ONE OF THESE FAILS
-----------------------
It is not a license to restamp the number.  A count that moved because the
reading improved is a count to restamp *after* the improvement has been looked
at entry by entry; a count that moved for no reason anybody can name is the bug
this file exists to find.
"""

from __future__ import annotations

import csv
import os
import unittest

from acquire.znaci import layouts, rosters as R

PERSONS_DIR = os.path.join(R.BUILD, "znaci", "persons")

#: Roster id -> (entries the segmenter cut, of which people this stage named).
#:
#: Measured after the roster 144 grammar was declared.  The totals
#: are asserted separately rather than written here, so that a typo in one line
#: cannot be absorbed by another.
COUNTS = {
    "108_21": (2161, 2144),
    "112": (1813, 1798),
    "133_15": (1508, 1437),
    "137_34": (9864, 9781),
    "140_14": (233, 233),
    "144": (1454, 1423),
    "148": (2087, 1971),
    "160_110": (8907, 8887),
    "163_10": (1020, 1011),
    "164_14": (903, 889),
    "183_15": (354, 351),
    "186_2": (4076, 3462),
    "193": (18522, 18399),
    "1pb": (14165, 14121),
    "205_3": (901, 893),
    "206_3": (1345, 1342),
    "242_36": (820, 790),
    "287": (1004, 997),
    "31": (1312, 1311),
    "382": (1196, 1184),
    "383": (1075, 1000),
    "394": (6262, 6130),
    "3kp": (2285, 2273),
    "44": (2553, 2537),
    "446": (517, 508),
    "544": (690, 680),
    "63_23": (1088, 1084),
    "698": (4574, 4299),
    "69_14": (8207, 8161),
    "707_1": (1101, 1098),
    "767": (2895, 2806),
    "769": (313, 305),
    "782": (3004, 2952),
    "787": (1655, 1618),
    "788": (5241, 5175),
    "803": (940, 935),
    "811": (1267, 1258),
    "813": (738, 708),
    "816": (256, 225),
    "825": (806, 778),
    "835": (113, 111),
    "94_5": (1669, 1649),
    "bs": (21285, 20708),
    "d1pb": (1199, 1044),
}

#: What the forty-four come to.  Written out because it is the figure the
#: corpus is described by, and because a per-roster table can be edited in two
#: places at once without either edit looking wrong.
# 212 byte-identical second captures of re-scanned pages dropped
# (persons.REPAIRS "double_capture"), and five nicknames no longer read as names
TOTAL_ENTRIES = 143_378
TOTAL_NAMED = 140_466


def _read(roster_id):
    """(entries, named) for one roster, or None where the build has no such file."""
    path = os.path.join(PERSONS_DIR, f"{roster_id}.csv")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    return (len(rows),
            sum(1 for row in rows if row["surname"] and row["given_name"]))


@unittest.skipUnless(os.path.isdir(PERSONS_DIR),
                     f"no parsed rosters under {PERSONS_DIR}")
class EveryRosterStillReadsWhatItRead(unittest.TestCase):
    """The forty-four, one subtest each."""

    def test_the_build_holds_exactly_the_rosters_recorded_here(self):
        """A roster that appears or disappears is the loudest failure of all.

        It means a book has been registered, unregistered or left unsegmented
        since these counts were taken, and every figure derived from the corpus
        moved with it.
        """
        built = {name[:-4] for name in os.listdir(PERSONS_DIR)
                 if name.endswith(".csv")}
        self.assertEqual(built, set(COUNTS))

    def test_each_roster_cuts_the_same_number_of_entries(self):
        """The segmenter's answer: page ranges, entry tests, column cuts."""
        for roster_id, (entries, _) in sorted(COUNTS.items()):
            with self.subTest(roster=roster_id):
                got = _read(roster_id)
                self.assertIsNotNone(got, f"{roster_id} is not in the build")
                self.assertEqual(got[0], entries)

    def test_each_roster_names_the_same_number_of_people(self):
        """This stage's answer over the same entries: the name grammar."""
        for roster_id, (_, named) in sorted(COUNTS.items()):
            with self.subTest(roster=roster_id):
                got = _read(roster_id)
                self.assertIsNotNone(got, f"{roster_id} is not in the build")
                self.assertEqual(got[1], named)

    def test_the_corpus_is_the_sum_of_its_books(self):
        self.assertEqual(sum(e for e, _ in COUNTS.values()), TOTAL_ENTRIES)
        self.assertEqual(sum(n for _, n in COUNTS.values()), TOTAL_NAMED)


class TheTableIsAboutTheRegistryAndNotAboutTheBuild(unittest.TestCase):
    """Checked without a build, because it is a statement about the code.

    The counts above are only as meaningful as the claim that they cover the
    corpus.  These two tests hold that claim: every roster counted is one the
    registry knows, and every roster the registry knows is either counted or
    one of the two whose absence :mod:`acquire.znaci.layouts` argues for.
    """

    def test_every_roster_counted_is_a_registered_one(self):
        self.assertEqual(set(COUNTS) - set(R.ROSTERS), set())

    def test_the_only_registered_rosters_missing_are_the_two_refusals(self):
        """Roster 499's columns cannot be cut and 33_21 is not a nominal roll.

        Both are argued in the module docstring of
        :mod:`acquire.znaci.layouts`.  Naming them here means that a third
        roster falling out of the corpus cannot be mistaken for one of them.
        """
        missing = set(R.ROSTERS) - set(COUNTS)
        self.assertEqual(missing, {"499", "33_21"})
        self.assertEqual(missing, set(R.ROSTERS) - set(layouts.LAYOUTS))


if __name__ == "__main__":
    unittest.main()
