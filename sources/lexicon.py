# -*- coding: utf-8 -*-
"""Biographical lexicons: the Croatian and the Jewish biographical lexicon.

What these sources are
----------------------
Scholarly reference works with signed, edited, individually sourced entries:
the *Hrvatski biografski leksikon* of the Miroslav Krleža Institute of
Lexicography, and the *Židovski biografski leksikon* of the same institute.
Each entry opens with the subject's name followed by a parenthesis giving place
and year of birth and, where known, of death.

Why they are used here
----------------------
Not as a further list of victims -- they are nothing of the kind -- but as an
*independent check*.  A lexicon entry is written by a named specialist, is
edited, and cites its evidence; where a lexicon and a victim list name the same
person, the lexicon's dates and places are an outside reading of that person's
data that was arrived at by a different route.  These are among the very few
records in this study against which a victim-list entry can be checked at all,
which is why they carry so much weight in
``analysis/verifiability.py``.

Their coverage is small and it is emphatically not a random sample: a lexicon
contains people who were notable, which correlates with having been documented.
That is precisely the property the "Jasenovac pattern" is about, and it is
stated in the paper rather than worked around: the fraction of the linkage
that can be checked against sources like these is a *measurement of how much of
it is checkable*, not a sample from which the rest can be inferred.

Parsing
-------
The entries are extracted from the published HTML by locating the headword and
the first following parenthesis that contains a four-digit year.  This is
crude and it is meant to be: anything cleverer would start guessing at the
lexicographers' conventions.  Entries whose headword or dates cannot be read
this way are skipped and counted, and the count is reported, so that the reach
of the check is never overstated by silently dropping what did not parse.
"""

from __future__ import annotations

import html
import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from linkkit import records

#: The lexicons mark the surname by setting it in capitals and leave the given
#: names in ordinary case.  This is the only structural signal in the headword,
#: and it is what lets the two parts be told apart without a name dictionary.
_TAGS = re.compile(r"<[^>]+>")
_YEAR = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")
_PARENS = re.compile(r"\(([^)]*)\)")
#: en dash, em dash, their HTML entities, and a plain hyphen: the separator
#: between the birth and the death parenthesis is written all five ways.
_DASHES = ("&mdash;", "&ndash;", "\u2014", "\u2013", "-")


@dataclass(frozen=True)
class LexiconSpec:
    """How to find the headword in one lexicon's HTML."""

    source: str
    title: str
    #: Regex whose match ends just before the headword text.
    headword: "re.Pattern"
    #: Regex matching the headword text itself, group 1.
    headword_text: Optional["re.Pattern"] = None
    #: Whether alternative name forms are given in a parenthesis inside the
    #: headword (the Jewish lexicon does this for Hebrew and germanized forms).
    parse_alternate_names: bool = False
    #: Whether alternative name forms are instead given in a parenthesis
    #: *following* the headword, where they sit in the same position as the
    #: biographical parenthesis and must not be mistaken for it.  The Croatian
    #: lexicon writes ``ACKERMANN, Hans Ludwig (Ackherman, Ackhermann), stolar
    #: i kipar (Heidelberg, ... -- Graz, 1640)``; where an entry has no dates at
    #: all, as family and clan entries usually do not, the variants are the only
    #: parenthesis there is and reading it as biographical would put a spelling
    #: of the surname into the place of birth.
    variants_follow_headword: bool = False


HBL = LexiconSpec(
    source="hbl",
    title="Hrvatski biografski leksikon",
    headword=re.compile(r"<div\s[^>]*class=[\"']tekst[\"'][^>]*>"),
    headword_text=re.compile(r"<span\s[^>]*class=[\"']natuknica[\"'][^>]*>(.*?)</span>", re.S),
    variants_follow_headword=True,
)

ZBL = LexiconSpec(
    source="zbl",
    title="Židovski biografski leksikon",
    headword=re.compile(r"<p class=\"Normal\"><span class=\"Bold\">"),
    headword_text=re.compile(r"(.*?)</span>", re.S),
    parse_alternate_names=True,
)


def _plain(fragment: str) -> str:
    return html.unescape(_TAGS.sub("", fragment)).strip()


def _split_headword(text: str) -> Tuple[str, str]:
    """Return (given names, surname) from a lexicon headword.

    The surname is the capitalized run.  Where the convention is not followed
    the whole headword becomes the given name and the surname is empty, which
    the caller can detect and count rather than being handed a silent guess.
    """
    words = text.replace("-", " ").replace(",", " ").split()
    given = [w for w in words if not w.isupper()]
    surname = [w for w in words if w.isupper()]
    return " ".join(given), " ".join(surname)


