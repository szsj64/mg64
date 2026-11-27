# -*- coding: utf-8 -*-
"""The four language bundles say the same things, and none of them says more.

:mod:`tests.test_vocabulary` checks the English vocabulary for terms of
correctness.  Adding three more languages adds three more places for such a
term to appear, and it adds a second failure mode the English never had: a
translation that is merely *missing*.  A page whose ethics notice is four
sections long in English and three in Croatian has not translated the notice,
it has abridged it, and the abridgement is invisible to anyone who reads only
one of the two.

So this file checks three things and nothing else:

**Completeness.**  Every key, every language, non-empty.  Every section and
every paragraph of the terms, in every language.  Where the English carries a
``{placeholder}``, so does every translation -- a dropped placeholder would
print a sentence with a hole where the place name should be, and a renamed one
would raise at the moment a reader switched language.

**Structure.**  The two verdicts that prefer one placement over the other are
built, in every language, from one template and one source name.  That is what
:data:`export.casebook.VERDICTS` argues the pair has to be, and generating them
is what makes it true of a language nobody has read carefully rather than true
because a word count happened to come out even.

**Neutrality.**  The English ban on terms of correctness is applied to every
language, in that language's own words.  The list per language is short and
deliberately so: it names the terms a well-meaning translator would reach for
when rendering "better supported" too freely.
"""

import json
import re
import unittest

from analysis import adjudicate, corpus as corpus_module

from export import (casebook, html_workbook, i18n, overview, pairbook,
                    pair_page, pair_workbook, review_tool, workbook)

from tests.test_vocabulary import FORBIDDEN

#: The English ban, in the other three languages.  Anchored at the front of a
#: word like the English, and the ``prov``/``prova`` families are anchored at
#: the end as well: without that they match "Provenance" in English and
#: "Provenienza" in Italian, both of which are section headings and neither of
#: which is an offense.
FORBIDDEN_BY_LANG = {
    "en": FORBIDDEN,
    "hr": re.compile(
        r"\b(neto\u010dn|pogre\u0161|kriv[oa]\b|krivotvor|la\u017en"
        r"|opovrg|osporen|istinit|neistin|provjeren|nevaljan|ispravan"
        r"|isprav(?:ak|ci|ka)\b)", re.IGNORECASE),
    "de": re.compile(
        r"\b(falsch|fehlerhaft|fehler\b|irrt|unrichtig|widerleg|beweis"
        r"|bewiesen|wahrheit|verifiz|korrekt|ungenau|entkr\u00e4ft)",
        re.IGNORECASE),
    "it": re.compile(
        r"\b(sbagliat|errat|errore|errori\b|fals|confut|smentit|verific"
        r"|inesatt|scorrett|prov(?:a|e|are|ato|ata)\b)", re.IGNORECASE),
}

#: The fields the linkage can find agreeing besides the name.  Named here
#: rather than imported, because they are what the *pages* print in a list and
#: this test is about what the pages print.
CORROBORATING_FIELDS = ("father_name", "birth_year", "birth_place")

_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _placeholders(text):
    return sorted(set(_PLACEHOLDER.findall(text)))


