# -*- coding: utf-8 -*-
"""The znaci.org roster registry: what it claims, and what must stay true of it.

:mod:`acquire.znaci.rosters` is a table of assertions about files on somebody
else's web server -- forty-six books, 123 URLs, and for each a SHA-256, a byte
count and a page count.  None of that can be checked here without the network,
and it is not the registry's arithmetic that would go wrong quietly anyway.
What would go wrong quietly is the bookkeeping around it, so that is what this
module pins:

  * that no book is read twice.  Three of the reference extraction's holdings
    are Miletić's Jasenovac volumes and a fourth is Romano, both of which this
    project already parses for itself.  Registering either here would put one
    edition on both sides of a linkage and let its agreement with itself count
    as corroboration.  The exclusion was a decision, not an omission, and a
    decision that leaves no trace in the code is one somebody undoes.
  * that every file is still fetchable from its publisher.  The whole point of
    the acquisition layer is that a reader rebuilds the corpus from public
    URLs; a path that crept in pointing at a local copy would pass every other
    test in the suite and quietly make the pipeline unreproducible.
  * that a roster's *kind* is recorded and is one of the three the analysis
    knows how to treat.  A brigade's own roll and a register of civilians
    killed outside combat are different evidence about a death, and the field
    that separates them has to be present and legible on every entry.
  * that the file names really are unique across the whole registry, because
    :mod:`acquire.znaci.download` caches all 123 of them in one flat directory
    and would otherwise overwrite one book's scan with another's.

One entry carries a correction rather than a transcription, and it has its own
test: see :class:`TheOneRecordThatWasReclassified`.
"""

from __future__ import annotations

import re
import unittest

from acquire import books
from acquire.znaci import layouts
from acquire.znaci import rosters as R

HEX64 = re.compile(r"\A[0-9a-f]{64}\Z")


class TheRegistryIsWellFormed(unittest.TestCase):
    """Every entry states the things the later stages read off it."""

    KINDS = ("combat", "victim", "mixed")
    SCRIPTS = ("latin", "cyrillic", "slovene")

    def test_size_of_the_corpus(self):
        """Forty-six books in 123 files.

        Stated here so that adding or dropping one is a deliberate act with a
        test to update, rather than a number that drifts.  The forty-six is
        what is left of the reference extraction's sixty-six once the nineteen
        Miletić sub-lists and the one Romano list are taken out.
        """
        self.assertEqual(len(R.ROSTERS), 46)
        self.assertEqual(sum(len(r.parts) for r in R.all_rosters()), 123)

    def test_every_roster_states_a_kind_and_a_script(self):
        for r in R.all_rosters():
            with self.subTest(roster=r.id):
                self.assertIn(r.kind, self.KINDS)
                self.assertIn(r.script, self.SCRIPTS)
                self.assertTrue(r.title.strip())
                self.assertGreater(r.predecessor_records, 0)

    def test_the_kinds_partition_the_registry(self):
        """Every roster is of exactly one kind and no kind is empty.

        An empty kind would mean the vocabulary claims a distinction the corpus
        does not draw, which is the same defect the document-type vocabulary in
        :mod:`linkkit.tables` is guarded against.
        """
        counted = 0
        for kind in self.KINDS:
            got = R.by_kind(kind)
            with self.subTest(kind=kind):
                self.assertTrue(got, f"no roster is classified {kind!r}")
            counted += len(got)
        self.assertEqual(counted, len(R.ROSTERS))

    def test_the_pins_are_the_right_shape(self):
        for r in R.all_rosters():
            for p in r.parts:
                with self.subTest(part=p.filename):
                    self.assertRegex(p.sha256, HEX64)
                    self.assertGreater(p.size_bytes, 0)
                    if p.pages_pdf is not None:
                        self.assertGreater(p.pages_pdf, 0)

    def test_roster_totals_are_the_sum_of_their_parts(self):
        for r in R.all_rosters():
            with self.subTest(roster=r.id):
                self.assertEqual(r.size_bytes,
                                 sum(p.size_bytes for p in r.parts))


