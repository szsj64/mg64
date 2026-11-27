# -*- coding: utf-8 -*-
"""What the scan viewers may mark, and where they may send a reader.

Two things here can go wrong quietly, and everything below is about one or the
other.

A mark in the wrong place is worse than no mark.  The viewer wraps a name in
``<mark>`` and flashes the line it is on, which is a statement -- *this line is
the one the record was read from* -- made in a file that will be forwarded, in
front of a page of names of people who were killed.  It is made by matching
against OCR of two languages full of diacritics, in rosters where a dozen lines
begin with the same given name.  So the tests below spend most of their length
on the cases where the match must be refused: a partial name, a token inside a
longer word, a name folded to something shorter than it was.

An address that does not resolve is a link that goes nowhere.  A citation is
turned into ``scans/miletic-II.html#p222l31`` in one module and the file with
that name and that anchor in it is written by another; nothing but the tests
here holds the two together, and a mismatch shows up as a browser landing at
the top of a page with no error anywhere.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import unittest

from export import i18n, pagetext, pdfview, sourcelink


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _scan(directory: str, body: str, pdf: bool = False) -> pagetext.Scan:
    """A one-file scan whose pages are whatever the caller wrote."""
    text_path = os.path.join(directory, "book.layout.txt")
    with open(text_path, "w", encoding="utf-8") as handle:
        handle.write(body)
    pdf_path = os.path.join(directory, "book.pdf")
    if pdf:
        with open(pdf_path, "wb") as handle:
            handle.write(b"%PDF-1.4\n%%EOF\n")
    return pagetext.Scan(
        key="fixture", title="A book", url="https://example.invalid/b.pdf",
        pdf_path=pdf_path, reading=pagetext.LAYOUT, text_path=text_path)


class TheFoldThatMayNotChangeLength(unittest.TestCase):
    """Offsets found in the folded line are applied to the original one.

    That is the only reason this module has a fold of its own rather than
    calling one of the two the linkage already uses.  Both of those are right
    for comparing two names and neither promises to give back a string as long
    as it was given; here a fold one character short would move every mark
    after it one place to the left, on every line, silently.
    """

    def test_it_folds_the_diacritics_the_sources_are_full_of(self):
        self.assertEqual(pdfview._fold("Bajri\u0107 \u0160imun"),
                         "bajric simun")

    def test_it_folds_the_two_letters_unicode_will_not_decompose(self):
        """``\u0111`` has no canonical decomposition, so stripping combining
        marks leaves it untouched; it is folded from a table instead."""
        self.assertEqual(pdfview._fold("\u0110ur\u0111evi\u0107"), "durdevic")

    def test_every_character_stands_for_exactly_one(self):
        for text in ("Bajri\u0107", "\u0110ur\u0111evi\u0107", "\u00dftra\u00dfe",
                     "Kalelic", "\u017divkovi\u0107", "\u0152uvre"):
            with self.subTest(text=text):
                self.assertEqual(len(pdfview._fold(text)), len(text))

    def test_a_character_that_cannot_fold_in_place_is_left_alone(self):
        """``\u00df`` folds to two letters everywhere else, and would shift the
        offsets.  Losing the match costs a highlight; taking it would move
        one."""
        self.assertEqual(pdfview._fold("\u00df"), "\u00df")


class WhatCountsAsAPartOfAName(unittest.TestCase):

    def test_a_name_becomes_its_folded_parts(self):
        self.assertEqual(pdfview.name_tokens("Kozar\u010di\u0107, Mirsad"),
                         ("kozarcic", "mirsad"))

    def test_initials_and_particles_are_not_looked_for(self):
        """They fall on every line of a printed roster, so a line chosen for
        carrying one is a line chosen at random."""
        self.assertEqual(pdfview.name_tokens("M. v. Kuna"), ("kuna",))

    def test_a_name_that_is_all_initials_asks_for_nothing(self):
        self.assertEqual(pdfview.name_tokens("A. B."), ())


class WhereAMarkMayBePut(unittest.TestCase):
    """The one thing this module must never get wrong."""

    def test_the_name_is_found_where_it_is_printed(self):
        lines = ["1. Pavlini\u0107 Ana", "2. Kozar\u010di\u0107 Mirsad"]
        line, spans = pdfview.locate(lines, "Mirsad Kozar\u010di\u0107")
        self.assertEqual(line, 2)
        self.assertEqual([lines[line - 1][a:b] for a, b in spans],
                         ["Kozar\u010di\u0107", "Mirsad"])

    def test_the_order_the_name_is_printed_in_does_not_matter(self):
        """The sources print both orders for the same person, and a roster may
        set the surname in a column of its own."""
        for name in ("Mirsad Kozar\u010di\u0107", "Kozar\u010di\u0107 Mirsad"):
            with self.subTest(name=name):
                self.assertEqual(
                    pdfview.locate(["  Kozar\u010di\u0107 Mirsad"], name)[0], 1)

    def test_a_reader_without_the_diacritics_is_still_found(self):
        self.assertEqual(pdfview.locate(["  Kozar\u010di\u0107 Mirsad"],
                                        "Kozarcic Mirsad")[0], 1)

    def test_a_token_inside_a_longer_word_is_not_the_person(self):
        """A roster of these surnames is dense in shared stems, and an
        unanchored search for Ili\u0107 marks the middle of Mili\u010devi\u0107."""
        self.assertEqual(pdfview.locate(["1. Mili\u010devi\u0107 Dragica"],
                                        "Ili\u0107 Teofil")[0], 0)

    def test_one_part_of_a_two_part_name_is_a_coincidence_not_a_person(self):
        """Half the lines of one of these pages begin with the same given
        name, and marking one of them would be picking a person at random."""
        self.assertEqual(pdfview.locate(["30. Kuna Tomo", "31. Lelas Bo\u017eo"],
                                        "Kuna Bo\u017eo"), (0, []))

    def test_a_name_the_source_gave_as_one_word_is_accepted_as_one(self):
        self.assertEqual(pdfview.locate(["7. Kuna, limar"], "Kuna")[0], 1)

    def test_the_line_carrying_most_of_the_name_wins(self):
        line, _ = pdfview.locate(
            ["1. Lelas Bo\u017eo", "2. Kuna Bo\u017eo", "3. Kuna Lelas"],
            "Kuna Bo\u017eo")
        self.assertEqual(line, 2)

    def test_a_tie_goes_to_the_first_line(self):
        """A tie means the page prints two people this study cannot tell apart
        by name, and preferring the later one would be a claim."""
        self.assertEqual(pdfview.locate(
            ["3. Kuna Bo\u017eo", "9. Kuna Bo\u017eo"], "Kuna Bo\u017eo")[0], 1)

    def test_a_page_that_does_not_print_the_name_marks_nothing(self):
        """Ordinary, not an error: the OCR may have mangled it, or the entry
        may run on from the page before."""
        self.assertEqual(pdfview.locate(["1. Pavlini\u0107 Ana"],
                                        "Kozar\u010di\u0107 Mirsad"), (0, []))

    def test_an_empty_page_marks_nothing(self):
        self.assertEqual(pdfview.locate([], "Kozar\u010di\u0107 Mirsad"), (0, []))

    def test_a_name_of_nothing_but_initials_marks_nothing(self):
        self.assertEqual(pdfview.locate(["1. A. B. Kuna"], "A. B."), (0, []))


class HowAMarkedLineIsWritten(unittest.TestCase):
    """The line is a page of a book, and it has to come out as one."""

    def test_the_name_is_wrapped_and_nothing_else_is(self):
        self.assertEqual(pdfview._mark_line("ab cd ef", [(3, 5)]),
                         "ab <mark>cd</mark> ef")

    def test_the_column_spacing_survives_to_the_character(self):
        """The padding is the printed geometry; it is the second column."""
        marked = pdfview._mark_line("Kuna    Tomo", [(0, 4)])
        self.assertEqual(marked, "<mark>Kuna</mark>    Tomo")

    def test_the_offsets_are_right_where_the_line_carries_diacritics(self):
        line = "\u0110ur\u0111evi\u0107 Vesna"
        marked = pdfview._mark_line(line, pdfview._spans_on(
            line, pdfview.name_tokens("\u0110ur\u0111evi\u0107")))
        self.assertEqual(marked, "<mark>\u0110ur\u0111evi\u0107</mark> Vesna")

    def test_the_page_is_escaped(self):
        """These are OCR'd pages and an angle bracket in one is a misread
        character, not markup."""
        self.assertIn("&lt;b&gt;", pdfview._mark_line("a <b> c", []))

    def test_a_name_escaped_inside_its_own_mark(self):
        marked = pdfview._mark_line("x <y> z", [(2, 5)])
        self.assertEqual(marked, "x <mark>&lt;y&gt;</mark> z")

    def test_a_line_with_nothing_marked_is_the_line(self):
        self.assertEqual(pdfview._mark_line("Kuna    Tomo", []),
                         "Kuna    Tomo")


class TheAddressesWrittenIntoOtherFiles(unittest.TestCase):
    """Anchors and URLs, which are read by software and never by a person."""

    def test_a_page_and_a_line_have_their_own_anchors(self):
        self.assertEqual(pdfview.anchor(60), "p60")
        self.assertEqual(pdfview.anchor(60, 12), "p60l12")

    def test_line_zero_means_the_page(self):
        self.assertEqual(pdfview.anchor(60, 0), "p60")

    def test_the_publishers_pdf_is_opened_at_the_page(self):
        self.assertEqual(pdfview.pdf_address("https://x/b.pdf", 60),
                         "https://x/b.pdf#page=60")

    def test_a_name_is_added_as_a_text_directive(self):
        """Chrome's own PDF viewer has honored these since 134; every other
        browser ignores the directive and opens at the page."""
        self.assertEqual(pdfview.pdf_address("https://x/b.pdf", 60, "Kuna Tomo"),
                         "https://x/b.pdf#page=60:~:text=Kuna%20Tomo")

    def test_a_comma_in_a_name_cannot_split_the_directive(self):
        """A text directive is terminated by a comma, so an unencoded one
        would be read as the start of a second range."""
        self.assertNotIn(",", pdfview.pdf_address(
            "https://x/b.pdf", 60, "Kuna, Tomo").split("text=")[1])

    def test_a_diacritic_in_a_name_is_encoded(self):
        address = pdfview.pdf_address("https://x/b.pdf", 5, "Kozar\u010di\u0107")
        self.assertTrue(address.endswith("text=Kozar%C4%8Di%C4%87"), address)


class WhatTheViewerPageContains(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.scan = _scan(self.dir, "one\f1. Kozar\u010di\u0107 Mirsad\n2. Kuna Ana\f")
        self.reader = pagetext.Reader([self.scan])
        marked = pdfview.Marked(page=2)
        lines = self.reader.lines("fixture", 2)
        line, spans = pdfview.locate(lines, "Mirsad Kozar\u010di\u0107")
        marked.lines[line] = "Mirsad Kozar\u010di\u0107"
        marked.spans[line] = spans
        self.page = pdfview.render(self.scan, [marked], self.reader)

    def test_every_line_is_addressable_not_only_the_cited_one(self):
        """A reader who has spotted the entry two lines down wants to be able
        to send someone to it."""
        self.assertIn('id="p2l1"', self.page)
        self.assertIn('id="p2l2"', self.page)

    def test_the_page_itself_is_addressable(self):
        self.assertIn('id="p2"', self.page)

    def test_the_cited_name_is_marked_and_the_other_is_not(self):
        self.assertIn("<mark>Kozar\u010di\u0107</mark>", self.page)
        self.assertNotIn("<mark>Ana</mark>", self.page)

    def test_the_scan_page_number_is_printed_beside_the_page(self):
        """It is the number of the image in the PDF and not the folio printed
        on the paper, and the two differ by the unnumbered leaves in front."""
        self.assertRegex(self.page, r"scan_page\">[^<]+</span> 2<")

    def test_only_the_cited_page_is_written_out(self):
        self.assertNotIn('id="p1"', self.page)

    def test_the_publishers_copy_is_always_offered(self):
        self.assertIn("https://example.invalid/b.pdf", self.page)

    def test_a_build_without_the_pdf_offers_no_facsimile_button(self):
        """The button would open a file that is not there, and a reader cannot
        tell that from a viewer that is broken."""
        self.assertNotIn("button class=\"facs\"", self.page)

    def test_a_build_with_the_pdf_offers_one(self):
        page = pdfview.render(self.scan, [pdfview.Marked(page=2)],
                              self.reader, local_pdf="../b.pdf")
        self.assertIn('class="facs" data-page="2"', page)

    def test_a_page_this_build_cannot_show_is_not_written_as_an_empty_one(self):
        page = pdfview.render(self.scan, [pdfview.Marked(page=99)], self.reader)
        self.assertNotIn('id="p99"', page)

    def test_the_notes_are_in_all_four_languages_at_once(self):
        """As on the other two exports: a paragraph is kept in the file in
        every language, so that a reader searching the file in their own finds
        it, and the script shows one."""
        for code in i18n.CODES:
            with self.subTest(lang=code):
                self.assertIn(f'data-lang="{code}"', self.page)
                self.assertIn(i18n.t("viewer_ocr", code)[:40], self.page)

    def test_the_reader_is_told_it_is_a_transcription_before_reading_it(self):
        self.assertLess(self.page.index(i18n.t("viewer_ocr")[:40]),
                        self.page.index('id="p2"'))

    def test_it_is_not_offered_to_search_engines(self):
        """It names people who were killed and is built locally."""
        self.assertIn('content="noindex, nofollow"', self.page)

    def test_outbound_links_do_not_hand_over_the_window(self):
        for opener in re.findall(r"<a [^>]*target=\"_blank\"[^>]*>", self.page):
            with self.subTest(link=opener):
                self.assertIn('rel="noopener noreferrer"', opener)

    def test_all_three_ways_of_showing_the_line_are_offered(self):
        """Marker, flash, or both: the two fail at opposite things, and which
        matters is the reader's to decide."""
        for value, key in pdfview.MARKS:
            with self.subTest(mark=value):
                self.assertIn(f'<option value="{value}"', self.page)
                self.assertIn(i18n.t(key), self.page)

    def test_the_flash_needs_no_script_to_run(self):
        """A file opened from a disk with scripting off still has to show the
        reader which line was cited."""
        self.assertIn("span.l:target", pdfview._STYLE)
        self.assertIn("@keyframes jrl-flash", pdfview._STYLE)

    def test_a_reader_who_asked_for_less_movement_is_shown_none(self):
        self.assertIn("prefers-reduced-motion", pdfview._STYLE)

    def test_the_transcription_is_set_in_a_fixed_width_block(self):
        """Two columns of names side by side are two columns of spaces in the
        extraction, and a proportional font shuffles them into one."""
        self.assertIn('<pre class="txt">', self.page)
        self.assertIn("monospace", pdfview._STYLE)


