# -*- coding: utf-8 -*-
"""A lexicon entry says what it stands on; a list does not.

Eight of the ten sources are lists, and a list gives no account of any one of
its lines.  The two biographical lexicons are signed articles, and each closes
with its own apparatus: ``LIT.:`` for the published literature, ``IZV.:``
(*izvori*) for the unpublished sources, which in the Jewish lexicon are named
archival files down to the box.  That is not a claim that a lexicon is more
reliable than a wartime roster -- the roster was written at the camp and the
entry decades afterward -- but it does mean a doubt about one lexicon entry
can be taken to one archive and settled, and a doubt about one roster line
cannot.  For a source whose job here is to corroborate somebody else's
identification, that is the property that matters, so the parser records it
and :func:`analysis.dq_audit.lexicon_apparatus` measures it on every run.

Two things are pinned down below.  The first is the detection rule: the label
counts only **with its colon attached**, because ``LIT.`` bare occurs inside an
article as an ordinary abbreviation and ``LIT.:`` at the head of a bibliography
does not.  The colon is the compositor's and these pages are published HTML
rather than OCR, so the rule keys on the printed structure and will survive a
re-fetch.  The second is the aggregation: the counts are reported twice, once
over all entries and once over the entries that appear in a link, and the
restricted figure is the one a reader of a particular match needs.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from analysis import dq_audit
from linkkit import records
from sources import lexicon

#: A Jewish-lexicon page carrying both labels, in the shape of the real thing.
#: The entry is constructed; the archives and the book cited are real holdings.
ZBL_BOTH = (
    '<p class="Normal"><span class="Bold">KORENI\u0106, Leon</span> '
    '(Zagreb, 1903 \u2014 Jasenovac, 1942), trgovac.</p>'
    '<p class="Normal">IZV.: Arhiv \u017dOZ, Knjiga kontribucije. \u2013 HDA, '
    'projekt Dotr\u0161\u0107ina, knjiga Vrap\u010de 31. \u2013 NAZ, skupina '
    'NDS, 512/1942, 117/1944. LIT.: I. i S. Goldstein: Holokaust u Zagrebu. '
    'Zagreb 2001.</p>'
)

#: The same page with only the unpublished sources named.
ZBL_SOURCES_ONLY = ZBL_BOTH.replace(
    'LIT.: I. i S. Goldstein: Holokaust u Zagrebu. Zagreb 2001.', '')

#: The same page with neither label.  Such entries exist in both lexicons.
ZBL_NEITHER = (
    '<p class="Normal"><span class="Bold">KORENI\u0106, Leon</span> '
    '(Zagreb, 1903 \u2014 Jasenovac, 1942), trgovac.</p>'
)

#: A Croatian-lexicon page whose article uses ``LIT.`` as a bare abbreviation
#: and never opens a bibliography.  Eight entries do this, and counting them
#: as documented would be counting a word.
HBL_BARE_ABBREVIATION = (
    '<div class="tekst"><span class="natuknica">KRALJ, Ivo</span> '
    '(Zagreb, 1891 \u2014 Jasenovac, 1942), pravnik. Objavljivao je u '
    'časopisu LIT. i drugdje.</div>'
)


def _apparatus(spec, page_id, content):
    """The parsed ``extra['apparatus']`` of one page, as a set of kinds."""
    rec = lexicon.parse_page(spec, page_id, content)
    assert rec is not None, page_id
    return {k for k in rec["extra"]["apparatus"].split("; ") if k}


class TheLabelIsReadFromThePage(unittest.TestCase):
    """What :func:`sources.lexicon.parse_page` writes into ``extra``."""

    def test_both_labels_are_recorded(self):
        self.assertEqual(_apparatus(lexicon.ZBL, "681", ZBL_BOTH),
                         {"literature", "sources"})

    def test_one_label_is_recorded_alone(self):
        self.assertEqual(_apparatus(lexicon.ZBL, "681", ZBL_SOURCES_ONLY),
                         {"sources"})

    def test_an_entry_with_no_apparatus_records_none(self):
        self.assertEqual(_apparatus(lexicon.ZBL, "681", ZBL_NEITHER), set())

    def test_the_colon_is_what_makes_it_a_label(self):
        """``LIT.`` inside an article is an abbreviation, not a bibliography."""
        self.assertEqual(_apparatus(lexicon.HBL, "horvat",
                                    HBL_BARE_ABBREVIATION), set())

    def test_the_field_is_a_flat_string(self):
        """It has to survive the CSV round trip the export layer performs."""
        rec = lexicon.parse_page(lexicon.ZBL, "681", ZBL_BOTH)
        self.assertEqual(rec["extra"]["apparatus"], "literature; sources")

    def test_the_apparatus_is_looked_for_beyond_the_opening_statement(self):
        """It is set at the foot of the article, not beside the headword.

        The dates are parsed from a short window after the headword.  Reading
        the apparatus from that same window would have found it on no page at
        all, and the field would have been silently empty everywhere.
        """
        padded = ZBL_BOTH.replace(
            'trgovac.</p>', 'trgovac.</p><p class="Normal">' + 'x ' * 500 + '</p>')
        self.assertEqual(_apparatus(lexicon.ZBL, "681", padded),
                         {"literature", "sources"})


class TheCountsAreReportedTwice(unittest.TestCase):
    """:func:`analysis.dq_audit.lexicon_apparatus`, over a made-up corpus.

    Four entries, of which two are matched.  The point of the fixture is that
    the two columns must be able to disagree: here every linked entry names
    its unpublished sources and only half of all entries do, which is exactly
    the kind of difference the restricted column exists to expose.
    """

    def setUp(self):
        def entry(record_id, apparatus):
            return records.make_record(
                "zbl", record_id, surname="Koreni\u0107",
                extra={"apparatus": apparatus})

        self.corpus = {"zbl": [
            entry("zbl/1", "literature; sources"),
            entry("zbl/2", "sources"),
            entry("zbl/3", "literature"),
            entry("zbl/4", ""),
        ], "hbl": []}
        self.linked = {"zbl": {"zbl/1", "zbl/2"}}

    def test_all_entries_are_counted(self):
        got = dq_audit.lexicon_apparatus(self.corpus, self.linked)["zbl"]
        self.assertEqual(got["entries"], {"total": 4, "literature": 2,
                                          "sources": 2, "both": 1, "either": 3})

    def test_the_linked_entries_are_counted_separately(self):
        got = dq_audit.lexicon_apparatus(self.corpus, self.linked)["zbl"]
        self.assertEqual(got["linked"], {"total": 2, "literature": 1,
                                         "sources": 2, "both": 1, "either": 2})

    def test_a_lexicon_with_no_records_does_not_raise(self):
        """The audit must survive a build in which a source failed to load."""
        got = dq_audit.lexicon_apparatus(self.corpus, self.linked)["hbl"]
        self.assertEqual(got["entries"]["total"], 0)
        self.assertEqual(got["linked"]["either"], 0)

    def test_a_share_of_nothing_is_printed_as_a_bare_count(self):
        self.assertEqual(dq_audit._share(0, 0), "0")
        self.assertEqual(dq_audit._share(1, 4), "1 (25.00%)")


if __name__ == "__main__":
    unittest.main()
