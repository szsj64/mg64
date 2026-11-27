# -*- coding: utf-8 -*-
"""The camp/not-camp boundary, and the folding of a place for comparison.

:mod:`linkkit.campplace` decides every headline number in the paper: a pair is
a disagreement exactly when one source's place is among the Jasenovac sites and
the other's is outside it.  Its docstring is unusually explicit about the
mistakes the rule has made, in both directions, and about which direction is
the safe one -- an unlisted camp spelling overstates the disagreement, an
over-eager pattern quietly erases one.  Each of those mistakes is a test here.
"""

from __future__ import annotations

import unittest

from linkkit import campplace, keys, namenorm


class JasenovacFamily(unittest.TestCase):
    """The oblique cases, which the fugitive 'a' of ``-ac`` drops out of.

    The comment records that 40 pairs printed "Gradina kod jasenovca" or "Kod
    jasenovca" were being counted as places outside the Jasenovac sites while
    saying, in words, at Jasenovac.
    """

    def test_the_inflected_forms_the_register_actually_prints(self):
        for place in ("Jasenovac", "jasenovca", "jasenovcu", "jasenovacu",
                      "Kod jasenovca", "Gradina kod Jasenovca",
                      "jasenovacki logor"):
            with self.subTest(place=place):
                self.assertTrue(campplace.is_camp_place(place), place)

    def test_the_unrelated_settlements_sharing_the_stem(self):
        """"jasenov" is also the stem of several other places; a loose ``\\w*``
        sweeps them in.  The comment lists them with their record counts."""
        for place in ("Jasenovo", "Jasenovik", "Jasenovi", "Jasenov\u010dani",
                      "Jasenova", "Jasenovica", "Jasenovaca"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)


class MisspeltCamps(unittest.TestCase):
    """Misspellings of the two camps that no stem rule reaches: a CLOSED list,
    because real villages sit one letter away."""

    def test_the_listed_misspellings_are_the_camp(self):
        for place in ("Jasnovac", "Jasanovac", "Jasenbovac", "Jasenvac",
                      "Jasenpvac", "Jasenivac", "Jasennovac", "Jasneovac",
                      "1889 Jasenenovac", "Stara gardi\u0161ka",
                      "Stara grdi\u0161ka", "Stara gbradi\u0161ka",
                      "Stara gtradi\u0161ka", "Stara gadi\u0161ka",
                      "Stara gradi\u0161ika"):
            with self.subTest(place=place):
                self.assertTrue(campplace.names_the_two_camps(place), place)

    def test_the_neighbors_they_must_not_sweep_in(self):
        for place in ("Jesenovac", "Jesenovec", "Jasenov\u010dani",
                      "Jasenovica", "Nova gardi\u0161ka", "Staro gradsko",
                      "Jasikovac"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)