class TheKeysTheViewerNames(unittest.TestCase):
    """A key is named in the markup, in the script, and in the table, and
    nothing but this connects the three.  Misspell one and the page prints
    ``undefined`` where a sentence should be."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        scan = _scan(self.dir, "one\ftwo\f")
        self.page = pdfview.render(scan, [pdfview.Marked(page=1)],
                                   pagetext.Reader([scan]), local_pdf="b.pdf")

    def test_every_key_the_markup_names_is_in_the_table(self):
        keys = set(re.findall(r'data-i18n="([a-z_]+)"', self.page))
        self.assertTrue(keys)
        for key in sorted(keys):
            with self.subTest(key=key):
                self.assertIn(key, i18n.UI)

    def test_every_key_the_script_sets_is_in_the_table(self):
        keys = set(re.findall(r'setAttribute\("data-i18n", "([a-z_]+)"\)',
                              pdfview._SCRIPT))
        self.assertTrue(keys)
        for key in sorted(keys):
            with self.subTest(key=key):
                self.assertIn(key, i18n.UI)

    def test_the_switches_are_under_the_ids_the_script_reads(self):
        for element in ("lang", "theme", "mark", "jump", "go"):
            with self.subTest(element=element):
                self.assertIn(f'id="{element}"', self.page)


class TheScanKeysBothSidesHaveToAgreeOn(unittest.TestCase):
    """:mod:`export.sourcelink` names the scan a citation opens and
    :mod:`export.pagetext` names the file that shows it.  The two are written
    in different modules from different sources -- the volume of a record and
    the list of books downloaded -- and a viewer keyed under a name the links
    do not use is a folder of files nothing points at.
    """

    def test_the_register_link_names_a_scan_the_viewer_knows(self):
        link = sourcelink.link_for(
            {"source": "mg64", "extra": {"file": "BiH.pdf", "page": "412",
                                         "column": "left"}})
        self.assertEqual(link.scan, "mg64-BiH")
        self.assertIn(link.scan, pagetext.by_key())
        self.assertEqual(link.page, "412")

    def test_the_document_link_names_a_scan_the_viewer_knows(self):
        link = sourcelink.link_for(
            {"source": "miletic", "extra": {"volume": "II", "pdf_page": "222"}})
        self.assertEqual(link.scan, "miletic-II")
        self.assertIn(link.scan, pagetext.by_key())
        self.assertEqual(link.page, "222")

    def test_a_source_with_no_page_of_its_own_names_no_scan(self):
        """Four of the ten publish no address for an individual entry, and a
        viewer for those would be a page of the search form."""
        for source in ("romano", "cendo", "pizzuti", "auschwitz"):
            with self.subTest(source=source):
                link = sourcelink.link_for({"source": source, "extra": {}})
                self.assertEqual(link.scan, "")

    def test_the_roster_link_opens_at_a_page_but_names_no_scan(self):
        """The znaci.org rosters are the one source that addresses an
        individual entry at a page of a scan the viewer does not hold.  The
        address must still be exact -- the reader can open it on znaci.org --
        and the scan key must still be empty, or :func:`export.pdfview._address`
        would offer a local page that was never rendered.
        """
        link = sourcelink.link_for(
            {"source": "znaci", "extra": {"roster": "1pb", "pdf_page": 1071}})
        self.assertTrue(link.exact)
        self.assertIn("#page=7", link.url)
        self.assertEqual(link.scan, "")
        self.assertNotIn(link.scan, pagetext.by_key())


class WhatTheExporterCollects(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.scan = _scan(self.dir, "one\f1. Kozar\u010di\u0107 Mirsad\n2. Kuna Ana\f",
                          pdf=True)
        self.out = os.path.join(self.dir, "out")
        self.viewers = pdfview.Viewers(
            self.out, pagetext.Reader([self.scan]))

    def test_a_cited_page_comes_back_as_an_address_into_the_viewer(self):
        self.assertEqual(self.viewers.note("fixture", "2", "Mirsad Kozar\u010di\u0107"),
                         "scans/fixture.html#p2l1")

    def test_a_page_whose_name_is_not_on_it_still_addresses_the_page(self):
        self.assertEqual(self.viewers.note("fixture", "2", "Nobody Here"),
                         "scans/fixture.html#p2")

    def test_a_scan_this_build_has_no_text_for_gets_no_address(self):
        """The caller then prints the publisher's address alone, which is what
        it printed before this module existed."""
        self.assertEqual(self.viewers.note("mg64-BiH", "412", "X"), "")

    def test_a_page_that_is_not_a_number_gets_no_address(self):
        for page in ("", "  ", "n.p.", None, "12a"):
            with self.subTest(page=page):
                self.assertEqual(self.viewers.note("fixture", page, "X"), "")

    def test_only_the_pages_that_were_asked_for_are_written(self):
        """Ninety pages of a build, not the two thousand its volumes hold."""
        self.viewers.note("fixture", "2", "Mirsad Kozar\u010di\u0107")
        paths = self.viewers.write()
        self.assertEqual([os.path.basename(p) for p in paths],
                         ["fixture.html"])
        page = _read(paths[0])
        self.assertIn('id="p2"', page)
        self.assertNotIn('id="p1"', page)

    def test_the_address_it_gave_out_is_in_the_file_it_wrote(self):
        """The one failure this whole arrangement makes easy: a link written
        into an export, and a viewer written without the anchor it names."""
        address = self.viewers.note("fixture", "2", "Mirsad Kozar\u010di\u0107")
        path = self.viewers.write()[0]
        self.assertTrue(path.endswith(address.split("#")[0].split("/")[-1]))
        self.assertIn(f'id="{address.split("#")[1]}"', _read(path))

    def test_two_citations_of_one_page_are_one_page_with_two_marks(self):
        self.viewers.note("fixture", "2", "Mirsad Kozar\u010di\u0107")
        self.viewers.note("fixture", "2", "Ana Kuna")
        page = _read(self.viewers.write()[0])
        self.assertEqual(page.count('id="p2"'), 1)
        self.assertIn("<mark>Kozar\u010di\u0107</mark>", page)
        self.assertIn("<mark>Ana</mark>", page)

    def test_nothing_is_written_when_nothing_was_cited(self):
        """A folder of viewers for a build that cites no scan is a folder of
        files naming the dead for no reason."""
        self.assertEqual(self.viewers.write(), [])
        self.assertFalse(os.path.exists(self.out))

    def test_the_facsimile_is_reached_by_a_relative_path(self):
        """So that the folder can be moved, or sent on whole, without every
        button in it breaking."""
        self.viewers.note("fixture", "2", "Mirsad Kozar\u010di\u0107")
        page = _read(self.viewers.write()[0])
        self.assertIn('var PDF = "../book.pdf"', page)


class WhatTheExportsDoWithTheAddress(unittest.TestCase):
    """The wiring, which is where this stops being a module and starts being a
    thing a reader can use.

    :func:`export.pdfview.attach` writes the address onto the cases and the two
    HTML exports print it.  Doing it in one place is the point: an exporter
    that decided for itself which citations get a local page would offer a
    reader a page the other exporter did not, from the same build.
    """

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.scan = _scan(self.dir, "one\f1. Kozar\u010di\u0107 Mirsad\n2. Kuna Ana\f")
        self.viewers = pdfview.Viewers(
            os.path.join(self.dir, "out", pdfview.DIRNAME),
            pagetext.Reader([self.scan]))
        self.link = sourcelink.Link(
            url="https://example.invalid/b.pdf#page=2", opens="a scan",
            exact=True, scan="fixture", page="2")

    def _case(self):
        from analysis import adjudicate
        from export import casebook
        return casebook.Case(
            number=1, identification=adjudicate.L_THREE, corroborating=(),
            via_alternative=(),
            list_id="a", list_name="Mirsad Kozar\u010di\u0107", list_father="",
            list_birth_year="", list_birth_place="", list_statement="",
            list_statement_parts=("silent", "", False), list_citation="",
            list_contested=(), list_contributing=(), list_link=self.link,
            register_id="b", register_name="Ana Kuna", register_father="",
            register_birth_year="", register_birth_place="",
            register_statement="",
            register_statement_parts=("silent", "", False),
            register_citation="", register_link=self.link,
            evidence=[casebook.Evidence(
                source="miletic", record_id="c", name="Nobody Here",
                corroborating=(), statement="", citation="", link=self.link)])

    def test_both_sides_and_every_piece_of_evidence_are_given_an_address(self):
        case = self._case()
        self.assertEqual(pdfview.attach([case], self.viewers), 3)
        self.assertEqual(case.list_here, "scans/fixture.html#p2l1")
        self.assertEqual(case.register_here, "scans/fixture.html#p2l2")
        self.assertEqual(case.evidence[0].here, "scans/fixture.html#p2")

    def test_a_citation_with_no_scan_of_its_own_is_left_alone(self):
        """Eight of the ten sources cite nothing the viewer can render, and a
        build with no scans downloaded is every one of them."""
        case = self._case()
        case.list_link = sourcelink.Link(url="https://x/", opens="the source",
                                         exact=False)
        case.register_link = None
        self.assertEqual(pdfview.attach([case], self.viewers), 1)
        self.assertEqual(case.list_here, "")
        self.assertEqual(case.register_here, "")

    def test_the_address_reaches_the_data_the_review_tool_reads(self):
        case = self._case()
        pdfview.attach([case], self.viewers)
        data = case.to_dict()
        self.assertEqual(data["list"]["here"], "scans/fixture.html#p2l1")
        self.assertEqual(data["evidence"][0]["here"], "scans/fixture.html#p2")

    def test_a_case_that_was_never_attached_has_the_key_and_no_address(self):
        """Every row of every export has the same shape, so that neither
        exporter has to ask whether the field is there."""
        self.assertEqual(self._case().to_dict()["register"]["here"], "")

    def test_the_workbook_prints_the_local_page_beside_the_publishers(self):
        from export import html_workbook
        cell = html_workbook._link_cell(self.link, "scans/fixture.html#p2l1")
        self.assertIn('href="https://example.invalid/b.pdf#page=2"', cell)
        self.assertIn('href="scans/fixture.html#p2l1"', cell)
        self.assertIn(i18n.t("read_here"), cell)

    def test_it_prints_only_the_publishers_where_there_is_no_local_page(self):
        from export import html_workbook
        cell = html_workbook._link_cell(self.link)
        self.assertIn('href="https://example.invalid/b.pdf#page=2"', cell)
        self.assertNotIn("read_here", cell)

    def test_the_two_exports_offer_the_local_page_under_the_same_label(self):
        """One key, so the workbook and the review tool cannot come to call
        the same link two different things."""
        from export import html_workbook, review_tool
        self.assertIn('data-i18n="read_here"',
                      html_workbook._link_cell(self.link, "scans/x.html#p1"))
        self.assertIn("T.ui.read_here", review_tool.SCRIPT)

    def test_the_page_and_its_viewers_are_written_together(self):
        """A page written without them is a page of links that open nothing."""
        from export import html_workbook
        out = os.path.join(self.dir, "out", "cases.html")
        html_workbook.write(out, [self._case()])
        self.assertTrue(os.path.exists(out))
        page = _read(out)
        # The rows are data (export.grid); the local
        # addresses are the last element of each address value.
        from export import grid
        data = grid.read_payload(page)
        addresses = []

        def walk(value):
            if isinstance(value, list):
                if value and value[0] == "L" and len(value) == 7 and value[6]:
                    addresses.append(value[6])
                for part in value:
                    walk(part)
        for row in grid.decoded_rows(data, "cases"):
            walk(row)
        for address in addresses:
            with self.subTest(address=address):
                name, _, fragment = address.partition("#")
                target = os.path.join(os.path.dirname(out), name)
                self.assertTrue(os.path.exists(target), target)
                self.assertIn(f'id="{fragment}"', _read(target))


class ThePayloadInsideTheScript(unittest.TestCase):

    def test_a_path_cannot_end_the_script_block_that_carries_it(self):
        self.assertNotIn("</script", pdfview._json_string("a</script>b"))

    def test_it_is_still_the_path_afterward(self):
        import json
        self.assertEqual(json.loads(pdfview._json_string("a</script>b")),
                         "a</script>b")


if __name__ == "__main__":
    unittest.main()


class TheNameAsThePagePrintsIt(unittest.TestCase):
    """The outbound text directive asks for the name as printed (a link
    asking BiH.pdf for "Milan Babić", which the page prints as
    "Babić (Marijan) Milan", finds nothing)."""

    LINES = ["  Babić (Franjo) Božidar, rođen 1925.",
             "  Babić (Marijan) Milan, rođen 1921. Hrvat"]

    def test_surname_first_with_the_fathers_name_between(self):
        line, spans = pdfview.locate(self.LINES, "Milan Babić")
        self.assertEqual(line, 2)
        self.assertEqual(pdfview.printed_name(self.LINES, line, spans, "Milan Babić"),
                         "Babić (Marijan) Milan")

    def test_nothing_located_keeps_the_name_as_held(self):
        self.assertEqual(pdfview.printed_name(self.LINES, 0, [], "Milan Babić"),
                         "Milan Babić")

    def test_a_stretch_across_two_entries_is_not_used(self):
        wide = ["Babić " + "x" * 80 + " Milan"]
        line, spans = pdfview.locate(wide, "Milan Babić")
        self.assertEqual(pdfview.printed_name(wide, line, spans, "Milan Babić"),
                         "Babić")


class TheDirectLinkHighlightsTheName(unittest.TestCase):
    """The link to the publisher's PDF itself (not only the
    viewer's) carries the printed name as a text directive."""

    def test_with_text(self):
        from export.sourcelink import Link
        viewers = pdfview.Viewers.__new__(pdfview.Viewers)
        viewers.last_printed = "Babić (Marijan) Milan"
        link = Link("https://x/BiH.pdf#page=2", "p", True, scan="mg64-BiH", page="2")
        out = pdfview._with_text(viewers, link, "Milan Babić")
        self.assertEqual(out.url, "https://x/BiH.pdf#page=2:~:text="
                                  "Babi%C4%87%20%28Marijan%29%20Milan")
        viewers.last_printed = ""
        self.assertIs(pdfview._with_text(viewers, link, "Milan Babić"), link)
        plain = Link("https://x/page", "p", True)
        viewers.last_printed = "Babić (Marijan) Milan"
        self.assertIs(pdfview._with_text(viewers, plain, "Milan Babić"), plain)