#: A sentence boundary: a full stop, white space, and a capital letter.  The
#: capital is required because Croatian abbreviates heavily in exactly the
#: position this has to scan -- ``XVI st.``, ``prva pol.``, ``13. X 1640`` --
#: and a bare full stop would end the opening statement in the middle of a
#: date.  A following capital is what distinguishes ``st. Prema`` (a new
#: sentence) from ``st. —`` (a century inside a life-span).
_SENTENCE_END = re.compile(r"\.\s+(?=[^\W\da-z_])", re.UNICODE)


def _opening_statement(fragment: str) -> str:
    """The entry's opening statement: everything before the article begins.

    Both lexicons open an entry the same way::

        HEADWORD (name variants), occupation (Place, date -- Place, date).
        Then the article begins.

    so the biographical parenthesis is the *last* parenthesis of the opening
    statement, and everything after the statement is prose that happens to
    contain parentheses of its own -- spans of office, citations, publication
    dates, an aside about somebody's nephew.

    The statement ends at the first sentence boundary that falls **outside**
    any parenthesis.  Both halves of that are necessary.  Scanning for a
    boundary at all is what stops an entry with no dates -- and there are many,
    because family and clan entries have none -- from reaching into the body of
    the article and taking a year out of it.  Requiring the boundary to be
    outside a parenthesis is what stops ``(Heidelberg, posljednja četvrtina XVI
    st. — Graz, 13. X 1640)`` from ending the statement four times over before
    it has finished.
    """
    depth = 0
    for i, char in enumerate(fragment):
        if char == "(":
            depth += 1
        elif char == ")":
            depth = max(0, depth - 1)
        elif char == "." and depth == 0:
            end = _SENTENCE_END.match(fragment, i)
            if end:
                return fragment[:i]
    return fragment


def _clean_place(half: str) -> str:
    """The place name at the head of one half of a biographical parenthesis.

    Punctuation is replaced by a space rather than deleted.  Deleting it welds
    two words together into a string that appears nowhere in the source --
    ``Železno/Eisenstadt`` became ``ŽeleznoEisenstadt`` -- and a manufactured
    token is worse than a clumsy one, because it cannot be checked against the
    page and it cannot match the same place written by anybody else.

    Apostrophes are kept rather than replaced, because in these place names
    they are orthography and not punctuation: ``Topoľčany`` and ``L'upča`` are
    Slovak towns whose names contain the mark, and turning it into a space
    breaks each of them into two words, the second of which then looks like the
    start of the descriptive matter that follows a place.
    """
    kept = re.sub(r"[^\w \-'\u2019\u2018\u00b4]", " ", half.split(",")[0])
    return " ".join(kept.split())


def _parse_dates(fragment: str, variants_follow_headword: bool = False) -> Dict[str, str]:
    """Read birth and death place and year out of the biographical parenthesis.

    The convention is ``(Place, 12 III 1901 -- Other place, 1945)``, optionally
    preceded by a parenthesis of alternative name forms.  The parenthesis taken
    is therefore the last one of the opening statement, as delimited by
    :func:`_opening_statement`.

    **It is taken whether or not it contains a year, and this is the whole
    point of the function.**  An earlier version searched for the first
    parenthesis anywhere near the headword that held a four-digit year, which
    is correct for the ordinary entry and quietly disastrous for the entry
    whose dates are not years.  A great many of these entries give a century --
    ``(Cres, prva pol. XVI st.)`` -- or nothing at all, and for those the search
    walked past the biographical parenthesis and into the body of the article,
    where it found the first parenthesis that did contain a year: a span of
    office, a citation, a publication date.  ``ADRARIO, Ivan Jakov`` acquired a
    birth year of 1535 from a bracketed ``1535-1541`` three sentences below,
    and ``ANDRIJA MARKOV``, who worked in the fourteenth century, acquired one
    of 1930 from a bibliographic reference.

    Those years then traveled into the corpus as ordinary stated birth years
    and were available to corroborate a link.  Stopping at the biographical
    parenthesis means an entry that states a century now states no year, which
    is what the entry actually does.  The cost is a lower date coverage for the
    two lexicons; it is reported in the parse tally and is the correct number.
    """
    out = {"birth_place": "", "birth_year": "", "death_place": "", "death_year": ""}
    statement = _opening_statement(fragment)
    parentheses = list(_PARENS.finditer(statement))
    if parentheses and variants_follow_headword:
        # A parenthesis abutting the headword holds spellings of the name, not
        # a life.  Dropping it leaves the biographical one where there is one
        # and leaves nothing where there is not, which is the right answer in
        # both cases.
        if not statement[:parentheses[0].start()].strip(" ,\t\r\n"):
            parentheses = parentheses[1:]
    if not parentheses:
        return out
    content = parentheses[-1].group(1)

    head = content
    tail = None
    for dash in _DASHES:
        if dash in content:
            head, tail = content.split(dash, 1)
            break

    out["birth_place"] = _clean_place(head)
    year = _YEAR.search(head)
    if year:
        out["birth_year"] = year.group(1)
    if tail is not None:
        out["death_place"] = _clean_place(tail)
        year = _YEAR.search(tail)
        if year:
            out["death_year"] = year.group(1)
    return out