class GradiskaFamily(unittest.TestCase):
    """Stara Gradiska, and the two towns that are not it."""

    def test_stara_gradiska_and_its_ocr_damage(self):
        """The metathesis "Star Gradisak" is the fix that had to be applied
        four times before this module existed."""
        for place in ("Stara Gradi\u0161ka", "logor Stara Gradi\u0161ka",
                      "Stara gredi\u0161ka", "logor Star Gradi\u0161ak",
                      "stara gradisak"):
            with self.subTest(place=place):
                self.assertTrue(campplace.is_camp_place(place), place)

    def test_nova_and_bosanska_gradiska_are_different_towns(self):
        for place in ("Nova Gradi\u0161ka", "Bosanska Gradi\u0161ka",
                      "Novoj Gradi\u0161ci", "Bos. Gradi\u0161ka"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)

    def test_the_abbreviated_forms_that_were_a_real_hole(self):
        """86 register records abbreviate the two towns to an initial, and
        every one was being read as the camp.  Correcting them moved the
        headline rate from 4.16% to 4.17% -- against the study's own interest,
        which is why the comment says so."""
        for place in ("N.gradi\u0161ka", "B. gradi\u0161ka", "N gradi\u0161ka",
                      "Kod n.gradi\u0161ke"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)

    def test_only_a_gradiska_that_says_stara_is_the_camp(self):
        """A bare "Gradiška" is ambiguous (Bosanska
        Gradiška is officially just "Gradiška"), and "near Gradiška" or a
        village of that name is not the camp.  They stay elsewhere, the
        direction that never hides a disagreement.  "blizu gradiške" is not
        the camp, on purpose."""
        for place in ("Gradi\u0161ka", "Kod gradi\u0161ke", "blizu gradi\u0161ke",
                      "Mala gradi\u0161ka", "Vel. gradi\u0161ka",
                      "Donja gradi\u0161ka", "Gradi\u0161ka bosans",
                      "Srbac,gradi\u0161ka", "Noava gradi\u0161ka",
                      "Gradi\u0161ka-hrv.", "Vrbas-v.gradi\u0161k"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)

    def test_the_stara_forms_the_register_prints(self):
        for place in ("St.gradi\u0161ka", "St. gradi\u0161ka", "S.gradi\u0161ka",
                      "Staragradi\u0161ka", "Star.gradi\u0161ka",
                      "u Staroj Gradi\u0161ki", "Kod Stare Gradi\u0161ke"):
            with self.subTest(place=place):
                self.assertTrue(campplace.is_camp_place(place), place)

    def test_gradiste_and_other_gradi_names_never_matched(self):
        for place in ("Gradi\u0161te", "Gradina-Imotski", "Podgradina"):
            with self.subTest(place=place):
                self.assertFalse(campplace.names_the_two_camps(place), place)


class ComplexLocalities(unittest.TestCase):
    """The outlying sites, matched as whole folded strings against a closed list.

    The list is a declared choice -- by default the site list of L64, kept in
    ``linkkit/camp_places.txt`` and editable there (see that file for why).  The
    whole-string rule is what settles the homonym problem, which is severe:
    "Jablanica" is a town in Herzegovina, "Struga" a different town again, and
    then there are the qualified Dubicas. The forms refused on those grounds
    are enumerated in :data:`campplace.REJECTED_NEAR_FORMS`, and how many
    register records each of them accounts for is counted and tabled by
    :mod:`analysis.aggregate` -- neither the list nor the counts is a comment
    any more, which is what lets the tests below be written at all.
    """

    def test_the_sites_of_the_sources_own_table(self):
        for place in ("Mlaka", "Jablanac", "Krapje", "U\u0161tica", "Strug",
                      "Ko\u0161utarica", "Crkveni Bok", "Drak\u0161eni\u0107",
                      "Dubica"):
            with self.subTest(place=place):
                self.assertTrue(campplace.is_camp_place(place), place)
        # Bare "Gradina" is not one of them: the L64 table lists only
        # "Gradina kod Jasenovca", which the Jasenovac rule accepts, so it is
        # excluded from the default.
        self.assertFalse(campplace.is_camp_place("Gradina"))
        self.assertTrue(campplace.is_camp_place("Gradina kod Jasenovca"))

    def test_the_homonyms_a_prefix_rule_would_sweep_in(self):
        for place in ("Jablanica", "Struga", "Mlakva", "Suha Mlaka",
                      "Kostajnica", "Podgradina", "Gradina-Imotski"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)

    def test_the_qualified_dubicas_are_other_towns(self):
        """Matched as whole strings, so only the bare form is the Jasenovac
        site; the qualified forms are other towns."""
        for place in ("Bosanska Dubica", "Donja Dubica", "Hrvatska Dubica"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)

    def test_a_canvasser_who_named_a_different_place_is_believed(self):
        for place in ("Krapje kraj Siska", "Jablanac,Sinj", "Jablanac-Zagreb"):
            with self.subTest(place=place):
                self.assertFalse(campplace.is_camp_place(place), place)

    def test_a_trailing_stop_does_not_defeat_the_lookup(self):
        """The register prints "Krec.dubica hr." with one; the lookup strips
        ".,;:" from both ends, which is why the stored form has none."""
        self.assertTrue(campplace.is_camp_place("Kre\u010d.dubica hr."))

    def test_the_narrow_reading_excludes_them(self):
        """:func:`names_the_two_camps` is the two camps only, and the analyses
        report the figure it produces beside the one they use."""
        self.assertFalse(campplace.names_the_two_camps("Mlaka"))
        self.assertTrue(campplace.is_camp_place("Mlaka"))

    def test_every_refused_form_is_actually_refused(self):
        """The exclusion list has to be true of the rule, not just beside it.

        ``REJECTED_NEAR_FORMS`` is prose about a decision until something
        checks that the decision was taken.  Its whole purpose is to let
        :mod:`analysis.aggregate` count what the boundary refuses, and a form
        listed there that the rule in fact accepts would make that count a
        misstatement in a published table.
        """
        for form, _reason in campplace.REJECTED_NEAR_FORMS:
            with self.subTest(form=form):
                self.assertFalse(campplace.is_camp_place(form), form)

    def test_no_form_is_both_accepted_and_refused(self):
        # The two lists are written by hand and are each other's complement on
        # the strings that matter.  An overlap would mean one of them is wrong
        # and would not otherwise announce itself.
        refused = {form for form, _reason in campplace.REJECTED_NEAR_FORMS}
        self.assertEqual(refused & campplace._COMPLEX_FORMS, set())

    def test_every_refused_form_carries_a_reason(self):
        # The reason is printed in the report table beside the count, so an
        # empty one would ship a blank cell into a released file.
        for form, reason in campplace.REJECTED_NEAR_FORMS:
            with self.subTest(form=form):
                self.assertTrue(reason.strip(), form)

    def test_the_refused_forms_are_stored_folded(self):
        # The lookup compares folded strings, so a form stored with a capital
        # or a diacritic would silently never be found in the register and
        # would report zero records rather than its real weight.
        for form, _reason in campplace.REJECTED_NEAR_FORMS:
            with self.subTest(form=form):
                self.assertEqual(campplace.fold_place(form), form)


