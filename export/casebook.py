# -*- coding: utf-8 -*-
"""One row per case: the two readings, the independent evidence, the citations.

    python3 -m export.casebook -v            # count the cases, write nothing
    python3 -m export.casebook --table cases.csv   # ... and write them flat

This module builds the list that :mod:`export.workbook` and
:mod:`export.review_tool` both write out.  It is a library first and a command
second: the command loads the build, assembles the cases and reports how many
there are, which is the cheapest way to find out whether an export will work
before spending a minute writing one.

What a case is
--------------
A linked pair between the Jasenovac Memorial Site list and the 1964 register in
which the two say different things about the death: the register names a place
outside the Jasenovac sites, or it records that the person survived.  That is the
same set :mod:`analysis.adjudicate` counts, and the identification label on each
case comes from that module rather than being computed again here.  If the two
ever disagreed the paper would be quoting one number and the workbook showing
another, and nobody would notice until a reader added the rows up.

What a case is *not*
--------------------
It is not a correction, a rejection, or an error report.  Every text this module
produces is phrased as *what a document states*: "the list places the death at
Jasenovac", "the register names Sisak", "an independent source states the person
survived".  Those are statements about texts.  Which of them describes what
happened to the person is not established by any of them, is not established by
their disagreement, and is not decided anywhere in this repository.

That restraint is not politeness.  These are records of people who were
murdered.  A pipeline that prints "incorrect" beside a name has made a finding
it cannot support out of an artifact of two compilations having been written by
different people from different evidence at different times -- and in this
particular historiography, such findings are made carelessly and used badly.
The vocabulary is therefore fixed in code, in :data:`NEUTRAL_PHRASES` and the
functions below, and not left to whoever writes the next exporter.

Citations
---------
Every side of every case carries three things: the record identifier, which is
what makes the row reproducible against a build; a human citation, which is what
makes it checkable against the source -- an archival signature and a page for a
wartime document, a file, page and column for the register; and, where the
source is published somewhere a browser can reach, an address, built by
:mod:`export.sourcelink` from the acquisition layer's own URLs and opened at the
scan page the entry is printed on.  A row without a citation would be an
assertion, and this package does not make assertions.

The citation and the address answer different questions and neither replaces
the other.  A citation is what goes in a footnote and stays true when a website
is reorganized; an address is what a reader can act on in the ten seconds they
will give it.  Four of the ten sources publish no address for an individual
entry, and for those the address opens the source as a whole and says so -- see
:attr:`export.sourcelink.Link.exact`.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit import campplace, fate as fate_module, keys

from collections import Counter

from analysis import adjudicate, corpus as corpus_module, link_all
from analysis import pairs as pairs_module
from analysis import verifiability
from analysis.link_all import PRINCIPAL_CONFIG
from analysis.paths import Paths

from export import pairbook

from export.sourcelink import Link, link_for

Record = Dict[str, object]

#: The phrases this package is allowed to use for what a document says.  They
#: are collected here, rather than written inline where each is needed, so that
#: the whole vocabulary of the export layer can be read in one place and
#: checked -- by us, by a reviewer, by anyone who suspects the tone drifts.
#: None of them contains "correct", "incorrect", "error", "false", "verified",
#: "refuted" or "rejected", and none should ever be made to.
NEUTRAL_PHRASES = {
    "camp": "names a place among the Jasenovac sites: {place}",
    "elsewhere": "names another place of death: {place}",
    "survived": "records that the person survived",
    "silent": "names no place of death",
    "list_camp": "places the death at {place}",
    "list_camp_unnamed": "places the death at the Jasenovac sites",
    #: Appended when the list's own asterisk marks the value as one its
    #: contributing sources disagreed about.  The list saying so about itself
    #: is evidence, and suppressing it would make the entry look more settled
    #: than its compilers say it is.
    "list_camp_marked": " (the list marks this value as one its sources "
                        "disagree about)",
}

#: The verdict vocabulary both exporters offer.  Every entry describes what the
#: *reader* concluded from the sources, and none of them says that a list is
#: wrong.  "The two records are not the same person" is second because it is
#: the answer that most often turns out to be right and the one a reader is
#: least likely to reach for unprompted.  The first entry means "no answer yet"
#: and is what an untouched case carries.
#:
#: It lives here, with the cases, rather than in either exporter, because two
#: readers working the same build in the spreadsheet and in the browser must
#: record answers that can be put side by side.
#:
#: The two substantive placement verdicts each name their own source and are
#: otherwise word-for-word identical.  That is deliberate and was not so at
#: first: they read "the camp placement" against "the other placement", which
#: names one reading and describes the second only as not being the first.
#: A reader picking from a drop-down reads the option that has a name as the
#: definite one, and a vocabulary that is careful never to say a list is wrong
#: should not put a thumb on the scale by which of the two it bothers to name.
#: :mod:`tests.test_vocabulary` now checks the two for symmetry, because the
#: earlier asymmetry passed every test in that file.
VERDICTS: Tuple[str, ...] = (
    "not yet examined",
    "the two records are not the same person",
    "same person; I find the Jasenovac list's placement better supported",
    "same person; I find the 1964 register's placement better supported",
    "same person; the sources do not settle it",
    "cannot be examined without further archival work",
)

#: The terms the outputs of this package are to be used under, as
#: ``(heading, [paragraph, ...])``.  The workbook writes them to the sheet it
#: opens on and the review tool to a banner that must be dismissed before any
#: name appears.  They are here, in the code, and not in the paper only,
#: because a file like this gets forwarded and the terms have to travel with it.
#:
#: The wording avoids naming a spreadsheet column or an HTML control, because
#: both exporters print it and it has to be true of both.
TERMS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("What this file is", (
        "One entry for every person that two compilations describe "
        "differently: the Jasenovac Memorial Site list of individual victims "
        "places the death at the Jasenovac sites, and the 1964 Yugoslav "
        "register of war victims names another place or records a survival.",
        "Each entry gives both statements, the reference for each, and "
        "whatever an independent source -- a wartime document, an internment "
        "file, a death registration, a lexicon article, a community register "
        "-- says about the same person, with its reference.",
    )),
    ("What this file does not say", (
        "It does not say that either compilation is wrong. It does not say "
        "that a death did not happen, that a person was not in the camp, or "
        "that any figure for the number of victims is too high or too low. "
        "None of those things follows from two documents disagreeing, and "
        "nothing in the pipeline that produced this file computes them.",
        "A difference between two records is, on its own, evidence about how "
        "the records were made. It becomes evidence about a person only after "
        "somebody reads the sources cited beside it.",
    )),
    ("How to use it", (
        "Read the two statements. Follow both references. Read whatever "
        "independent source the case names, if it names one. Then record what "
        "you found as the verdict, and why in the notes beside it.",
        "The verdict is empty in the file as generated and nothing in this "
        "software ever fills it in. The wording offered describes what a "
        "reader concluded from the sources; none of the options is a mark "
        "awarded to one of the lists.",
        "'How securely identified' says how much had to agree, besides the "
        "name, for the two records to be linked at all. Cases labeled 'name "
        "only' are the ones to distrust: in a register of 657,101 people a "
        "shared South-Slavic name is more often a coincidence than a person. "
        "They are included, and labeled, rather than quietly dropped.",
        "What the Jasenovac list's own sources say is that list's 'Source:' "
        "field, split in two. It cites its contributing compilations by "
        "abbreviation, and where they disagree with its headline entry it "
        "prints their readings after an asterisk; those readings are shown "
        "separately from the compilations that are merely cited. "
        "Abbreviations are given as the list prints them, because no "
        "published table expands them. An entry already contested among the "
        "list's own sources is one where a difference with the 1964 register "
        "is least surprising.",
    )),
    ("What it must not be used for", (
        "These are records of people who were murdered. An entry in this file "
        "is not a correction to a victim list and must not be quoted as one, "
        "in aggregate or individually. In particular, the number of entries "
        "in this file is not a number of erroneous entries, and it is not "
        "evidence about the size of the crime.",
        "The compilers of both lists worked from what evidence survived, at "
        "different times and with different purposes, much of it from the "
        "memory of relatives decades after the events. That two such "
        "compilations differ about a place of death is expected, and is a "
        "statement about the documentary record rather than about the people "
        "in it.",
        #: Not everyone in these entries is dead.  The 1964 register recorded
        #: survivors as well as victims, so a case can pair a list entry with
        #: a register entry for somebody who lived, and the youngest of those
        #: were children in 1945 and may be alive now.  A file whose other
        #: subjects are all long dead invites being handled as historical
        #: material with no living interest, and that is the one assumption
        #: this notice exists to remove.  It says what to do rather than only
        #: what not to, because "be careful" is not an instruction.
        "Some of the people named here are not dead. The 1964 register "
        "recorded survivors as well as victims, and the youngest of them were "
        "children at the end of the war. Where an entry concerns a person who "
        "may be living, or a relative of one, the data-protection law of the "
        "reader's jurisdiction applies to it in full and this file grants no "
        "permission that overrides it: do not publish the entry, do not "
        "approach the person on the strength of it, and treat what it says "
        "about them as you would any other unverified statement about a "
        "living person.",
    )),
    ("Provenance", (
        "Generated by the export layer of this repository from a local build. "
        "The code, including everything that produced these entries and the "
        "wording of every phrase in them, is published; the data is not, "
        "because the rights in the underlying lists belong to their compilers "
        "and the people named in them consented to nothing.",
    )),
)

#: Values the ``Camp:`` field takes that name no place.  ``NULL`` is the
#: database's own empty marker and reaches us as text; printed as a place name
#: it would read as though the list named somewhere called Null.
_NOT_A_PLACE = {"", "null", "n/a", "-"}


def _link_fields(link: Optional[Link], here: str = "") -> Dict[str, object]:
    """One address, as the flat keys both exporters read.

    A missing address is empty-ish values rather than absent keys, so that
    every row of every export has the same shape and neither exporter has to
    ask whether the field is there before deciding how to print it.

    ``here`` is the same page in the local viewer :mod:`export.pdfview` writes,
    when there is one.  It is not an alternative to the address: the two are
    printed side by side, because they answer different questions.  The
    publisher's address is the document of record and the only one that will
    still resolve when this folder is gone; the local one opens at the line in
    a second, offline, in any browser.  A reader checking a citation wants the
    first and a reader working through a hundred cases wants the second.
    """
    return {
        "url": link.url if link else "",
        "opens": link.opens if link else "",
        # the same label as a key and its untranslated arguments, so a page
        # can show it in the reader's language (sourcelink.LABELS)
        "lk": link.label_key if link else "",
        "la": dict(link.label_args) if link else {},
        "exact": bool(link and link.exact),
        "here": here,
    }


@dataclass
class Evidence:
    """One independent source's statement about the person in a case."""

    source: str
    record_id: str
    name: str
    #: Which of father's name, birth year and birth place this source stated
    #: and the linkage therefore compared and found to agree.
    corroborating: Tuple[str, ...]
    statement: str
    citation: str
    #: Where this record can be looked at, or ``None`` for a source that
    #: publishes no address at all.
    link: Optional[Link] = None
    #: The same statement before it was put into English, so that the HTML
    #: exports can put it into the reader's language instead.  See
    #: :data:`StatementParts`.  Defaulted rather than required because a caller
    #: constructing an :class:`Evidence` by hand -- the tests do -- should not
    #: have to know about a field only the browser uses.
    statement_parts: StatementParts = ("silent", "", False)
    #: The same page in the local scan viewer, as
    #: :meth:`export.pdfview.Viewers.note` gives it, or empty.  Filled in by
    #: :func:`export.pdfview.attach` after the cases are built, because
    #: whether a page can be shown depends on what the build downloaded and
    #: not on anything the linkage knows.
    here: str = ""
    #: The Jasenovac record cites the document this evidence comes from (a
    #: Miletić volume, or the parcel-office index), so it is shown but is not
    #: an independent check: see analysis.verifiability.cited_by_the_list.
    cited_by_the_list: bool = False

    def to_dict(self) -> Dict[str, object]:
        out = {
            "source": self.source,
            "record_id": self.record_id,
            "name": self.name,
            "corroborating": list(self.corroborating),
            "statement": self.statement,
            "says": list(self.statement_parts),
            "citation": self.citation,
        }
        out.update(_link_fields(self.link, self.here))
        return out