class EveryLanguageIsComplete(unittest.TestCase):
    """No key, and no paragraph, may be missing from any of the four."""

    def test_the_default_language_is_one_of_the_four_and_is_first(self):
        self.assertIn(i18n.DEFAULT, i18n.CODES)
        # The pages open in it, and the terms are read in the order the
        # switch offers them.  English first because English governs.
        self.assertEqual(i18n.CODES[0], "en")
        self.assertEqual(i18n.DEFAULT, "en")

    def test_every_language_has_a_name_in_its_own_language(self):
        for code, endonym in i18n.LANGUAGES:
            with self.subTest(code=code):
                self.assertTrue(endonym.strip())

    def test_every_chrome_phrase_exists_in_every_language(self):
        for key, wordings in i18n.UI.items():
            for code in i18n.CODES:
                with self.subTest(key=key, lang=code):
                    self.assertIn(code, wordings)
                    self.assertTrue(
                        wordings[code].strip(),
                        f"{key!r} is empty in {code!r}; a blank phrase prints "
                        f"as a gap in the page and looks like a bug in the "
                        f"data rather than a hole in the translation")

    def test_every_chrome_phrase_keeps_its_placeholders(self):
        for key, wordings in i18n.UI.items():
            want = _placeholders(wordings["en"])
            for code in i18n.CODES:
                with self.subTest(key=key, lang=code):
                    self.assertEqual(
                        _placeholders(wordings[code]), want,
                        f"{key!r} in {code!r} does not carry the same "
                        f"placeholders as the English")

    def test_the_tables_keyed_by_the_code_cover_exactly_the_code(self):
        """A column, label or phrase added elsewhere must arrive here as a
        missing key rather than as an untranslated string on the page."""
        expected = {
            "columns": ({key for key, _h, _f in workbook.COLUMNS},
                        i18n.COLUMN_HEADINGS),
            "labels": (set(adjudicate.LABEL_TEXT), i18n.LABEL_TEXT),
            "phrases": (set(casebook.NEUTRAL_PHRASES), i18n.NEUTRAL_PHRASES),
            "fields": (set(CORROBORATING_FIELDS), i18n.FIELD_NAMES),
            "pair_columns": ({key for key, _h, _w
                              in pair_workbook.PAIR_COLUMNS
                              + pair_workbook.LEFT_COLUMNS},
                             i18n.PAIR_COLUMN_HEADINGS),
            "place_kind": (set(pair_workbook.PLACE_KIND_TEXT),
                           i18n.PLACE_KIND),
        }
        for what, (keys, table) in expected.items():
            for code in i18n.CODES:
                with self.subTest(table=what, lang=code):
                    self.assertEqual(set(table[code]), keys)
                    for key, text in table[code].items():
                        self.assertTrue(text.strip(), (what, code, key))

    def test_the_neutral_phrases_keep_the_place_they_name(self):
        for key, english in casebook.NEUTRAL_PHRASES.items():
            want = _placeholders(english)
            for code in i18n.CODES:
                with self.subTest(phrase=key, lang=code):
                    self.assertEqual(
                        _placeholders(i18n.NEUTRAL_PHRASES[code][key]), want)

    def test_the_terms_have_the_same_shape_in_every_language(self):
        english = i18n.TERMS["en"]
        for code in i18n.CODES:
            with self.subTest(lang=code):
                translated = i18n.TERMS[code]
                self.assertEqual(
                    len(translated), len(english),
                    f"the terms have {len(translated)} sections in {code!r} "
                    f"and {len(english)} in English; a section dropped in "
                    f"translation is a notice quietly shortened for the "
                    f"readers who most need it")
                for (heading, paragraphs), (_en_h, en_paragraphs) in zip(
                        translated, english):
                    self.assertTrue(heading.strip())
                    self.assertEqual(len(paragraphs), len(en_paragraphs),
                                     heading)
                    for text in paragraphs:
                        self.assertTrue(text.strip(), heading)