class StatesAPlace(unittest.TestCase):
    """Silence is a third value and must not be folded into either other one.

    "A source that wrote nepoznato did not place the death anywhere, and
    counting that as a disagreement with a source that did would invent a
    conflict; counting it as agreement would invent a corroboration."
    """

    def test_the_ways_a_source_says_it_does_not_know(self):
        for place in ("", "nepoznato", "Nepoznat", "nepoznata",
                      "nepoznati logor", "NN", "N.N.", "-", "?", "/", "(null)"):
            with self.subTest(place=place):
                self.assertFalse(campplace.states_a_place(place), place)
                self.assertEqual(campplace.classify_place(place), "none")

    def test_a_named_place_states_one(self):
        self.assertTrue(campplace.states_a_place("Sisak"))

    def test_the_three_way_classification(self):
        self.assertEqual(campplace.classify_place("Jasenovac"), "camp")
        self.assertEqual(campplace.classify_place("Sisak"), "elsewhere")
        self.assertEqual(campplace.classify_place("nepoznato"), "none")


class PlacesCompatible(unittest.TestCase):
    """Deliberately generous, so that the disagreement count is a lower bound.

    "Counting those as disagreements would fill the disagreement column with
    grammar."
    """

    def test_a_slavic_case_ending_is_not_a_disagreement(self):
        self.assertTrue(campplace.places_compatible("Sutjeska", "na Sutjesci"))

    def test_differing_granularity_is_not_a_disagreement(self):
        self.assertTrue(campplace.places_compatible("Sanski Most",
                                                    "Umci, Sanski Most"))

    def test_a_real_geographic_difference_is_reported_as_one(self):
        self.assertFalse(campplace.places_compatible("Jasenovac", "Sutjeska"))

    def test_a_blank_side_is_never_a_disagreement(self):
        self.assertTrue(campplace.places_compatible("", "Jasenovac"))
        self.assertTrue(campplace.places_compatible("Jasenovac", ""))


