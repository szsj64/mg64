# -*- coding: utf-8 -*-
"""The znaci.org roster loader: :mod:`sources.znaci`.

Three things are worth testing here and they are quite different in kind.

The **mapping** is ordinary: a parsed CSV row becomes a canonical record, the
comparable form of a place goes in the canonical field and the printed form
goes in ``extra``, and a row that names nobody never becomes a record at all.

The **selection** is not ordinary, because it is the one place in this package
where a published number depends on a list of book identifiers that a person
typed.  :data:`sources.znaci.DEFAULT_ROSTERS` is a literal, and a literal can
drift away from the rule it is supposed to express without anything failing.
:class:`TheDefaultSelectionAgainstItsOwnRule` recomputes the rule over the
build and fails if the two have parted company.  It is skipped, not passed,
where there is no build to recompute it from: a test that quietly passes
because it found nothing to check is worse than no test.

The **flag vocabulary** matters because :data:`sources.znaci.INFERRED_FLAGS`
decides which records count as independently readable, and that figure reaches
the manuscript.  A flag renamed in the parser and not here would silently
promote every record carrying it.
"""

from __future__ import annotations

import csv
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

from acquire.znaci import persons as znaci_persons
from acquire.znaci import rosters as znaci_rosters
from linkkit import config, keys
from sources import znaci

BUILD = os.environ.get(
    "JRL_BUILD",
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "build"))
PERSONS_DIR = os.path.join(BUILD, "znaci", "persons")


def _row(**over):
    """One parsed row, with every column the loader reads present."""
    row = {
        "record_id": "1pb/7", "roster": "1pb", "pdf_page": "1071",
        "index": "7", "section": "III", "serial": "7",
        "surname": "АНТОНИЈЕВИЋ", "given_name": "МИЛОРАД",
        "father_name": "Тиосава", "father_initial": "Т.", "nickname": "",
        "birth_year": "1921",
        "birth_place": "Сињу", "birth_place_nom": "Sinj",
        "municipality": "Сплиту", "municipality_nom": "Split",
        "nationality": "Srbin", "rank": "borac", "fate": "poginuo",
        "death_year": "1943", "death_place": "Сутјесци",
        "death_place_nom": "Sutjeska", "unit": "I bataljon",
        "name_raw": "Антонијевић Т. Милорад", "row_raw": "7. ...",
        "flags": "",
    }
    row.update(over)
    return row


class TheMappingOntoTheCanonicalSchema(unittest.TestCase):

    def test_the_comparable_form_of_a_place_is_the_one_compared_on(self):
        """The book prints an oblique, Cyrillic form; the linkage needs one
        spelling for every source.  The printed form is not lost -- it is what
        :mod:`analysis.validate_parse` checks the parse against -- but it is
        not what a comparison sees."""
        rec = znaci.to_record(_row())
        self.assertEqual(rec["birth_place"], "Sinj")
        self.assertEqual(rec["birth_municipality"], "Split")
        self.assertEqual(rec["death_place"], "Sutjeska")
        self.assertEqual(rec["extra"]["birth_place_printed"], "Сињу")
        self.assertEqual(rec["extra"]["municipality_printed"], "Сплиту")
        self.assertEqual(rec["extra"]["death_place_printed"], "Сутјесци")

    def test_a_place_with_no_comparable_form_falls_back_to_the_printed_one(self):
        """Empty means the parser could not put the word into the nominative,
        not that the book printed nothing.  Dropping the value would lose a
        place the page states."""
        rec = znaci.to_record(_row(birth_place_nom="", municipality_nom=""))
        self.assertEqual(rec["birth_place"], "Сињу")
        self.assertEqual(rec["birth_municipality"], "Сплиту")

    def test_the_name_keeps_the_alphabet_the_book_printed(self):
        """Transliteration is :mod:`linkkit.namenorm`'s job and happens inside
        the comparison.  Doing it here would put a spelling in the record that
        no page carries."""
        rec = znaci.to_record(_row())
        self.assertEqual(rec["surname"], "АНТОНИЈЕВИЋ")
        self.assertEqual(rec["name"], "МИЛОРАД")

    def test_the_book_survives_the_pooling_of_forty_two_of_them(self):
        titles = {"1pb": {"title": "Prva proleterska", "kind": "combat",
                          "author": "", "landing_url": "https://znaci.org/x"}}
        rec = znaci.to_record(_row(), titles)
        self.assertEqual(rec["extra"]["roster"], "1pb")
        self.assertEqual(rec["extra"]["roster_kind"], "combat")
        self.assertEqual(rec["extra"]["roster_title"], "Prva proleterska")

    def test_sex_is_never_stated(self):
        """None of these books prints the column, and guessing it from a given
        name is a claim this study would have to defend everywhere."""
        self.assertEqual(znaci.to_record(_row())["sex"], "")

    def test_flags_arrive_as_a_tuple_however_they_were_written(self):
        for text in ("a,b", "a;b", "a, b"):
            with self.subTest(text=text):
                rec = znaci.to_record(_row(flags=text))
                self.assertEqual(
                    tuple(f.strip() for f in rec["extra"]["flags"]), ("a", "b"))