class ThePairVocabularyIsCompleteInEveryLanguage(unittest.TestCase):
    """The six relations and the notice the pair pages put above them.

    The relations are the strings this project is most careful about: each is
    deliberately a statement about two *texts*, and the mixed case deliberately
    says "one ... and the other" rather than naming a side.  A translation is a
    fresh chance to lose both properties, so both are checked here rather than
    only in the English.
    """

    def test_every_language_has_all_six_relations(self):
        english = i18n.PAIR_RELATIONS["en"]
        self.assertEqual(english, pairbook.RELATIONS)
        for code in i18n.CODES:
            with self.subTest(lang=code):
                translated = i18n.PAIR_RELATIONS[code]
                self.assertEqual(len(translated), len(english))
                for phrase, explanation in translated:
                    self.assertTrue(phrase.strip())
                    self.assertTrue(explanation.strip())

    def test_no_language_gives_the_same_phrase_to_two_relations(self):
        # The page writes the English into ``data-rel`` and looks the reader's
        # language up by it; two relations sharing a phrase would be two
        # different findings shown as one.
        for code in i18n.CODES:
            with self.subTest(lang=code):
                phrases = [phrase for phrase, _e in i18n.PAIR_RELATIONS[code]]
                self.assertEqual(len(set(phrases)), len(phrases))

    def test_no_relation_names_a_source_in_any_language(self):
        # "Different places" is a fact about two strings.  Naming a source in
        # the phrase that reports it would make it a finding about that source.
        for code in i18n.CODES:
            for phrase, explanation in i18n.PAIR_RELATIONS[code]:
                for title in corpus_module.TITLES.values():
                    with self.subTest(lang=code, phrase=phrase[:30]):
                        self.assertNotIn(title, phrase)
                        self.assertNotIn(title, explanation)

    def test_no_relation_calls_a_difference_a_correction(self):
        for code in i18n.CODES:
            pattern = FORBIDDEN_BY_LANG[code]
            for phrase, explanation in i18n.PAIR_RELATIONS[code]:
                with self.subTest(lang=code, phrase=phrase[:30]):
                    self.assertIsNone(pattern.search(phrase), phrase)

    def test_the_relations_accessor_keys_on_the_english(self):
        english = [phrase for phrase, _e in pairbook.RELATIONS]
        for code in i18n.CODES:
            with self.subTest(lang=code):
                table = i18n.relations(code)
                self.assertEqual(sorted(table), sorted(english))
                self.assertEqual(
                    [table[phrase] for phrase in english],
                    [phrase for phrase, _e in i18n.PAIR_RELATIONS[code]])

    def test_a_count_is_grouped_the_way_the_language_groups_it(self):
        self.assertEqual(i18n.group(65530, "en"), "65,530")
        for code in ("hr", "de", "it"):
            with self.subTest(lang=code):
                self.assertEqual(i18n.group(65530, code), "65.530")

    def test_the_notice_has_the_same_shape_in_every_language_and_medium(self):
        for medium in pair_workbook.MEDIA:
            english = i18n.pair_terms("zbl__jms", 100, 5, True, medium)
            for code in i18n.CODES:
                with self.subTest(medium=medium, lang=code):
                    notice = i18n.pair_terms("zbl__jms", 100, 5, True,
                                             medium, code)
                    self.assertEqual(len(notice), len(english))
                    for (heading, paragraphs), (_h, en) in zip(notice,
                                                               english):
                        self.assertTrue(heading.strip())
                        self.assertEqual(len(paragraphs), len(en), heading)
                        for text in paragraphs:
                            self.assertTrue(text.strip(), heading)
                            self.assertNotIn("{", text)

    def test_the_notice_states_the_counts_in_every_language(self):
        # The whole point of the file is that the page and the workbook
        # describe one build.  A translation that dropped the count would say
        # nothing false and would still leave the reader unable to check it.
        for code in i18n.CODES:
            for medium in pair_workbook.MEDIA:
                with self.subTest(lang=code, medium=medium):
                    text = " ".join(
                        paragraph
                        for _h, paragraphs in i18n.pair_terms(
                            "zbl__jms", 1234, 56, False, medium, code)
                        for paragraph in paragraphs)
                    self.assertIn(i18n.group(1234, code), text)
                    self.assertIn(i18n.group(56, code), text)

    def test_the_english_notice_is_the_workbooks_own_wording(self):
        # Not a copy of it: the sheet and the page must not be able to drift.
        for medium in pair_workbook.MEDIA:
            with self.subTest(medium=medium):
                self.assertEqual(
                    i18n.pair_terms("zbl__jms", 100, 5, True, medium),
                    pair_workbook.terms_for("zbl__jms", 100, 5, True, medium))

    def test_only_three_paragraphs_differ_between_the_two_media(self):
        # Both media come from one function so that the notice is written
        # once.  If more than the three paragraphs its docstring names start
        # to differ, the two have begun to be two notices again.
        sheet = [p for _h, ps in pair_workbook.terms_for(
            "zbl__jms", 100, 5, False, "sheet") for p in ps]
        page = [p for _h, ps in pair_workbook.terms_for(
            "zbl__jms", 100, 5, False, "page") for p in ps]
        # The page always carries the paragraph about its links; the sheet
        # carries its counterpart only when it is over the hyperlink cap.
        self.assertEqual(len(page), len(sheet) + 1)
        # Three paragraphs are rewritten -- the second sheet, the instruction
        # to record a verdict, and the note about the verdict column -- and
        # one is added, the page's account of its own links.
        self.assertEqual(len(set(sheet) - set(page)), 3,
                         sorted(set(sheet) - set(page)))
        self.assertEqual(len(set(page) - set(sheet)), 4,
                         sorted(set(page) - set(sheet)))

    def test_an_unknown_medium_is_refused(self):
        with self.assertRaises(ValueError):
            pair_workbook.terms_for("zbl__jms", 1, 1, False, "leaflet")