@dataclass
class Case:
    """One linked pair the two lists describe differently."""

    number: int
    #: ``adjudicate.L_THREE`` .. ``adjudicate.L_SHARED``.
    identification: str
    #: Which fields agreed besides the name.
    corroborating: Tuple[str, ...]
    #: Fields that matched only through a reading the Jasenovac list itself
    #: marks as contested between its own contributing sources.
    via_alternative: Tuple[str, ...]

    list_id: str
    list_name: str
    list_father: str
    list_birth_year: str
    list_birth_place: str
    list_statement: str
    #: :data:`StatementParts` for the sentence above, so that the HTML exports
    #: can render it in the reader's language rather than only in English.
    list_statement_parts: StatementParts
    list_citation: str
    #: The two halves of the Jasenovac list's own ``Source:`` field, as
    #: :func:`parse_alternatives` splits it: the readings its contributing
    #: compilations give where they disagree with the headline entry, and the
    #: compilations that are merely cited.  Both are carried, because the first
    #: is the list documenting its own internal disagreements -- dropping it
    #: would make the entry look more settled than its compilers say it is --
    #: and the second is what the entry rests on.
    list_contested: Tuple[str, ...]
    list_contributing: Tuple[str, ...]
    #: Where each side can be looked at.  Kept beside the citation rather than
    #: folded into it: the citation has to survive being printed on paper.
    list_link: Optional[Link]

    register_id: str
    register_name: str
    register_father: str
    register_birth_year: str
    register_birth_place: str
    register_statement: str
    #: As :attr:`list_statement_parts`, for the other side.
    register_statement_parts: StatementParts
    register_citation: str
    register_link: Optional[Link]

    evidence: List[Evidence] = field(default_factory=list)

    #: The two sides' pages in the local scan viewer, or empty.  See
    #: :attr:`Evidence.here`: filled in afterward, by
    #: :func:`export.pdfview.attach`, because it depends on which scans the
    #: build downloaded rather than on the linkage.
    list_here: str = ""
    register_here: str = ""

    #: Which of :data:`export.pairbook.RELATIONS` holds between the two death
    #: places, taken from :func:`export.pairbook.relation` rather than decided
    #: again here.  Every case in this module is one of the two
    #: :data:`export.pairbook.DIFFERING` relations by construction -- that is
    #: what opens a case -- so the value says *which* of the two, which is the
    #: one thing the pair of statement columns does not make scannable in a
    #: table.  Carried so that the table view and the pair workbooks cannot
    #: come to classify the same pair differently.
    relation: str = ""

    #: Each field only one of the two records states, and which record --
    #: :func:`export.pairbook.one_sided_parts`, so the review tool names the
    #: silent side in the words the pair page uses.
    one_sided: Tuple[Tuple[str, str], ...] = ()
    #: The strictest blank rule the pair survives
    #: (:func:`export.pairbook.blank_rule`).
    blank_rule: str = ""

    @property
    def independent_sources(self) -> Tuple[str, ...]:
        return tuple(sorted({e.source for e in self.evidence}))

    def to_dict(self) -> Dict[str, object]:
        """A plain dict, for the review tool's embedded data."""
        return {
            "number": self.number,
            "identification": self.identification,
            "identification_text": adjudicate.LABEL_TEXT[self.identification],
            "corroborating": list(self.corroborating),
            "via_alternative": list(self.via_alternative),
            "relation": self.relation,
            "one_sided": [list(part) for part in self.one_sided],
            "blank_rule": self.blank_rule,
            "list": {
                "record_id": self.list_id, "name": self.list_name,
                "father": self.list_father, "birth_year": self.list_birth_year,
                "birth_place": self.list_birth_place,
                "statement": self.list_statement,
                "says": list(self.list_statement_parts),
                "citation": self.list_citation,
                "contested": list(self.list_contested),
                "contributing": list(self.list_contributing),
                **_link_fields(self.list_link, self.list_here),
            },
            "register": {
                "record_id": self.register_id, "name": self.register_name,
                "father": self.register_father,
                "birth_year": self.register_birth_year,
                "birth_place": self.register_birth_place,
                "statement": self.register_statement,
                "says": list(self.register_statement_parts),
                "citation": self.register_citation,
                **_link_fields(self.register_link, self.register_here),
            },
            "evidence": [e.to_dict() for e in self.evidence],
        }