class BothPlaceRelationsAreReflexiveSymmetricAndNotTransitive(unittest.TestCase):
    """The three properties of a "same thing?" test, and why only two hold.

    Reflexivity and symmetry are what the callers assume without saying so.
    Every analysis in the package feeds these functions an unordered pair --
    ``(register record, cross-reference record)`` in whichever order the loop
    produced them -- so an asymmetric answer would make the disagreement count
    depend on the iteration order of a dictionary. That is the kind of bug that
    is invisible until someone re-runs the pipeline on a different Python and
    gets a different table.

    Transitivity does NOT hold, and is asserted not to, because the temptation
    is to treat compatibility as an equivalence and cluster on it. Nothing in
    this package does -- both functions are asked about one pair at a time --
    and this test is here so that a later change which starts clustering has to
    argue with it rather than inherit a false guarantee.

    Where the failure comes from is worth stating, because it is not an
    oversight. The locality test is generous on purpose: a shared token of five
    letters is enough. "Stara Gradiška" shares *Stara* with "Stara Pazova" and
    *Gradišk-* with "Nova Gradiška", and the two outer places have nothing in
    common at all. Tightening the rule to make the relation transitive would
    make it miss the orthographic variation it exists to absorb, and the
    disagreement count would stop being a lower bound.
    """

    #: Real settlements, chosen so that between them they exercise the substring
    #: rule, the shared-stem rule, the Jasenovac-sites fold and none of them.
    PLACES = ("Jasenovac", "Stara Gradiška", "Nova Gradiška", "Gradiška",
              "Stara Pazova", "Mlaka", "Krapje", "Sutjeska",
              "Sinj", "Sinjska Draga", "Draga", "Sanski Most")

    RELATIONS = (("places_compatible", campplace.places_compatible),
                 ("places_agree_for_the_camp_system",
                  campplace.places_agree_for_the_camp_system))

    def test_a_place_is_compatible_with_itself(self):
        for name, relation in self.RELATIONS:
            for place in self.PLACES:
                with self.subTest(relation=name, place=place):
                    self.assertTrue(relation(place, place))

    def test_the_order_of_the_pair_never_changes_the_answer(self):
        for name, relation in self.RELATIONS:
            for first in self.PLACES:
                for second in self.PLACES:
                    with self.subTest(relation=name, pair=(first, second)):
                        self.assertEqual(relation(first, second),
                                         relation(second, first))

    def test_the_locality_relation_is_not_transitive(self):
        """Both halves share a word with the middle; the ends share nothing."""
        self.assertTrue(campplace.places_compatible("Nova Gradiška",
                                                    "Stara Gradiška"))
        self.assertTrue(campplace.places_compatible("Stara Gradiška",
                                                    "Stara Pazova"))
        self.assertFalse(campplace.places_compatible("Nova Gradiška",
                                                     "Stara Pazova"))

    def test_the_camp_system_relation_is_not_transitive_either(self):
        """And it fails one step sooner, because the fold adds a way in:
        Jasenovac reaches Stara Gradiška through the Jasenovac sites and Stara
        Gradiška reaches Stara Pazova through a shared word."""
        agree = campplace.places_agree_for_the_camp_system
        self.assertTrue(agree("Jasenovac", "Stara Gradiška"))
        self.assertTrue(agree("Stara Gradiška", "Stara Pazova"))
        self.assertFalse(agree("Jasenovac", "Stara Pazova"))

    def test_an_unstated_place_is_the_other_source_of_non_transitivity(self):
        """And the deliberate one. A source that names no place contradicts
        nobody, so it is compatible with everything -- which makes any two
        places transitively "compatible" through it. That is a statement about
        silence and not about geography, and it is why the relation may not be
        clustered on."""
        for name, relation in self.RELATIONS:
            with self.subTest(relation=name):
                self.assertTrue(relation("", "Jasenovac"))
                self.assertTrue(relation("Sutjeska", ""))
                self.assertFalse(relation("Jasenovac", "Sutjeska"))


