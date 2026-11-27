# -*- coding: utf-8 -*-
"""The Miletić documents read by a person: declared lists, document facts,
and the given-name short forms.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

import unittest

from linkkit import declared_lists, miletic_documents, namenorm


class DeclaredLists(unittest.TestCase):

    def test_the_release_order_is_declared(self):
        self.assertTrue(declared_lists.is_declared("knjiga3", "main-196"))

    def test_the_list_of_perpetrators_is_never_read(self):
        self.assertIsNotNone(declared_lists.exclusion("knjiga3", "main-244"))
        self.assertIn("PERPETRATORS", declared_lists.exclusion("knjiga3", "main-244"))

    def test_no_document_is_both_declared_and_excluded(self):
        self.assertFalse(set(declared_lists.DECLARED) & set(declared_lists.EXCLUDED))

    def test_capitals_are_title_cased_despite_an_ocr_slip(self):
        self.assertEqual(declared_lists._normalize_capitals("HADŽIMUJlC REFIK"), "Hadžimujlc Refik")
        self.assertEqual(declared_lists._normalize_capitals("Marko Babić"), "Marko Babić")


class DocumentFacts(unittest.TestCase):

    def test_an_order_attests_its_people_alive_in_its_year(self):
        self.assertEqual(miletic_documents.alive_year("I", "main-007"), 1941)

    def test_a_register_with_its_own_fates_attests_nothing(self):
        self.assertIsNone(miletic_documents.alive_year("II", "main-356"))

    def test_an_unknown_document_attests_nothing(self):
        self.assertIsNone(miletic_documents.alive_year("IX", "main-000"))
        self.assertFalse(miletic_documents.is_post_war("IX", "main-000"))

    def test_every_date_is_a_year_a_month_or_a_day(self):
        for key, doc in miletic_documents.DOCUMENTS.items():
            with self.subTest(key=key):
                self.assertRegex(doc.date, r"^(?:$|1[89]\d\d(?:-\d\d(?:-\d\d)?)?)$")

    def test_a_post_war_list_attests_no_one_alive_in_the_war(self):
        for key, doc in miletic_documents.DOCUMENTS.items():
            if doc.post_war and doc.alive and doc.date:
                with self.subTest(key=key):
                    self.assertGreaterEqual(int(doc.date[:4]), 1945)


class ShortForms(unittest.TestCase):

    def test_a_short_form_and_its_full_name_fold_alike(self):
        for short, full in (("Jovo", "Jovan"), ("Đuro", "Đorđe"), ("Mara", "Marija")):
            with self.subTest(short=short):
                self.assertEqual(namenorm.prepare_name(f"Petrović {short}"),
                                 namenorm.prepare_name(f"Petrović {full}"))

    def test_a_surname_is_never_rewritten_from_inside(self):
        # "jovo -> jovan" as a substring would turn Jovović into Jovanvić
        self.assertNotEqual(namenorm.prepare_name("Jovović Marko"),
                            namenorm.prepare_name("Jovanvić Marko"))
        self.assertIn("ovovic", namenorm.prepare_name("Jovović Marko"))

    def test_different_names_are_not_equated(self):
        self.assertNotEqual(namenorm.prepare_name("Babić Marko"), namenorm.prepare_name("Babić Mirko"))
        self.assertNotEqual(namenorm.prepare_name("Babić Mile"), namenorm.prepare_name("Babić Milan"))

    def test_the_forms_apply_only_with_synonyms_on(self):
        self.assertNotEqual(namenorm.prepare_name("Petrović Jovo", use_synonyms=False),
                            namenorm.prepare_name("Petrović Jovan", use_synonyms=False))

    def test_every_pair_is_two_different_names(self):
        for short, full in namenorm.GIVEN_NAME_SHORT_FORMS:
            with self.subTest(short=short):
                self.assertNotEqual(short, full)


if __name__ == "__main__":
    unittest.main()