class TheVerdictsAreThreeTranslationsOfOneList(unittest.TestCase):
    """Position is meaningful: the page records ``casebook.VERDICTS[i]``."""

    def test_the_english_bundle_is_the_canonical_list_itself(self):
        # Not a copy of it.  If these two ever diverged, a reader working in
        # English would pick an option that recorded a different string from
        # the one they read, and the drop-down would be lying about what it
        # was doing.
        self.assertEqual(i18n.verdicts("en"), casebook.VERDICTS)

    def test_every_language_offers_the_same_number_of_options(self):
        for code in i18n.CODES:
            with self.subTest(lang=code):
                self.assertEqual(len(i18n.verdicts(code)),
                                 len(casebook.VERDICTS))

    def test_no_language_offers_the_same_option_twice(self):
        # Two identical options are two options a reader cannot choose
        # between, and one of the two records an answer they did not mean.
        for code in i18n.CODES:
            with self.subTest(lang=code):
                offered = i18n.verdicts(code)
                self.assertEqual(len(set(offered)), len(offered), offered)

    def test_the_two_placement_verdicts_are_one_template_in_every_language(self):
        for code in i18n.CODES:
            template = i18n.PLACEMENT_TEMPLATE[code]
            source = i18n.PLACEMENT_SOURCE[code]
            with self.subTest(lang=code):
                self.assertEqual(set(source), {"list", "register"})
                offered = i18n.verdicts(code)
                self.assertEqual(offered[2],
                                 template.format(source=source["list"]))
                self.assertEqual(offered[3],
                                 template.format(source=source["register"]))
                # And the template must actually put a source in, or the two
                # options would be generated identical and the symmetry would
                # be the symmetry of saying nothing.
                self.assertIn("{source}", template)

    def test_neither_placement_verdict_names_the_other_side(self):
        """The failure the English pair originally had: one option named its
        source and the other was defined as not being the first."""
        for code in i18n.CODES:
            source = i18n.PLACEMENT_SOURCE[code]
            for mine, theirs in (("list", "register"), ("register", "list")):
                with self.subTest(lang=code, side=mine):
                    verdict = i18n.verdicts(code)[2 if mine == "list" else 3]
                    self.assertIn(source[mine], verdict)
                    self.assertNotIn(source[theirs], verdict)

    def test_the_first_option_is_the_non_answer_in_every_language(self):
        # Both pages treat index 0 as "no answer yet" and store the empty
        # string for it.  A language whose first option was substantive would
        # arrive with every unexamined case pre-judged.
        for code in i18n.CODES:
            with self.subTest(lang=code):
                self.assertEqual(i18n.verdicts(code)[0],
                                 i18n._PLAIN_VERDICTS[code][0])


