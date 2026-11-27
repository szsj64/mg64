# -*- coding: utf-8 -*-
"""The manuscript's own number check, and the annotation that narrows it.

``checknums.py`` reads every numeral the paper prints and asks whether the
build still states it.  On its own that is a weak question, and the weakness is
what this module is about: the build states several thousand values, so a
figure that has gone stale can still be found somewhere and passed.  It
happened -- four numbers in the defect-audit paragraph were wrong through
several builds because 298 and 50 are stated by analyses that have nothing to
do with defects -- and the repair was to let a paragraph name the analysis it
speaks for, in a LaTeX comment reading ``% checknums: dq_audit``.

That mechanism is small, is invisible in the typeset paper, and decides whether
a wrong number is reported or waved through, which is exactly the combination
that needs a test.  Nothing here touches a build: the scope parser is exercised
against fixture manuscripts written out in the tests, and the prefix matcher
against the three shapes of path the script records.

``checknums.py`` lives at the repository root rather than inside ``code/``,
because it is a check *on* the manuscript rather than a part of the released
pipeline, and it is deliberately outside the code digest for the same reason.
Importing it therefore needs the root on the path, which is done once here.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest

from analysis.paths import CODE_ROOT

_ROOT = os.path.normpath(os.path.join(CODE_ROOT, ".."))
if not os.path.isfile(os.path.join(_ROOT, "checknums.py")):
    # A checkout of the released ``code/`` alone has no manuscript and no
    # checker beside it.  Skip, the way ``test_goldsets`` skips without its
    # data, rather than fail collection for the whole suite.
    raise unittest.SkipTest(
        f"checknums.py is not at {_ROOT}: it checks the manuscript, which is "
        f"not part of the released code")
sys.path.insert(0, _ROOT)

import checknums  # noqa: E402  (needs the path insertion above)


def _numbers(text: str):
    """Run :func:`checknums.paper_numbers` over a fixture manuscript."""
    handle = tempfile.NamedTemporaryFile("w", suffix=".tex", delete=False,
                                         encoding="utf-8")
    try:
        handle.write(text)
        handle.close()
        return checknums.paper_numbers(handle.name)
    finally:
        os.unlink(handle.name)


class ThePrefixMatcher(unittest.TestCase):
    """An annotation names an analysis, not one of its two output files.

    The script records a value's origin in three shapes and a paragraph naming
    ``dq_audit`` has to admit all three, because the paragraph is about the
    audit and not about whether the audit happened to state the figure in its
    JSON or in its report.
    """

    SCOPE = ("dq_audit",)

    def test_a_dotted_path_into_the_stats_file(self):
        self.assertTrue(checknums.in_scope(
            "dq_audit.sources.jms.no_name_at_all.records", self.SCOPE))

    def test_a_line_of_the_report_beside_it(self):
        self.assertTrue(checknums.in_scope("dq_audit (report):41", self.SCOPE))

    def test_the_analysis_named_with_nothing_after_it(self):
        self.assertTrue(checknums.in_scope("dq_audit", self.SCOPE))

    def test_the_parse_report_is_named_corpus(self):
        self.assertTrue(checknums.in_scope("corpus (parse).miletic.records",
                                           ("corpus",)))

    def test_another_analysis_is_not_admitted(self):
        self.assertFalse(checknums.in_scope(
            "age_heaping.sources.jms.whipple", self.SCOPE))

    def test_a_longer_name_beginning_with_the_same_letters(self):
        """``dq`` must not admit ``dq_audit``: the boundary is a real one.

        The three admitted shapes all continue with ``.`` or `` (``, so the
        test is a prefix *plus a separator* rather than a bare
        ``startswith``.  Without the separator an annotation could be
        satisfied by an analysis nobody named, which is the failure the whole
        mechanism exists to prevent, arriving through the mechanism itself.
        """
        self.assertFalse(checknums.in_scope("dq_audit.sources", ("dq",)))

    def test_several_analyses_may_be_named(self):
        scope = ("triangulate", "combat_deaths")
        self.assertTrue(checknums.in_scope("combat_deaths.pooled", scope))
        self.assertTrue(checknums.in_scope("triangulate (report):9", scope))
        self.assertFalse(checknums.in_scope("aggregate.pairs", scope))

    def test_an_unannotated_paragraph_admits_everything(self):
        """The empty scope is what makes the annotation opt-in."""
        for path in ("aggregate.pairs", "corpus (parse).x", "anything"):
            with self.subTest(path=path):
                self.assertTrue(checknums.in_scope(path, ()))


class TheScopeOfAnAnnotation(unittest.TestCase):
    """It runs to the end of the paragraph, because that is what it looks like.

    The annotation is a comment, so nothing in LaTeX delimits it and the
    delimiter has to be chosen.  A blank line is the choice: it is what ends a
    paragraph in the document the annotation is written in, so a reader who
    knows LaTeX and nothing about this script can still see how far the line
    reaches.
    """

    PAPER = (
        "% checknums: dq_audit\n"
        "Digits appear in 293 names, of which none is in a link; 47 records\n"
        "name nobody.\n"
        "\n"
        "An unannotated paragraph stating 1,234 and 5,678.\n"
        "\n"
        "% checknums: triangulate combat_deaths\n"
        "A paragraph drawing on two analyses: 4,321.\n"
    )

    def setUp(self):
        self.numbers = {value: scope
                        for _ln, _ctx, value, scope in _numbers(self.PAPER)}

    def test_the_annotated_paragraph_carries_the_scope(self):
        self.assertEqual(self.numbers[293.0], ("dq_audit",))
        self.assertEqual(self.numbers[47.0], ("dq_audit",))

    def test_a_blank_line_ends_it(self):
        self.assertEqual(self.numbers[1234.0], ())
        self.assertEqual(self.numbers[5678.0], ())

    def test_a_second_annotation_replaces_the_first(self):
        """Not adds to it.  Two adjacent annotated paragraphs must not merge.

        If a second annotation widened the first, a paragraph would be checked
        against analyses it never named merely for standing further down the
        section, and the scope of an annotation would depend on how many
        paragraphs happened to precede it.
        """
        self.assertEqual(self.numbers[4321.0], ("triangulate", "combat_deaths"))

    def test_the_annotation_states_no_number_of_its_own(self):
        """It is a comment, so the numeral scan must not see it.

        Worth a test rather than an assumption: an analysis named with a digit
        in it would otherwise be read as a figure the paragraph prints, and
        would be checked against the build as though the paper had claimed it.
        """
        numbers = _numbers("% checknums: mg64 zbl1391\n"
                           "A paragraph stating 8,888.\n")
        self.assertEqual([value for _l, _c, value, _s in numbers], [8888.0])


class WhatTheAnnotationCatches(unittest.TestCase):
    """The collision the plain check passes and the scoped check does not.

    This is the failure the mechanism was written for, reconstructed at the
    smallest scale that still shows it: a number that is stale, and that some
    unrelated analysis happens to state.
    """

    #: Two analyses, as :func:`checknums.build_values` would return them.
    VALUES = {
        293.0: ["dq_audit.sources.mg64.digit_inside_a_name.records"],
        298.0: ["age_heaping.sources.cendo.years.1898"],
    }

    def test_the_plain_check_finds_the_stale_number(self):
        """Which is the whole problem: it is in the build, so it passes."""
        self.assertTrue(self.VALUES.get(298.0))

    def test_the_scoped_check_does_not(self):
        stale = [path for path in self.VALUES[298.0]
                 if checknums.in_scope(path, ("dq_audit",))]
        self.assertEqual(stale, [])

    def test_and_still_accepts_the_correct_one(self):
        good = [path for path in self.VALUES[293.0]
                if checknums.in_scope(path, ("dq_audit",))]
        self.assertEqual(len(good), 1)


class AnExtraDirectoryOfStats(unittest.TestCase):
    """``build_values(extra_dirs=...)`` and the ``--extra-stats`` flag on it.

    Five figures the manuscript prints come from ``orientation/``, beside the
    build rather than inside it, for the reason :func:`checknums.build_values`
    gives.  Nothing else in the suite touches that path, so the mechanism that
    sources the paper's reversal numbers was being re-verified by hand.  What
    matters is not only that an extra directory is read, but that dropping one
    makes its values **unaccounted** rather than quietly excused: the residue
    is what the gate reports, and a silently smaller one would be worse than
    no check at all.
    """

    STATS = '{"links_published": 106536, "checkable_pct_reversed": 0.44}'

    def _dir(self, name="orientation_stats.json", body=None):
        directory = tempfile.mkdtemp()
        with open(os.path.join(directory, name), "w", encoding="utf-8") as fh:
            fh.write(self.STATS if body is None else body)
        self.addCleanup(shutil.rmtree, directory, True)
        return directory

    def _empty_build(self):
        """An analysis directory with nothing in it, so only extras can match."""
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        return directory

    def test_a_value_in_an_extra_directory_is_found(self):
        values = checknums.build_values(self._empty_build(), "", [self._dir()])
        self.assertIn(106536.0, values)

    def test_it_is_recorded_under_that_file_s_own_name(self):
        values = checknums.build_values(self._empty_build(), "", [self._dir()])
        self.assertTrue(
            any(origin.startswith("orientation.") for origin in values[106536.0]),
            f"expected an orientation.* origin, got {values[106536.0]}")

    def test_the_rounding_of_a_rate_is_recorded_too(self):
        values = checknums.build_values(self._empty_build(), "", [self._dir()])
        self.assertIn(0.44, values)

    def test_without_the_directory_the_value_is_gone(self):
        """The failure has to be loud.  An unfound value lands in the residue,
        and the residue is what makes ``checknums`` exit non-zero."""
        values = checknums.build_values(self._empty_build(), "", [])
        self.assertNotIn(106536.0, values)

    def test_two_directories_are_both_read(self):
        other = self._dir("second_stats.json", '{"n": 4242}')
        values = checknums.build_values(self._empty_build(), "",
                                        [self._dir(), other])
        self.assertIn(106536.0, values)
        self.assertIn(4242.0, values)

    def _default(self):
        options = [a for a in checknums.build_parser()._actions
                   if "--extra-stats" in getattr(a, "option_strings", [])]
        self.assertEqual(len(options), 1, "no --extra-stats option")
        return options[0].default

    def test_the_flag_defaults_to_the_orientation_directory(self):
        """The default is what the gate actually runs with."""
        self.assertEqual(self._default(),
                         [os.path.join(checknums.REPO, "orientation")])

    def test_that_default_directory_is_really_there(self):
        """Renaming or losing it is caught here, in a line, rather than three
        paragraphs later as numbers going unaccounted in a full run.  The gate
        does still fail in that case -- ``main`` drops a directory that is not
        there, the values stop resolving, and the residue makes the exit code
        non-zero -- but it fails a long way from the cause."""
        for directory in self._default():
            with self.subTest(directory=directory):
                self.assertTrue(
                    os.path.isdir(directory),
                    f"{directory} is gone; the manuscript's reversal figures "
                    f"are sourced from it")

    def test_the_orientation_stats_still_state_what_the_paper_prints(self):
        """The five figures Section 3.3 and the data availability statement
        quote.  Not a substitute for a full run -- it pins the keys, so that
        renaming one in ``compare.py`` fails here and not in the residue."""
        path = os.path.join(checknums.REPO, "orientation",
                            "orientation_stats.json")
        if not os.path.isfile(path):
            self.skipTest("orientation stats not present")
        with open(path, "r", encoding="utf-8") as handle:
            stats = json.load(handle)
        for key in ("links_published", "links_reversed", "links_gained",
                    "checkable_pct_published", "checkable_pct_reversed"):
            with self.subTest(key=key):
                self.assertIn(key, stats)


FULL = "6dcd2c74d2c80313bb09d23d793b54d46a6026039ed91847db940e2a1032b2df"
OTHER = "0d0758b82e2a2158" + "0" * 48


class TheDigestChecks(unittest.TestCase):
    """The number check looks at digests.

    Without it a paper naming one build passes against another whenever the
    numbers coincide, which is how a stale 6.99% can pass.  (a) the stats files
    must agree on one digest, (b) every digest the paper prints must be that
    one, and (c) an extra-stats file with no provenance is named as
    unverifiable rather than silently trusted.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.analysis = os.path.join(self.tmp, "build", "analysis")
        os.makedirs(self.analysis)
        self.extra = os.path.join(self.tmp, "orientation")
        os.makedirs(self.extra)

    def stats(self, name, digest=FULL, directory=None, provenance=True):
        body = {"n": 4242}
        if provenance:
            body["_provenance"] = {"code_digest": digest}
        path = os.path.join(directory or self.analysis, f"{name}_stats.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(body, fh)
        return path

    def tex(self, text):
        path = os.path.join(self.tmp, "main.tex")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    PAPER = ("% the numbers were computed at code digest 6dcd2c74d2c80313.\n"
             "\\begin{document}\n"
             "It was computed at digest \\texttt{6dcd2c74d2c80313}, with 4,242.\n")

    def check(self, paper=None):
        return checknums.check_digests(self.analysis,
                                       self.tex(paper or self.PAPER),
                                       [self.extra])

    def test_one_build_and_a_paper_that_names_it_pass(self):
        self.stats("a")
        self.stats("b")
        report = self.check()
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["digest"], FULL)
        self.assertEqual([(ln, ok) for ln, _, ok in report["paper"]],
                         [(1, True), (3, True)])

    def test_both_printed_forms_are_read(self):
        self.assertEqual(
            checknums.paper_digests(self.tex(self.PAPER)),
            [(1, "6dcd2c74d2c80313"), (3, "6dcd2c74d2c80313")])

    def test_a_digest_written_both_ways_on_one_line_counts_once(self):
        self.assertEqual(
            checknums.paper_digests(self.tex(
                "at digest \\texttt{6dcd2c74d2c80313} and 6dcd2c74d2c80313\n")),
            [(1, "6dcd2c74d2c80313")])

    def test_a_mixed_build_fails(self):
        self.stats("a")
        self.stats("b", OTHER)
        report = self.check()
        self.assertTrue(any("mixed build" in f for f in report["failures"]))
        self.assertEqual(report["digest"], "")

    def test_a_stats_file_without_provenance_fails(self):
        self.stats("a")
        self.stats("b", provenance=False)
        report = self.check()
        self.assertTrue(any("b_stats.json" in f for f in report["failures"]))

    def test_a_paper_naming_another_build_fails_on_every_line(self):
        self.stats("a", OTHER)
        report = self.check()
        self.assertEqual(len(report["failures"]), 2)
        self.assertTrue(all("6dcd2c74d2c80313" in f
                            for f in report["failures"]))

    def test_a_non_hex_neighbor_is_not_a_digest(self):
        self.assertEqual(checknums.paper_digests(self.tex(
            "\\texttt{jms__mg64} digest of the list\n")), [])

    def test_an_extra_file_without_provenance_is_unverifiable_not_fine(self):
        self.stats("a")
        path = self.stats("orientation", directory=self.extra, provenance=False)
        report = self.check()
        self.assertEqual(report["unverifiable"], [path])
        self.assertEqual(report["failures"], [])

    def test_an_extra_file_from_another_build_fails(self):
        self.stats("a")
        path = self.stats("orientation", OTHER, directory=self.extra)
        report = self.check()
        self.assertEqual([p for p, _ in report["stale"]], [path])
        self.assertTrue(report["failures"])

    def test_an_extra_file_from_this_build_is_fine(self):
        self.stats("a")
        self.stats("orientation", directory=self.extra)
        report = self.check()
        self.assertEqual((report["unverifiable"], report["failures"]), ([], []))

    def run_main(self):
        from contextlib import redirect_stdout
        import io
        from unittest import mock
        out = io.StringIO()
        # The real table excuses sentences of the real paper; against this
        # fixture its keys would all be dead and fail the run for that reason.
        with redirect_stdout(out), \
                mock.patch.dict(checknums.RESIDUE_REASONS, {}, clear=True):
            code = checknums.main(["--build", os.path.join(self.tmp, "build"),
                                   "--tex", self.tex(self.PAPER),
                                   "--extra-stats", self.extra])
        return code, out.getvalue()

    def test_main_passes_when_the_digests_agree(self):
        self.stats("a")
        code, out = self.run_main()
        self.assertEqual(code, 0, out)

    def test_main_exits_non_zero_when_the_paper_names_another_build(self):
        """The numbers all resolve -- 4,242 is stated -- so the only thing
        that can fail this run is the digest.  That is the 6.99% case."""
        self.stats("a", OTHER)
        code, out = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("DIGEST FAILURE", out)
        self.assertNotIn("UNACCOUNTED", out)

    def test_main_exits_non_zero_on_a_mixed_build(self):
        self.stats("a")
        self.stats("b", OTHER)
        code, out = self.run_main()
        self.assertEqual(code, 1)

    def test_main_names_an_unverifiable_extra_file_and_still_passes(self):
        self.stats("a")
        self.stats("orientation", directory=self.extra, provenance=False)
        code, out = self.run_main()
        self.assertEqual(code, 0, out)
        self.assertIn("UNVERIFIABLE", out)


class TheManuscriptItself(unittest.TestCase):
    """The annotations actually in ``paper/main.tex``, checked for shape.

    Not for correctness -- that needs a build, and ``checknums.py`` run against
    one is where it is done.  What is checked here is that every annotation
    names something this package could plausibly satisfy, so that a typo in an
    analysis name fails loudly in the suite instead of silently widening the
    scope of a paragraph to nothing.
    """

    TEX = os.path.normpath(os.path.join(CODE_ROOT, "..", "paper", "main.tex"))
    #: the live manuscript; ``paper/`` is frozen
    LIVE = os.path.normpath(os.path.join(CODE_ROOT, "..", "paper2", "main.tex"))

    def test_every_annotation_names_a_module_of_this_package(self):
        self._check(self.TEX)

    def test_the_live_manuscript_too(self):
        self._check(self.LIVE)

    def _check(self, tex):
        if not os.path.isfile(tex):
            self.skipTest("manuscript not present")
        named = set()
        with open(tex, "r", encoding="utf-8") as handle:
            for line in handle:
                match = checknums._SCOPE.match(line)
                if match:
                    named.update(match.group(1).split())
        self.assertTrue(named, "the manuscript carries no annotation at all")
        for analysis in sorted(named):
            with self.subTest(analysis=analysis):
                # ``corpus`` is the parse report and is written by
                # ``acquire.miletic.validate``, not by an analysis module.
                path = os.path.join(CODE_ROOT, "analysis", analysis + ".py")
                self.assertTrue(analysis == "corpus" or os.path.isfile(path),
                                f"no analysis module named {analysis}")



class ThePrintedPrecision(unittest.TestCase):
    """A register share printed as 7.50% for 7.55% would pass if the paper's
    numbers were compared as floats, because 7.55 rounded to one place is
    7.5.  A number printed with decimals has to be
    stated AT that precision by an analysis its paragraph may speak for."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.build = os.path.join(self.tmp, "build")
        os.makedirs(os.path.join(self.build, "analysis"))
        self.empty = os.path.join(self.tmp, "no_extra")
        os.makedirs(self.empty)
        for name, body in (("aggregate", {"share": 7.55, "weight": 6.0}),
                           ("age_heaping", {"myers": 7.5})):
            body["_provenance"] = {"code_digest": FULL}
            with open(os.path.join(self.build, "analysis", f"{name}_stats.json"),
                      "w", encoding="utf-8") as fh:
                json.dump(body, fh)

    def run_on(self, text):
        tex = os.path.join(self.tmp, "main.tex")
        with open(tex, "w", encoding="utf-8") as fh:
            fh.write("\\begin{document}\n" + text)
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = checknums.main(["--build", self.build, "--tex", tex,
                                   "--extra-stats", self.empty])
        return code, out.getvalue()

    def test_a_wrong_second_decimal_is_caught(self):
        # the exit status is not asserted: a fixture paper leaves the real
        # residue excuses unmatched, which fails the run on its own
        _code, out = self.run_on("% checknums: aggregate\nA share of 7.50\\% here.\n")
        self.assertIn("coarser precision", out)
        self.assertIn("7.50", out.split("coarser precision", 1)[1])

    def test_the_right_one_passes(self):
        _code, out = self.run_on("% checknums: aggregate\nA share of 7.55\\% here.\n")
        self.assertNotIn("coarser precision", out)

    def test_a_coarser_printing_still_passes(self):
        code, out = self.run_on("% checknums: aggregate\nA share of 7.6\\% here.\n")
        self.assertNotIn("coarser precision", out)

    def test_an_exact_value_licenses_trailing_zeros(self):
        code, out = self.run_on("% checknums: aggregate\nA weight of 6.00 here.\n")
        self.assertNotIn("coarser precision", out)

    def test_the_printed_class(self):
        self.assertEqual(checknums.Printed("7.50").places, 2)
        self.assertEqual(checknums.Printed("1,044,095").places, 0)
        self.assertEqual(float(checknums.Printed("7.50")), 7.5)
        self.assertEqual({checknums.Printed("7.50"): 1}.get(7.5), 1)


if __name__ == "__main__":
    unittest.main()


class ACitedTotalInAScopedParagraph(ThePrintedPrecision):
    """"Some 250 sources", cited to the Memorial Site's key, sits in a
    paragraph scoped to one analysis while another analysis happens to state
    a 250.  A value with a residue reason is a citation, not a stale statistic:
    it is reported as cited, never as out of scope."""

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.build, "analysis", "triangulate_stats.json"),
                  "w", encoding="utf-8") as fh:
            json.dump({"unrelated": 250, "_provenance": {"code_digest": FULL}}, fh)

    def test_it_is_reported_as_cited(self):
        _code, out = self.run_on("% checknums: aggregate\nSome 250 sources.\n")
        self.assertNotIn("not by the analysis their paragraph names", out)
        self.assertIn("'some 250', cited", out)