#: The two labels a lexicon entry uses to introduce its own evidence.
#:
#: ``LIT.:`` opens the published literature the entry rests on; ``IZV.:``
#: (*izvori*) opens the unpublished sources, and in the Jewish lexicon those
#: are named archival files -- ``HDA, Ponova, Prijava imetka, kut. 684``, or
#: ``NAZ, skupina NDS, 768/1942``.  Both are set at the end of the article, in
#: small type, one label per entry.
#:
#: They are detected with the colon attached.  ``LIT.`` without one occurs
#: inside an article as an ordinary abbreviation; ``LIT.:`` at the head of a
#: bibliography does not, and the difference is eight entries in the Croatian
#: lexicon.  The colon is the compositor's, not the scanner's -- these pages
#: are published HTML rather than OCR -- so this is structure and not an
#: artifact, and it will survive a re-fetch.
#:
#: Why the parser records this at all: it is the one property that separates
#: these two sources from every other in the study.  A roster line states; a
#: lexicon entry states *and shows what it is standing on*, per person.  That
#: is a difference a reader of the paper is entitled to have measured rather
#: than asserted, and a measurement of a source is exactly the kind that goes
#: stale if it is made once by hand -- so it is made here, on every run.
_APPARATUS = {"literature": "LIT.:", "sources": "IZV.:"}


#: A word made only of Roman-numeral letters.  In these two lexicons such a
#: word is always a century and never a place: the entries write ``(XVIII st.
#: -- 1802)`` for a person whose birthplace is unknown but whose century is
#: not, and ``(Zadar, XII st.)`` when only the century of a life is known.
_ROMAN_NUMERAL = re.compile(r"^[IVXLCDM]+$")


def _place_or_nothing(place: str) -> str:
    """The place a parenthesis half names, or the empty string if it names none.

    Two things have to be got right here, and an earlier version got both
    wrong in the same way: by preferring to return *something*.

    The first is that the half often carries the place run together with the
    date and with descriptive matter -- ``Zagreb 12 III``, ``Beč danas
    Austrija`` -- so only the leading capitalized words are the place.  That
    much the earlier version did.

    The second is that the half frequently carries **no place at all**, because
    the entry states only when the person lived: ``prva pol. XI st.``, ``oko
    1158``, ``poslije 1583``, or a bare ``XVIII``.  The earlier version, having
    found no leading capital, fell back to returning the whole half, so 883
    Croatian and 107 Jewish lexicon entries acquired a place of birth or death
    that was a fragment of a date.  ``hbl/gusici`` -- a clan documented across
    the eleventh to thirteenth centuries -- was recorded as born in ``XI`` and
    dead in ``XIII``.  Those values then sat in the place fields as ordinary
    stated places, available to agree with somebody else's place and help
    endorse a link.

    The test that separates the two cases is that a place contains at least one
    capitalized word which is not a Roman numeral.  It is not a vocabulary of
    Croatian date words, and deliberately not, because the lower-case-initial
    values are *not* all date matter: the Jewish lexicon writes ``logor
    Jasenovac`` for five hundred and fifty-five people, and ``okolica
    Fojnice``, ``dvorac Sv. Petar kod Gorice`` and ``negdje u Turskoj`` are all
    places stated exactly as the page states them.  Each of those has a
    capitalized proper name in it; ``oko 1158`` and ``prva pol. XI st.`` do
    not, and neither does ``XI``.

    A trailing Roman numeral is dropped from an otherwise good place, because
    it is the century following the town: ``Dubrovnik XVIII`` is Dubrovnik.
    """
    words = place.split()
    if not any(w[0].isupper() and not _ROMAN_NUMERAL.match(w) for w in words):
        return ""
    kept = []
    for word in words:
        if word[0].isupper():
            kept.append(word)
        else:
            break
    while kept and _ROMAN_NUMERAL.match(kept[-1]):
        kept.pop()
    return " ".join(kept) if kept else place