class NoLanguageSaysASourceIsWrong(unittest.TestCase):
    """The English ban, applied in each language's own words."""

    def _check(self, text, code, what):
        for pattern_lang, pattern in FORBIDDEN_BY_LANG.items():
            with self.subTest(against=pattern_lang):
                self.assertIsNone(
                    pattern.search(text),
                    f"{what} in {code!r} reads {text!r}, which carries a term "
                    f"of correctness; the export layer must not offer a "
                    f"reader a way to record that a source is wrong")

    def test_no_verdict_in_any_language(self):
        for code in i18n.CODES:
            for verdict in i18n.verdicts(code):
                if verdict in i18n._PLAIN_VERDICTS["en"][:1] or (
                        "examin" in verdict):
                    # "not yet examined" and "cannot be examined without
                    # further archival work" are the English exemptions
                    # test_vocabulary already accounts for.
                    continue
                self._check(verdict, code, "a verdict")

    def test_no_neutral_phrase_in_any_language(self):
        for code in i18n.CODES:
            for key, phrase in i18n.NEUTRAL_PHRASES[code].items():
                self._check(phrase, code, f"the phrase {key!r}")

    def test_no_terms_heading_in_any_language(self):
        # Headings only, as in test_vocabulary: the paragraphs necessarily
        # contain the forbidden terms, in every language, in the sentences
        # forbidding the reader to draw those conclusions.
        for code in i18n.CODES:
            for heading, _paragraphs in i18n.TERMS[code]:
                self._check(heading, code, "a terms heading")

    def test_no_identification_label_in_any_language(self):
        for code in i18n.CODES:
            for key, text in i18n.LABEL_TEXT[code].items():
                self._check(text, code, f"the label {key!r}")


class EveryStatementRendersInEveryLanguage(unittest.TestCase):
    """:func:`export.casebook.format_statement` against each vocabulary.

    The pages build these sentences in the browser, from the phrase key and
    the place name, so a phrase missing from one language would not be an
    untranslated sentence -- it would be a blank where the reading should be,
    and only for the readers of that language.
    """

    #: Every shape the pipeline can produce: the four a death statement takes,
    #: the two the list statement takes, and the list statement with the
    #: asterisk that appends a second phrase.
    PARTS = (
        ("camp", "Jasenovac", False),
        ("elsewhere", "Gospi\u0107", False),
        ("survived", "", False),
        ("silent", "", False),
        ("list_camp", "Stara Gradi\u0161ka", False),
        ("list_camp", "Stara Gradi\u0161ka", True),
        ("list_camp_unnamed", "", False),
    )

    def test_it_renders_and_says_something(self):
        for code in i18n.CODES:
            phrases = i18n.NEUTRAL_PHRASES[code]
            for parts in self.PARTS:
                with self.subTest(lang=code, parts=parts):
                    text = casebook.format_statement(parts, phrases)
                    self.assertTrue(text.strip())
                    self.assertNotIn("{", text)

    def test_the_place_is_carried_through_exactly_as_the_source_prints_it(self):
        # The one thing a translation may never touch.  A diacritic dropped
        # here would be this package altering a value read from a source in
        # order to make its own sentence read well.
        for code in i18n.CODES:
            phrases = i18n.NEUTRAL_PHRASES[code]
            for parts in self.PARTS:
                if not parts[1]:
                    continue
                with self.subTest(lang=code, parts=parts):
                    self.assertIn(
                        parts[1], casebook.format_statement(parts, phrases))

    def test_the_asterisk_appends_the_same_extra_phrase_everywhere(self):
        for code in i18n.CODES:
            phrases = i18n.NEUTRAL_PHRASES[code]
            with self.subTest(lang=code):
                plain = casebook.format_statement(
                    ("list_camp", "Jasenovac", False), phrases)
                marked = casebook.format_statement(
                    ("list_camp", "Jasenovac", True), phrases)
                self.assertEqual(marked,
                                 plain + phrases["list_camp_marked"])

    def test_the_english_vocabulary_is_the_default(self):
        for parts in self.PARTS:
            with self.subTest(parts=parts):
                self.assertEqual(
                    casebook.format_statement(parts),
                    casebook.format_statement(parts,
                                              i18n.NEUTRAL_PHRASES["en"]))