class WhatCountsAsIndependentlyReadable(unittest.TestCase):

    def test_an_inferred_field_withdraws_the_record(self):
        for flag in sorted(znaci.INFERRED_FLAGS):
            with self.subTest(flag=flag):
                rec = znaci.to_record(_row(flags=flag))
                self.assertFalse(znaci.is_independently_readable(rec))

    def test_a_record_with_nothing_inferred_stands(self):
        self.assertTrue(znaci.is_independently_readable(znaci.to_record(_row())))

    def test_a_record_that_cannot_be_cited_to_a_page_does_not_stand(self):
        """The test is whether another scholar could go and look, so an entry
        with no page is withdrawn however cleanly it parsed."""
        self.assertFalse(
            znaci.is_independently_readable(znaci.to_record(_row(pdf_page=""))))

    def test_a_multi_token_name_is_not_treated_as_inferred(self):
        """A name of several tokens is what the page prints, not something the
        parser worked out, so it must not withdraw the record.  Half the
        corpus carries this flag and putting it in would roughly halve the
        published figure for no reason."""
        rec = znaci.to_record(_row(flags="name_multi_token"))
        self.assertNotIn("name_multi_token", znaci.INFERRED_FLAGS)
        self.assertTrue(znaci.is_independently_readable(rec))

    def test_every_inferred_flag_is_one_the_parser_can_actually_raise(self):
        """A flag renamed in :mod:`acquire.znaci.persons` and not here would
        stop matching anything, and every record carrying it would silently be
        promoted to readable."""
        vocabulary = _parser_flag_vocabulary()
        for flag in sorted(znaci.INFERRED_FLAGS | znaci.REJECTED_FLAGS):
            with self.subTest(flag=flag):
                self.assertIn(flag, vocabulary)

    def test_the_two_vocabularies_do_not_overlap(self):
        """A flag cannot both mark a field the parser inferred and mark one it
        threw away; the two call for opposite treatment."""
        self.assertFalse(znaci.INFERRED_FLAGS & znaci.REJECTED_FLAGS)

    def test_every_inferred_flag_says_which_fields_it_concerns(self):
        self.assertEqual(set(znaci.INFERRED_FIELDS), set(znaci.INFERRED_FLAGS))


def _parser_flag_vocabulary():
    """Every flag string the parse can write.

    Two modules raise them: :mod:`acquire.znaci.persons`, which reads the
    printed row, and :mod:`linkkit.tables`, which the loader shares with the
    other sources and which raises the name-shape flags.  Both are read out of
    their own source rather than declared here, so that the check cannot be
    satisfied by updating a second copy of the list.
    """
    import re
    from linkkit import tables
    vocabulary = set()
    for module in (znaci_persons, *znaci_persons.PARTS, tables, *tables.PARTS):
        with open(module.__file__, "r", encoding="utf8") as fh:
            vocabulary |= set(re.findall(r'"([a-z0-9_]+)"', fh.read()))
    return vocabulary


class TheSelectionRule(unittest.TestCase):

    def test_all_takes_every_roster_the_build_holds(self):
        self.assertEqual(znaci.selection("all", ["b", "a"]), ("a", "b"))

    def test_a_named_list_overrides_the_default(self):
        self.assertEqual(znaci.selection("bs,193", ["193", "bs", "44"]),
                         ("193", "bs"))

    def test_a_name_the_build_does_not_hold_is_dropped(self):
        """The run is a fact about what was read, so naming a roster that is
        not there must not put an empty roster in the provenance."""
        self.assertEqual(znaci.selection("bs,nosuch", ["bs"]), ("bs",))

    def test_the_default_is_intersected_with_what_the_build_holds(self):
        self.assertEqual(znaci.selection(None, ["bs"]), ("bs",))


