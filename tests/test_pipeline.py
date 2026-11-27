# -*- coding: utf-8 -*-
"""The pipeline driver: the map, the cache that may not lie, and the purge that may not overreach.

Three things are being tested, and they fail in three quite different ways.

**The map** (:mod:`pipeline.stages`) is data, so what can go wrong with it is
that it disagrees with the code it describes.  A stage naming an output no
module writes puts that file on the purge list for no reason; a stage whose
outputs are missing from the map leaves rubbish behind after a purge and, worse,
lets the cache call a stage fresh on the strength of files it never checked.

**The cache** (:mod:`pipeline.cache`) fails by saying *yes*.  Every test of it
below is a test that some change -- to the code, to an input, to an output, to
the set of files rather than their contents -- is noticed.  A cache that says
"recompute" when it need not is slow; a cache that says "reuse" when it must not
is a wrong number in a published paper, and this project has already had four of
those from an unrelated mechanism with the same shape.

**The purge** (:mod:`pipeline.clean`) fails by deleting.  The tests below build
a small build tree containing exactly the hazards the real one contains -- a
downloaded scan, a file written by a tool outside this repository, and symbolic
links standing in for work done elsewhere -- and check that a full purge leaves
all three untouched and byte-identical.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import unittest

from pipeline import cache, clean, stages

#: A digest of the right shape but not any real one, so that the tests never
#: depend on what the working tree happens to hash to today.
FAKE_DIGEST = "0" * 64
OTHER_DIGEST = "1" * 64


def write(path, text):
    """Put ``text`` at ``path``, making the directories it needs."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8") as handle:
        handle.write(text)
    return path