class WhatTheAccessorsGuarantee(unittest.TestCase):

    def test_a_missing_key_raises_rather_than_falling_back(self):
        with self.assertRaises(KeyError):
            i18n.t("no_such_phrase_exists", "en")

    def test_a_missing_language_raises_rather_than_falling_back(self):
        # A silent fallback to English is how a page ends up half translated
        # with nobody noticing.
        with self.assertRaises(KeyError):
            i18n.t("title", "fr")

    def test_every_bundle_survives_being_embedded_as_json(self):
        # Both pages inline all four as a JSON literal.  A value that cannot
        # be serialized would take the whole page's script with it.
        payload = json.dumps(i18n.bundles(), ensure_ascii=False)
        back = json.loads(payload)
        self.assertEqual(set(back), set(i18n.CODES))
        for code in i18n.CODES:
            with self.subTest(lang=code):
                self.assertEqual(back[code]["verdicts"],
                                 list(i18n.verdicts(code)))
                self.assertEqual(set(back[code]),
                                 {"ui", "verdicts", "phrases", "labels",
                                  "fields", "columns", "pair_columns",
                                  "person_columns", "relations", "place_kind",
                                  # what an address opens (sourcelink.LABELS)
                                  "links", "link_columns"})

    def test_the_payload_cannot_end_the_script_block_that_carries_it(self):
        # Two phrases carry ``<b>`` markup, so the literal really does contain
        # ``</b>``, and ``</`` inside an inlined script ends the block wherever
        # the parser finds it.  The pages guard the *case* payload for the same
        # reason; this one is written by hand, which is exactly the material a
        # guard tends not to be applied to.
        text = i18n.payload()
        self.assertNotIn("</", text)
        # And it must still be the same data after the escape.
        self.assertEqual(json.loads(text.replace("<\\/", "</")),
                         json.loads(json.dumps(i18n.bundles())))

    def test_field_lists_translate_what_they_know_and_keep_what_they_do_not(self):
        self.assertEqual(
            i18n.field_list(("father_name", "birth_year"), "de"),
            "Vatersname, Geburtsjahr")
        self.assertEqual(i18n.field_list(("some_new_field",), "hr"),
                         "some new field")

    def test_the_terms_renderer_escapes_through_the_function_it_is_given(self):
        marked = i18n.terms_html("it", lambda text: "<<" + str(text) + ">>")
        self.assertIn("<h3><<", marked)
        self.assertIn("<p><<", marked)


