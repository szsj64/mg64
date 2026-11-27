# -*- coding: utf-8 -*-
"""One definition of "the source does not know", for every field.

The death place reads the register's ``Nepoznato`` as no place.  The father's
name must not read the register's ``Nn`` as a name ("n"), nor the birth place
``Nepoznato`` as a place, nor the inventory table count a marker as a stated
value.  These tests hold all of them to the one rule in
:mod:`linkkit.unknown`, and pin the two ways that rule could go wrong silently:
erasing a genuine name, and letting a marker back in as a value.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from analysis.link_all import PRINCIPAL_CONFIG as C
from linkkit import campplace, keys, linkage, unknown


class TheMarkersAreUnknown(unittest.TestCase):

    def test_the_registers_father_markers(self):
        for raw in ("Nn", "N.N.", "N. N.", "Nn.", "N.n", "Nepoznat", "Nepoznato", "Nepoznt"):
            with self.subTest(raw=raw):
                self.assertTrue(unknown.is_unknown(raw))
                self.assertEqual(keys.father_key({"father_name": raw}, C), "")

    def test_the_birth_place_markers(self):
        for raw in ("Nepoznato", "Null", "", "  ", "-", "?"):
            with self.subTest(raw=raw):
                self.assertEqual(keys.birth_place_key({"birth_place": raw}), "")

    def test_the_lists_bilingual_null(self):
        """The Jasenovac list writes 'value (VALUE)'; one fate is a database
        null in that form.  Every other null leak was already caught."""
        self.assertTrue(unknown.is_unknown("NULL (NULL)"))

    def test_missing_is_a_stated_outcome_not_a_marker(self):
        """'Missing' says the person disappeared.  linkkit.fate reads it as an
        unknown fate for the died/survived question, which is right for that
        question, but Table 1's Fate column asks whether the source states ANY
        outcome, and going missing is one.  It must not be read as a marker."""
        for raw in ("Missing (NESTAO)", "nestao", "nestala", "osuđen na smrt"):
            self.assertFalse(unknown.is_unknown(raw), raw)

    def test_qualified_forms_of_nepoznat(self):
        for raw in ("Nepoznat logor", "Nepozn. logor", "nepoznata jedinica"):
            self.assertTrue(unknown.is_unknown(raw), raw)


class WordByWord(unittest.TestCase):
    """A value made only of "unknown" words and generic nouns names nothing.

    Found by sweeping every source: "Nepoznat logor" was already no place,
    while the same words reversed, "Logor nepoznat" (298 register records),
    were a place outside the Jasenovac sites."""

    def test_the_word_order_no_longer_matters(self):
        for raw in ("Logor nepoznat", "Nepoznat logor", "Log. nepoznat",
                    "Jedinica nepoznata", "Nepoz.", "Nepoz. logor",
                    "Nepoz.logor", "Nep.jedinica", "Nep.jed.", "Nep jed",
                    "Nepoz.partizan.jed.", "Vojna jedinica nepoz",
                    "Napoznato", "Nepozanto", "Ostali podaci nepoznati"):
            with self.subTest(raw=raw):
                self.assertTrue(unknown.is_unknown(raw))
                self.assertFalse(campplace.states_a_place(raw))

    def test_a_value_that_also_names_something_stays_a_value(self):
        """"nepoz" is not a prefix: these go on to name a place, a direction,
        a person, or nothing unknown at all."""
        for raw in ("Nepoz.mađarska mađarska", "Nepoz. na drini",
                    "Vaganac.nep.div", "Oteran u nepoz.prav.",
                    "ostali podaci nepoznati- RAKIĆ STEVAN",
                    "Logor", "Konc.logor", "Nep", "Ostali"):
            with self.subTest(raw=raw):
                self.assertFalse(unknown.is_unknown(raw))


class GenuineValuesSurvive(unittest.TestCase):
    """The failure mode that would not raise: a real name read as "unknown"."""

    def test_a_single_initial_is_a_name(self):
        """Folding collapses a doubled letter, so Nn and N both become "n";
        the test runs on the raw value precisely so that N survives."""
        self.assertFalse(unknown.is_unknown("N"))
        self.assertEqual(keys.father_key({"father_name": "N"}, C), "n")
        self.assertFalse(unknown.is_unknown("N."))

    def test_an_initial_followed_by_a_name(self):
        """'N. Nikola' begins with 'n. n'; as a prefix rule it would vanish."""
        self.assertFalse(unknown.is_unknown("N. Nikola"))
        self.assertTrue(keys.father_key({"father_name": "N. Nikola"}, C))

    def test_ordinary_values(self):
        for raw in ("Avram", "Nikola", "Sisak", "Nova Gradiška", "Novska"):
            self.assertFalse(unknown.is_unknown(raw), raw)


class OneRuleEverywhere(unittest.TestCase):

    def test_the_death_place_uses_it(self):
        self.assertFalse(campplace.states_a_place("Nepoznato"))
        self.assertFalse(campplace.states_a_place("Nepoznat logor"))
        self.assertTrue(campplace.states_a_place("Sisak"))

    def test_the_one_death_place_the_move_reclassified(self):
        """The n-forms are whole-field forms for the death place, not prefixes,
        so they do not swallow 'N.na i.', whose meaning is unsettled."""
        self.assertTrue(campplace.states_a_place("N.na i."))

    def test_a_list_name_against_a_register_nn_is_not_a_disagreement(self):
        """The 39 reference-extraction cases: the register says it does not know the
        father; with symmetric tolerance that silence is forgiven."""
        ok, _ = linkage._field_verdict(
            {"father_name": "Avram"}, {"father_name": "Nn"}, C,
            reader=lambda r: keys.father_key(r, C),
            allow_empty=C.allow_empty_father_name,
            allow_alternative=False, fuzzy=False)
        self.assertTrue(ok)

    def test_two_markers_do_not_corroborate(self):
        """The other half of campplace's principle: no invented corroboration."""
        a = {"father_name": "Nn", "birth_year": "", "birth_place": "Nepoznato"}
        self.assertEqual(keys.compared_fields(a, dict(a), C), ())