class EveryFileComesFromThePublisher(unittest.TestCase):
    """The acquisition layer's one promise: rebuildable from public URLs."""

    def test_every_part_is_served_by_znaci_org(self):
        for r in R.all_rosters():
            for p in r.parts:
                with self.subTest(part=p.filename):
                    self.assertTrue(p.url.startswith("https://znaci.org/"),
                                    f"{r.id}: {p.url} is not a znaci.org URL")

    def test_every_landing_page_is_served_by_znaci_org(self):
        for r in R.all_rosters():
            if r.landing_url:
                with self.subTest(roster=r.id):
                    self.assertTrue(r.landing_url.startswith("https://znaci.org/"))

    def test_the_slovene_volumes_have_no_landing_page(self):
        """Eleven books are served without a contents page at their own id.

        This is a fact about the library, not a gap in the registry, and it is
        pinned because the obvious "fix" -- inventing a plausible landing URL --
        would put an unverified claim in a file whose whole purpose is that
        everything in it was checked.
        """
        without = [r.id for r in R.all_rosters() if not r.landing_url]
        self.assertEqual(sorted(without),
                         ["767", "769", "782", "787", "788", "803",
                          "811", "813", "816", "825", "835"])


class NoBookIsReadTwice(unittest.TestCase):
    """The exclusions, and the two ways a duplicate could get back in."""

    def test_the_miletic_volumes_are_not_registered(self):
        for znaci_id in ("510", "512", "513"):
            with self.subTest(znaci_id=znaci_id):
                self.assertNotIn(znaci_id, R.ROSTERS)
                self.assertIn(znaci_id, R.EXCLUDED)

    def test_romano_is_not_registered(self):
        self.assertNotIn("191_4", R.ROSTERS)
        self.assertIn("191_4", R.EXCLUDED)

    def test_asking_for_an_excluded_roster_says_why(self):
        """A bare ``KeyError`` would read as "not built yet"; it is not.

        Anyone reaching for one of these four has a reason, and the reason it
        is refused is exactly what they need to be told.
        """
        for znaci_id in ("510", "512", "513", "191_4"):
            with self.subTest(znaci_id=znaci_id):
                with self.assertRaises(KeyError) as caught:
                    R.get(znaci_id)
                self.assertIn("excluded", str(caught.exception))

    def test_every_exclusion_gives_a_reason(self):
        for znaci_id, reason in R.EXCLUDED.items():
            with self.subTest(znaci_id=znaci_id):
                self.assertGreater(len(reason), 60,
                                   "an exclusion needs an argument, not a label")

    def test_no_part_url_belongs_to_a_book_acquire_books_already_fetches(self):
        """The cross-package version of the same invariant.

        :mod:`acquire.books` and this registry are separately maintained and
        both point at znaci.org, so the check that matters is not whether the
        *ids* were kept apart but whether the *URLs* were.  Comparing the URLs
        catches a duplicate that arrived under a different slug, which is how
        one would actually arrive.
        """
        miletic = {b.pdf_url for b in books.all_books()}
        for r in R.all_rosters():
            for p in r.parts:
                with self.subTest(part=p.filename):
                    self.assertNotIn(p.url, miletic)


class TheFilenamesAreUsableAsCacheKeys(unittest.TestCase):
    """:mod:`acquire.znaci.download` puts all 123 files in one directory."""

    def test_no_two_parts_share_a_filename(self):
        seen = {}
        for r in R.all_rosters():
            for p in r.parts:
                with self.subTest(part=p.filename):
                    self.assertNotIn(
                        p.filename, seen,
                        f"{r.id} and {seen.get(p.filename)} would collide")
                seen[p.filename] = r.id

    def test_no_two_parts_share_a_url(self):
        seen = set()
        for r in R.all_rosters():
            for p in r.parts:
                with self.subTest(part=p.filename):
                    self.assertNotIn(p.url, seen)
                seen.add(p.url)

    def test_the_cache_path_is_the_filename_under_build(self):
        part = R.get("835").parts[0]
        self.assertEqual(part.filename, "835.pdf")
        self.assertTrue(part.path.endswith("/build/pdf/835.pdf"),
                        part.path)


