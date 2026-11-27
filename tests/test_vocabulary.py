"""The closed output vocabulary contains no term of correctness.

This is the one property the paper asserts about the export layer that a reader
is asked to take on trust, and until this file existed it *was* taken on trust:
``export/casebook.py`` carried a comment saying the vocabulary "should be
checked -- by us, by a reviewer, by anyone who suspects the tone drifts", and
nothing checked it.  A comment asking future editors to behave is not
enforcement.  These tests are what turns the claim into one a reviewer can run.

What is being protected
-----------------------
The pipeline reports that two sources say different things and never records
that either of them is mistaken.  That restriction is only as good as the words
the outputs are allowed to use: a verdict list containing "correct" would let a
reader record exactly the finding the whole design refuses to make, and would do
it in a file that travels away from the paper explaining why it must not.

Why a regex and not a set of strings
------------------------------------
So that inflections are caught too.  "verify" must fail as well as "verified",
because the offense is the concept and not the spelling.  The patterns are
matched against the casefolded text so that a capitalized term cannot slip past.
"""

import re
import unittest

from export import casebook


#: Terms that assert one account of a person is right and another wrong.  The
#: first seven are the ones ``casebook.py``'s own comment names; the rest are
#: the obvious near neighbors a well-meaning editor might reach for instead.
#: Word-boundary anchored at the front, so that inflections ("verifies",
#: "erroneous", "falsified") are caught along with the stems.  The ``prove``
#: family additionally needs an anchor at the *end*: without one it matches
#: "Provenance", which is a heading in TERMS and is not an offense.  That was
#: not hypothetical -- this test failed on it the first time it was run.
FORBIDDEN = re.compile(
    r"\b("
    r"correct|incorrect|error|erroneous|false|falsif|verif|refut|reject"
    r"|accurate|inaccurate|mistak|wrong|invalid|debunk"
    r"|disprov(?:e|es|ed|ing)\b|prov(?:e|es|ed|ing)\b"
    r"|truth|untrue|fabricat|bogus|discredit"
    r")",
    re.IGNORECASE,
)

#: Checked separately, because "not yet examined" and "cannot be examined
#: without further archival work" are both legitimate and both contain a word
#: that a cruder rule would catch.  Nothing in the vocabulary may say a *record*
#: was validated; saying a *case* was examined by a reader is the point.
ALLOWED_EXAMINE = ("not yet examined",
                   "cannot be examined without further archival work")


class ClosedVocabularyTest(unittest.TestCase):
    """Every string the exporters may print, checked term by term."""

    def test_verdicts_carry_no_term_of_correctness(self):
        for verdict in casebook.VERDICTS:
            with self.subTest(verdict=verdict):
                self.assertIsNone(
                    FORBIDDEN.search(verdict),
                    f"verdict {verdict!r} contains a term of correctness; the "
                    f"export layer must not offer a reader a way to record "
                    f"that a source is wrong")

    def test_neutral_phrases_carry_no_term_of_correctness(self):
        for key, phrase in casebook.NEUTRAL_PHRASES.items():
            with self.subTest(phrase=key):
                self.assertIsNone(
                    FORBIDDEN.search(phrase),
                    f"neutral phrase {key!r} = {phrase!r} contains a term of "
                    f"correctness")

    def test_verdicts_are_a_closed_tuple(self):
        # A list would let a caller append at runtime, which would defeat every
        # other test in this file.  The type is part of the guarantee.
        self.assertIsInstance(casebook.VERDICTS, tuple)

    def test_the_empty_verdict_is_first(self):
        # The exporters use the first entry as the value an untouched case
        # carries.  If it ever stopped being the non-answer, every unexamined
        # case in a released workbook would arrive pre-judged.
        self.assertEqual(casebook.VERDICTS[0], "not yet examined")

    def test_no_verdict_prefers_a_placement_by_default(self):
        # The two substantive placement verdicts must both be present, so that
        # neither reading is available to a reader without the other also being.
        substantive = [v for v in casebook.VERDICTS if "better supported" in v]
        self.assertEqual(len(substantive), 2, casebook.VERDICTS)

    def test_the_two_placement_verdicts_are_worded_symmetrically(self):
        # Both must be present is not enough.  The pair originally read "the
        # camp placement" against "the other placement": one reading had a
        # name and the second was defined as not being the first, which reads
        # from a drop-down as a default and its exception.  Every other test in
        # this file passed on that wording, because nothing in it is a term of
        # correctness -- the slip is in what is *left out* of one option.
        #
        # The check: strip each verdict down to the words the two do not share
        # and require the leftovers to be the same length in words.  Two
        # options that each name their own source differ by a name apiece; an
        # option that names a source against one that says "the other" does
        # not.  Comparing word counts rather than pinning the exact strings
        # leaves the wording free to be improved without editing this test.
        first, second = [v for v in casebook.VERDICTS if "better supported" in v]
        common = set(first.split()) & set(second.split())
        first_only = [w for w in first.split() if w not in common]
        second_only = [w for w in second.split() if w not in common]
        self.assertEqual(
            len(first_only), len(second_only),
            f"the two placement verdicts are not worded symmetrically: "
            f"{first!r} contributes {first_only} where {second!r} contributes "
            f"{second_only}; each should name its own source and be otherwise "
            f"identical")
        # Neither may describe itself only by reference to the other.
        for verdict in (first, second):
            with self.subTest(verdict=verdict):
                self.assertNotIn("the other", verdict)

    def test_examined_wording_is_confined_to_the_known_phrases(self):
        for verdict in casebook.VERDICTS:
            if "examin" in verdict:
                with self.subTest(verdict=verdict):
                    self.assertIn(verdict, ALLOWED_EXAMINE)

    def test_terms_of_use_carry_no_term_of_correctness(self):
        # The terms block travels inside every exported file.  It is prose
        # rather than vocabulary, so it is allowed to *deny* correctness
        # findings -- and it does, at length.  What it may not do is make one.
        # Only the headings are checked: the paragraphs necessarily contain
        # "erroneous" in the sentence forbidding the reader to infer it.
        for heading, _paragraphs in casebook.TERMS:
            with self.subTest(heading=heading):
                self.assertIsNone(FORBIDDEN.search(heading), heading)


if __name__ == "__main__":
    unittest.main()