if __name__ == "__main__":
    unittest.main()


class AFatherGivenAsAnInitial(unittest.TestCase):
    """Compatible with a name it begins; never corroboration.

    The register prints fathers as initials thousands of times ("M." 949,
    "M" 933; znaci.org's Cyrillic "М." 1,766).  Scoring "A." against "Ahmo" as
    a disagreement invented a conflict; counting it as agreement would invent a
    corroboration, since "A." fits Ahmo, Ante and Anton.  So: the pair may form,
    the field earns nothing.
    """

    def _compatible(self, a, b):
        return linkage._field_verdict(
            {"father_name": a}, {"father_name": b}, C,
            reader=lambda r: keys.father_key(r, C), allow_empty=True,
            allow_alternative=False, fuzzy=False,
            allow_initial=C.allow_initial_father_name)[0]

    def _corroborates(self, a, b):
        return "father_name" in keys.compared_fields(
            {"father_name": a}, {"father_name": b}, C)

    def test_it_is_on_in_the_published_configuration(self):
        self.assertTrue(C.allow_initial_father_name)
        self.assertIn("ini", C.label())

    def test_an_initial_is_compatible_with_a_name_it_begins(self):
        for a, b in (("A.", "Ahmo"), ("A", "Ahmo"), ("Ahmo", "A."),
                     ("М.", "Milan"), ("Đ", "Đorđije"), ("Dž.", "Džemal"),
                     ("Lj.", "Ljubomir"), ("M.", "M")):
            with self.subTest(a=a, b=b):
                self.assertTrue(self._compatible(a, b))
                self.assertFalse(self._corroborates(a, b))

    def test_a_mismatching_initial_is_still_a_disagreement(self):
        """A real pair of this kind (not named here): the register's G against
        the list's Milan."""
        self.assertFalse(self._compatible("G", "Milan"))
        self.assertFalse(self._compatible("M.", "S."))

    def test_a_short_name_is_a_name_not_an_initial(self):
        for a in ("Vid", "Ivo", "Iso", "Ile"):
            self.assertEqual(keys.father_initial(keys.father_key({"father_name": a}, C)), "")
        self.assertFalse(self._compatible("Vid", "Vidoje"))

    def test_the_known_nj_limit_fails_safe(self):
        """The normalizer folds a lone Nj to 'ni' but Njegoš to 'negos', so the
        initial does not reach the name.  Documented, not patched: it stays a
        disagreement, which is the old behavior, not a new error."""
        self.assertFalse(self._compatible("Nj.", "Njegoš"))

    def test_two_full_names_still_need_to_agree(self):
        self.assertFalse(self._compatible("Milan", "Mile"))
        self.assertTrue(self._corroborates("Milan", "Milan"))

    def test_the_workbook_and_the_model_count_the_same_fields(self):
        """compared_fields is what pairbook shows and what Fellegi--Sunter
        weighs; an initial must be absent from all three."""
        from linkkit import fellegisunter
        left = {"name": "x", "father_name": "A.", "birth_year": "1901", "birth_place": "Sisak"}
        right = {"name": "x", "father_name": "Ahmo", "birth_year": "1901", "birth_place": "Sisak"}
        weighed = {f for f, _l, _n in fellegisunter.compute_comparison_vector(left, right, C) if f != "name"}
        compared = set(keys.compared_fields(left, right, C))
        self.assertEqual(weighed, {"year", "place"})
        self.assertEqual(compared, {"birth_year", "birth_place"})