# ------------------------------------------------------------- what it says

#: What a record says about a death, before it is put into words: the key of
#: the phrase in :data:`NEUTRAL_PHRASES`, the place name if that phrase names
#: one, and whether the list's own asterisk applies.
#:
#: Kept apart from the sentence because the sentence has four translations
#: (:mod:`export.i18n`) and the fact does not.  A page that offered the reading
#: in Croatian would otherwise have to translate an English sentence it had
#: already built, which means either shipping four sentences per record --
#: on a hundred thousand records -- or parsing its own output back into the
#: fact.  The place name inside is never translated and is carried through
#: exactly as the source prints it.
StatementParts = Tuple[str, str, bool]


def format_statement(parts: StatementParts,
                     phrases: Optional[Dict[str, str]] = None) -> str:
    """One :data:`StatementParts` as a sentence, in a given vocabulary.

    ``phrases`` defaults to the English :data:`NEUTRAL_PHRASES`, which is the
    authoritative wording and the one every non-HTML output uses.
    """
    key, place, marked = parts
    words = NEUTRAL_PHRASES if phrases is None else phrases
    text = words[key].format(place=place) if "{place}" in words[key] \
        else words[key]
    if marked:
        text += words["list_camp_marked"]
    return text


def death_statement_parts(rec: Record) -> StatementParts:
    """What one record states about a death.

    The place is consulted before the fate for the same reason as in
    :func:`analysis.verifiability.external_verdict`: naming a place is the
    stronger statement, and a record that names one has said where and not
    merely that.
    """
    place = str(rec.get("death_place", "")).strip()
    classified = campplace.classify_place(place)
    if classified == "camp":
        return ("camp", place, False)
    if classified == "elsewhere":
        return ("elsewhere", place, False)
    if fate_module.record_fate(rec) == fate_module.SURVIVED:
        return ("survived", "", False)
    return ("silent", "", False)


