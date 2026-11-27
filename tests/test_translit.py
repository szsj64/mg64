# -*- coding: utf-8 -*-
"""The alphabet pass: Serbian Cyrillic onto Gaj's Latin.

Everything else in :mod:`linkkit.namenorm` compares Latin strings.  A name the
printer set in Cyrillic is, to those rules, a string of characters they have
never heard of: Марковић and Marković share no blocking key, agree on no
letter, and can be linked only by a coincidence of birth year and place.  The
sources loaded at the time of writing are all Latin, so nothing in the study
depends on this yet; the rosters printed in Serbia do, and the pass was put in
before them so that its effect on the figures -- which is none, and the tests
below say why -- could be observed on its own.

Three things are worth pinning rather than trusting.

*The table is complete.*  Vuk's Cyrillic and Gaj's Latin were designed as a
matched pair, one letter to one letter, so a plain character map is the whole
of the correspondence and any gap in it is a bug rather than a limitation.

*The pass is the identity on Latin.*  That is the entire argument that adding
it did not move a published number, and it is cheap to state as a test.

*The digraphs carry their casing.*  Љ Њ Џ become two Latin characters, and a
capital one has two correct forms -- ``Lj`` in a name, ``LJ`` in a heading set
in capitals.  The convention was taken from the transliterator that produced
the roster texts, so getting it wrong would put this package one character out
of step with its own inputs.
"""

from __future__ import annotations

import unittest

from linkkit import namenorm


class TheTableCoversTheAlphabet(unittest.TestCase):
    """A missing letter would leave Cyrillic in a comparison key."""

    #: The thirty letters of the Serbian Cyrillic alphabet, in azbuka order.
    AZBUKA = "\u0410\u0411\u0412\u0413\u0414\u0402\u0415\u0416\u0417\u0418" \
             "\u0408\u041a\u041b\u0409\u041c\u041d\u040a\u041e\u041f\u0420" \
             "\u0421\u0422\u040b\u0423\u0424\u0425\u0426\u0427\u040f\u0428"

    def test_every_letter_has_a_latin_form_in_both_cases(self):
        for letter in self.AZBUKA:
            with self.subTest(letter=letter):
                self.assertIn(letter, namenorm.CYRILLIC_LETTERS)
                self.assertIn(letter.lower(), namenorm.CYRILLIC_LETTERS)

    def test_nothing_cyrillic_survives_the_pass(self):
        """The property that matters downstream, stated over the whole
        alphabet rather than over the examples that happen to be tested."""
        both_cases = self.AZBUKA + self.AZBUKA.lower()
        out = namenorm.transliterate(both_cases)
        self.assertEqual([], [c for c in out if "\u0400" <= c <= "\u04ff"])

    def test_the_casing_rule_covers_every_capital_with_a_long_form(self):
        """Six letters map to two Latin characters -- Љ Њ Џ and their
        lower-case forms -- and only the three capitals can be ambiguous.  If a
        seventh ever appeared, a capital one would need the casing rule and
        would not get it, so the two sets are compared rather than listed."""
        long_forms = {letter for letter, latin
                      in namenorm.CYRILLIC_LETTERS.items() if len(latin) > 1}
        self.assertEqual(long_forms,
                         set("\u0409\u040a\u040f\u0459\u045a\u045f"))
        self.assertEqual(set(namenorm._DIGRAPH_CAPITALS),
                         {letter for letter in long_forms if letter.isupper()})


class LatinPassesThroughUntouched(unittest.TestCase):
    """Why adding the pass could not move a figure in the study."""

    def test_a_latin_name_is_returned_exactly(self):
        for name in ("Markovi\u0107", "Wei\u00df", "M\u00fcller",
                     "\u0110ur\u0111evi\u0107", "Ljubica", "Njego\u0161",
                     "d'Alessandro", "Schwarz-Kohn", ""):
            with self.subTest(name=name):
                self.assertEqual(namenorm.transliterate(name), name)

    def test_punctuation_digits_and_spacing_are_preserved(self):
        self.assertEqual(
            namenorm.transliterate("\u041f\u0435\u0442\u0430\u0440 (1912), br. 7"),
            "Petar (1912), br. 7")

    def test_a_latin_lj_is_not_a_digraph_to_be_re_cased(self):
        """The casing rule reads Cyrillic Љ only.  A Latin name that already
        contains "Lj" is not this function's business."""
        self.assertEqual(namenorm.transliterate("LJUBICA"), "LJUBICA")
        self.assertEqual(namenorm.transliterate("Ljubica"), "Ljubica")