class TheDefaultSelectionAgainstItsOwnRule(unittest.TestCase):
    """:data:`sources.znaci.DEFAULT_ROSTERS` is a typed list standing in for a
    rule over the parse.  Recompute the rule and require the two to agree.
    """

    @classmethod
    def setUpClass(cls):
        if not os.path.isdir(PERSONS_DIR):
            raise unittest.SkipTest(f"no parse to check against: {PERSONS_DIR}")

    def test_the_literal_still_expresses_the_rule(self):
        import csv
        qualifying = []
        for name in sorted(os.listdir(PERSONS_DIR)):
            if not name.endswith(".csv"):
                continue
            rid = name[:-4]
            total = stated = 0
            with open(os.path.join(PERSONS_DIR, name), encoding="utf8",
                      newline="") as fh:
                for row in csv.DictReader(fh):
                    total += 1
                    if any(row.get(f, "").strip()
                           for f in znaci.SELECTION_FIELDS):
                        stated += 1
            if total and stated / total >= znaci.SELECTION_THRESHOLD:
                qualifying.append(rid)
        self.assertEqual(sorted(znaci.DEFAULT_ROSTERS), qualifying)

    def test_the_threshold_is_not_sitting_on_a_cliff(self):
        """The rule is a statement about the schema of a book -- does it record
        anything a link can be corroborated by -- and not a yield target.  If a
        small move in the threshold changed the selection it would be the
        second thing, and would have to be defended as one.
        """
        import csv
        shares = []
        for name in sorted(os.listdir(PERSONS_DIR)):
            if not name.endswith(".csv"):
                continue
            total = stated = 0
            with open(os.path.join(PERSONS_DIR, name), encoding="utf8",
                      newline="") as fh:
                for row in csv.DictReader(fh):
                    total += 1
                    if any(row.get(f, "").strip()
                           for f in znaci.SELECTION_FIELDS):
                        stated += 1
            if total:
                shares.append(stated / total)
        chosen = len(znaci.DEFAULT_ROSTERS)
        for threshold in (0.02, 0.05, 0.10, 0.20, 0.25):
            with self.subTest(threshold=threshold):
                self.assertEqual(sum(1 for s in shares if s >= threshold),
                                 chosen)


class TheRostersThemselves(unittest.TestCase):

    def test_every_selected_roster_is_registered(self):
        """A parse file with no registry entry has no title, no address and no
        kind, so its records would be pooled in and cite nothing."""
        for rid in znaci.DEFAULT_ROSTERS:
            with self.subTest(roster=rid):
                self.assertIn(rid, znaci_rosters.ROSTERS)

    def test_the_miletic_volumes_are_not_among_them(self):
        """510, 512 and 513 are the books :mod:`acquire.miletic` already
        parses.  Reading them here as well would put one edition on both sides
        of a linkage and destroy the independence the merge rests on.
        """
        for rid in ("510", "512", "513", "191_4"):
            with self.subTest(roster=rid):
                self.assertIn(rid, znaci_rosters.EXCLUDED)
                self.assertNotIn(rid, znaci.DEFAULT_ROSTERS)
                self.assertNotIn(rid, znaci_rosters.ROSTERS)


class EveryPerSourceTableNamesEverySource(unittest.TestCase):
    """The tables a source has to be entered in by hand, and nothing else.

    Adding a tenth source is not one edit.  The corpus knows how to load it as
    soon as ``ALL_SOURCES`` names it, and every table that has to be written by
    a person -- what the source is called, what kind of thing it is, how it was
    delivered, where a reader can go and look -- is a separate literal in a
    separate package.  Registering znaci.org left two of them behind: the run
    died on ``KIND['znaci']`` after eleven minutes of linkage, and the two
    figure labels would have failed later still, in the drawing pass.

    A table missing a source fails in one of two ways and neither is pleasant.
    It raises, late, after the expensive part of a run; or it silently omits a
    row, and the table in the paper is short by one source that nothing draws
    attention to.  This test turns both into a failure in a second.
    """

    def test_the_written_tables_cover_the_sources_the_corpus_loads(self):
        from analysis import corpus as corpus_module
        from analysis import inventory_table
        from figures import base as figures_base
        tables = {
            "analysis.corpus.TITLES": corpus_module.TITLES,
            "analysis.inventory_table.KIND": inventory_table.KIND,
            "analysis.inventory_table.DELIVERY": inventory_table.DELIVERY,
            "figures.base.SOURCE_LABELS": figures_base.SOURCE_LABELS,
            "figures.base.SOURCE_SHORT": figures_base.SOURCE_SHORT,
        }
        for name, table in sorted(tables.items()):
            with self.subTest(table=name):
                self.assertEqual(
                    sorted(corpus_module.ALL_SOURCES), sorted(table))

    def test_a_source_with_no_published_address_is_allowed(self):
        """:data:`export.sourcelink.BUILDERS` is the exception, and it is the
        exception on purpose: a source nobody has published at a citable
        address gets no link, and that is a fact about the source rather than
        an omission.  Requiring an entry here would invite a builder that
        returns a plausible-looking URL for a page that is not there.
        """
        from analysis import corpus as corpus_module
        from export import sourcelink
        self.assertTrue(set(sourcelink.BUILDERS)
                        <= set(corpus_module.ALL_SOURCES))