def list_statement_parts(jms_rec: Record) -> StatementParts:
    """What the Jasenovac list states, which is always a camp placement.

    Every record in that list is a record of a death at the Jasenovac sites -- that
    is what the list is -- so the informative part is which of the two camps it
    names.  The two are never merged here, because they are two places and the
    study counts them separately throughout.
    """
    raw = str(jms_rec.get("extra", {}).get("camp", "")).strip()  # type: ignore[union-attr]
    marked = "*" in raw
    # ``death_place`` is the same field already stripped of the asterisk and
    # folded out of the list's all-capitals presentation, which is the form the
    # rest of the study prints.  The raw value is consulted only for the mark.
    place = str(jms_rec.get("death_place", "")).strip()
    if not place or place.lower() in _NOT_A_PLACE:
        return ("list_camp_unnamed", "", False)
    return ("list_camp", place, marked)


def statement_about_death(rec: Record) -> str:
    """:func:`death_statement_parts`, in the authoritative English."""
    return format_statement(death_statement_parts(rec))


def list_statement(jms_rec: Record) -> str:
    """:func:`list_statement_parts`, in the authoritative English."""
    return format_statement(list_statement_parts(jms_rec))


# -------------------------------------------------------------- citations

def citation(rec: Record) -> str:
    """A human-readable reference to the document a record came from.

    One function rather than a per-source method, because what a reader needs
    is one column they can act on and not seven differently shaped ones.  The
    identifier is always carried separately: this is the citation a person
    follows, ``record_id`` is the one a program follows.
    """
    source = str(rec.get("source", ""))
    extra: Dict[str, object] = rec.get("extra", {}) or {}     # type: ignore[assignment]
    link = str(rec.get("link", "")).strip()

    def part(*bits: str) -> str:
        return ", ".join(b for b in bits if b)

    if source == "jms":
        # The list publishes a page per person and that page's address is the
        # citation.  When the build has no address -- the URL is the redirect
        # target rather than anything printed on the page, so a build whose
        # pages came from elsewhere will not have it -- the fallback is the
        # keys the published list is searchable by, which is how a reader finds
        # the entry in the absence of a link.  The owning institution is not
        # printed: it is the Memorial Site on all 83,837 records, so naming it
        # per row would only repeat the first half of the citation.
        if link:
            return part("Jasenovac Memorial Site, list of individual victims",
                        link)
        father = father_shown(rec)
        return part("Jasenovac Memorial Site, list of individual victims",
                    f"search: {_name(rec)}",
                    f"father {father}" if father else "",
                    f"born {rec.get('birth_year', '')}"
                    if rec.get("birth_year") else "")

    if source == "mg64":
        # The register is cited positionally, because that is how it can be
        # found again in the scanned original.
        return part("1964 register of war victims",
                    f"file {extra.get('file', '')}".strip(),
                    f"p. {extra.get('page', '')}".strip(),
                    f"col. {extra.get('column', '')}".strip(),
                    f"entry {extra.get('id_number', '')}".strip())

    if source == "miletic":
        # A wartime document reproduced in an edition: the edition locates it,
        # the archival signature identifies the document itself.  Both are
        # given, because the second is what lets a reader go past the edition.
        # The signature is printed as the edition prints it and is not prefixed
        # with an archive name here.  It already carries one -- the footnote it
        # was captured from opens with it, and the capture starts there -- and
        # the archive is not always the same one: 2,532 of these records cite
        # Arhiv VII, 667 the Jevrejski istorijski muzej in Belgrade. Prefixing
        # them all with "Arhiv VII" printed the name twice on the first group
        # and attributed the second group to an archive that does not hold it.
        return part(f"Mileti\u0107, Dokumenta {extra.get('volume', '')}".strip(),
                    f"doc. {extra.get('document_number', '')}".strip(),
                    f"p. {extra.get('printed_page', '')}".strip(),
                    str(extra.get("archival_signature", "")).strip())

    if source == "romano":
        return part("Romano, Jevreji Jugoslavije 1941\u20131945",
                    f"entry {rec.get('record_id', '')}")

    if source == "cendo":
        return part("CENDO / \u0160vob, register of the Jewish communities",
                    str(extra.get("community", "")).strip())

    if source == "pizzuti":
        # Pizzuti's database cites the Italian files each entry rests on; that
        # string is the real citation and is passed through as the source
        # gives it.
        return part("Pizzuti, foreign Jews interned in Italy",
                    str(extra.get("sources", "")).strip(),
                    f"entry {rec.get('record_id', '')}")

    if source == "auschwitz":
        return part("Auschwitz death certificates (Sterbeb\u00fccher) 1942\u20131943",
                    f"entry {rec.get('record_id', '')}")

    from sources import booklists
    if source in booklists.BOOKS:
        from acquire.booklists.registry import BOOKS as BOOKLISTS
        book = BOOKLISTS[source]
        return part(f"{book.author}, {book.title} ({book.year})",
                    f"list {extra.get('list', '')}".strip(),
                    str(extra.get("village", "")).strip(),
                    f"page {extra.get('page', '')}".strip() if extra.get("page") else "")

    if source in ("hbl", "zbl"):
        return part(str(extra.get("lexicon", "")).strip(),
                    f"article {extra.get('headword', '')}".strip(),
                    f"page {extra.get('page', '')}".strip())

    return str(rec.get("record_id", ""))


