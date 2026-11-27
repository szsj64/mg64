# -*- coding: utf-8 -*-
"""What an address opens: frame words translated, arguments never.

The English template is the canonical wording and :attr:`export.sourcelink.Link.opens` is
built from it, so the workbooks, which print ``opens``, did not change by a
byte.  The pages that switch language render the same key and arguments.
"""

from __future__ import annotations

import re
import unittest

from export import htmlkit, i18n, sourcelink

PLACEHOLDER = re.compile(r"\{(\w+)\}")


class EveryLabelInEveryLanguage(unittest.TestCase):

    def test_all_four_languages(self):
        for key, texts in sourcelink.LABELS.items():
            with self.subTest(key=key):
                self.assertEqual(set(texts), set(i18n.CODES))

    def test_the_same_placeholders_as_the_english(self):
        """A translation that dropped {page} would drop the page number."""
        for key, texts in sourcelink.LABELS.items():
            want = set(PLACEHOLDER.findall(texts["en"]))
            for lang, text in texts.items():
                with self.subTest(key=key, lang=lang):
                    self.assertEqual(set(PLACEHOLDER.findall(text)), want)

    def test_the_bundle_carries_them(self):
        for lang in i18n.CODES:
            b = i18n.bundle(lang)
            self.assertEqual(set(b["links"]), set(sourcelink.LABELS))
            self.assertEqual(b["link_columns"]["left"],
                             sourcelink.COLUMN_WORDS["left"][lang])


class ArgumentsAreNeverTranslated(unittest.TestCase):

    ARGS = (("column", "left"), ("file", "Hrv"), ("page", "412"))

    def test_the_english_is_the_canonical_opens(self):
        self.assertEqual(
            sourcelink.label("mg64_page_column", self.ARGS),
            "the Museum of Genocide Victims' PDF of Hrv, page 412, "
            "left column")

    def test_croatian_keeps_file_and_page_and_translates_the_column(self):
        text = sourcelink.label("mg64_page_column", self.ARGS, "hr")
        self.assertIn("Hrv", text)
        self.assertIn("412", text)
        self.assertIn("lijevi", text)
        self.assertNotIn("left", text)

    def test_a_link_carries_its_key_and_arguments(self):
        link = sourcelink.link_for({
            "source": "mg64",
            "extra": {"file": "Hrv.pdf", "page": "412", "column": "left"}})
        self.assertEqual(link.label_key, "mg64_page_column")
        self.assertEqual(link.opens,
                         sourcelink.label(link.label_key, link.label_args))

    def test_the_cell_hands_the_page_both(self):
        link = sourcelink.link_for({
            "source": "mg64",
            "extra": {"file": "Hrv.pdf", "page": "412", "column": "left"}})
        cell = htmlkit.link_cell(link)
        self.assertIn('data-lk="mg64_page_column"', cell)
        self.assertIn("&quot;page&quot;: &quot;412&quot;", cell)
        self.assertIn(link.opens.replace("'", "&#x27;"), cell)


if __name__ == "__main__":
    unittest.main()