def parse_page(spec: LexiconSpec, page_id: str, content: str) -> Optional[Dict[str, object]]:
    """Parse one lexicon page into a canonical record, or None if unreadable."""
    anchor = spec.headword.search(content)
    if not anchor:
        return None
    rest = content[anchor.end():]
    if spec.headword_text is not None:
        found = spec.headword_text.search(rest[:2000])
        if not found:
            return None
        raw_headword = found.group(1)
        after = rest[found.end():found.end() + 400]
    else:
        raw_headword, after = rest[:200], rest[200:600]

    headword = _plain(raw_headword)
    alternates = [_plain(m.group(1)) for m in _PARENS.finditer(headword)] \
        if spec.parse_alternate_names else []
    headword = _PARENS.sub("", headword).strip()
    given, surname = _split_headword(headword)
    if not headword:
        return None

    # Dates are parsed from the text, not from the markup.  Reading them out of
    # raw HTML let a tag inside a parenthesis become a place: the punctuation
    # cleaner turned ``<span class="Bold">`` into ``span classBold``, which then
    # traveled into the corpus as somebody's place of birth.
    plain_after = _plain(after)
    plain_page = _plain(content)
    dates = _parse_dates(plain_after, spec.variants_follow_headword)
    # The snippet is the whole of the text the parser read, not a shorter
    # extract of it, and the two must stay equal.  It exists so that
    # :mod:`analysis.validate_parse` can look for a parsed value in the text it
    # was parsed from; if the snippet is the narrower of the two, the audit
    # reports as unfindable every value the parser read beyond the snippet's
    # edge.  It did: sixteen entries with unusually long lists of name variants
    # -- KATANČIĆ, DRAŠKOVIĆ, IVAN KAPISTRAN and their like -- pushed the
    # biographical parenthesis past two hundred characters, and their correctly
    # parsed dates were reported as parse failures of a source that had none.
    snippet = " ".join((headword + " " + plain_after).split())

    alt_names = []
    for alternate in alternates:
        words = alternate.replace(",", " ").split()
        if len(words) >= 2:
            alt_given, alt_surname = _split_headword(alternate)
            alt_names.append(" ".join(p for p in (alt_given, alt_surname) if p))

    return records.make_record(
        spec.source, f"{spec.source}/{page_id}",
        name=given,
        surname=surname,
        name_full="" if surname else headword,
        birth_year=dates["birth_year"],
        birth_place=_place_or_nothing(dates["birth_place"]),
        death_year=dates["death_year"],
        death_place=_place_or_nothing(dates["death_place"]),
        # alternative name forms are the lexicon's own record of variant
        # spellings, so they belong in the field the matcher searches for
        # alternative readings
        alt_text="; ".join(alt_names),
        # The apparatus is read from the whole page and not from ``after``,
        # because it is set at the foot of the article and ``after`` is the
        # opening statement.  Semicolon-joined for the same reason
        # ``camps_named`` is: a flat string survives a CSV round trip, and
        # nothing in the package iterates ``extra`` generically.
        extra={"lexicon": spec.title, "page": page_id, "snippet": snippet,
               "headword": headword,
               "apparatus": "; ".join(
                   name for name, label in sorted(_APPARATUS.items())
                   if label in plain_page)},
    )


def load(spec: LexiconSpec, pages_dir: str,
         verbose: bool = False) -> Tuple[List[Dict[str, object]], Dict[str, int]]:
    """Parse a directory of lexicon pages.

    Returns the records *and* a tally of what could not be read, because the
    reach of these sources is part of the result and an unreported parse
    failure would quietly shrink it.
    """
    names = sorted(f for f in os.listdir(pages_dir) if not f.startswith("."))
    out: List[Dict[str, object]] = []
    tally = {"pages": len(names), "parsed": 0, "no_headword": 0, "no_dates": 0}
    for name in names:
        with open(os.path.join(pages_dir, name), "r", encoding="utf8", errors="replace") as fh:
            content = fh.read()
        rec = parse_page(spec, os.path.splitext(name)[0], content)
        if rec is None:
            tally["no_headword"] += 1
            continue
        if not rec["birth_year"] and not rec["death_year"]:
            tally["no_dates"] += 1
        out.append(rec)
        tally["parsed"] += 1
    if verbose:
        print(f"{spec.title}: {tally}")
    return out, tally
