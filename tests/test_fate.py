# -*- coding: utf-8 -*-
"""What a source says happened to a person -- and what it does not say.

:mod:`linkkit.fate` is the module whose whole discipline is that a silence
stays a silence.  "The difference between a source that says a person died and
a source that says it does not know is exactly the kind of difference this
study exists to measure", so the cases that matter most here are the ones that
must come back ``UNKNOWN``.

Fixture entries are constructed: the repository quotes no real person's
record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from linkkit import fate


class DeathAndSurvival(unittest.TestCase):
    """One vocabulary, replacing four that had come apart.

    The module docstring records that of the scripts this package replaced,
    "one of them counted zrtva as a death and another did not, so two tables in
    the same directory disagreed about the same people".
    """

    def test_each_sources_own_wording_for_a_death(self):
        for value in ("ubijen od usta\u0161a", "killed (ubijen)", "\u017ertva",
                      "likvidiran", "strijeljan", "umro", "poginuo",
                      "vittima", "perished"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.DIED, value)

    def test_each_sources_own_wording_for_a_survival(self):
        for value in ("pre\u017eivjeli", "pre\u017eivio", "survived",
                      "oslobo\u0111en", "oslobodjen", "liberated", "otpu\u0161ten"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.SURVIVED, value)

    def test_one_folded_marker_covers_every_spelling(self):
        """"preziv" covers prezivio, prezivjela, prezivio and prezivjeli."""
        for value in ("pre\u017eivio", "pre\u017eivjela", "pre\u017eiveo",
                      "pre\u017eivjeli"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.SURVIVED, value)

    def test_both_spellings_of_oslobodjen_are_reachable(self):
        """:func:`fold` maps the stroke letter to ``d`` and not to ``dj``, so a
        single spelling in the marker list silently missed one of them -- and
        did, for the spelling a Croatian or Serbian source actually uses."""
        self.assertEqual(fate.classify("oslobo\u0111en"), fate.SURVIVED)
        self.assertEqual(fate.classify("oslobodjen"), fate.SURVIVED)


class TheFourMarkerGroupsAddedAfterTheVocabularySweep(unittest.TestCase):
    """The 99 records that stated a death in words and read as ``UNKNOWN``.

    These were not found by reading the marker list, which looked complete, but
    by the reverse question: which values in the corpus does the vocabulary
    *not* reach?  :func:`analysis.dq_audit.fate_vocabulary_reach` now asks it on
    every run, so that the next gap of this kind is printed rather than waited
    for.
    """

    def test_a_hanging_is_a_death(self):
        """78 Jasenovac-list records: the list's own English and the two
        Croatian spellings, one of which has the stroke letter folded away."""
        for value in ("obje\u0161en", "objesen", "obesen", "hanged",
                      "Hanged in the camp"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.DIED, value)

    def test_a_drowning_stated_in_the_passive_is_a_death(self):
        """14 register records.  ``utopio se`` -- drowned himself, reflexive --
        was already read and is a combat marker; ``utopljen`` is the passive,
        was drowned, and in this register it is followed by ``od usta\u0161a``
        as often as not."""
        for value in ("utopljen", "utopljena", "utopljen od usta\u0161a"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.DIED, value)

    def test_a_drowning_in_the_passive_is_not_filed_as_a_combat_death(self):
        """The deliberate asymmetry inside the pair.  ``utopio se`` is somebody
        drowning; ``utopljen od usta\u0161a`` is a killing, and putting it in
        the combat vocabulary would file a murder as a death in action."""
        self.assertTrue(fate.is_combat("utopio se"))
        self.assertFalse(fate.is_combat("utopljen od usta\u0161a"))

    def test_a_suicide_is_a_death(self):
        """6 records.  One stem covers samoubistvo, samoubojstvo and samoubica."""
        for value in ("samoubistvo", "samoubojstvo", "izvr\u0161io samoubistvo"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.DIED, value)

    def test_the_feminine_italian_form(self):
        """One record.  ``Morto`` was added when two records carried it; the
        feminine ``Morta`` was not, and one record carried that."""
        self.assertEqual(fate.classify("Morta in Italia"), fate.DIED)

    def test_the_remaining_ways_a_killing_is_stated(self):
        for value in ("zaklan", "spaljen", "otrovan", "podlegao ranama"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.DIED, value)

    def test_the_added_markers_do_not_reach_a_silence(self):
        """The point of the sweep was to add nothing that fires on a value
        stating no death.  These are the near misses in the corpus."""
        for value in ("nestao", "nepoznato", "obe\u0107ana", "spa\u0161en",
                      "otpu\u0161ten", "samo u logoru"):
            with self.subTest(value=value):
                self.assertNotEqual(fate.classify(value), fate.DIED, value)


class TheAbbreviatedDeathWord(unittest.TestCase):
    """``u.`` for *umro*, matched as a whole value and never as a substring.

    Volume I's Br. 48 writes the death out for the first name of a block and
    abbreviates it for the rest, so ``Weiss Mavro umro 8. IX 41`` and ``Kabiljo
    Rafael u. 12. IX 41`` stand three lines apart in the same column of the same
    page.  The parser stores the word as printed, so the field arrives at
    :func:`fate.classify` holding one letter, and before this the classifier
    reported that a record carrying a death date stated no fate.
    """

    #: The 69 records' value as it reaches the classifier, in both the cases
    #: the page prints.  The parser has already taken the abbreviating period.
    ABBREVIATED = ("u", "U")

    #: Values from the corpus that contain the letter as the preposition *in*,
    #: which is why the rule can never be a substring test.  The first three
    #: already classify as deaths on their own death word; the last two must
    #: not be moved by this rule at all.
    PREPOSITION = (
        ("ubijen u logoru", fate.DIED),
        ("umro u Jasenovcu", fate.DIED),
        ("streljan u Gradi\u0161ki", fate.DIED),
        ("nestao u logoru", fate.UNKNOWN),
        ("u logoru", fate.UNKNOWN),
    )

    def test_the_abbreviation_is_read_as_the_death_it_stands_for(self):
        for value in self.ABBREVIATED:
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.DIED)

    def test_the_word_it_abbreviates_reads_the_same(self):
        """Stated to fix that the two readings agree: the page writes both, and
        a difference between them would be this package, not the source."""
        self.assertEqual(fate.classify("umro"), fate.classify("u"))

    def test_the_letter_inside_a_value_is_never_the_abbreviation(self):
        for value, expected in self.PREPOSITION:
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), expected, value)

    def test_it_is_a_death_in_custody_and_not_in_the_field(self):
        """Br. 48 is a list of deportees dying in a camp, so the record must not
        reach :mod:`analysis.combat_deaths`."""
        self.assertFalse(fate.is_combat("u"))

    def test_a_cell_whose_field_is_in_doubt_is_not_refiled_on_one_letter(self):
        """:func:`fate.opens_with_death` does not consult the whole-value list:
        it decides what a doubtful cell *is*, and one letter cannot say."""
        self.assertFalse(fate.opens_with_death("u"))

    def test_the_switch_that_withholds_the_abbreviation(self):
        """The same letter, asked about as a fate and as a doubtful cell."""
        self.assertEqual(fate.classify("U"), fate.DIED)
        self.assertEqual(fate.classify("U", abbreviations=False), fate.UNKNOWN)

    def test_withholding_it_takes_away_nothing_else(self):
        """The switch governs :data:`fate.DEATH_VALUES` and nothing besides, so
        a cell that says a death in words is still read when it is off."""
        for value in ("Likvidiran 5.XI.44.", "Obje\u0161en 21.IX.1944.",
                      "umro", "pre\u017eivio"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value, abbreviations=False),
                                 fate.classify(value), value)

    def test_the_document_the_switch_exists_for(self):
        """Volume II's Br. 356 numbers its work groups in the column whose
        remainder :mod:`linkkit.listparse` reads as a fate, and eight of its
        rows print a ``U-`` among the Roman numerals.  Read as a unit label it
        is nothing; read as the abbreviation it is eight deaths the page does
        not state."""
        for label in ("U-", "U", "I-", "E-", "HI.", "IX.b."):
            with self.subTest(label=label):
                self.assertEqual(
                    fate.classify(label.strip(" .-"), abbreviations=False),
                    fate.UNKNOWN, label)

    def test_the_record_level_reader_carries_it_through(self):
        self.assertEqual(fate.record_fate({"fate": "u", "circumstances": ""}),
                         fate.DIED)


class Negation(unittest.TestCase):
    """The Italian files are the reason negation handling exists at all."""

    def test_the_value_that_prompted_it(self):
        """"Da nije prezivio" -- yes, did not survive -- read as a survival."""
        self.assertEqual(fate.classify("Da nije pre\u017eivio"), fate.DIED)

    def test_the_italian_form(self):
        """The compound cell the translation table does not match.

        ``translate_deported_outcome`` keys on a whole cell, and the Italian
        file also prints ``No Non sopravvissuta`` -- the ``No`` answering the
        deportation question, the rest stating the outcome -- which no key
        matches, so it arrives here as printed.  Writing this test is what
        found that it was reading as ``UNKNOWN``: four records said, in words,
        did not survive, and the module's own comment cited the value as a
        worked example of a negated survival.
        """
        self.assertEqual(fate.classify("non sopravvissuto"), fate.DIED)
        self.assertEqual(fate.classify("No Non sopravvissuta"), fate.DIED)

    def test_the_italian_words_for_a_death(self):
        """``Morto`` arrives in the same compound cell as ``Vittima``, which
        was already read; two records carried it and were read as ``UNKNOWN``."""
        self.assertEqual(fate.classify("No Vittima in Italia"), fate.DIED)
        self.assertEqual(
            fate.classify("No Morto in Italia in stato di detenzione"),
            fate.DIED)

    def test_a_negation_governing_only_the_survival_word(self):
        """The one value in the corpus carrying a negation and a death marker
        at once: the ``non`` governs ``sopravvissuto``, not ``vittima``, and
        the reading is ``DIED`` by either route."""
        self.assertEqual(
            fate.classify("No Vittima in Italia non sopravvissuto"), fate.DIED)

    def test_a_negation_is_not_applied_to_a_death_marker(self):
        """The asymmetry is deliberate: withdrawing a death on the strength of
        a negation word elsewhere in a free-text field would be this package
        deciding that a source did not mean what it wrote.  So "nije ubijen"
        classifies as DIED -- a known limitation, preferred to the alternative,
        and measured at nil cost across all 868,365 records."""
        self.assertEqual(fate.classify("nije ubijen"), fate.DIED)

    def test_is_negated_reports_the_markers_it_lists(self):
        self.assertTrue(fate.is_negated("da nije pre\u017eivio"))
        self.assertFalse(fate.is_negated("ubijen"))


class Silence(unittest.TestCase):
    """Everything that must not be promoted to a death."""

    def test_a_disappearance_is_not_a_death(self):
        """The comment: a source that wrote nestao recorded that it did not know."""
        for value in ("nestao", "nestala", "nestalo", "missing", "disappeared"):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.UNKNOWN, value)

    def test_nepoznato_stays_unknown_all_the_way_into_the_table(self):
        self.assertEqual(fate.classify("nepoznato"), fate.UNKNOWN)

    def test_an_empty_value_is_unknown(self):
        for value in (None, "", "   "):
            with self.subTest(value=value):
                self.assertEqual(fate.classify(value), fate.UNKNOWN)

    def test_a_bare_yes_or_no_is_not_interpreted_at_all(self):
        """In the internment files these answer a different question -- whether
        the person was deported -- and reading them as a fate would manufacture
        thousands of statements no source made."""
        self.assertEqual(fate.classify("da"), fate.UNKNOWN)
        self.assertEqual(fate.classify("ne"), fate.UNKNOWN)


class CombatDeaths(unittest.TestCase):
    """A death in action is a different kind of event, not a different place."""

    def test_the_registers_own_vocabulary_for_a_death_outside_custody(self):
        for value in ("poginuo", "stradao", "podlegao ranama", "smrznuo se",
                      "utopio se"):
            with self.subTest(value=value):
                self.assertTrue(fate.is_combat(value), value)

    def test_a_death_in_custody_is_not_a_combat_death(self):
        for value in ("ubijen", "likvidiran", "strijeljan", "umro"):
            with self.subTest(value=value):
                self.assertFalse(fate.is_combat(value), value)

    def test_a_combat_death_is_still_a_death(self):
        self.assertEqual(fate.classify("poginuo"), fate.DIED)


class RecordFate(unittest.TestCase):
    """Both fields that carry a fate are read, and ``fate`` wins a tie.

    The loaders resolve the sources' differing splits before a record gets
    here: ``fate`` holds the manner, ``circumstances`` the setting.
    """

    def test_the_manner_is_read_when_it_is_stated(self):
        self.assertEqual(fate.record_fate({"fate": "ubijen",
                                           "circumstances": "u logoru"}),
                         fate.DIED)

    def test_the_setting_is_read_when_the_manner_is_silent(self):
        self.assertEqual(
            fate.record_fate({"fate": "",
                              "circumstances": "in the massacre during raids "
                                               "on villages"}),
            fate.UNKNOWN)
        self.assertEqual(fate.record_fate({"fate": "",
                                           "circumstances": "killed"}),
                         fate.DIED)

    def test_where_both_are_definite_and_disagree_the_manner_wins(self):
        self.assertEqual(fate.record_fate({"fate": "ubijen",
                                           "circumstances": "pre\u017eivio"}),
                         fate.DIED)

    def test_a_record_stating_nothing_is_unknown(self):
        self.assertEqual(fate.record_fate({}), fate.UNKNOWN)


if __name__ == "__main__":
    unittest.main()