class TheDigraphsCarryTheirCasing(unittest.TestCase):
    """``Lj`` in a name, ``LJ`` in a heading, decided by the next character."""

    def test_a_capital_before_a_lower_case_letter_is_title_cased(self):
        self.assertEqual(
            namenorm.transliterate("\u0409\u0443\u0431\u0438\u0446\u0430"),
            "Ljubica")
        self.assertEqual(
            namenorm.transliterate("\u040a\u0435\u0433\u043e\u0448"),
            "Njego\u0161")
        self.assertEqual(
            namenorm.transliterate("\u040f\u0435\u043c\u0430\u043b"),
            "D\u017eemal")

    def test_a_capital_before_a_capital_is_upper_cased(self):
        """A roster heading set in capitals."""
        self.assertEqual(
            namenorm.transliterate("\u0409\u0423\u0411\u0418\u0426\u0410"),
            "LJUBICA")
        self.assertEqual(
            namenorm.transliterate("\u040a\u0415\u0413\u041e\u0428"),
            "NJEGO\u0160")

    def test_the_following_capital_may_be_latin(self):
        """Mixed-script strings are what these scans actually produce, and the
        rule has to read a Latin capital as readily as a Cyrillic one."""
        self.assertEqual(namenorm.transliterate("\u0409UBICA"), "LJUBICA")

    def test_a_capital_at_the_end_of_the_string_is_title_cased(self):
        """Nothing follows, so nothing says the word is being shouted."""
        self.assertEqual(namenorm.transliterate("\u0409"), "Lj")

    def test_a_lower_case_digraph_never_varies(self):
        self.assertEqual(
            namenorm.transliterate("\u043a\u0440\u0430\u0459"), "kralj")


class MixedScriptStringsConverge(unittest.TestCase):
    """Half the alphabet has a Latin homoglyph, and OCR reads them either way.

    А О Е С Р Х are drawn like A O E S P X, so a single surname can come back
    part in one script and part in the other.  Copying unknown characters
    through rather than dropping them is what makes those strings fold onto the
    same key as the clean reading.
    """

    def test_a_half_cyrillic_surname_folds_onto_the_clean_reading(self):
        clean = "\u041f\u0430\u0432\u043b\u043e\u0432\u0438\u045b"
        # The same word with its first letter read as a Latin P.
        mixed = "P" + clean[1:]
        self.assertEqual(namenorm.transliterate(clean), "Pavlovi\u0107")
        self.assertEqual(namenorm.transliterate(mixed), "Pavlovi\u0107")

    def test_an_unknown_cyrillic_letter_is_left_visible(self):
        """Not silently dropped.  A letter outside the table is a signal that
        the source is not Serbian Cyrillic, and losing it would hide that."""
        self.assertEqual(namenorm.transliterate("\u0429"), "\u0429")


class TheFoldSeesThroughTheAlphabet(unittest.TestCase):
    """What the pass is for: :func:`namenorm.prepare_name` on both scripts."""

    def test_the_same_name_in_two_alphabets_gives_one_key(self):
        for cyrillic, latin in (
                ("\u041c\u0430\u0440\u043a\u043e\u0432\u0438\u045b",
                 "Markovi\u0107"),
                ("\u0408\u043e\u0432\u0430\u043d\u043e\u0432\u0438\u045b",
                 "Jovanovi\u0107"),
                ("\u0402\u0443\u0440\u0452\u0435\u0432\u0438\u045b",
                 "\u0110ur\u0111evi\u0107"),
                ("\u0428\u0442\u0435\u0440\u043d", "Stern"),
                ("\u0426\u0432\u0435\u0442\u043a\u043e\u0432\u0438\u045b",
                 "Cvetkovi\u0107")):
            with self.subTest(name=latin):
                self.assertEqual(namenorm.prepare_name(cyrillic),
                                 namenorm.prepare_name(latin))

    def test_the_later_passes_still_reach_a_cyrillic_name(self):
        """Јаков in Cyrillic has to reach the same key as Jacob in Latin, which
        it can only do if the alphabet pass runs before the synonym table."""
        self.assertEqual(
            namenorm.prepare_name("\u0408\u0430\u043a\u043e\u0432"),
            namenorm.prepare_name("Jacob"))

    def test_the_blocking_key_agrees_across_scripts(self):
        """Folding the name is no use if the two records never meet: the
        blocking key is computed from the folded form, so it moves too."""
        cyrillic = namenorm.prepare_name(
            "\u041c\u0438\u043b\u0430\u043d \u041f\u0435\u0442\u0440\u043e"
            "\u0432\u0438\u045b")
        latin = namenorm.prepare_name("Milan Petrovi\u0107")
        self.assertEqual(namenorm.sorted_initials(cyrillic),
                         namenorm.sorted_initials(latin))


if __name__ == "__main__":
    unittest.main()