class TheColumnNamesTheLoaderAsksForAreTheOnesTheParseWrites(unittest.TestCase):
    """The seam, and the one place in this source that fails silently.

    :func:`sources.znaci.to_record` reads its input with ``row.get(name, "")``,
    which is the right call for a CSV whose optional columns are genuinely
    optional and the wrong one for a column that has been renamed: a
    ``birth_place_nom`` that became ``birth_place_nominative`` upstream does
    not raise here, it comes back empty, and the linkage simply stops using
    birth places without anything in the run saying so.

    The reference extraction's records carry a different vocabulary for several of these
    fields -- ``father_name_nominative``, ``redni_broj``, ``*_cyr``,
    ``birth_place_raw`` -- so the seam has a live source of wrong names on the
    other side of it, and "it read empty" is what a mistake there looks like.

    ``.get`` is not replaced by ``[]``, because a column may legitimately be
    absent: a CSV written by an older run of the parse has fewer of them, and
    an old build should read as a smaller record rather than a crash. The
    guarantee is put here instead, where it can be stated once over all
    twenty-five columns.
    """

    #: Every column name that appears as ``row.get("...")`` in the loader,
    #: read out of the source rather than listed here, so that a column added
    #: to the loader is covered by this test the moment it is added.
    ASKED_FOR = frozenset(re.findall(
        r'row\.get\(\s*"([^"]+)"',
        open(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "sources", "znaci.py"),
            encoding="utf-8").read()))

    def test_the_loader_asks_for_nothing_the_parse_does_not_write(self):
        self.assertTrue(self.ASKED_FOR)
        self.assertEqual(sorted(self.ASKED_FOR - set(znaci_persons.FIELDS)), [])

    def test_the_fixture_these_tests_use_is_the_parse_s_own_row(self):
        """Otherwise every test above is checking the loader against a shape
        the parse does not produce, which is the same failure one level up."""
        self.assertEqual(list(_row()), znaci_persons.FIELDS)

    def test_a_row_with_none_of_the_optional_columns_still_names_a_person(self):
        """The documented default is the empty string, in every field.

        An older build has fewer columns and must read as a smaller record.
        What may not happen is that it reads as a *different* one, so the two
        fields that decide whether the record exists at all are asserted, and
        so is the fact that nothing was invented to fill the rest.
        """
        rec = znaci.to_record({"record_id": "1pb/7", "roster": "1pb",
                               "surname": "АНТОНИЈЕВИЋ",
                               "given_name": "МИЛОРАД"})
        self.assertEqual(rec["surname"], "АНТОНИЈЕВИЋ")
        self.assertEqual(rec["name"], "МИЛОРАД")
        for field in ("birth_year", "birth_place", "birth_municipality",
                      "death_year", "death_place", "fate", "nationality",
                      "father_name", "sex"):
            with self.subTest(field=field):
                self.assertEqual(rec[field], "")
        self.assertEqual(rec["extra"]["flags"], ())

    def test_a_record_that_lost_its_page_cannot_be_offered_as_a_check(self):
        """Which is the guard against the silent-empty failure reaching a
        published figure: a renamed ``pdf_page`` withdraws the record from the
        independently-readable count rather than leaving it there uncitable."""
        rec = znaci.to_record({"record_id": "1pb/7", "roster": "1pb",
                               "surname": "А", "given_name": "М"})
        self.assertFalse(znaci.is_independently_readable(rec))