class PlacesAgreeForTheCampSystem(unittest.TestCase):
    """The wider of the two readings: the Jasenovac sites, whichever site each names.

    Two sources that place a death at two different Jasenovac sites
    are not in conflict about whether it was a death at the Jasenovac sites.
    The locality reading below them, :func:`campplace.places_compatible`, keeps
    the sites apart and is reported beside this one; the two together are what
    the paper prints, because the boundary is a choice.

    Every case here is asserted in both directions, because the function must
    be symmetric: which of two sources is on the left is an accident of which
    list is smaller, and a rule that depended on it would put an artifact into
    the headline figure.
    """

    def assertAgree(self, first, second):
        self.assertTrue(campplace.places_agree_for_the_camp_system(first, second))
        self.assertTrue(campplace.places_agree_for_the_camp_system(second, first))

    def assertDiffer(self, first, second):
        self.assertFalse(campplace.places_agree_for_the_camp_system(first, second))
        self.assertFalse(campplace.places_agree_for_the_camp_system(second, first))

    def test_two_sites_of_the_complex_now_agree(self):
        # The point of the function.  Under the locality reading each of these
        # is a disagreement; under this one none of them is.
        self.assertAgree("Jasenovac", "Stara Gradiska")
        self.assertAgree("Jasenovac", "Mlaka")
        self.assertAgree("Mlaka", "Krapje")
        self.assertAgree("Jasenovac", "Jablanac")
        self.assertAgree("Stara Gradiska", "Gradina")
        self.assertAgree("Kod jasenovca", "Dubicke krecane")

    def test_the_locality_reading_still_keeps_those_sites_apart(self):
        # The pairs above, under the reading this one falls back on.  Asserted
        # here so that the difference between the two readings is pinned and
        # not merely described: if places_compatible ever started accepting
        # them, the Jasenovac-sites figure and the locality figure would silently
        # become the same number and the paper would be reporting one thing
        # twice.
        self.assertFalse(campplace.places_compatible("Jasenovac",
                                                     "Stara Gradiska"))
        self.assertFalse(campplace.places_compatible("Jasenovac", "Mlaka"))
        self.assertFalse(campplace.places_compatible("Mlaka", "Krapje"))

    def test_a_camp_death_against_a_death_elsewhere_still_differs(self):
        # The other camps and the transit camps are not among the Jasenovac sites, and
        # folding them in would erase exactly the disagreements the study is
        # about.
        self.assertDiffer("Jasenovac", "Auschwitz")
        self.assertDiffer("Jasenovac", "Djakovo")
        self.assertDiffer("Jasenovac", "Zemun Sajmiste")
        self.assertDiffer("Stara Gradiska", "Sutjeska")

    def test_an_unknown_place_never_reaches_the_camp_branch(self):
        # states_a_place draws a three-way distinction -- the Jasenovac sites,
        # somewhere else, or nothing at all -- and this function must not
        # collapse it.  Its guard is what stops two "nepoznato"s from becoming
        # evidence that the death was a death at the Jasenovac sites.
        #
        # What the guard does NOT do is make the function return False for
        # them.  It cannot, and it is not asked to: the fallback is
        # places_compatible, and making this function disagree with its own
        # fallback would break the one property the rest of the module relies
        # on -- that it can only ever rescue, never the reverse.  So two
        # "nepoznato"s still come back True, by the plain route of being the
        # same string, exactly as they did before this function existed.
        self.assertFalse(campplace.states_a_place("nepoznato"))
        self.assertEqual(campplace.classify_place("nepoznato"), "none")
        self.assertTrue(campplace.places_agree_for_the_camp_system(
            "nepoznato", "nepoznato"))
        self.assertTrue(campplace.places_compatible("nepoznato", "nepoznato"))

        # The guard is nevertheless observable, and this is the case that
        # shows it.  A canvasser who wrote "nepoznat logor kod Jasenovca" said
        # they did not know which camp; the string mentions Jasenovac, so
        # is_camp_place accepts it, and without the guard it would corroborate
        # a Mlaka death as a death at the Jasenovac sites on the strength of a sentence
        # that disclaims knowledge.  With the guard it falls through to the
        # locality reading, which finds no shared stem.
        self.assertTrue(campplace.is_camp_place("nepoznat logor kod Jasenovca"))
        self.assertDiffer("nepoznat logor kod Jasenovca", "Mlaka")

        # The three-way distinction itself is enforced upstream, where it
        # belongs: analysis.triangulate._statements drops any death place
        # failing states_a_place before a comparison is attempted, so a person
        # whose sources wrote only unknowns is not comparable and is counted in
        # neither column.  Neither function here has to know that.

    def test_the_six_non_camp_gradiskas_are_not_folded_in(self):
        # The abbreviated Nova and Bosanska Gradiska -- see the comment on
        # _NOT_CAMP_INITIALS in linkkit/campplace.py, which records that six of
        # these sit inside a published pair.  They are real towns elsewhere in
        # Slavonia and Bosnia, so against the camp they must still be a
        # disagreement.  If the initial-token rule ever regressed, this reading
        # would quietly rescue all six and the headline would improve for the
        # wrong reason.
        for other in ("N.gradiska", "N. gradiska", "N gradiska",
                      "B.gradiska", "B. gradiska", "Nova Gradiska",
                      "Bosanska Gradiska"):
            with self.subTest(other=other):
                self.assertDiffer("Jasenovac", other)

    def test_it_can_only_ever_rescue_never_the_reverse(self):
        # The fallback is places_compatible itself, so anything the locality
        # reading accepts this one must accept too.  Checked on the cases the
        # class above pins.
        for first, second in (("Sutjeska", "na Sutjesci"),
                              ("Sanski Most", "Umci, Sanski Most"),
                              ("", "Jasenovac"),
                              ("Jasenovac", "")):
            with self.subTest(pair=(first, second)):
                self.assertTrue(campplace.places_compatible(first, second))
                self.assertTrue(campplace.places_agree_for_the_camp_system(
                    first, second))