# ------------------------------------------------- the list's own conflicts

#: One entry of the Jasenovac list's ``Source:`` field:
#: ``ABBREV``, ``ABBREV=NUMBER``, ``ABBREV*READINGS`` or
#: ``ABBREV*READINGS=NUMBER`` -- where ``ABBREV`` is the list's abbreviation for
#: a contributing compilation, ``NUMBER`` that compilation's own entry number,
#: and ``READINGS`` the values it gives where they differ from the headline
#: entry.  The asterisk is the list's documented conflict mark: "The asterisk *
#: indicates there are conflicting reports from different sources."
_SOURCE_ENTRY = re.compile(
    r"^(?P<abbrev>[^*=]+?)"
    r"(?:\*(?P<readings>[^=]*))?"
    r"(?:=(?P<number>[^=*]*))?$")


def parse_alternatives(alt_text: str) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
    """Split the list's ``Source:`` field into contested readings and the rest.

    Returns ``(contested, contributing)``.  ``contested`` holds one readable
    line per compilation that gives a *different* value for something; that is
    the Jasenovac list documenting a disagreement among its own sources, and it
    is the single most useful thing on the row for a reader deciding whether a
    difference with the 1964 register is news.  ``contributing`` holds the
    compilations that are merely cited, with their entry numbers.

    Abbreviations are passed through as the list prints them.  Expanding them
    would need a table mapping all 169 of the list's source abbreviations to
    titles, and no such table is published with the list; inventing one would
    put a citation in this file that the list does not make.

    About one entry in a thousand does not fit the notation -- a compilation
    whose own entry number contains ``=``, a doubled asterisk.  Those are
    passed through verbatim rather than guessed at, and they are put on the
    contested side, because every ragged form observed carries readings.
    """
    contested: List[str] = []
    contributing: List[str] = []
    for chunk in alt_text.split(";"):
        entry = chunk.strip()
        if not entry:
            continue
        found = _SOURCE_ENTRY.match(entry)
        if not found:
            contested.append(entry)
            continue
        abbrev = found.group("abbrev").strip()
        readings = (found.group("readings") or "").strip().strip("*")
        number = (found.group("number") or "").strip()
        cited = f"{abbrev} (no. {number})" if number else abbrev
        if readings:
            spaced = ", ".join(v.strip() for v in readings.split(",") if v.strip())
            contested.append(f"{cited} reads: {spaced}")
        else:
            contributing.append(cited)
    return tuple(contested), tuple(contributing)


#: How the 1964 register writes "father not recorded".  Of its 657,101 entries
#: this pattern matches 52,139, and the whole of the tail is accounted for:
#: ``Nn`` 51,524, ``N.`` 322, ``N`` 291, ``N.n`` 1, ``Nn.`` 1.  Both figures
#: are given because the headline spelling and the pattern's reach are
#: different numbers and the difference -- 615 entries -- is exactly the rarer
#: spellings the pattern exists to catch.  It is an absence, not a name.
_UNRECORDED_FATHER = re.compile(r"^n\.?\s*n?\.?$", re.IGNORECASE)


def father_shown(rec: Record) -> str:
    """The father's name as it should be *displayed* for one record.

    An abbreviation for "not recorded" is shown as nothing, because a reader
    who sees "father Nn" in a column headed "father" reads it as a name, and
    then reads the two sides of a case as disagreeing about the father when in
    fact one of them says nothing about him.

    This is a display rule and touches no comparison.  The linkage never forms
    a pair on it either: the Jasenovac list writes an unrecorded father as an
    empty field and no record of it folds to the register's marker, so "both
    fathers unknown" cannot become "the fathers agree".
    """
    value = str(rec.get("father_name", "")).strip()
    return "" if _UNRECORDED_FATHER.match(value) else value


def _name(rec: Record) -> str:
    from linkkit.records import full_name
    return full_name(rec)


# ----------------------------------------------------------------- building