class WhatTheLoaderReadsAndWhatItReportsHavingNotRead(unittest.TestCase):
    """:func:`sources.znaci.load`, over a directory written for the test.

    The tally is half of what this function returns and it is the half that is
    easy to leave untested, because nothing downstream crashes when it is
    wrong.  Two of the numbers a reader needs are numbers about what was *not*
    loaded -- how many rosters the selection left out, and how many parsed
    entries name nobody -- and a loader that returned only the records would
    leave both to be inferred from a shortfall against a figure quoted
    somewhere else.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="znaci-load-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        # The selection can be overridden from the environment, so a developer
        # who has set it would otherwise see a different test run from CI's.
        patch = mock.patch.dict(os.environ, {}, clear=False)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop(znaci.SELECTION_ENV, None)

    def write(self, roster_id, *rows):
        """One roster's CSV, in the columns :mod:`acquire.znaci.persons` writes."""
        path = os.path.join(self.tmp, roster_id + ".csv")
        with open(path, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(_row()))
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        return path

    def test_a_row_that_names_nobody_is_counted_rather_than_dropped_silently(self):
        """The parser keeps such rows on purpose; this is where they stop.

        :func:`linkkit.schema.is_usable`'s test, applied at the same point the
        Miletić pipeline applies it: a row without both parts of a name cannot
        be blocked on, compared, or cited about anybody.
        """
        self.write("1pb", _row(record_id="1pb/1"),
                   _row(record_id="1pb/2", given_name=""),
                   _row(record_id="1pb/3", surname="", given_name=""))
        got, tally = znaci.load(self.tmp, rosters=["1pb"])
        self.assertEqual([r["record_id"] for r in got], ["znaci/1pb/1"])
        self.assertEqual(tally["entries"], 3)
        self.assertEqual(tally["unnamed"], 2)

    def test_the_tally_separates_the_build_from_the_run(self):
        """A roster present but unselected is not the same as one absent."""
        self.write("1pb", _row())
        self.write("bs", _row(record_id="bs/1"))
        got, tally = znaci.load(self.tmp, rosters=["1pb"])
        self.assertEqual(tally["rosters_in_build"], 2)
        self.assertEqual(tally["rosters_read"], 1)
        self.assertEqual(len(got), 1)

    def test_a_selected_roster_the_build_does_not_hold_is_a_smaller_run(self):
        """And not a crash: the selection is data and may name a book not
        parsed yet.  It is still counted as read, because the run asked for
        it -- the shortfall is in ``entries``, where it can be seen."""
        self.write("1pb", _row())
        got, tally = znaci.load(self.tmp, rosters=["1pb", "nosuch"])
        self.assertEqual(tally["rosters_read"], 2)
        self.assertEqual(tally["entries"], 1)
        self.assertEqual(len(got), 1)

    def test_passing_no_selection_resolves_the_default(self):
        """Which is what a caller outside the corpus module wants."""
        self.write("1pb", _row())
        self.write("813", _row(record_id="813/1"))
        got, tally = znaci.load(self.tmp)
        self.assertEqual(tally["rosters_read"], 1)
        self.assertEqual([r["extra"]["roster"] for r in got], ["1pb"])

    def test_excluding_a_flag_counts_what_it_excluded(self):
        self.write("1pb", _row(record_id="1pb/1"),
                   _row(record_id="1pb/2", flags="name_order_reversed"))
        got, tally = znaci.load(self.tmp, rosters=["1pb"],
                                exclude_flags=["name_order_reversed"])
        self.assertEqual(len(got), 1)
        self.assertEqual(tally["excluded_by_flag"], 1)

    def test_the_limit_stops_reading_and_says_what_it_read(self):
        self.write("1pb", _row(record_id="1pb/1"), _row(record_id="1pb/2"))
        got, tally = znaci.load(self.tmp, rosters=["1pb"], limit=1)
        self.assertEqual(len(got), 1)
        self.assertEqual(tally["entries"], 1)