class PlaceKeyKeepsDiacritics(unittest.TestCase):
    """The asymmetry with :func:`namenorm.prepare_name`, which does fold them.

    :func:`keys.place_key`'s docstring gives the reason and the measurement:
    Cukovi/Cukovi and Sas/Sas are distinct settlements, 169 folded forms carry
    more than one spelling, and folding anyway takes the principal linkage from
    43,379 pairs to 43,081 -- it loses 298.
    """

    def test_two_settlements_that_differ_only_by_a_diacritic_stay_apart(self):
        self.assertNotEqual(keys.place_key("\u010cukovi"), keys.place_key("\u0106ukovi"))
        self.assertNotEqual(keys.place_key("\u0160a\u0161"), keys.place_key("Sas"))

    def test_a_name_by_contrast_is_folded(self):
        self.assertEqual(namenorm.prepare_name("\u0160varc"),
                         namenorm.prepare_name("Svarc"))

    def test_only_the_two_largest_cities_are_collapsed(self):
        """"Zagreb II" and "Zagreb - Tresnjevka" are how one list records a
        city district; every other place is compared as printed."""
        self.assertEqual(keys.place_key("Zagreb II"), "zagreb")
        self.assertEqual(keys.place_key("Zagreb - Tre\u0161njevka"), "zagreb")
        self.assertEqual(keys.place_key("Beograd VI"), "beograd")
        self.assertEqual(keys.place_key("Sisak II"), "sisak ii")

    def test_hyphenation_and_spacing_are_reconciled(self):
        """One list hyphenates compound place names and the other spaces them."""
        self.assertEqual(keys.block_token("Bosanski-Novi"),
                         keys.block_token("Bosanski Novi"))


if __name__ == "__main__":
    unittest.main()