def build_linkage(name: str,
                  paths: Optional[Paths] = None,
                  corpus: Optional[corpus_module.Corpus] = None,
                  verbose: bool = False,
                  keep=None) -> List[Case]:
    """The cases of any one linkage, for the sixteen that are not the principal.

    :func:`build` is the principal linkage and only the principal linkage: it
    asks :func:`analysis.adjudicate.difference_kind`, which is written on the
    Jasenovac list being a register of deaths at the Jasenovac sites by
    construction and the other side being the 1964 register.  Neither half of
    that holds for ``znaci`` against ``mg64``, so the test does not generalize
    and is not stretched to.

    What does generalize is :func:`export.pairbook.relation`, which is
    symmetric, is written on :mod:`linkkit.campplace` and nothing else, and is
    already computed on every row of every pair workbook.  Its two
    :data:`export.pairbook.DIFFERING` values are the same reading
    ``adjudicate`` opens a case on -- measured, not assumed: over the
    principal linkage this function's test selects exactly the 1,800 pairs
    ``build`` does, so the two views of that linkage cannot diverge.

    **No independent-evidence block.**  "Independent" in this study means
    independent *of the two principal lists* -- that is what
    :func:`analysis.verifiability.coverage_index` builds and what the
    checkable share reports.  For a pair like ``cendo`` against ``mg64`` a
    third source reaching the ``cendo`` side is not independent in that sense
    and may be one of the compilations ``cendo`` itself drew on.  Printing it
    under the same word would assert a relation this study has not
    established, so the sixteen carry the two records, their citations and
    their addresses, and the page says that no third-source check is offered.
    """
    paths = paths or Paths()
    corpus = corpus or corpus_module.Corpus(paths, verbose=verbose)
    linkage = {link.name: link for link in link_all.linkages()}.get(name)
    if linkage is None:
        raise SystemExit(f"no linkage named {name}")

    left_records = corpus.get(linkage.left)
    right_records = corpus.get(linkage.right)
    pairset = pairs_module.load(paths, linkage.left, linkage.right)

    # The same two frequency tables the principal linkage uses, under this
    # linkage's own configuration rather than the principal one's, so that
    # "the name occurs once in each list" means what the linkage that formed
    # the pair meant by it.
    left_freq = Counter(keys.name_key(r, linkage.config) for r in left_records)
    right_freq = Counter(keys.name_key(r, linkage.config) for r in right_records)

    cases: List[Case] = []
    for left_rec, right_rec, row in pairset.resolve(left_records, right_records):
        relation = pairbook.relation(left_rec, right_rec)
        # ``keep(left, right, relation)``: which pairs become cases.  The
        # default is the differing pairs; the labeled sample passes its own.
        if keep is None:
            if relation not in pairbook.DIFFERING:
                continue
        elif not keep(left_rec, right_rec, relation):
            continue
        fields = keys.compared_fields(left_rec, right_rec, linkage.config)
        name_key = keys.name_key(left_rec, linkage.config)
        unique = (left_freq.get(name_key, 0) <= 1
                  and right_freq.get(name_key, 0) <= 1)
        left_says = death_statement_parts(left_rec)
        right_says = death_statement_parts(right_rec)
        one_sided, rule = pairbook.blanks(left_rec, right_rec, linkage.config)
        cases.append(Case(
            one_sided=one_sided, blank_rule=rule,
            number=0,
            identification=adjudicate.label_for(fields, unique),
            corroborating=fields,
            via_alternative=tuple(row.via_alternative),
            relation=relation,
            list_id=str(left_rec["record_id"]),
            list_name=_name(left_rec),
            list_father=father_shown(left_rec),
            list_birth_year=str(left_rec.get("birth_year", "")),
            list_birth_place=str(left_rec.get("birth_place", "")),
            list_statement=format_statement(left_says),
            list_statement_parts=left_says,
            list_citation=citation(left_rec),
            list_contested=(),
            list_contributing=(),
            list_link=link_for(left_rec),
            register_id=str(right_rec["record_id"]),
            register_name=_name(right_rec),
            register_father=father_shown(right_rec),
            register_birth_year=str(right_rec.get("birth_year", "")),
            register_birth_place=str(right_rec.get("birth_place", "")),
            register_statement=format_statement(right_says),
            register_statement_parts=right_says,
            register_citation=citation(right_rec),
            register_link=link_for(right_rec),
            evidence=[]))

    # The same sort key :func:`build` uses -- how securely identified, then by
    # identifier -- so the sixteen pages walk their cases in the order the
    # principal page walks its own, and never in an order that would imply
    # which of these people matters more.
    cases.sort(key=lambda c: (adjudicate.LABEL_ORDER.index(c.identification),
                              c.list_id, c.register_id))
    for position, case in enumerate(cases, start=1):
        case.number = position
    if verbose:
        print(f"{name}: {len(cases):,} cases", file=sys.stderr)
    return cases