class EveryKeyTheTwoPagesAskForExists(unittest.TestCase):
    """The one mistake this whole arrangement makes easy, caught here.

    A key is named in three places -- the markup's ``data-i18n``, the script's
    ``T.ui.something``, and the table in :mod:`export.i18n` -- and nothing but
    this test connects them.  Misspell one and the page prints ``undefined``
    where a sentence should be, in a language the person who wrote the key
    does not read, on a file that will have been forwarded by then.
    """

    #: ``data-i18n="key"`` in what the two pages actually write out.
    IN_MARKUP = re.compile(r'data-i18n="([a-z_]+)"')
    #: ``T.ui.key`` and ``bundle.ui.key`` in what their scripts actually run.
    IN_SCRIPT = re.compile(r"\b(?:T|bundle)\.ui\.([a-z_]+)\b")
    #: ``T.phrases.key`` -- the one phrase either script names outright rather
    #: than looking up by a key the build wrote into the element.
    PHRASE_IN_SCRIPT = re.compile(r"\b(?:T|bundle)\.phrases\.([a-z_]+)\b")

    def _pages(self):
        """Every page, rendered from no rows: the chrome is all that matters
        here, and it is the same chrome whether the build found 1,800 cases or
        none.

        The pair page is rendered for the principal linkage, because two of
        its three filters are written only where a variants sidecar exists and
        the third names its options out of the relation vocabulary; passing
        the sidecar as present is what puts all of their keys into the markup.
        """
        return (("workbook", html_workbook.render([])),
                ("review", review_tool._page([])),
                ("overview", overview.render([])),
                ("pairs", pair_page.render("jms__mg64", [], [], [],
                                           variant={})))

    def test_every_key_the_markup_names_is_in_the_table(self):
        for name, page in self._pages():
            for key in sorted(set(self.IN_MARKUP.findall(page))):
                with self.subTest(page=name, key=key):
                    self.assertIn(key, i18n.UI)

    def test_every_key_the_scripts_name_is_in_the_table(self):
        for name, script in (("workbook", html_workbook._SCRIPT),
                             ("review", review_tool.SCRIPT)):
            for key in sorted(set(self.IN_SCRIPT.findall(script))):
                with self.subTest(page=name, key=key):
                    self.assertIn(key, i18n.UI)
            for key in sorted(set(self.PHRASE_IN_SCRIPT.findall(script))):
                with self.subTest(page=name, phrase=key):
                    self.assertIn(key, casebook.NEUTRAL_PHRASES)

    def test_the_two_verdict_lists_can_be_paired_by_position(self):
        """The review page builds its drop-down by pairing the English list
        with the translated one by index, and records the English value.  Two
        readers working in two languages have to hand back answers that go in
        the same column.
        """
        for code in i18n.CODES:
            with self.subTest(lang=code):
                self.assertEqual(len(i18n.verdicts(code)),
                                 len(casebook.VERDICTS))


class TheChromeTheTwoPagesEmit(unittest.TestCase):
    """Properties of the markup that checking the bundles cannot catch,
    because they are about which elements the pages' scripts may rewrite.
    """

    def test_the_terms_stay_in_the_source_in_all_four_languages(self):
        """The scripts rewrite the text of every element carrying
        ``data-i18n``.  A heading inside a language block must therefore not
        carry one, or all four blocks end up headed in whichever language is
        being shown -- and the reason for shipping four blocks rather than one
        is that a reader searching the page source in their own language finds
        the notice.
        """
        for name, markup in (("workbook", html_workbook._terms_html()),
                             ("review", review_tool._notice_html())):
            key = ("terms_heading_page" if name == "workbook"
                   else "terms_heading_review")
            for code in i18n.CODES:
                with self.subTest(page=name, lang=code):
                    self.assertIn(i18n.t(key, code), markup)
            self.assertNotIn('data-i18n="%s"' % key, markup)

    def test_the_theme_names_follow_the_language(self):
        """The opposite mistake: chrome that is *not* inside a language block
        has to carry ``data-i18n``, or it stays in English forever.
        """
        markup = i18n.controls(str)
        for _value, key in i18n.THEMES:
            with self.subTest(key=key):
                self.assertIn('data-i18n="%s"' % key, markup)

    def test_the_language_names_do_not(self):
        """The one exception, and why the test above is not a blanket rule: a
        language is named in its own language wherever it is offered, so that
        a reader who cannot read the current one can still find theirs.
        """
        markup = i18n.controls(str)
        for code, name in i18n.LANGUAGES:
            with self.subTest(lang=code):
                self.assertIn(">%s</option>" % name, markup)

    def test_both_pages_offer_the_same_two_switches(self):
        """Under the same element ids, because both scripts read them by id."""
        for name, page in (("workbook", html_workbook.render([])),
                           ("review", review_tool._page([]))):
            for probe in ('<select id="lang">', '<select id="theme">',
                          'data-theme="auto"'):
                with self.subTest(page=name, probe=probe):
                    self.assertIn(probe, page)


if __name__ == "__main__":
    unittest.main()