class TheOneSourceThatIsNotAScan(unittest.TestCase):
    """Source 31 is served as HTML, and that is what the missing page count means.

    :mod:`acquire.znaci.download` reads ``pages_pdf is None`` as "do not apply
    the PDF structural checks to this one", so the absence is load-bearing and
    not merely untidy.  If a second HTML source is ever added the test below
    fails, which is the right moment to decide whether the convention still
    carries its weight or wants a field of its own.
    """

    def test_exactly_one_part_has_no_page_count(self):
        without = [p for r in R.all_rosters() for p in r.parts
                   if p.pages_pdf is None]
        self.assertEqual(len(without), 1)
        self.assertTrue(without[0].url.endswith(".htm"), without[0].url)

    def test_it_is_source_31(self):
        self.assertIsNone(R.get("31").pages_pdf)
        self.assertEqual(R.get("31").parts[0].filename, "31_263.htm")

    def test_every_other_roster_reports_a_page_total(self):
        for r in R.all_rosters():
            if r.id != "31":
                with self.subTest(roster=r.id):
                    self.assertIsNotNone(r.pages_pdf)


class TheOneRecordThatWasReclassified(unittest.TestCase):
    """137_34 is a brigade roll, not a register of civilian victims.

    The reference extraction cataloged ``137_34.pdf`` as a Cyrillic register of
    victims of Chetnik terror in the Užice district, and its own contribution
    table repeats that label.  All three claims are wrong.  The file's first
    page reads "Spisak boraca Prve proleterske brigade »Marko Orešković
    Krntija«"; it is set in Latin, not Cyrillic; and znaci.org serves it under
    Jovo Popović's monograph on the 1st Lika Proletarian Brigade, which is what
    its landing page says.

    It is worth a test of its own for one reason.  With 9,851 records it is the
    third largest holding registered here, and a match between it and a camp
    register means something quite different depending on which label is
    believed: on the old one it would be two victim lists agreeing, on the
    corrected one it is the combat-deaths question.  A silent reversion would
    therefore not look like a bug -- it would look like a finding.
    """

    def test_it_is_a_combat_roster(self):
        self.assertEqual(R.get("137_34").kind, "combat")

    def test_it_is_in_latin_script(self):
        self.assertEqual(R.get("137_34").script, "latin")

    def test_the_correction_is_written_down_beside_the_entry(self):
        notes = R.get("137_34").notes
        self.assertIn("Spisak boraca", notes)
        self.assertIn("reference extraction", notes)


class TheSelectorsBehave(unittest.TestCase):
    """``resolve`` is what every stage's ``-r`` option is implemented with."""

    def test_no_argument_means_all_of_them(self):
        self.assertEqual(len(R.resolve(None)), 46)
        self.assertEqual(len(R.resolve([])), 46)

    def test_a_bare_string_is_one_roster(self):
        self.assertEqual([r.id for r in R.resolve("446")], ["446"])

    def test_an_unknown_id_is_refused(self):
        with self.assertRaises(KeyError):
            R.resolve(["no-such-roster"])

    def test_all_rosters_is_sorted_and_stable(self):
        ids = [r.id for r in R.all_rosters()]
        self.assertEqual(ids, sorted(ids))


class ABookCannotBeRegisteredTwice(unittest.TestCase):
    """Both registries are built by repeated calls at import time.

    Which makes a second entry for the same identifier the one mistake the
    shape invites: the file is three thousand lines long, the books are named
    by number, and the later call simply wins. What that looks like downstream
    is a roster parsed with someone else's page range -- records attributed to
    a scan that does not contain them -- and nothing further down can tell.

    Neither guard can fire while the registries are as they are, which is why
    it is worth having a test that they still would.
    """

    def test_a_second_roster_with_the_same_id_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            R._add(R.get("446"))
        self.assertIn("duplicate roster id", str(caught.exception))
        self.assertEqual(len(R.ROSTERS), 46)

    def test_a_second_layout_for_the_same_roster_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            layouts._add("446", layouts.get("446"))
        self.assertIn("duplicate layout", str(caught.exception))
        self.assertEqual(len(layouts.LAYOUTS), 44)


if __name__ == "__main__":
    unittest.main()
