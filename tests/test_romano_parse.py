# -*- coding: utf-8 -*-
"""Where a Romano entry ends, and why that is a question worth a test module.

:mod:`acquire.crossref.romano.parse` reads one line of ``jr_persons.txt`` as one
person.  That is right for most of the register's entries and wrong for thirteen,
because thirteen are broken across a column or a page and arrive from ``extract``
as two lines.  Read one line to a person, and the second half of each of those
becomes somebody: a surname and a given name cut out of the middle of another
person's sentence.

This module is here because the failure has the shape this project treats as the
serious one.  A parser that misses an entry fails to assert a person; a parser
that invents one asserts a person who is not there, and everything downstream --
the blocking, the linkage, the multiple-systems estimate -- treats the invention
exactly as it treats a real record.  It costs a second time as well, and that
cost is the one that reached the published result: the sentence being stolen was
carrying facts about the person above it, and five people Romano records as
killed were reaching the pipeline as survivors, four of them with the place and
year of their death handed to the invention instead.

The tests below are of three kinds.

  * :class:`TheTwelveContinuationsAreJoinedToTheEntryAbove` works on a small
    hand-written stand-in and checks the mechanism.
  * :class:`TheMergeRefusesAFileItWasNotWrittenAgainst` checks that it fails
    loudly rather than quietly, which is the whole reason the table is keyed on
    the text of the continuation and not on a line number.
  * :class:`WhatTheRegisterActuallyYields` needs ``jr_persons.txt`` in the
    build and is skipped without it.  It pins the count and the two name fields
    in which the publisher's own edition prints a digit inside a name -- the
    anomaly that made the thirteen visible in the first place.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import os
import re
import unittest

from acquire.crossref.romano import parse as P

PERSONS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "build", "crossref", "romano", "jr_persons.txt")


#: The scenario the tests below read: two whole constructed entries with one
#: of the register's real continuations (a sentence fragment naming no one)
#: between them, below a constructed entry it continues.  The register's column ends after "u logor u".
SCENARIO = [
    "Adler Zoran, student iz Zemuna, ubijen 1945.",
    "Gross Vera-Beba, službenica iz Beograda, interniran u logor u",
    "Bačkoj Topoli i krajem maja 1944. odvedena u Aušvic.",
    "Kon Mavra Ivica, učenik iz Đurđevca.",
]

#: The one continuation the scenario exercises.
USED = "Bačkoj Topoli i krajem maja 1944"


def whole_file(scenario=SCENARIO):
    """The scenario padded until every one of the thirteen prefixes is present.

    :func:`acquire.crossref.romano.parse.merge_continuation_lines` insists that
    each prefix match exactly one line, so it cannot be handed four lines and
    asked about one of them -- which is the contract behaving, not an
    awkwardness to work around.  The padding is therefore part of the fixture:
    a stub entry and its continuation for each of the other twelve, appended
    after the scenario so that the scenario stays at the front and the
    assertions can be read as if the padding were not there.
    """
    lines = list(scenario)
    for prefix in P._CONTINUATION_LINES:
        if prefix != USED:
            lines.append("Stubić Ime, radnik iz Zagreba, u logoru u")
            lines.append(prefix + " ostao do kraja rata.")
    return lines


class TheTwelveContinuationsAreJoinedToTheEntryAbove(unittest.TestCase):
    """The mechanism, on a scenario of four lines rather than on four thousand."""

    def merged(self):
        return P.merge_continuation_lines(whole_file())[:3]

    def test_the_continuation_stops_being_a_line_of_its_own(self):
        given = whole_file()
        got = P.merge_continuation_lines(given)
        self.assertEqual(len(got), len(given) - 13)
        self.assertNotIn(SCENARIO[2], got)

    def test_what_it_carried_ends_up_on_the_entry_it_belongs_to(self):
        got = self.merged()
        self.assertTrue(got[1].startswith("Gross Vera-Beba"), got[1])
        self.assertTrue(got[1].endswith("odvedena u Aušvic."), got[1])

    def test_the_entries_around_it_are_left_exactly_as_they_were(self):
        got = self.merged()
        self.assertEqual(got[0], SCENARIO[0])
        self.assertEqual(got[2], SCENARIO[3])

    def test_and_so_the_register_gains_no_person(self):
        """The point of all of it, stated as the parser states it.

        Parsing the unmerged line yields a person whose surname is "Bačkoj" and
        whose given name is the year 1944.  Nobody printed that person.
        """
        invented = P.parse_entry(SCENARIO[2])
        self.assertEqual(invented["surname"], "Bačkoj")
        self.assertEqual(invented["given_name"], "1944")

        self.assertEqual([P.parse_entry(l)["surname"] for l in self.merged()],
                         ["Adler", "Gross", "Kon"])


class TheMergeRefusesAFileItWasNotWrittenAgainst(unittest.TestCase):
    """Loudly, because the quiet alternative is thirteen people.

    Each of the thirteen is named by the words it opens with.  Those words are a
    fact about the printed page and will hold across any change to ``extract``;
    a line number would not, and a line number that had gone stale would move
    the merge onto an innocent entry and destroy it without a word.  So the
    contract is exact-once, both ways.
    """

    def test_a_prefix_that_matches_nothing_is_an_error(self):
        with self.assertRaises(ValueError) as caught:
            P.merge_continuation_lines(["Adler Zoran, student iz Zemuna."])
        self.assertIn("did not match exactly one line", str(caught.exception))

    def test_a_prefix_that_matches_twice_is_an_error_too(self):
        doubled = ["Adler Zoran, student iz Zemuna."]
        doubled += [p + " ..." for p in P._CONTINUATION_LINES]
        doubled.append(P._CONTINUATION_LINES[0] + " again")
        with self.assertRaises(ValueError) as caught:
            P.merge_continuation_lines(doubled)
        self.assertIn(P._CONTINUATION_LINES[0], str(caught.exception))

    def test_a_continuation_with_nothing_above_it_is_an_error(self):
        with self.assertRaises(ValueError) as caught:
            P.merge_continuation_lines([P._CONTINUATION_LINES[0] + " ..."])
        self.assertIn("cannot be the first line", str(caught.exception))

    def test_there_are_thirteen_of_them_and_no_two_are_the_same(self):
        self.assertEqual(len(P._CONTINUATION_LINES), 13)
        self.assertEqual(len(set(P._CONTINUATION_LINES)), 13)


@unittest.skipUnless(os.path.isfile(PERSONS),
                     "needs build/crossref/romano/jr_persons.txt; "
                     "run acquire.crossref.romano.download and .extract")
class WhatTheRegisterActuallyYields(unittest.TestCase):
    """The real file, when there is one.

    Skipped rather than faked.  A fixture cut out of the register would be cut
    by somebody who already knew where the twelve are, and would therefore
    prove only that the twelve are where they were put.
    """

    @classmethod
    def setUpClass(cls):
        with open(PERSONS, encoding="utf-8") as fh:
            cls.raw = [l.strip() for l in fh if l.strip()]
        cls.joined = P.merge_continuation_lines(cls.raw)
        cls.merged = P.split_embedded_entries(cls.joined)
        cls.records = [P.parse_entry(l) for l in cls.merged]

    def test_the_register_holds_four_thousand_five_hundred_and_forty_seven(self):
        # 4,447 lines, thirteen continuations joined, 113 embedded people split
        self.assertEqual(len(self.raw), 4447)
        self.assertEqual(len(self.joined), 4434)
        self.assertEqual(len(self.records), 4547)

    #: Three entries of the register that print one surname and one given name
    #: and differ only in the father, identified by their position in the
    #: parse (the real file is read, but no person is quoted).
    NAMESAKES = (3311, 3312, 3313)

    def test_three_namesakes_each_hold_only_themselves(self):
        trio = [self.records[i] for i in self.NAMESAKES]
        self.assertEqual(len({(r["surname"], r["given_name"]) for r in trio}), 1)
        fathers = [r["father_name"] for r in trio]
        self.assertTrue(all(fathers), fathers)
        self.assertEqual(len(set(fathers)), 3)
        for i, r in zip(self.NAMESAKES, trio):
            with self.subTest(entry=i):
                # each entry's father is its own, and nobody else's
                self.assertIn(r["father_name"], r["name_raw"])
                for other in trio:
                    if other is not r:
                        self.assertNotIn(other["father_name"], r["name_raw"])
        self.assertEqual([r["death_place"] for r in trio],
                         ["Jasenovac", "Knin", "Sutjeska"])

    def test_a_parent_named_mid_sentence_is_not_a_person(self):
        line = self.merged[1867]
        self.assertRegex(line, r"^\S+ \(ime nepoznato\), kći ")
        self.assertRegex(
            line, r"\bing\. [A-ZČĆŠŽĐ]\w+ [A-ZČĆŠŽĐ]\w+\. Učenica iz Petrovgrada")

    def test_every_entry_begins_with_a_surname(self):
        """Which is what the twelve did not, and how they were found.

        A surname here is a capitalized word: the register sets every entry as
        "Surname [initial] [title] Given name, ...".  This does not catch a
        continuation that happens to begin with a capital -- eight of the
        twelve did -- so it is a weak test on its own and is kept because it is
        free and because the failure it does catch is unambiguous.
        """
        for i, line in enumerate(self.merged):
            with self.subTest(line=i):
                self.assertTrue(line[:1].isupper(), line[:60])

    def test_only_two_name_fields_contain_a_digit_and_both_are_printed(self):
        """The anomaly that found the twelve, kept as the guard against more.

        A digit inside a name is either a defect in the edition or a defect in
        the parse.  Fourteen name fields held one before the merge; twelve of
        those were the inventions, and the two that are left are what the
        published PDF prints -- checked against the page at 300 dpi.
        Correcting those two would be correcting the publisher,
        which is a different act from correcting a misreading and wants the
        printed book; see the subpackage docstring.  A third appearing here is
        a parse defect and should be read as one.
        """
        digit = re.compile(r"[0-9]")
        found = sorted(
            (f, r[f]) for r in self.records
            for f in ("surname", "given_name", "father_name", "title")
            if r.get(f) and digit.search(str(r[f])))
        self.assertEqual(found,
                         [("father_name", "1."), ("given_name", "Isak-2ak")])

    #: The five entries, by their position in the parse, each standing above
    #: one of the continuations.
    FIVE = {2624: "Zaječar", 2841: "Brčko", 2988: "Klis", 3596: None, 3988: None}

    def test_the_five_deaths_that_were_going_to_the_wrong_person(self):
        """Romano records these five as killed; the parse called them survivors.

        Each is the entry above one of the twelve, and the sentence stating the
        death was the part that had been cut off.  They are pinned one by one
        because a regression would put five people back among the living, and
        a count alone would not say which.  They are identified by position
        rather than by name, so that the repository quotes no one's entry.
        """
        for i in self.FIVE:
            with self.subTest(entry=i):
                self.assertEqual(self.records[i]["status"], "died")

    def test_and_the_places_of_death_that_went_with_them(self):
        """Death place is this study's principal comparison, so these matter most."""
        for i, place in self.FIVE.items():
            if place is None:
                continue
            with self.subTest(entry=i):
                self.assertEqual(self.records[i]["death_place"], place)


if __name__ == "__main__":
    unittest.main()


class TheSplitRefusesAFileItWasNotWrittenAgainst(unittest.TestCase):
    """People printed inside another's paragraph."""

    def test_a_stand_in_is_refused_on_its_count(self):
        lines = ["Aaa Bbb, radnik iz Sarajeva. Ubijen. Aab Ccc, učenik iz Splita.",
                 "Aac Ddd, trgovac iz Zagreba."]
        with self.assertRaises(ValueError):
            P.split_embedded_entries(lines)

    def test_the_head_rule_needs_alphabetical_order(self):
        line = "Aaa Bbb, radnik. Kći Lajoša Fehera. Zzz Eee, učenik iz Splita."
        heads = [m.group(1) for m in P._EMBEDDED_HEAD.finditer(line)]
        self.assertEqual(heads, ["Zzz"])  # the rule proposes; order disposes