def build(paths: Optional[Paths] = None, corpus: Optional[corpus_module.Corpus] = None,
          verbose: bool = False, select=None) -> List[Case]:
    """Every case in the build, in a fixed order.

    ``select(jms_rec, register_rec, evidence)`` chooses the pairs; the default,
    ``None``, is the differing pairs, exactly as before it existed.  The
    checked-pairs workbook (:mod:`export.checked`) passes its own.

    Sorted by how securely the person is identified and then by record
    identifier.  Not by anything that could be read as importance: the export
    layer is in no position to decide which of these people matters more, and
    an order that implied it had would be making a claim in the sort key.
    """
    paths = paths or Paths()
    corpus = corpus or corpus_module.Corpus(paths, verbose=verbose)

    def log(message: str):
        if verbose:
            print(message, file=sys.stderr)

    jms_records = corpus.jms()
    register = corpus.mg64()
    pairset = pairs_module.load(paths, "jms", "mg64")
    resolved = list(pairset.resolve(jms_records, register))
    log(f"principal linkage: {len(resolved):,} pairs")

    # The same two frequency tables adjudicate uses, so that "the name occurs
    # once in each list" means the same thing in the workbook as in the report.
    jms_freq = adjudicate.name_frequencies(jms_records)
    register_freq = adjudicate.name_frequencies(register)

    coverage = {
        source: {
            "jms": verifiability.coverage_index(paths, corpus, source, "jms"),
            "mg64": verifiability.coverage_index(paths, corpus, source, "mg64"),
        }
        for source in corpus_module.CROSSREF_SOURCES
    }
    log("independent sources indexed")

    cases: List[Case] = []
    for jms_rec, register_rec, row in resolved:
        if select is None and adjudicate.difference_kind(register_rec) is None:
            continue
        jms_id = str(jms_rec["record_id"])
        register_id = str(register_rec["record_id"])
        fields = keys.compared_fields(jms_rec, register_rec, PRINCIPAL_CONFIG)
        name_key = keys.name_key(jms_rec, PRINCIPAL_CONFIG)
        unique = (jms_freq.get(name_key, 0) <= 1
                  and register_freq.get(name_key, 0) <= 1)

        # One entry per independent *record*, not per link.  A source that
        # links to both sides of the pair -- which is the strongest kind of
        # independent evidence there is, and therefore common among the cases
        # worth reading -- is reached twice here, once from each side.  Listing
        # it twice would show a reader the same document as two witnesses and
        # would double the "independent records" count on the row.  Where the
        # two links corroborate on different fields the richer one is kept,
        # because that is what the record actually stated.
        by_record: Dict[Tuple[str, str], Evidence] = {}
        for source, sides in coverage.items():
            hits = sides["jms"].get(jms_id, []) + sides["mg64"].get(register_id, [])
            for rec, corroborating, _alt in hits:
                key = (source, str(rec["record_id"]))
                seen = by_record.get(key)
                if seen is not None and len(seen.corroborating) >= len(corroborating):
                    continue
                says = death_statement_parts(rec)
                by_record[key] = Evidence(
                    source=source, record_id=str(rec["record_id"]),
                    name=_name(rec), corroborating=corroborating,
                    statement=format_statement(says), citation=citation(rec),
                    link=link_for(rec), statement_parts=says,
                    cited_by_the_list=verifiability.cited_by_the_list(
                        source, rec, jms_rec))
        evidence: List[Evidence] = list(by_record.values())
        # Sources in their canonical order, then by identifier, so two runs
        # produce the same row and a diff of two exports is readable.
        evidence.sort(key=lambda e: (corpus_module.CROSSREF_SOURCES.index(e.source),
                                     e.record_id))
        if select is not None and not select(jms_rec, register_rec, evidence):
            continue
        contested, contributing = parse_alternatives(
            str(jms_rec.get("alt_text", "")))
        list_says = list_statement_parts(jms_rec)
        register_says = death_statement_parts(register_rec)
        one_sided, rule = pairbook.blanks(jms_rec, register_rec,
                                          PRINCIPAL_CONFIG)

        cases.append(Case(
            one_sided=one_sided, blank_rule=rule,
            number=0,                       # assigned after sorting
            identification=adjudicate.label_for(fields, unique),
            corroborating=fields,
            via_alternative=tuple(row.via_alternative),
            list_id=jms_id,
            list_name=_name(jms_rec),
            list_father=father_shown(jms_rec),
            list_birth_year=str(jms_rec.get("birth_year", "")),
            list_birth_place=str(jms_rec.get("birth_place", "")),
            relation=pairbook.relation(jms_rec, register_rec),
            list_statement=format_statement(list_says),
            list_statement_parts=list_says,
            list_citation=citation(jms_rec),
            list_contested=contested,
            list_contributing=contributing,
            list_link=link_for(jms_rec),
            register_id=register_id,
            register_name=_name(register_rec),
            register_father=father_shown(register_rec),
            register_birth_year=str(register_rec.get("birth_year", "")),
            register_birth_place=str(register_rec.get("birth_place", "")),
            register_statement=format_statement(register_says),
            register_statement_parts=register_says,
            register_citation=citation(register_rec),
            register_link=link_for(register_rec),
            evidence=evidence,
        ))

    cases.sort(key=lambda c: (adjudicate.LABEL_ORDER.index(c.identification),
                              c.list_id))
    for position, case in enumerate(cases, start=1):
        case.number = position
    log(f"{len(cases):,} cases")
    return cases


def filtered(cases: Sequence[Case], secure_only: bool = False,
             with_independent_only: bool = False) -> List[Case]:
    """The cases a caller asked for.

    Both filters narrow toward the better-identified cases, and both are off
    by default.  A worklist that silently dropped the weak identifications
    would leave a reader with a file that looked stronger than the study is;
    the weak ones are labeled as weak and shipped, and whether to work on them
    is the reader's decision, taken with the label in front of them.
    """
    out = list(cases)
    if secure_only:
        out = [c for c in out if c.identification in adjudicate.SECURE_LABELS]
    if with_independent_only:
        out = [c for c in out if c.evidence]
    return out


# ------------------------------------------------- the cases as a flat table

#: The columns :func:`write_delimited` writes, in order.  One row per case and
#: one value per cell: the nested parts of a :class:`Case` -- the statement
#: parts, the evidence, the links -- are flattened or dropped rather than
#: encoded, because a file whose cells hold JSON is not a table and the two
#: HTML exports already carry the structure for a reader who wants it.
#:
#: THE VERDICT COLUMN IS DELIBERATELY LAST AND DELIBERATELY EMPTY.  It is the
#: same abstention the workbook makes: this package prints what each source
#: says and never which one is right, and the column exists for a reader to
#: fill in after consulting the two citations beside it.
DELIMITED_COLUMNS = (
    "number",
    "identification",
    "corroborating",
    "via_alternative",
    "list_id", "list_name", "list_father", "list_birth_year",
    "list_birth_place", "list_says", "list_citation", "list_url",
    "register_id", "register_name", "register_father", "register_birth_year",
    "register_birth_place", "register_says", "register_citation",
    "register_url",
    "independent_sources", "independent_beyond_the_name",
    "verdict",
)


def _delimited_row(case: Case) -> Dict[str, object]:
    """One case as one flat dict, keyed by :data:`DELIMITED_COLUMNS`."""
    return {
        "number": case.number,
        "identification": adjudicate.LABEL_TEXT[case.identification],
        "corroborating": " ".join(case.corroborating),
        "via_alternative": " ".join(case.via_alternative),
        "list_id": case.list_id,
        "list_name": case.list_name,
        "list_father": case.list_father,
        "list_birth_year": case.list_birth_year,
        "list_birth_place": case.list_birth_place,
        "list_says": case.list_statement,
        "list_citation": case.list_citation,
        "list_url": case.list_link.url if case.list_link else "",
        "register_id": case.register_id,
        "register_name": case.register_name,
        "register_father": case.register_father,
        "register_birth_year": case.register_birth_year,
        "register_birth_place": case.register_birth_place,
        "register_says": case.register_statement,
        "register_citation": case.register_citation,
        "register_url": case.register_link.url if case.register_link else "",
        "independent_sources": " ".join(case.independent_sources),
        # The same split analysis.adjudicate makes: a source that names the
        # person on the bare name is weaker evidence than one that names them
        # with a birth year attached, and one column collapsing the two would
        # not reconcile with the report.
        "independent_beyond_the_name":
            "yes" if any(e.corroborating and not e.cited_by_the_list for e in case.evidence) else "",
        "verdict": "",
    }