def sha(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


class TheMapAgreesWithTheCode(unittest.TestCase):
    """The map is a claim about the rest of the repository.  Check the claim."""

    def test_every_stage_is_downloaded_or_derived_and_nothing_else(self):
        for name, stage in stages.STAGES.items():
            with self.subTest(stage=name):
                self.assertIn(stage.kind, (stages.DOWNLOADED, stages.DERIVED))

    def test_the_two_groups_partition_the_map(self):
        self.assertEqual(
            len(stages.DERIVED_STAGES) + len(stages.DOWNLOADED_STAGES),
            len(stages.STAGES))
        self.assertFalse(set(stages.DERIVED_STAGES)
                         & set(stages.DOWNLOADED_STAGES))

    def test_every_stage_declares_what_it_writes(self):
        for name, stage in stages.STAGES.items():
            with self.subTest(stage=name):
                self.assertTrue(stage.writes, f"{name} writes nothing")
                for pattern in stage.writes:
                    self.assertFalse(
                        pattern.startswith("/"),
                        f"{name}: {pattern} is absolute; the map is "
                        f"build-relative so that a build can be moved")
                    self.assertNotIn(
                        "..", pattern.split("/"),
                        f"{name}: {pattern} climbs out of the build root")

    #: Stages whose command is a script rather than ``python3 -m <module>``.
    #: The rule it breaks is worth keeping, so the exception is named here and
    #: not written into the rule: every other stage is a module of the released
    #: code, which is what makes the map runnable by anyone who has the code.
    #: This one is not released -- it needs a match list frozen out of the
    #: earlier project, which is not ours to redistribute -- but it does write
    #: into the build, and anything there the map does not claim survives a
    #: purge, so it is on the map anyway.
    NOT_A_MODULE = {"report.predecessor": "python3 ../predecessor_compare.py"}

    def test_every_stage_names_a_command_and_a_sentence(self):
        for name, stage in stages.STAGES.items():
            with self.subTest(stage=name):
                if name in self.NOT_A_MODULE:
                    self.assertTrue(
                        stage.command.startswith(self.NOT_A_MODULE[name]),
                        f"{name}: {stage.command}")
                else:
                    self.assertTrue(stage.command.startswith("python3 -m "))
                self.assertTrue(stage.note.endswith("."), f"{name}: {stage.note}")

    def test_no_two_stages_claim_the_same_output(self):
        """Two owners for one path means a purge deletes it for one stage's
        reasons while the other still believes it is there."""
        owner = {}
        for name, stage in stages.STAGES.items():
            for pattern in stage.writes:
                self.assertNotIn(
                    pattern, owner,
                    f"{pattern} is claimed by both {owner.get(pattern)} and {name}")
                owner[pattern] = name

    def test_nothing_is_excluded_that_was_not_first_claimed(self):
        """An exclusion that matches nothing the stage writes is a leftover, and
        a leftover exclusion is how a real output silently stops being owned."""
        for name, stage in stages.STAGES.items():
            for pattern in stage.excludes:
                with self.subTest(stage=name, excludes=pattern):
                    self.assertTrue(
                        any(pattern.split("/")[0] == claimed.split("/")[0]
                            for claimed in stage.writes),
                        f"{name} excludes {pattern} but writes nothing there")

    def test_everything_a_stage_reads_is_a_stage(self):
        for name, stage in stages.STAGES.items():
            for other in stage.reads:
                with self.subTest(stage=name, reads=other):
                    self.assertIn(other, stages.STAGES)

    def test_a_downloaded_stage_reads_nothing_from_this_build(self):
        """It got its bytes from a server.  If it read a derived artifact it
        would not be downloaded, and the purge's central distinction would be
        false."""
        for name in stages.DOWNLOADED_STAGES:
            with self.subTest(stage=name):
                self.assertEqual(stages.STAGES[name].reads, ())

    def test_the_reads_graph_has_no_cycle(self):
        settled = set()

        def settle(name, seen):
            self.assertNotIn(name, seen, f"cycle through {name}")
            for other in stages.STAGES[name].reads:
                settle(other, seen | {name})
            settled.add(name)

        for name in stages.STAGES:
            settle(name, frozenset())
        self.assertEqual(len(settled), len(stages.STAGES))

    def test_the_directories_the_brief_listed_are_all_accounted_for(self):
        """The task named the build's top-level contents.  Every one of them
        must be claimed by some stage, or the map has a hole in it."""
        named = {"pdf", "text", "toc", "jms", "mg64", "crossref", "miletic",
                 "exports", "reports", "analysis", "manifest.json"}
        claimed = {stage.writes[0].split("/")[0]
                   for stage in stages.STAGES.values()} | {
                   pattern.split("/")[0]
                   for stage in stages.STAGES.values()
                   for pattern in stage.writes}
        self.assertEqual(named - claimed, set())

    def test_human_reads_as_a_person_would_say_it(self):
        for count, expected in ((0, "0 B"), (999, "999 B"), (2048, "2 kB"),
                                (5 * 1024 * 1024, "5.0 MB"),
                                (3 * 1024 ** 3, "3.00 GB")):
            with self.subTest(count=count):
                self.assertEqual(stages.human(count), expected)


class TheMemorialBooksAreBuiltAndRead(unittest.TestCase):
    """The map knows ten booklists stages: ``pipeline.sh`` must run them, or
    a clean run fails in the analysis, and ``analyze`` must list them as
    inputs, or ``--reuse`` does not notice a changed book."""

    HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def script(self):
        with open(os.path.join(self.HERE, "pipeline.sh"), encoding="utf8") as fh:
            return fh.read()

    def test_the_named_books_are_the_registered_books(self):
        from acquire.booklists import registry
        self.assertEqual(set(stages.BOOKLISTS_PARSE),
                         {f"{book}.parse" for book in registry.BOOKS})

    def test_pipeline_sh_runs_every_book(self):
        text = self.script()
        for name in stages.BOOKLISTS_PARSE:
            book = name.split(".")[0]
            with self.subTest(book=book):
                self.assertRegex(
                    text, rf"derive {re.escape(name)} .*\\\n\s+"
                          rf"python3 -m acquire\.booklists\.{book} -v")

    def test_every_stage_pipeline_sh_derives_is_on_the_map(self):
        for name in re.findall(r"^\s*derive (\S+) ", self.script(), re.M):
            with self.subTest(stage=name):
                self.assertIn(name, stages.STAGES)
                self.assertEqual(stages.STAGES[name].kind, stages.DERIVED)

    def test_the_books_are_acquired_before_the_analysis(self):
        text = self.script()
        self.assertLess(text.index("derive miljkovic.parse"),
                        text.index('if [ "$DO_ANALYZE" = yes ]'))

    def test_the_stages_that_load_every_source_read_the_books(self):
        for consumer in ("analyze", "export.sources"):
            for name in stages.BOOKLISTS_PARSE:
                with self.subTest(stage=consumer, reads=name):
                    self.assertIn(name, stages.STAGES[consumer].reads)

    def test_the_books_that_read_the_register_say_so(self):
        """Dizdarević and Baić print places in the locative, and
        ``acquire.booklists.locative`` checks every candidate nominative against
        the 1964 register, so those two parses stop without ``mg64.tsv``."""
        for book in ("dizdarevic", "baic"):
            with self.subTest(book=book):
                self.assertIn("mg64.parse", stages.STAGES[f"{book}.parse"].reads)
        text = self.script()
        self.assertLess(text.index("derive mg64.parse"),
                        text.index("derive dizdarevic.parse"))

    def test_the_header_no_longer_counts_ten_sources(self):
        self.assertNotIn("the ten sources", self.script())


class ASmallBuildWithEveryHazardInIt(unittest.TestCase):
    """A build tree shaped like the real one, four inches across.

    It contains a downloaded scan, a derived artifact, a file written by a tool
    outside this repository sitting in a directory a stage writes into, and a
    symbolic link out of the tree standing in for work done elsewhere.  Every
    one of those is a thing the real build contains and a thing a plausible
    implementation destroys.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pipeline")
        self.root = os.path.join(self.tmp, "build")
        self.elsewhere = write(os.path.join(self.tmp, "elsewhere", "jms.json"),
                               '{"from": "another repository"}')

        # Downloaded: must survive everything.
        self.scan = write(os.path.join(self.root, "pdf", "510.pdf"), "%PDF fake")
        write(os.path.join(self.root, "toc", "510.html"), "<html></html>")
        # All three volumes: since rule 4, a download with a file missing makes
        # what is derived from it the only copy, and it is spared.
        for volume in ("512", "513"):
            write(os.path.join(self.root, "pdf", volume + ".pdf"), "%PDF fake")
            write(os.path.join(self.root, "toc", volume + ".html"), "<html></html>")
        write(os.path.join(self.root, "manifest.json"), '{"510.pdf": "sha"}')

        # Derived: fair game.
        write(os.path.join(self.root, "text", "knjiga1.layout.txt"), "page one")
        write(os.path.join(self.root, "text", "knjiga1.pagemap.json"), "[0]")
        write(os.path.join(self.root, "miletic", "knjiga1", "documents",
                           "001.txt"), "document one")
        write(os.path.join(self.root, "reports", "corpus.json"), '{"rows": 3}')

        # Somebody else's file, in a directory two stages write into.
        self.foreign = write(os.path.join(self.root, "reports",
                                          "numbermap.json"), '{"not": "ours"}')

        # A link standing in for a stage run in another repository.
        os.makedirs(os.path.join(self.root, "jms"), exist_ok=True)
        self.link = os.path.join(self.root, "jms", "jms.json")
        os.symlink(self.elsewhere, self.link)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class WhatTheMapResolvesTo(ASmallBuildWithEveryHazardInIt):

    def test_no_two_stages_own_the_same_file_on_disk(self):
        """The patterns can be distinct while the files are not.  ``pdf/*.pdf``
        and ``pdf/510.pdf`` are two strings and one file, and that is exactly
        the collision the real build has between the roster scans and Miletic's
        volumes.  So the check is made against a filesystem, not against
        strings."""
        write(os.path.join(self.root, "pdf", "129_1.pdf"), "%PDF roster")
        owner = {}
        for name, stage in stages.STAGES.items():
            for path in stages.outputs(self.root, stage):
                if os.path.isfile(path):
                    with self.subTest(path=os.path.relpath(path, self.root)):
                        self.assertNotIn(
                            path, owner,
                            f"{os.path.relpath(path, self.root)} is claimed by "
                            f"both {owner.get(path)} and {name}")
                    owner[path] = name

    def test_the_exclusion_is_what_keeps_them_apart(self):
        roster = write(os.path.join(self.root, "pdf", "129_1.pdf"), "%PDF roster")
        znaci = stages.outputs(self.root, stages.STAGES["znaci.download"])
        self.assertIn(roster, znaci)
        self.assertNotIn(self.scan, znaci, "it took Miletic's volume as its own")
        self.assertIn(self.scan,
                      stages.outputs(self.root, stages.STAGES["miletic.download"]))

    def test_a_glob_finds_the_files_and_a_trailing_slash_finds_the_directory(self):
        self.assertEqual(
            [os.path.basename(p)
             for p in stages.resolve(self.root, "text/*.layout.txt")],
            ["knjiga1.layout.txt"])
        found = stages.resolve(self.root, "miletic/*/documents/")
        self.assertEqual(len(found), 1)
        self.assertTrue(os.path.isdir(found[0]))

    def test_a_pattern_matching_nothing_is_empty_rather_than_an_error(self):
        self.assertEqual(stages.resolve(self.root, "znaci/text/"), [])

    def test_size_does_not_follow_a_link_out_of_the_build(self):
        """Counting the target would make the purge report bytes it will not
        free, and a size that overstates what it frees is a size that has
        followed something it should not."""
        self.assertEqual(stages.size([self.link]), 0)
        self.assertGreater(stages.size([self.scan]), 0)


class WhenNothingHasChanged(ASmallBuildWithEveryHazardInIt):
    """The only case in which the cache is allowed to say yes."""

    def test_a_stage_is_stale_until_it_has_been_recorded(self):
        current, why = cache.is_current(self.root, "miletic.extract",
                                        FAKE_DIGEST)
        self.assertFalse(current)
        self.assertEqual(why, "never recorded")

    def test_and_reusable_immediately_after(self):
        cache.record(self.root, "miletic.extract", FAKE_DIGEST)
        current, why = cache.is_current(self.root, "miletic.extract",
                                        FAKE_DIGEST)
        self.assertTrue(current, why)
        self.assertIn("unchanged since", why)

    def test_the_sidecar_is_json_a_person_can_read(self):
        path = cache.record(self.root, "miletic.extract", FAKE_DIGEST)
        self.assertTrue(path.endswith("miletic.extract.json"))
        with open(path, encoding="utf8") as handle:
            recorded = json.load(handle)
        self.assertEqual(recorded["stage"], "miletic.extract")
        self.assertEqual(recorded["kind"], stages.DERIVED)
        self.assertEqual(recorded["code_digest"], FAKE_DIGEST)
        self.assertIn("text/knjiga1.layout.txt", recorded["outputs"])
        self.assertIn("pdf/510.pdf", recorded["inputs"])

    def test_the_sidecar_is_keyed_relatively_so_a_build_can_be_moved(self):
        cache.record(self.root, "miletic.extract", FAKE_DIGEST)
        with open(cache.sidecar_path(self.root, "miletic.extract"),
                  encoding="utf8") as handle:
            recorded = json.load(handle)
        for key in list(recorded["inputs"]) + list(recorded["outputs"]):
            with self.subTest(key=key):
                self.assertFalse(os.path.isabs(key))
                self.assertNotIn(self.tmp, key)

    def test_forgetting_it_makes_it_stale_again(self):
        cache.record(self.root, "miletic.extract", FAKE_DIGEST)
        self.assertTrue(cache.forget(self.root, "miletic.extract"))
        self.assertFalse(cache.forget(self.root, "miletic.extract"))
        current, _ = cache.is_current(self.root, "miletic.extract", FAKE_DIGEST)
        self.assertFalse(current)


class EveryWayOfBecomingStale(ASmallBuildWithEveryHazardInIt):
    """The tests that matter.  Each changes one thing and demands a miss."""

    def setUp(self):
        super().setUp()
        cache.record(self.root, "miletic.extract", FAKE_DIGEST)

    def stale(self, expect):
        current, why = cache.is_current(self.root, "miletic.extract",
                                        FAKE_DIGEST)
        self.assertFalse(current, f"cache said reusable: {why}")
        self.assertIn(expect, why)

    def test_the_code_changing_is_enough_on_its_own(self):
        """Same bytes in, different code, different answer.  This is the
        ordinary case here, not the exotic one."""
        current, why = cache.is_current(self.root, "miletic.extract",
                                        OTHER_DIGEST)
        self.assertFalse(current)
        self.assertIn("code changed", why)

    def test_an_input_whose_contents_changed(self):
        write(self.scan, "%PDF a different scan entirely")
        self.stale("inputs differ")

    def test_an_input_that_has_gone(self):
        os.remove(self.scan)
        self.stale("inputs differ")

    def test_an_input_that_is_new(self):
        """A file appearing among the inputs is a change even though nothing
        that was there has been touched -- a set, not a checklist."""
        toc = os.path.join(self.root, "toc", "512.html")
        os.remove(toc)
        cache.record(self.root, "miletic.extract", FAKE_DIGEST)
        write(toc, "<html></html>")
        self.stale("inputs differ")

    def test_an_output_edited_by_hand(self):
        write(os.path.join(self.root, "text", "knjiga1.layout.txt"), "meddled")
        self.stale("outputs differ")

    def test_an_output_half_deleted(self):
        os.remove(os.path.join(self.root, "text", "knjiga1.pagemap.json"))
        self.stale("outputs differ")

    def test_all_of_its_output_deleted(self):
        for name in os.listdir(os.path.join(self.root, "text")):
            os.remove(os.path.join(self.root, "text", name))
        self.stale("nothing of it is on disk")

    def test_a_sidecar_that_is_not_json(self):
        write(cache.sidecar_path(self.root, "miletic.extract"), "{ broken")
        self.stale("never recorded")

    def test_a_sidecar_that_is_json_but_not_a_record(self):
        write(cache.sidecar_path(self.root, "miletic.extract"), '["a list"]')
        self.stale("never recorded")

    def test_a_sidecar_missing_its_fingerprints(self):
        write(cache.sidecar_path(self.root, "miletic.extract"),
              json.dumps({"stage": "miletic.extract", "code_digest": FAKE_DIGEST,
                          "reads": ["miletic.download"]}))
        self.stale("records no inputs")

    def test_the_map_saying_the_stage_reads_something_different(self):
        recorded = cache.read(self.root, "miletic.extract")
        recorded["reads"] = ["znaci.download"]
        write(cache.sidecar_path(self.root, "miletic.extract"),
              json.dumps(recorded))
        self.stale("reads something different")

    def test_a_downloaded_stage_is_never_reusable_however_it_is_asked(self):
        cache.record(self.root, "miletic.download", FAKE_DIGEST)
        current, why = cache.is_current(self.root, "miletic.download",
                                        FAKE_DIGEST)
        self.assertFalse(current)
        self.assertIn("never cached", why)


class WhenTheArtefactStatesItsOwnDigest(ASmallBuildWithEveryHazardInIt):
    """``analyze`` writes ``_provenance.code_digest`` into every ``*_stats.json``.

    That record was written by the run that produced the numbers.  The sidecar
    was written afterward by this package.  When they disagree, the artifact
    wins and the stage is stale -- which is what has happened when somebody has
    re-run part of a build by hand.
    """

    def stats(self, name, digest):
        return write(os.path.join(self.root, "analysis", f"{name}_stats.json"),
                     json.dumps({"n": 1, "_provenance": {"code_digest": digest}}))

    def test_the_digest_is_read_from_the_artifact_not_invented(self):
        self.stats("adjudicate", FAKE_DIGEST)
        self.assertEqual(
            cache.stated_digest(self.root, stages.STAGES["analyze"]),
            FAKE_DIGEST)

    def test_a_stage_with_no_such_artifact_states_nothing(self):
        self.assertIsNone(
            cache.stated_digest(self.root, stages.STAGES["miletic.extract"]))

    def test_an_artifact_disagreeing_with_the_sidecar_is_stale(self):
        self.stats("adjudicate", FAKE_DIGEST)
        cache.record(self.root, "analyze", FAKE_DIGEST)
        self.stats("adjudicate", OTHER_DIGEST)
        # The sidecar's own output fingerprints would also catch this; the
        # point of the check is that it catches it for the right reason and
        # says so.
        current, why = cache.is_current(self.root, "analyze", FAKE_DIGEST)
        self.assertFalse(current)

    def test_artifacts_disagreeing_among_themselves_are_a_mixed_build(self):
        self.stats("adjudicate", FAKE_DIGEST)
        self.stats("dq_audit", OTHER_DIGEST)
        stated = cache.stated_digest(self.root, stages.STAGES["analyze"])
        self.assertTrue(stated.startswith("mixed:"))
        cache.record(self.root, "analyze", FAKE_DIGEST)
        current, why = cache.is_current(self.root, "analyze", FAKE_DIGEST)
        self.assertFalse(current)
        self.assertIn("which is not the code now on disk", why)

    def test_a_stats_file_that_is_unreadable_is_not_a_crash(self):
        write(os.path.join(self.root, "analysis", "broken_stats.json"), "{{{")
        self.assertIsNone(
            cache.stated_digest(self.root, stages.STAGES["analyze"]))


class WhatThePurgeWouldDo(ASmallBuildWithEveryHazardInIt):
    """Planning is separate from doing, and the plan is what gets printed."""

    def test_planning_deletes_nothing(self):
        before = sorted(os.walk(self.root))
        clean.plan(self.root)
        self.assertEqual(sorted(os.walk(self.root)), before)

    def test_the_plan_names_derived_files_and_no_downloaded_one(self):
        what = clean.plan(self.root)
        doomed = {os.path.relpath(item.path, self.root) for item in what.doomed}
        self.assertIn("text/knjiga1.layout.txt", doomed)
        self.assertIn("miletic/knjiga1/documents/001.txt", doomed)
        self.assertIn("reports/corpus.json", doomed)
        for safe in ("pdf/510.pdf", "toc/510.html", "manifest.json"):
            with self.subTest(path=safe):
                self.assertNotIn(safe, doomed)

    def test_a_file_no_stage_claims_is_not_in_the_plan(self):
        """``reports/numbermap.json`` is written by the manuscript's number
        checker, which is not in this repository, and it sits in a directory two
        stages write into.  An allowlist leaves it; a denylist would not."""
        what = clean.plan(self.root)
        doomed = {os.path.relpath(item.path, self.root) for item in what.doomed}
        self.assertNotIn("reports/numbermap.json", doomed)

    def test_a_symbolic_link_is_spared_and_said_to_be_spared(self):
        what = clean.plan(self.root)
        self.assertNotIn(self.link, [item.path for item in what.doomed])
        spared = {item.path: item.reason for item in what.spared}
        self.assertIn(self.link, spared)
        self.assertIn("symbolic link", spared[self.link])

    def test_asking_for_a_downloaded_stage_is_refused_with_a_reason(self):
        with self.assertRaises(ValueError) as caught:
            clean.plan(self.root, ["miletic.download"])
        self.assertIn("downloaded stage", str(caught.exception))

    def test_asking_for_a_stage_that_does_not_exist_is_refused(self):
        with self.assertRaises(ValueError):
            clean.plan(self.root, ["miletic.imaginary"])

    def test_the_total_is_the_sum_of_what_is_listed(self):
        what = clean.plan(self.root)
        self.assertEqual(what.bytes, sum(item.size for item in what.doomed))
        self.assertGreater(what.bytes, 0)

    def test_the_description_says_what_will_go_and_what_will_not(self):
        text = clean.describe(clean.plan(self.root), verbose=True)
        self.assertIn("text/knjiga1.layout.txt", text)
        self.assertIn("Downloads are never touched", text)
        self.assertIn("miletic.download", text)
        self.assertNotIn("pdf/510.pdf", text)

    def test_one_stage_can_be_purged_without_the_others(self):
        what = clean.plan(self.root, ["miletic.validate"])
        self.assertEqual(
            [os.path.relpath(item.path, self.root) for item in what.doomed],
            ["reports/corpus.json"])


class ALinkedParentDirectory(ASmallBuildWithEveryHazardInIt):
    """Rule 3 applies to every component of a path, not only its last one.

    With ``build/crossref`` a link to another repository, the file
    ``build/crossref/romano/jr_parsed.json`` is not itself a link, but deleting
    it deletes the other repository's file.  The first version of ``_consider``
    tested ``islink`` on the last component only and marked exactly that file.
    """

    def setUp(self):
        super().setUp()
        self.outside = os.path.join(self.tmp, "other_repository")
        self.parsed = write(os.path.join(self.outside, "romano", "jr_parsed.json"),
                            '{"theirs": true}')
        write(os.path.join(self.outside, "romano", "jr_persons.txt"), "theirs")
        os.symlink(self.outside, os.path.join(self.root, "crossref"))
        # And a derived *directory* reached through a linked parent.
        self.volumes = os.path.join(self.tmp, "other_volumes")
        self.document = write(os.path.join(self.volumes, "knjiga2", "documents",
                                           "001.txt"), "theirs too")
        os.symlink(self.volumes, os.path.join(self.root, "miletic_linked"))
        os.symlink(os.path.join(self.volumes, "knjiga2"),
                   os.path.join(self.root, "miletic", "knjiga2"))
        self.before = sha(self.parsed), sha(self.document)

    def outside_paths(self, what):
        inside = []
        for item in what.doomed:
            real = os.path.realpath(item.path)
            if not real.startswith(os.path.realpath(self.root) + os.sep):
                inside.append(item.path)
        return inside

    def test_nothing_outside_the_build_is_marked(self):
        what = clean.plan(self.root)
        self.assertEqual(self.outside_paths(what), [])
        doomed = {os.path.relpath(item.path, self.root) for item in what.doomed}
        self.assertNotIn("crossref/romano/jr_parsed.json", doomed)
        self.assertNotIn("miletic/knjiga2/documents/001.txt", doomed)
        # The real files are still planned, so the check is not vacuous.
        self.assertIn("miletic/knjiga1/documents/001.txt", doomed)

    def test_the_named_stage_marks_nothing_through_the_link(self):
        what = clean.plan(self.root, ["romano.parse", "romano.extract"])
        self.assertEqual(what.doomed, ())
        spared = {item.path: item.reason for item in what.spared}
        self.assertIn(os.path.join(self.root, "crossref"), spared)

    def test_the_directories_behind_the_link_are_not_candidates_either(self):
        what = clean.plan(self.root)
        for directory in what.directories:
            with self.subTest(directory=directory):
                self.assertIsNone(clean._linked_component(self.root, directory))

    def test_carrying_it_out_leaves_the_other_repository_whole(self):
        removed, trouble = clean.carry_out(clean.plan(self.root))
        self.assertEqual(trouble, [])
        self.assertEqual((sha(self.parsed), sha(self.document)), self.before)
        self.assertTrue(os.path.islink(os.path.join(self.root, "crossref")))
        self.assertTrue(os.path.islink(os.path.join(self.root, "miletic",
                                                    "knjiga2")))

    def test_a_linked_build_root_is_still_a_build(self):
        """The root itself may be a link (a build on another disk): only links
        *below* it are refused."""
        alias = os.path.join(self.tmp, "alias")
        os.symlink(self.root, alias)
        what = clean.plan(alias)
        doomed = {os.path.relpath(item.path, alias) for item in what.doomed}
        self.assertIn("reports/corpus.json", doomed)
        self.assertNotIn("crossref/romano/jr_parsed.json", doomed)


class TheReuseRecordsAreNotUnclaimed(ASmallBuildWithEveryHazardInIt):
    """``.pipeline/`` is written by this repository and swept by the purge."""

    def test_the_two_names_agree(self):
        self.assertEqual(stages.REUSE_RECORD_DIR, cache.SIDECAR_DIR)

    def test_a_reuse_record_is_not_reported(self):
        cache.record(self.root, "miletic.extract", FAKE_DIGEST)
        self.assertFalse([p for p in stages.unclaimed(self.root)
                          if p.startswith(cache.SIDECAR_DIR)])

    def test_the_figure_sidecars_are_claimed(self):
        write(os.path.join(self.root, "reports", "figures", "tiers.json"), "{}")
        self.assertNotIn(os.path.join("reports", "figures", "tiers.json"),
                         stages.unclaimed(self.root))


class TheOnlyCopyIsKept(ASmallBuildWithEveryHazardInIt):
    """Rule 4: a derived file whose downloads are not on disk is the only copy.

    Found by a purge-and-rebuild in a copy of the real build: the
    links rule 3 protects had become plain files, the Jasenovac list's pages
    were never on this machine, and ``--clean`` planned ``jms/jms.json`` for
    deletion with nothing that could make it again.
    """

    def setUp(self):
        super().setUp()
        os.remove(self.link)
        self.only = write(self.link, '{"assembled": "elsewhere"}')
        self.before = sha(self.only)

    def test_it_is_spared_and_the_reason_names_the_missing_download(self):
        what = clean.plan(self.root)
        self.assertNotIn(self.only, [item.path for item in what.doomed])
        spared = {item.path: item.reason for item in what.spared}
        self.assertIn(self.only, spared)
        self.assertIn("jms.fetch", spared[self.only])
        self.assertIn("jms/pages/", spared[self.only])

    def test_naming_the_stage_does_not_override_it(self):
        self.assertEqual(clean.plan(self.root, ["jms.extract"]).doomed, ())

    def test_with_the_pages_back_it_is_derived_again(self):
        write(os.path.join(self.root, "jms", "pages", "0"), "<html></html>")
        write(os.path.join(self.root, "jms", "page_urls.txt"), "u\n")
        doomed = [item.path for item in clean.plan(self.root).doomed]
        self.assertIn(self.only, doomed)

    def test_a_purge_leaves_it_byte_for_byte(self):
        clean.carry_out(clean.plan(self.root))
        self.assertEqual(sha(self.only), self.before)

    def test_what_else_is_derived_still_goes(self):
        doomed = {os.path.relpath(item.path, self.root)
                  for item in clean.plan(self.root).doomed}
        self.assertIn("reports/corpus.json", doomed)

    def test_the_incomplete_downloads_are_named_with_what_is_missing(self):
        missing = clean.incomplete_downloads(self.root)
        self.assertIn("jms/pages/", missing["jms.fetch"])
        self.assertNotIn("miletic.download", missing, "its scan is in the fixture")


class AnExtractWithNothingToReadWritesNothing(unittest.TestCase):
    """The other half of the same finding: ``acquire.jms extract`` with no
    pages must not write ``[]`` over the list, nor Pizzuti's extract.  Both
    refuse and leave the file alone."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="extract")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_jms(self):
        from unittest import mock
        from acquire import jms
        out = write(os.path.join(self.tmp, "jms.json"), '[{"kept": true}]')
        pages = os.path.join(self.tmp, "pages")
        for present in (False, True):
            with self.subTest(empty_directory_present=present):
                if present:
                    os.makedirs(pages, exist_ok=True)
                with mock.patch.object(jms, "PAGES_DIR", pages), \
                        mock.patch.object(jms, "JSON_PATH", out):
                    self.assertEqual(jms.extract(), 1)
                self.assertEqual(open(out).read(), '[{"kept": true}]')

    def test_pizzuti(self):
        import sys
        from unittest import mock
        from acquire.crossref.pizzuti import extract
        out = write(os.path.join(self.tmp, "ap.json"), '[{"kept": true}]')
        pages = os.path.join(self.tmp, "pages")
        for present in (False, True):
            with self.subTest(empty_directory_present=present):
                if present:
                    os.makedirs(pages, exist_ok=True)
                argv = ["extract", "-d", pages, "-o", out]
                with mock.patch.object(sys, "argv", argv):
                    self.assertEqual(extract.main(), 1)
                self.assertEqual(open(out).read(), '[{"kept": true}]')


class WhatThePurgeActuallyDoes(ASmallBuildWithEveryHazardInIt):
    """Carrying it out, then checking the downloads are not merely present but
    byte-identical.  Present is not the same as unharmed."""

    def setUp(self):
        super().setUp()
        self.before = {path: sha(path) for path in
                       (self.scan,
                        os.path.join(self.root, "toc", "510.html"),
                        os.path.join(self.root, "manifest.json"),
                        self.foreign,
                        self.elsewhere)}
        cache.record(self.root, "miletic.extract", FAKE_DIGEST)

    def test_a_full_purge_leaves_every_download_byte_for_byte(self):
        what = clean.plan(self.root)
        removed, trouble = clean.carry_out(what)
        self.assertEqual(trouble, [])
        self.assertEqual(removed, len(what.doomed))
        for path, digest in self.before.items():
            with self.subTest(path=os.path.relpath(path, self.tmp)):
                self.assertTrue(os.path.exists(path), "it went")
                self.assertEqual(sha(path), digest, "it changed")

    def test_and_removes_every_derived_file(self):
        clean.carry_out(clean.plan(self.root))
        for gone in ("text/knjiga1.layout.txt", "text/knjiga1.pagemap.json",
                     "miletic/knjiga1/documents/001.txt", "reports/corpus.json"):
            with self.subTest(path=gone):
                self.assertFalse(os.path.exists(os.path.join(self.root, gone)))

    def test_the_link_survives_and_still_points_where_it_did(self):
        clean.carry_out(clean.plan(self.root))
        self.assertTrue(os.path.islink(self.link))
        self.assertEqual(os.readlink(self.link), self.elsewhere)
        self.assertEqual(sha(self.elsewhere), self.before[self.elsewhere])

    def test_emptied_directories_go_but_ones_still_holding_something_stay(self):
        clean.carry_out(clean.plan(self.root))
        self.assertFalse(os.path.exists(os.path.join(self.root, "text")))
        self.assertTrue(os.path.isdir(os.path.join(self.root, "reports")),
                        "it still holds the number checker's file")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "jms")),
                        "it still holds the link")

    def test_the_reuse_records_go_with_the_files_they_describe(self):
        self.assertTrue(os.path.exists(
            cache.sidecar_path(self.root, "miletic.extract")))
        clean.carry_out(clean.plan(self.root))
        self.assertFalse(os.path.exists(
            cache.sidecar_path(self.root, "miletic.extract")))
        self.assertFalse(os.path.isdir(
            os.path.join(self.root, cache.SIDECAR_DIR)))

    def test_nothing_is_reusable_afterward(self):
        clean.carry_out(clean.plan(self.root))
        for name in stages.DERIVED_STAGES:
            with self.subTest(stage=name):
                current, _ = cache.is_current(self.root, name, FAKE_DIGEST)
                self.assertFalse(current)

    def test_purging_twice_is_not_an_error(self):
        clean.carry_out(clean.plan(self.root))
        removed, trouble = clean.carry_out(clean.plan(self.root))
        self.assertEqual((removed, trouble), (0, []))


class TheDefaultIsNoReuseAndItIsSaidOutLoud(unittest.TestCase):
    """11d: a default a user has to discover by experiment is not a default.

    So it is stated in the module, in ``--help``, in the README and in
    ``pipeline.sh``, and these tests fail if any of the four stops saying it.
    """

    HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def read(self, *parts):
        with open(os.path.join(self.HERE, *parts), encoding="utf8") as handle:
            return handle.read()

    def test_the_cache_module_says_so_in_its_first_paragraph(self):
        self.assertIn("Reuse is off by default", cache.__doc__)

    def test_the_help_says_so(self):
        parser_text = cache.main.__doc__ or ""
        self.assertNotIn("--reuse is on", parser_text)
        self.assertIn("REUSE IS OFF BY DEFAULT", _help(cache))

    def test_the_purge_help_says_it_deletes_nothing_without_being_told(self):
        self.assertIn("deletes nothing unless --delete", _help(clean))

    def test_the_readme_says_so(self):
        self.assertIn("Reuse is off by default", self.read("README.md"))

    def test_the_pipeline_script_says_so(self):
        self.assertIn("Reuse is off by default", self.read("pipeline.sh"))

    def test_the_package_records_which_side_of_the_digest_it_is_on(self):
        """11f.  Putting this in ``analysis/runner.py`` would have cost a
        twenty-minute re-run for every edit to the scheduler."""
        import pipeline
        self.assertIn("digest", pipeline.__doc__)
        from analysis import runner
        self.assertNotIn("pipeline", runner.CODE_PACKAGES)


def _help(module):
    """The argparse help of a module's ``main``, without running it."""
    import contextlib
    import io
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            module.main(["--help"])
        except SystemExit:
            pass
    return out.getvalue()


if __name__ == "__main__":
    unittest.main()