class TheTwoAlphabetsMeetInTheKeyAndNowhereElse(unittest.TestCase):
    """The one thing this corpus does that no other source in the study does.

    Nine of the ten sources are Latin throughout. These forty-four books are
    not: a third of the parse is Cyrillic, and the same man appears in a Serbian
    volume as ``ЈОВАНОВИЋ Љубиша`` and in a Croatian one as ``Jovanović
    Ljubiša``. If the two do not reach the same key they are two people, and
    the linkage does not fail loudly -- it simply returns fewer pairs.

    Where the fold happens matters as much as that it happens. The record keeps
    the alphabet the book printed, because a record is a reading of a page; the
    fold is inside :mod:`linkkit.keys`, which every source goes through.
    Transliterating at load time would put a spelling in the record that no page
    carries, and it would do it for one source out of ten.

    The letters checked are the ones that have broken this before: the three
    digraphs, which are one Cyrillic letter and two Latin ones, and the six
    accented letters an OCR pass most often loses.
    """

    #: Latin and Cyrillic spellings of the same name, chosen so that between
    #: them they use every digraph and every accented letter in the alphabet.
    PAIRS = (
        ("Jovanović", "Јовановић"),
        ("Ljubiša", "Љубиша"),
        ("Njegoš", "Његош"),
        ("Džafić", "Џафић"),
        ("Đurđević", "Ђурђевић"),
        ("Čačić", "Чачић"),
        ("Šešelj", "Шешељ"),
        ("Žižić", "Жижић"),
    )

    CONFIG = config.LinkConfig(prepare_names=True)

    def record(self, surname, name="Milorad", **over):
        return znaci.to_record(_row(surname=surname, given_name=name, **over))

    def test_the_same_surname_in_two_alphabets_gives_one_key(self):
        for latin, cyrillic in self.PAIRS:
            with self.subTest(name=latin):
                self.assertEqual(
                    keys.name_key(self.record(latin), self.CONFIG),
                    keys.name_key(self.record(cyrillic), self.CONFIG))

    def test_it_blocks_across_the_alphabets_too(self):
        """A key that agreed but a block that did not would be worse than
        either failing: the pair is never compared, so nothing reports it."""
        for latin, cyrillic in self.PAIRS:
            with self.subTest(name=latin):
                self.assertEqual(
                    keys.blocking_name(self.record(latin), self.CONFIG),
                    keys.blocking_name(self.record(cyrillic), self.CONFIG))

    def test_a_name_half_in_each_alphabet_folds_onto_the_clean_reading(self):
        """Which the scans produce constantly: a Cyrillic page whose ``a``,
        ``e`` and ``o`` the OCR read as their Latin twins."""
        self.assertEqual(
            keys.name_key(self.record("Јovanoвић"), self.CONFIG),
            keys.name_key(self.record("Jovanović"), self.CONFIG))

    def test_the_record_itself_keeps_the_alphabet_the_book_printed(self):
        """The fold is in the key. Doing it here would put a spelling in the
        record that no page carries, for one source out of ten."""
        self.assertEqual(self.record("Јовановић")["surname"], "Јовановић")

    def test_the_place_folds_on_the_comparable_column_and_not_the_printed_one(self):
        """:func:`linkkit.keys.place_key` folds neither script nor inflection,
        which is why the parse writes two columns and this loader takes the
        second. The printed one is kept beside it and never compared on."""
        rec = self.record("Jovanović")
        self.assertEqual(keys.place_key(rec["birth_place"]),
                         keys.place_key("Sinj"))
        self.assertNotEqual(keys.place_key(rec["extra"]["birth_place_printed"]),
                            keys.place_key("Sinj"))


class TheCitationPointsAtAPageAndNotAtAnAssertion(unittest.TestCase):
    """What a historian is given is somewhere to look.

    The book, the roster identifier that names its file on znaci.org, and the
    page of the scan the pipeline downloaded from a public URL.  Each part is
    printed only when it is there, because a citation that names a page number
    the record does not carry is worse than a shorter one.
    """

    def test_it_names_the_book_the_file_the_page_and_the_number(self):
        rec = znaci.to_record(_row(), {"1pb": {"title": "Prva proleterska",
                                               "kind": "combat"}})
        self.assertEqual(znaci.citation(rec),
                         "Prva proleterska, znaci.org/1pb, scan p. 1071, no. 7")

    def test_a_book_whose_title_is_not_to_hand_still_cites_the_page(self):
        """``titles`` is optional, and a citation without it is shorter but
        not wrong: the roster identifier names the file on znaci.org."""
        rec = znaci.to_record(_row())
        self.assertEqual(znaci.citation(rec),
                         "znaci.org/1pb, scan p. 1071, no. 7")

    def test_an_unnumbered_entry_claims_no_number(self):
        """Most of these books number nothing; a serial invented here would
        be quoted back as the compiler's own."""
        rec = znaci.to_record(_row(serial=""))
        self.assertNotIn("no.", znaci.citation(rec))


if __name__ == "__main__":
    unittest.main()