def write_delimited(cases: Sequence[Case], path: str) -> int:
    """Write the cases to ``path`` as a delimited table.  Returns the rows.

    The delimiter follows the extension -- ``.tsv`` is tab-separated, anything
    else comma-separated -- because the two are wanted by different readers and
    neither is worth a second flag.  ``utf-8-sig`` and CRLF are the encoding
    and line ending a spreadsheet program opens without being asked twice; the
    names in these files carry diacritics, and a file that renders them wrongly
    on the first double-click will be worked from anyway.
    """
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    delimiter = "\t" if path.lower().endswith(".tsv") else ","
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(DELIMITED_COLUMNS),
                                delimiter=delimiter)
        writer.writeheader()
        for case in cases:
            writer.writerow(_delimited_row(case))
    return len(cases)


def published_case_count(paths: Paths) -> Optional[int]:
    """How many differing pairs ``analysis.adjudicate`` last published.

    Read so that the command can print it beside its own count.  The two are
    the same quantity computed twice from the same build, and they should never
    differ; if they do, one of the two is stale, and a reader finds that out on
    the spot rather than at the next full verification of the paper.

    ``None`` when the file is absent, which is the ordinary state of a build on
    which ``analysis.run_all`` has not been run.  That is not an error here --
    this command reads the linkage, not the analyses -- so it is reported as
    "not run" and nothing is compared.
    """
    path = os.path.join(paths.analysis, "adjudicate_stats.json")
    try:
        with open(path, "r", encoding="utf8") as fh:
            stats = json.load(fh)
    except (OSError, ValueError):
        return None
    value = stats.get("differing_pairs", {}).get("pairs_where_the_two_lists_differ")
    return value if isinstance(value, int) else None


def add_arguments(ap: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """The arguments both exporters share, so that they cannot drift apart."""
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root holding the linkage "
                         "(default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--secure-only", action="store_true",
                    help="Only cases resting on at least two corroborating "
                         "fields besides the name.")
    ap.add_argument("--with-independent-only", action="store_true",
                    help="Only cases an independent source also names.")
    ap.add_argument("--limit", type=int, default=0, metavar="N",
                    help="Write at most N cases, in the order described in "
                         "export.casebook (identification, then identifier).")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="Report progress on standard error.")
    return ap


def add_table_argument(ap: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """The one argument only this command takes.

    Kept out of :func:`add_arguments` because that function's contract is the
    arguments the exporters SHARE, and the workbook and the review tool have
    their own output paths already.
    """
    ap.add_argument("--table", default=None, metavar="PATH",
                    help="Also write the cases to PATH as a delimited table. "
                         "A .tsv extension gives tab-separated, anything else "
                         "comma-separated.")
    return ap


def from_arguments(args: argparse.Namespace) -> List[Case]:
    """Build and filter the cases according to the shared arguments."""
    cases = build(Paths(getattr(args, "build", None)),
                  verbose=bool(getattr(args, "verbose", False)))
    cases = filtered(cases,
                     secure_only=bool(getattr(args, "secure_only", False)),
                     with_independent_only=bool(
                         getattr(args, "with_independent_only", False)))
    limit = int(getattr(args, "limit", 0) or 0)
    return cases[:limit] if limit > 0 else cases


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(ap)
    add_table_argument(ap)
    args = ap.parse_args(argv)

    cases = from_arguments(args)
    print(f"{len(cases):,} cases")
    by_label: Dict[str, int] = {}
    for case in cases:
        by_label[case.identification] = by_label.get(case.identification, 0) + 1
    for label in adjudicate.LABEL_ORDER:
        print(f"  {adjudicate.LABEL_TEXT[label]:<48} {by_label.get(label, 0):>6,}")
    # Split the same two ways analysis.adjudicate splits it.  A case an
    # independent source names on the bare name is not the same evidence as
    # one it names with a birth year attached, and a single combined count
    # here would not reconcile with the report.
    beyond = sum(1 for c in cases if any(e.corroborating and not e.cited_by_the_list for e in c.evidence))
    name_only = sum(1 for c in cases
                    if c.evidence and not any(e.corroborating and not e.cited_by_the_list for e in c.evidence))
    print(f"  {'independent source, beyond the name':<48} {beyond:>6,}")
    print(f"  {'independent source, name only':<48} {name_only:>6,}")

    # The drift check.  Printed on every run, not only when it disagrees,
    # because a check nobody sees pass is a check nobody trusts.  Suppressed
    # when a filter is in force: a filtered count is meant to be smaller and
    # comparing it with the published total would report a difference on every
    # run and teach the reader to ignore the line.
    paths = Paths(getattr(args, "build", None))
    published = published_case_count(paths)
    filters_in_force = bool(getattr(args, "secure_only", False)
                            or getattr(args, "with_independent_only", False)
                            or int(getattr(args, "limit", 0) or 0) > 0)
    if filters_in_force:
        print("analysis.adjudicate: not compared, a filter is in force")
    elif published is None:
        print("analysis.adjudicate: not run on this build, nothing to compare")
    elif published == len(cases):
        print(f"analysis.adjudicate agrees: {published:,} differing pairs")
    else:
        print(f"MISMATCH: analysis.adjudicate published {published:,} "
              f"differing pairs, this build assembles {len(cases):,}. "
              "One of the two is stale; re-run python3 -m analysis.run_all.")

    table = getattr(args, "table", None)
    if table:
        rows = write_delimited(cases, table)
        print(f"wrote {rows:,} rows to {table}")
    else:
        print("nothing written: this command counts, "
              "export.workbook and export.review_tool write; "
              "--table PATH writes the cases as a delimited table")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
