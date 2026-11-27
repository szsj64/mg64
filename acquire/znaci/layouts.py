# -*- coding: utf-8 -*-
"""What each roster's pages look like, one entry per book.

:mod:`acquire.znaci.entries` knows how to cut a hanging-indent nominal list
into people.  It does not know which pages of *this* book are the list, what
this printer's running head says, or which capitalized words on this page are
headings rather than surnames.  That is what is written down here.

Every person quoted in this module's comments and notes -- a name, with a
father's name, a birth year or a birthplace where the printed line has one --
is a constructed stand-in of the same shape: the repository quotes
no real person's record except the cases the paper itself names.  The page
numbers, counts, settings and scanner damage described beside them are as read
off the books.

HOW TO READ AN ENTRY, AND HOW TO ADD ONE
----------------------------------------
Every field of a :class:`~acquire.znaci.entries.Layout` is a claim about a
printed volume, so every entry below carries, in its ``notes``, what was read
off the page to establish it -- and in particular where the roster starts and
stops.  That claim is the one that matters most and the one with no natural
check: nearly all of these books are narrative monographs carrying their
nominal list as an appendix, and a page range that runs one page too far reads
a page of prose as forty people, each of whom is a sentence.

The ranges are stated in the roster's own GLOBAL page numbering, which for a
single-file roster is simply the PDF page.  For the seven rosters served in
parts it counts across the whole concatenation; see
:mod:`acquire.znaci.extract`, which also provides ``page_source`` to turn such
a number back into a file a reader can open.

WHY THE INDEPENDENT EXTRACTION'S COUNT IS RECORDED AND NOT MATCHED
-------------------------------------------------------
``Roster.predecessor_records`` in :mod:`acquire.znaci.rosters` is how many
entries an earlier, separate pass over the same file produced.  It is a
sanity check with a known provenance, not a target.  Tuning a layout until the
two numbers agree would be fitting this parser to that one, and would hide
precisely the disagreements that are worth looking at -- the independent extraction's own
extractors are where the reclassified roster 137_34 and the three duplicated
leaves were found.  Where the counts differ, the difference is reported by
``python3 -m acquire.znaci.segment`` and is a finding to be explained, not a
number to be closed.

WHAT IS NOT REGISTERED, AND WHY
-------------------------------
Absence from :data:`LAYOUTS` is a decision as much as presence is, and two
rosters were examined at length and left out on the evidence rather than for
want of attention.  They are left out for opposite reasons: one cannot be read,
and the other is not the kind of thing this module reads.

Roster 499, the Belgrade Battalion of the First Proletarian Brigade, prints its
roll on pages 397-452 in THREE columns of continuous biography, and the book
itself says how many people are in it: the table on page 460 totals ``UKUPNO
M/ž ... 2239``, which is also what the independent extraction read.  Twenty-five of
those fifty-six pages cannot be cut into columns at all.  The printer set the
measure tight and the text layer gives back a single space where he left a
gutter -- "Baćevac, Barajevo; član KPJ od sekretar ćelije KPJ u četi" is the end
of one man's column and the beginning of another's, run together -- so on those
pages no channel of white runs down the sheet at any width
:func:`~acquire.znaci.entries.split_columns` will cut at, and they are dropped
rather than read as one column, for the reason that function gives.  What
remains reads as 1,135 people of the 2,239 the book counts.

That is not a layout that needs another field.  It is a page whose columns are
not recoverable from ``pdftotext -layout``, and recovering them needs the glyph
coordinates this pipeline deliberately does not use (see
:mod:`acquire.znaci.extract`).  Half a battalion, silently, is worse than none:
the roster is left unregistered until the extraction can answer for it.

Roster 33_21, the appendix to the monograph of the Second Dalmatian Brigade, is
left out for a different reason and one that no amount of work on the scan would
change.  Its nineteen pages are clean -- there is barely an OCR fault in them --
but what they print is not a nominal roll.  It is a table of APPOINTMENTS: a
post is named ("Komandanti brigade:", "Zamjenici političkog komesara:"), and
under it stand the men and women who held that post in turn, one to a line and
numbered where the list is long.  A record of this book is therefore a person in
a post and not a person, and the same person is printed as many times as he was
promoted -- the independent extraction's 642 records are 442 distinct names, and
one officer is six of them.

Nothing else is printed.  Of the 642, forty-nine carry a span of dates in office
and the rest carry nothing at all: no year of birth, no place, no occupation, no
fate.  A name alone is the one thing this project must not assert about a person
-- it is what the linkage BLOCKS on, not what it matches on -- and a source that
supplies 442 names with no field to corroborate any of them would enter the
corpus as 642 unresolvable duplicates.  The appendix is also a list of officers
rather than of the dead, so it is not a casualty list either, and
:mod:`analysis.combat_deaths` would have nothing to do with it.

Reading it needs a parser that knows about posts and units and can carry both on
a record, which :class:`~acquire.znaci.entries.Entry` cannot; that is a different
module, and this one should not pretend to be it.
"""

from __future__ import annotations

import re
from typing import Dict

from acquire.znaci import entries as E
from acquire.znaci.entries import Layout

#: Registered layouts, keyed by roster id.  A roster with no entry here is one
#: whose layout is not a hanging-indent nominal list and which is waiting for
#: the module that suits it; absence is not an oversight, and
#: ``segment.py`` says as much when asked for one.
LAYOUTS: Dict[str, Layout] = {}

#: Words that cannot end a Slovene place name, shared by the two Tomšič
#: brigade volumes because they are a fact about the language and not about
#: either book.  See :attr:`~acquire.znaci.entries.Layout.dangling_tail`: when
#: one of these is the last word of a printed line, what follows on the next
#: line finishes it -- "Soteska pri" / "Mozirju", "Slovenska" / "Benečija" --
#: and would otherwise read as the next fighter.  The prepositions and the
#: adjectives are listed in the forms the books actually print, including the
#: abbreviations the compilers used for them.
_SLOVENE_DANGLING = frozenset({
    "pri", "na", "nad", "pod", "ob", "do", "kod", "v", "za", "iz",
    # Not a word but the mark these compilers put between a village and the
    # municipality it belongs to -- "Zdole — Šmarje", "Kotredež — Zagorje".
    # It hangs at the end of a line exactly as a preposition does and means
    # exactly the same thing about the line beneath it.  Both dashes, because
    # the recognizer is not consistent about which one it read.
    "—", "–",
    "Slovenska", "Slovenski", "Slovensko",
    "Gorenja", "Gorenji", "Dolenja", "Dolenji",
    "Gornja", "Gornji", "Spodnja", "Spodnji",
    "Velika", "Veliki", "Velike", "Mala", "Mali", "Male",
    "Nova", "Novi", "Nove", "Stara", "Stari",
    "Sv.", "Vel.", "Sp.", "Zg.", "Gor.", "Dol.",
})

#: The committee's acknowledgment that closes each of these lists, and the
#: only thing on those pages that is not a fighter.  Matched on the one clause
#: both volumes share; the rest of the sentence names different people in each
#: and is reworded between them.
_TOMSIC_COMMITTEE_NOTE = re.compile(r"Seznam je delo komisije")


def _add(roster_id: str, layout: Layout) -> Layout:
    if roster_id in LAYOUTS:
        raise ValueError(f"duplicate layout for roster {roster_id!r}")
    LAYOUTS[roster_id] = layout
    return layout


def get(roster_id: str) -> Layout:
    try:
        return LAYOUTS[roster_id]
    except KeyError:
        raise KeyError(
            f"no layout is registered for roster {roster_id!r}. Absence is a "
            f"decision, not an oversight: rosters 499 and 33_21 are argued out "
            f"in this module's docstring, and the rest are waiting to be read "
            f"off the page, one book at a time, in the order the families of "
            f"layout suggest."
        ) from None


# ---------------------------------------------------------------------------
# 163_10 -- Peta krajiška (kozaračka) NOU brigada, list of the fallen
# ---------------------------------------------------------------------------
_add("163_10", Layout(
    # The whole file is the list: znaci.org serves this appendix as its own
    # PDF, separate from the monograph it belongs to. Pages 1-49 are the main
    # alphabetical roll and 50-53 the supplement ("DOPUNA SPISKA"), which is
    # the same record type and is read as part of the same list.
    pages=None,
    not_surname=frozenset({
        # The two section headings and the words their wrapped second lines
        # begin with. Each is set in the same capitals as a surname and at the
        # same left margin, so nothing but the vocabulary separates them.
        "SPISAK", "POGINULIH", "NESTALIH", "UMRLIH", "BORACA",
        "RUKOVODILA", "RUKOVODILACA", "CA", "BRIGADE", "KRAJIŠKE",
        "KOZARACKE", "KOZARAČKE", "DOPUNA", "SPISKA", "IZGINULIH",
        "NOU", "NOV", "NOB",
    }),
    furniture=(
        # A bare folio, or a signature mark and a folio far apart on the same
        # line: "244", "16*        243", "17»        259", '18"        275'.
        E.FOLIO_LINE,
        # The running head, in the two spellings the scan produces.
        re.compile(r"Peta\s+kraji[šs]ka|kozara[čc]ka\)?\s*brigad"),
        # A signature mark followed by prose and closing on a folio, which the
        # line above does not cover because something is printed between them.
        re.compile(r'^\s*\d{1,3}\s*[»"*].*\d\s*$'),
    ),
    stop_lines=(
        # The supplement's own heading, three quarters of the way through.
        # Naming its words in not_surname keeps it from opening an entry, but
        # that is only half the problem: it then reads as a continuation and
        # is filed inside the last person of the main roll, who acquires a
        # section title after his archival reference.
        re.compile(r"^\s*DOPUNA\s+SPISKA"),
    ),
    hanging_indent=True,
    # This scan is good but not clean; a strict all-capitals test loses entries
    # whose surname carries one lower-case glyph. 0.7 was the independent extraction's
    # value and is kept, with the caps OCR fixes doing most of the work.
    caps_threshold=0.7,
    name_ends_within=70,
    notes=(
        "Single column throughout, ABBYY FineReader text layer, no image OCR "
        "needed -- all 53 pages render with their diacritics. A person is an "
        "ALL-CAPS surname at column 0, an optional father's name or initial, "
        "an ALL-CAPS given name, then a comma and the biography; continuations "
        "are indented. Two continuations in the book wrap to column 0, and "
        "they are caught by the comma test rather than by the margin."
    ),
))


# ---------------------------------------------------------------------------
# 769 -- Prva in druga prekomorska brigada, list of the fallen
# ---------------------------------------------------------------------------
_add("769", Layout(
    # PDF pages 349-357 (printed 356-365), "SEZNAM PADLIH BORCEV IN BORK".
    # The volume is otherwise narrative. It also carries an "ABECEDNI SEZNAM
    # OSEB" -- an alphabetical name INDEX, not a biographical roster -- and
    # that is deliberately outside this range: an index prints a name and a
    # page number and nothing else, so it can corroborate no link, exactly as
    # the Miletić name register cannot (see rosters.EXCLUDED).
    pages=(349, 357),
    not_surname=frozenset({"SEZNAM", "PADLIH", "BORCEV", "BORK",
                           "ABECEDNI", "OSEB"}),
    furniture=(E.FOLIO_LINE,),
    # This list does not indent its continuations, so the margin cannot decide
    # anything and the capitals have to carry it alone -- which is why the
    # threshold below stays at 1.0 where 163_10's is relaxed.
    hanging_indent=False,
    caps_threshold=1.0,
    notes=(
        "Slovene, one logical record per person: SURNAME Given, r. <date> "
        "(<place>), p./u. <date> (<place>). r. = rojen, p. = padel, u. = "
        "umrl. FineReader hyphenates at line ends with a SOFT hyphen, which "
        "is invisible in an editor and is stripped rather than rendered."
    ),
))


# ---------------------------------------------------------------------------
# 63_23 -- Sedma banijska brigada "Vasilj Gaćeša", the fallen and the dead
# ---------------------------------------------------------------------------
_add("63_23", Layout(
    # The whole file is the roster: znaci.org serves this appendix -- "4.
    # NEPOTPUNI SPISAK POGINULIH U RATU I UMRLIH PRIPADNIKA ..." -- as its own
    # PDF. 69 pages, printed 394-462, alphabetical A-Ž throughout.
    pages=None,
    not_surname=frozenset({
        # The two title lines.
        "NEPOTPUNI", "SPISAK", "POGINULIH", "UMRLIH", "PRIPADNIKA",
        "BANIJSKE", "BRIGADE", "SEDME",
        # Capitalized words that open a WRAPPED line and never a surname: the
        # Roman numeral of an offensive ("IV ofanzive ...") and the acronyms
        # of the wartime and post-war organizations ("NOVJ od ...").  Without
        # these the continuation reads as a new person and the biography of
        # the person above it is cut in half.
        "II", "III", "IV", "V", "VI", "VII", "VIII",
        "NOV", "NOVJ", "NOR", "NOB", "KPJ", "SKOJ", "JNA", "SUBNOR", "AVNOJ",
    }),
    furniture=(
        # A lone page-footer number, left- or right-aligned.
        E.FOLIO_LINE,
        # The running head, in the spellings the scan produces.
        re.compile(r"NEPOTPUNI SPISAK|BANIJSKE BRIGADE|PRIPADNIKA"),
    ),
    stop_lines=(
        # The editor's numbered footnote on page 394, which explains that the
        # 2,365 known members of the brigade are more than the list prints and
        # names the archives it was compiled from.  Its own first line is a
        # footnote number followed by prose -- a shape no entry in this book
        # has, since every entry opens with a surname -- and the ten lines
        # after it are indistinguishable from continuations, which is why the
        # block and not the line has to be stopped.
        re.compile(r"^\s*\d{1,2}\s+[^\W\d_]"),
    ),
    hanging_indent=True,
    # This is the book auto_margin exists for: the text block sits at a
    # different column on almost every page, so a fixed margin reads whole
    # pages as one continuation.  Against a margin measured on the page
    # itself, the default one-column tolerance is right and reproduces the
    # independent extraction's 1,088 entries exactly, entry for entry.
    auto_margin=True,
    # OCR-mangled surnames ("ANlC" for ANIĆ, "MlCO" for MIĆO) have to pass,
    # while a continuation opener ("Poginuo", "Sutjesci.") has to fail.  The
    # caps fixes repair the l-for-I substitution that accounts for most of the
    # mangling, and 0.7 covers the rest.
    caps_threshold=0.7,
    notes=(
        "Single column, clean ABBYY text layer, all 69 pages render. A person "
        "is an ALL-CAPS surname at the page's own left margin followed by a "
        "given name and a biography; continuations carry a hanging indent. "
        "The margin drifts from page to page because the volume was scanned "
        "off a bound copy, which is why the margin is measured per page "
        "rather than assumed. The independent extraction also skipped a numbered "
        "explanatory footnote near the front as a block ended by a blank "
        "line; here its first line fails the two-word capitals test on its "
        "own, and any prose that follows it is swept into the entry above, "
        "which is a difference to watch in the count rather than a mechanism "
        "to reproduce."
    ),
))


# ---------------------------------------------------------------------------
# 816 -- Peta prekomorska brigada, "SEZNAM" of the fallen
# ---------------------------------------------------------------------------
_add("816", Layout(
    # PDF pages 282-296. The volume is narrative; the roster is a short
    # single-column appendix that opens under a "SEZNAM" heading on 282 and
    # closes with ŽAGAR TONE on 296. The list is interleaved with two
    # full-page plates: 287 carries the photograph of the war grave at
    # Divoselo with its caption, and 295 a four-line memorial verse (which
    # the scanner did not read -- it comes out as "Qz kta&ke glabóèLne") above
    # the caption of the Ilirska Bistrica monument. Neither page holds any
    # roster, and 294 is blank.
    pages=(282, 296),
    skip_pages=frozenset({287, 295}),
    not_surname=frozenset({"SEZNAM", "PADLIH", "BORCEV", "BRIGADE",
                           "PETA", "PREKOMORSKA"}),
    furniture=(
        # A folio, alone or after the signature mark of a gathering ("19*
        # ... 291", which is how page 291 of this volume opens).
        E.FOLIO_LINE,
        re.compile(r"Peta prekomorska brigada"),
    ),
    hanging_indent=True,
    caps_threshold=1.0,
    notes=(
        "Slovene, same record format as roster 769 -- SURNAME Given, r. "
        "<date> (<place>), p. <date> (<place>). Text layer covers only 69% of "
        "the volume's pages, but the roster pages themselves all render; the "
        "missing pages are plates elsewhere in the book. OCR substitutes a "
        "digit for a letter inside surnames ('2NIDARIČ' for ŽNIDARIČ, "
        "'B02IĆNIK' for BOŽIČNIK), which the shared caps fixes cover. One "
        "entry differs from the independent extraction's on purpose: HROVAT PETER is "
        "printed 'Krizevci—-Bjelovar' with a dash and a hyphen, and the "
        "independent extraction normalized the pair to one dash. That is a correction to "
        "the text rather than to the reading of it, and this pipeline does not "
        "make them -- a record that disagrees with its scan gives a reader "
        "checking one against the other no way to tell which is wrong."
    ),
))


# ---------------------------------------------------------------------------
# The two Tomšičeva brigada volumes: title-case surnames, one line per person
# ---------------------------------------------------------------------------
# These two are set unlike the four above.  A record is a single printed line
# -- "Arko Jože * 1924 Log t 1944 Pohorje Resnik" -- with the surname in TITLE
# case, so the capitals test that carries the Bosnian and Croatian volumes says
# nothing here; and there is no hanging indent, so the margin says nothing
# either.  What is left is that a line begins with a capitalized word, which is
# also true of every line of prose in the book, and that is why the page range
# and the block rules below are carrying almost the whole decision.
#
# They are also the two volumes compiled from a unit's own membership records
# rather than from a register of the dead, and it shows in what they hold: a
# fighter the committee could name only as "Hudopisk" or "Jug" or "Lino" gets
# a line of his own.  Hence ``min_words=1`` and a ``min_chars`` of three, and
# hence the rule in :func:`acquire.znaci.entries.reads_as_a_name` that a lone
# word is read as the page prints it, without the OCR repairs: the repairs
# would promote the tail of a wrapped place name into one of these.
#
# The settings they share are written once because they are one printer's
# house style and not two coincidences; what differs between the volumes --
# which pages, how many lists -- is stated on each.
_TOMSIC = dict(
    not_surname=frozenset({
        # The heading of each list, set in full capitals and passing the
        # title-case test as easily as a surname.  Only the words that can
        # OPEN a line are needed: the second line of every heading in both
        # volumes begins with a date.
        "SEZNAM", "BORCEV", "TOMŠIČEVE", "BRIGADE", "ZA",
    }),
    furniture=(E.LETTERLESS_LINE,),
    page_stop_lines=(_TOMSIC_COMMITTEE_NOTE,),
    hanging_indent=False,
    title_case=True,
    min_words=1,
    min_chars=3,
    dangling_tail=_SLOVENE_DANGLING,
)


# ---------------------------------------------------------------------------
# 787 -- Tomšičeva brigada 1942/43, roster for 16 July 1942 - 13 July 1943
# ---------------------------------------------------------------------------
_add("787", Layout(
    # Pages 840-871 of a 941-page volume. 840 carries the heading and 871 ends
    # with Žagar Milka-Cvetka; 872 opens the index of names and places, which
    # reprints the same surnames beside page numbers and would double the
    # roster with entries that can corroborate nothing.
    pages=(840, 871),
    notes=(
        "Slovene, one line per fighter: Surname Given-nomdeguerre * <year> "
        "<birthplace> t <year> <place of death>, the last two omitted for "
        "those who survived. The independent extraction read this volume with word "
        "coordinates rather than a text layer and reached the same 1,655 "
        "entries, 1,651 of which agree character for character. Of the four "
        "that differ, two are the independent extraction's: it swept the first line of "
        "the committee's acknowledgment into Bizjak Anton, and it left the "
        "printer's signature mark '55*' inside Kranjc Miroslav's birthplace. "
        "The other two are the price of reading a text layer instead of word "
        "boxes -- 'Krka Zagradec' and 'po osvoboditvi' are set with a wide "
        "gap that pdftotext closes up, giving 'KrkaZagradec' and "
        "'poosvoboditvi'. Two lines in 1,655 is not what a second extractor "
        "and a second geometry library are for."
    ),
    **_TOMSIC,
))


# ---------------------------------------------------------------------------
# 788 -- Tomšičeva brigada 1944/45, two rosters
# ---------------------------------------------------------------------------
_add("788", Layout(
    # This volume prints its membership twice, once for each period it covers,
    # and a great many names appear in both. Pages 573-620 are the first list,
    # 621-678 the second, and 679 opens the index.
    sections=(
        ("1943-07-13..1944-04-01", 573, 620),
        ("1944-04-01..1945-05-15", 621, 678),
    ),
    notes=(
        "Same format as roster 787 and by the same committee. 5,241 entries, "
        "2,372 in the first list and 2,869 in the second, agreeing with the "
        "independent extraction character for character -- the only one of "
        "these volumes with no disagreement at all. Its "
        "``predecessor_records`` is 5,240, one fewer, and the difference is "
        "not about this page range: that figure is what the independent extraction's "
        "PARSER emitted, while its own notes record 5,241 entries going into "
        "it. The entry lost between those two stages is a defect of that "
        "parser."
    ),
    **_TOMSIC,
))


# ---------------------------------------------------------------------------
# 242_36 -- Cyrillic, and the first book that numbers its own entries
# ---------------------------------------------------------------------------
#: The running number of roster 242_36: "1." to "820.", at the head of the
#: entry, with a letter suffix allowed because compilers of lists like this add
#: "270a." for a name that arrived after the type was set.  This book does not
#: happen to use one, and the pattern tolerates it anyway: an entry the parser
#: cannot see is expensive, and a suffix it never meets costs nothing.
_NUMBERED_ENTRY = re.compile(r"^\d{1,4}[a-zA-Z]?\.\s+")

_add("242_36", Layout(
    # PDF pages 2-88 of 92. Page 1 is the title, 89-90 are a duplicate scan of
    # two leaves already read, and 91-92 the table of contents. The duplicate
    # is why the range stops at 88 rather than at the last page carrying
    # names: reading it would enroll forty people twice.
    pages=(2, 88),
    furniture=(
        E.FOLIO_LINE,
        # The four section headings, which are also the four categories the
        # book records: killed, captured, tortured, terrorized.
        re.compile(r"ИЗГИНУЛИ|ЗАРОБЉЕНИ|МУЧЕНИ|ТЕРОРИСАНИ"),
    ),
    # The number carries the decision here, and it carries it better than
    # anything the four books above have: this volume indents the FIRST line
    # of an entry and sets its continuations flush, which is the reverse of a
    # hanging indent, so the margin is not merely silent but actively
    # misleading. The capitals test still earns its place behind the number,
    # because a continuation may open on a date -- "1941. године у Карану" --
    # and match the number pattern; what stops it is that "године" is not a
    # surname.
    entry_number=_NUMBERED_ENTRY,
    hanging_indent=False,
    spaced_capitals=True,
    notes=(
        "Serbian in Cyrillic, and the first roster here that numbers its own "
        "entries: 1 to 820, unbroken, which is a check the four books above "
        "cannot offer -- a hole in the run is an entry this stage lost and it "
        "says so without anyone opening the scan. A record is '<n>. SURNAME "
        "P. GIVEN, occupation, born <year> in <place>, unit; what was done to "
        "him', in four sections. 810 of the 820 agree with the independent extraction's "
        "extraction character for character. Of the ten, four are a wide gap "
        "before a semicolon that pdftotext reports and word boxes do not; two "
        "are a whole line the printer letterspaced in lower case ('п а р т и "
        "з а н с к о г'), which no rule can put back together without the "
        "word boxes; two are where a speck of ink left of the number for "
        "entry 653 is filed, at the head of 653 here and at the foot of 652 "
        "there; one is 'Кру-1пику', which the independent extraction joins up and this "
        "pipeline does not, because a hyphen before a DIGIT is as likely to "
        "be a date range broken across a line as a broken word; and one is a "
        "semicolon the independent extraction spaced and this does not, in the one place "
        "it was inconsistent with itself."
    ),
))


# ---------------------------------------------------------------------------
# 382 -- Prva proleterska brigada, the roll of its founding members
# ---------------------------------------------------------------------------
#: The running number of roster 382.  Three digits at most, and that ceiling is
#: the point rather than an economy: this book restarts its count at every
#: company, so the highest number it ever prints is 85, and a four-digit
#: "number" at the head of a line is therefore a year -- "1937. Narodni heroj",
#: the tail of the biography above.  Allowing four digits here reads eight such
#: continuations as people.
#:
#: The two tolerances are this scan's, and both were read off the page.  It
#: sets entry 48 of the Kruševac company as ``4-8.``, with the printer's rule
#: or a fold in the paper taken for a hyphen; and it drops the point after
#: ``28`` in the Posavina company.  Neither is guessed at: without them the
#: person is not merely mis-numbered but swept into the biography of the one
#: above him, which is the more expensive of the two errors by a wide margin.
_PROLETERSKA_ENTRY = re.compile(r"^\d{1,3}(?:-\d)?\.?\s+")

_add("382", Layout(
    # PDF pages 463-521 of a 568-page volume. 462 is the part title "PRILOZI",
    # and 522 opens "NARODNI HEROJI PRVE ..." -- a set of illustrated
    # biographies of the brigade's decorated dead, which repeat names already
    # in the roll and are not set as a list.
    pages=(463, 521),
    furniture=(E.FOLIO_LINE,),
    entry_number=_PROLETERSKA_ENTRY,
    # Like 242_36, this book indents the first line of an entry and sets the
    # continuations flush, so the margin argues for the wrong answer.
    hanging_indent=False,
    # And unlike 242_36 it sets its surnames in title case: "Popović Vlada",
    # not "ПОПОВИЋ ВЛАДА".
    title_case=True,
    stop_lines=(
        # The brigade's own table of organization, which is how this roll is
        # ordered: a battalion, its staff, its companies, each heading set on
        # a line of its own with the count restarting under it.  A heading is
        # printed flush left exactly as a continuation is, so nothing about
        # its position gives it away and it is named instead -- the same
        # device roster 163_10 needs for "DOPUNA SPISKA", and needed here for
        # thirty-eight headings rather than one.  Left unnamed, each is filed
        # at the end of the last biography above it: "... zemljoradnik, član
        # KPJ od 1934. Druga četa".
        re.compile(r"^\s*(ŠTAB PRVE PROLETERSKE BRIGADE|BRIGADNI SANITET"
                   r"|SANITETSKO ODJELJENJE|HIRURŠKA EKIPA)\s*$"),
        re.compile(r"^\s*(PRVI|DRUGI|TREĆI|ČETVRTI|PETI|ŠESTI)"
                   r"\s*[—–-]\s*\S+\s+BATALJON\s*$"),
        re.compile(r"^\s*(Štab bataljona|Bataljonski sanitet)\s*$"),
        # "Prva četa", "Kruševačka četa*", "Četvrta — Rudarska četa".  Anchored
        # at both ends so that a biography ending "na dužnosti komandira čete"
        # cannot match: the heading is the whole line or it is not a heading.
        re.compile(r"^\s*\S+(\s*[—–-]\s*\S+)?\s+četa\*?\s*$"),
        # The editor's starred footnotes, which explain a reorganization or a
        # man's arrival and run to several lines.
        re.compile(r"^\s*\*\s+\S"),
    ),
    notes=(
        "Serbo-Croatian in Latin script, and the roll of who stood in the "
        "ranks at Rudo on 21 December 1941 rather than a list of the dead: it "
        "gives rank or duty, birth year and place, trade, party membership, "
        "and for those who did not survive the date and place of death. 1,196 "
        "entries, the same number the independent extraction read. Twelve of them differ "
        "and the disagreement runs both ways. Three are the independent extraction's: it "
        "swept entries 27, 33 and 30 of three different companies into the "
        "biographies above them. Three are this pipeline's, and are the price "
        "of keeping a test on the name behind the number: where the scanner "
        "left the surname unreadable -- 'B orj ano vic', 'M and il', and one "
        "man the compilers themselves could name only as '. . . Mladenko' -- "
        "the line fails it and is read as a continuation. Dropping the name "
        "test recovers those three and costs eight, because a biography that "
        "wraps onto 'Umro 11.' / 'januara 1942.' then reads as a person. Two "
        "are footnotes the independent extraction filed inside the entry above and this "
        "stage drops. The remaining four are the two extractors disagreeing "
        "about a hyphen."
    ),
))


#: The running number of roster 446.  Three digits is enough: the longest of
#: its three lists runs to 373, and the two short ones to 55 and 81.
_GENOCID_ENTRY = re.compile(r"^\d{1,3}\.\s+")

#: The letterhead of the Ustasha police document that opens the third of these
#: lists, reproduced in facsimile at the head of the page and so falling in the
#: middle of the run of victims rather than before it.  Two of its lines --
#: "MINISTARSTVO UNUTARNJIH POSLOVA" broken across "UNUTARNJIH POSLOVA" -- are
#: anchored to the whole line, because those words are ordinary Croatian and do
#: occur inside an entry; the rest are distinctive enough to match at the head.
_NDH_LETTERHEAD = re.compile(
    r"^\s*(NEZAVISNA DR[ŽZ]AVA"
    r"|MINISTARSTVO UNUTARNJIH POSLOVA\s*$"
    r"|UNUTARNJIH POSLOVA\s*$"
    r"|GLAVNO RAVNATELJSTVO"
    r"|Odjel za javnu"
    r"|Broj:\s*V\.T\."
    r"|Predmet:\s*Popis"
    r"|upu[ćc]enih u logore)")

#: The sub-headings of the third list, which is a court's docket rather than a
#: single roll: "I. OSUDOM od 5. ožujka 1945. Ukp. br. 1/1945.".  Furniture and
#: not a stop, because the numbering runs straight through them -- the sentence
#: begun under heading I is finished under heading II -- so a stop here would
#: end an entry the court did not end.
_OSUDOM_HEADING = re.compile(r"^\s*[IVXL]+\.\s+OSUDOM", re.IGNORECASE)

_add("446", Layout(
    # Three numbered lists inside a 177-document collection, each kept under
    # the number the editors gave the document it comes from, because the
    # numbering restarts in each and the provenance differs: BR. 139 is a
    # police return of Muslims interned in Jasenovac, BR. 140 the record of a
    # mass shooting at Marijin Dvor, BR. 141 the sentences of Luburić's
    # summary court.  The collection's other name-lists are set as tables and
    # are read badly enough by the scanner that the independent extraction excluded them;
    # they are left for the table-column family rather than forced in here.
    sections=(("139", 374, 432), ("140", 433, 436), ("141", 438, 444)),
    furniture=(E.FOLIO_LINE, _NDH_LETTERHEAD, _OSUDOM_HEADING),
    entry_number=_GENOCID_ENTRY,
    # The entries are indented and their continuations are not, as in 242_36
    # and 382; the number carries the decision.
    hanging_indent=False,
    stop_lines=(
        # The editors' footnotes, marked with an asterisk in the first two
        # lists and with a bullet in the third.
        re.compile(r"^\s*[*•]\s*\S"),
        # The paragraph in which the camp commander commutes a sentence
        # already passed -- "Odlukom Zapovjednika pukovnika Luburića, a
        # temeljom propisa čl. 65. ZOUVS-a ..." -- which is about the men
        # numbered above it and belongs to none of them.  It is stopped rather
        # than dropped as furniture: what follows it is more of the same
        # paragraph, and the second line opens "65." and would otherwise be
        # read as a person.
        re.compile(r"^\s*Odlukom Zapovjednik"),
    ),
    notes=(
        "Croatian in Latin script, and prose rather than a table: each entry "
        "gives parentage, birth year and place, marital status, trade, the "
        "authority that ordered the internment, its length, and the conduct "
        "alleged. 517 entries across the three documents, the same number the "
        "independent extraction read, and 505 of them agree character for character. Of "
        "the twelve that differ, five are lines the printer letterspaced in "
        "lower case -- 'n e o ž e n j e n', 'H a d ž i m a h o v i ć' -- which "
        "the independent extraction's word boxes close up and a text layer cannot; two "
        "are hyphenated proper names broken across a line, 'Gora-Prigorje' and "
        "'Gazi-Husrefbegove', where the independent extraction joins the halves and drops "
        "the printed hyphen and this stage keeps it. The remaining five are "
        "cases where this stage reads the page better: two surnames the "
        "independent extraction splits at a scanner's gap ('PAV LIĆ', 'MATIJA ŠEVIĆ'), the "
        "two commutation paragraphs it files inside the last man sentenced, "
        "and one 'strijeljanjem;' it discards because its noise filter matches "
        "the word wherever it stands."
    ),
))


#: The running number of roster 108_21: "1." to "2207.", with the letter suffix
#: this book actually uses -- "1383a. Modrić Ivan", a man added after the type
#: was set.
_DALMATINSKA_ENTRY = re.compile(r"^\d{1,4}[a-zA-Z]?\.\s+")

_add("108_21", Layout(
    # PDF pages 41-109 of 123. The roll opens on 41 under "SPISAK / BORACA
    # PRVE DALMATINSKE PROLETERSKE NOU BRIGADE POGINULI / U TOKU
    # NARODNOOSLOBODILACKOG RATA" and closes on 109 with the compilers' own
    # total. What precedes it is the brigade's narrative history and what
    # follows it is a bibliography and an index of names, both of which repeat
    # these people without saying anything new about them.
    pages=(41, 109),
    furniture=(E.FOLIO_LINE,),
    entry_number=_DALMATINSKA_ENTRY,
    # Entries are indented and their continuations set flush, as in 242_36,
    # 382 and 446: the number carries the decision, not the margin.
    hanging_indent=False,
    # "Akrap I. Ante", not "AKRAP I. ANTE".
    title_case=True,
    stop_lines=(
        # "Ukupno 2.229 poginulih boraca." -- the compilers' count, which is
        # not the number of entries they printed and is left to stand as their
        # statement rather than reconciled with the roll.
        re.compile(r"^\s*Ukupno\b"),
    ),
    notes=(
        "Serbo-Croatian in Latin script; a roll of the brigade's dead giving "
        "father's initial, birth year and place, battalion or duty, and the "
        "action the fighter fell in. 2,161 entries against the 2,160 the "
        "independent extraction's own extraction stage produced, and the surplus is a "
        "genuine person: entry 757, whom the independent extraction files inside entry "
        "756 and then recovers later, by splitting the merged text at the "
        "name. It recovers three more the same way -- 463, 1386 and 1420, "
        "where the scanner set the running number as '4G3.', '138Ö.' and "
        "'14.,,n.' -- which is why the registry records 2,164 for this book "
        "and why the comparable number here is 2,160. Those three are still "
        "merged at this stage and are left so: a number that is not a number "
        "cannot be matched as one, and cutting an entry at a capitalized word "
        "in mid-line is a judgment about the text rather than a reading of "
        "the page. Seventy-five entries are not "
        "character-for-character identical, and none of the seventy-five is a "
        "reading of the page -- they are the independent extraction rewriting the text it "
        "keeps. It substitutes Ž for the scanner's 2 and đ for its d, restores "
        "a father's initial the scanner set as '1', closes up the "
        "letterspacing this book uses in lower case ('m a r t a', 'J a j c a', "
        "'S K O J - a'), and joins words broken at a line end. This stage does "
        "none of that: the repairs decide whether a line opens an entry and "
        "are then thrown away, so the text kept is the text the page carries. "
        "The remainder are stray folio marks -- this book letterspaces its "
        "page numbers too, '5 1 8' and '5 3', which no folio pattern catches "
        "-- that the two stages file in adjacent entries. Recovering the 2 for "
        "Ž at the head of a surname is what "
        ":func:`~acquire.znaci.entries.is_title_token` was widened for: without "
        "it the eleven fighters whose surname begins with Ž, all consecutive "
        "at the end of an alphabetical roll, were read as continuations."
    ),
))


#: The unit headings of the paragraph-caps volumes, and the only line in them
#: that reaches this pattern rather than being caught by structure.
#:
#: It is here for one book and one reason: roster 164_14 sets its brigade's
#: five companies as "1. ČETA", and the scanner, on this scan, reads that word
#: as ČETA, CETA, GETA and "CE TA" -- four spellings of four letters.  All four
#: are followed by white space and then a name, so :attr:`Layout.needs_body`
#: already rules every one of them out, and this pattern exists only to keep
#: the *ordinal* out of the entry above: "2." on a line by itself is not a
#: heading the segmenter can see, because it carries no letters at all.
_ORDINAL_ALONE = re.compile(r"^\s*[0-9IVX]{1,3}\.\s*$")

#: The compilers' closing note in roster 164_14, and everything printed after
#: it: eleven fighters named in running prose who were *not* enrolled, and then
#: the brigade's summary table.  A page stop and not a line stop, because the
#: block below it opens lines that pass every test an entry has to pass --
#: "TREĆA PROLETERSKA (SANDŽAČKA) NOU BRIGADA" is a capitalized line with
#: a table under it -- and what rules them out is not their wording but that
#: they stand below the last fighter in the book.
_NAPOMENA = re.compile(r"^\s*NAPOMENA\s*$")

_add("164_14", Layout(
    # PDF pages 2-72 of 72.  Page 1 is the section title, "SPISAK BORACA I
    # STAREŠINA / NA DAN FORMIRANJA BRIGADE", and carries no names.
    pages=(2, 72),
    furniture=(E.FOLIO_LINE, _ORDINAL_ALONE),
    page_stop_lines=(_NAPOMENA,),
    # The name stands on a line of its own and the biography begins flush with
    # it on the next, so there is no indent anywhere on the page to read.
    hanging_indent=False,
    # Which is why the book needs the other two tests instead: the whole of
    # the head line in capitals, and something printed under it.
    caps_line=True,
    needs_body=True,
    # Four letters in five.  What the fifth buys is the honorifics this roster
    # prints inside the name -- "RADOJKOVIĆ dr MILAN", "MILOSAVLJEVIĆ proto
    # JOVAN" -- and the twenty-odd surnames whose "-IĆ" the scanner set as
    # "-ie" or "-ic" ("BEGOVie REMZO", "MILOVANOVie SLOBODAN"), which is this
    # scan's single commonest error and always falls at the end of the word.
    # It does not admit a biography line: those are lower case throughout, and
    # the one shape that reaches four in five -- a line opening "SKOJ-a." where
    # the scanner broke the sentence -- is one word long and stopped by
    # `min_words`.
    caps_threshold=0.8,
    notes=(
        "Serbo-Croatian in Latin script; the brigade's roll on the day it was "
        "formed, ordered by unit and giving each fighter's duty, birth year "
        "and place, occupation, party membership and -- for the four in ten "
        "who did not survive -- how and where he died. The name is set in "
        "capitals on a line of its own and the biography runs on beneath it "
        "with no indent, which is the shape this whole family of volumes "
        "takes and the reason unit headings are the hard part rather than the "
        "entries: see :attr:`~acquire.znaci.entries.Layout.needs_body`. "
        "903 entries against the independent extraction's 892, and 872 of them agree "
        "with it word for word. Thirteen of the surplus are fighters the "
        "independent extraction lost and this stage keeps, all of them for the same "
        "reason: their surname reaches the text layer damaged in one letter "
        "-- 'GAJANlCie LJUBOMIR', 'RAKie NEĐELJKO', 'ZiVlC NOVAK' -- and a "
        "test that asks only about the first word of the line has nothing "
        "else to go on. Asking about the whole line does, because the rest of "
        "it is still in capitals. "
        "What is lost the other way is a handful of column scrambles. "
        "FineReader occasionally interleaves a name with the line beside it: "
        "'bra 1943. A V D O * / SEHIC' is Avdo Šehić with his given name "
        "left in the previous fighter's last sentence, and 'BAJICrođen / "
        "borac, MUJO' is Mujo Bajić with the birth verb wrapped into his "
        "surname. Both leave a name line one word long, and admitting those "
        "costs more than it recovers: the same setting cuts forty real "
        "biographies in half at the word 'SKOJ-a.', which this book prints at "
        "the head of a line whenever the scanner breaks a sentence there. The "
        "page says two things at once and only the word coordinates can "
        "separate them; neither stage has read it. "
        "The text layer has a second limit worth stating, because it is "
        "visible in every entry rather than in six of them. This printer "
        "letterspaced for justification, and set the surname and the given "
        "name at the same tracking as the letters within them, so "
        "'J O V A N O V I Ć V L A D I M I R' arrives from ``pdftotext -layout`` "
        "with no wider gap at the word boundary than inside the words. The "
        "boundary is real -- it is 6.3 points against 0.8 in the PDF's own "
        "word boxes -- but it is not in the text, so this stage closes the "
        "run up to 'JOVANOVIĆVLADIMIR', exactly as the independent extraction did, and "
        "leaves the split to a parser that can read coordinates."
    ),
))


_add("205_3", Layout(
    # PDF pages 2-68 of 71, printed pages 407-473.  Page 1 is the section
    # title; 69 is blank, 70 an index of the brigade's twenty People's Heroes
    # and 71 the half-title of the chapter that follows.
    pages=(2, 68),
    furniture=(E.FOLIO_LINE, _ORDINAL_ALONE),
    hanging_indent=False,
    caps_line=True,
    needs_body=True,
    # Four letters in five, as in the Latin printing and for the same two
    # reasons: the honorifics this volume prints inside the name ("РАДОЈКОВИЋ
    # др МИЛАН", "МИЛОСАВЉЕВИЋ прото ЈОВАН"), and the surnames the
    # scanner damaged in one letter ("ТзУКИЋ" for ЂУКИЋ, "МИЛОШЕВИТг" for
    # МИЛОШЕВИЋ).  Sixteen fighters turn on it and every one of them is a
    # person; nothing else in the book reaches four in five.
    caps_threshold=0.8,
    notes=(
        "Serbian in Cyrillic; the same roll as roster 164_14 -- the third "
        "proletarian (Sandžak) brigade on the day it was formed -- printed in "
        "the other script, in a different volume of the same series, and with "
        "a fuller biography for many of the same men: this one names the party "
        "and staff offices a fighter held, which the Latin printing does not. "
        "Nothing about the two texts says they are the same list, and this "
        "stage does not treat them as one; that they overlap almost entirely "
        "is a finding for the linkage rather than an input to it, and is "
        "exactly the sort of thing the corpus is being built to measure. "
        "902 entries against the independent extraction's 895."
    ),
))


#: The alphabetical divider of roster 137_34: a line carrying one letter, or
#: two where the letter is a Croatian digraph -- ``A``, ``B``, ``LJ``, ``NJ``.
#:
#: It has to be dropped rather than merely not read as an entry.  A book with a
#: hanging indent decides by the margin, and a divider stands at the margin, so
#: a line that is only "N" is either the head of a person with no given name or
#: a continuation of the person above; the segmenter takes the second reading
#: and files the letter at the end of somebody's biography.
#:
#: The case is not required, because on this scan the dividers for C, O and Š
#: come off the page in lower case while the rest do not.
_ALPHABET_DIVIDER = re.compile(r"^\s*[^\W\d_]{1,2}\s*$")

_add("137_34", Layout(
    # PDF pages 4-366 of 366.  Pages 1-3 are the compiler's preface, which
    # names people in running prose and is the reason the range is stated at
    # all: read as roster it yields the archivists he thanks.
    pages=(4, 366),
    # 360 and 361 are a second scan of 358 and 359.  Both pairs carry the
    # printed folios 922 and 923, which is how it was established and is
    # checkable by anyone who opens the file; the entries on them are the same
    # entries, down to the OCR ("Danin"/"Dänin"). The independent extraction found the
    # same duplication and named it 359-360, one page earlier, because its own
    # extractor counted from the first page of the roster rather than of the
    # file.
    skip_pages=frozenset({360, 361}),
    furniture=(E.FOLIO_LINE, _ALPHABET_DIVIDER),
    # Page 116 is the page that proves this is needed.  Its whole text block,
    # the "J" divider included, sits four columns right of the same block on
    # pages 115 and 117, so against a fixed margin of 0 not one of its lines
    # opens an entry and the page's twenty-seven fighters -- JELIĆ Milivoje
    # through JEVTOVIĆ Radomira Miodrag -- were filed inside the last man on
    # the page before.  Against a margin measured on the page itself they read
    # normally.
    auto_margin=True,
    # Four letters in five.  The margin is what decides where a person begins
    # in this book, so the capitals only corroborate, and holding out for all
    # of them costs two fighters whose surname reached the text layer with a
    # letter in the wrong case -- "SEKULiĆ Petrov Boško", "SAVKtfOVIĆ Mile"
    # -- each of whom was then read as the tail of the man above.  Nothing is
    # admitted in exchange: a continuation line in a hanging-indent book is
    # indented, and the margin has already ruled it out whatever its case.
    caps_threshold=0.8,
    notes=(
        "Serbo-Croatian in Latin script, and not the paragraph-and-capitals "
        "shape the other four rosters of this family take: the compiler set "
        "one fighter per paragraph with a hanging indent, surname in capitals "
        "and given name in title case -- 'BOROVIĆ Savin Damjan, 14. 3. 1921, "
        "Zavlaka, Donji Lapac, radnik, u NOB od 27. 7. 1941, komandir 2. "
        "čete, poručnik.' -- so the margin decides where a person begins "
        "and the capitals only corroborate it. "
        "The largest roster in this set and the third largest holding: 10,148 "
        "names by the compiler's own count in the preface, of which the text "
        "layer yields what is reported here. "
        "9,864 entries against the independent extraction's 9,851, and every one of the "
        "independent extraction's is here: the difference is entirely surplus, and it "
        "divides in two. Eight are fighters the independent extraction lost, most of them "
        "on a page whose text block is shifted -- see the note on "
        ":attr:`~acquire.znaci.entries.Layout.auto_margin` above -- and the "
        "rest to a damaged surname: 'Kl RINI Ivan', 'BOŽK . , i j a C Petra "
        "Mifić', a 'JOVANOVIĆ Savin M i l a n' the scanner letterspaced "
        "through the whole line. "
        "The other five are entries the book itself prints twice. The "
        "compiler's alphabetical run slips and returns -- KRSTIĆ Aleksandra "
        "Dušan is set on page 143, then KRSTONIĆ Dane, then KRSTIĆ "
        "Aleksandra Dušan again, word for word -- and this stage keeps both "
        "copies where the independent extraction kept one. That is deliberate. What a "
        "roster prints twice is a fact about the roster, and collapsing it "
        "here would silently do, on one book and by a rule nobody stated, the "
        "work the linkage exists to do and to report on. "
        "The independent extraction cataloged this file as a Cyrillic register "
        "of civilians killed by Chetniks; it is a Latin roll of a Partisan "
        "brigade's own fighters. See the registry note."
    ),
))

#: ``Н. Н.`` -- *nomen nescio*, the compiler's mark for a death he can record
#: but not name.  Matched with a following separator so that it cannot catch a
#: real surname beginning ``Н``, and with the space between the two letters
#: optional because the scan sets it both ways on facing pages.
#:
#: See :attr:`~acquire.znaci.entries.Layout.anonymous` for why these are kept.
_NN_CYRILLIC = re.compile(r"Н\.\s?Н[.,\s]")

_add("112", Layout(
    # Ten separately served parts, concatenated into one page numbering by
    # `extract`.  Six of them carry the register and four do not: part 1 is the
    # front matter and the historian's foreword, part 8 the summary tables,
    # part 9 the conclusion and part 10 the list of abbreviations, the sources
    # and the index of names.  The index is the one that has to be excluded
    # rather than merely ignored -- it is nothing but names, and read as roster
    # it would silently double the book.
    #
    # The six that remain are not a single list.  The compiler divides his dead
    # by who killed them, and prints each group under its own heading, and the
    # znaci.org split falls on those headings: one part per perpetrator. That
    # is not a filing convenience, it is the book's argument, and a record that
    # arrived without it would have lost the one thing this source says that
    # the others do not.  So the parts are declared as labeled sections and
    # the label rides on every entry.
    sections=(
        # "ЛИЦА КОЈА СУ СТРЕЉАЛИ СРПСКА ЖАНДАРМЕРИЈА И НЕДИЋЕВЦИ"
        ("zandarmerija_nedic", 31, 43),
        # "ЛИЦА КОЈА СУ СТРЕЉАЛИ ЉОТИЋЕВЦИ"
        ("ljoticevci", 44, 56),
        # "ЛИЦА СТРАДАЛА ОД ЧЕТНИКА"
        ("cetnici", 57, 177),
        # "ЛИЦА КОЈА СУ СТРАДАЛА ОД ЧЕТНИЧКИХ ОДМЕТНИЧКИХ ГРУПА ПОСЛЕ
        # ОСЛОБОЂЕЊА УЖИЧКОГ ОКРУГА"
        ("cetnicke_odmetnicke_grupe", 178, 182),
        # "ЗАРОБЉЕНИ ПАРТИЗАНИ КОЈЕ СУ ЧЕТНИЦИ ПРЕДАЛИ НЕМЦИМА"
        ("predati_nemcima", 183, 225),
        # "ЛИЦА КОЈА СУ СТРЕЉАЛИ НАРОДНООСЛОБОДИЛАЧКА ВОЈСКА И ОРГАНИ ВЛАСТИ"
        ("nov_organi_vlasti", 226, 255),
    ),
    furniture=(E.FOLIO_LINE,),
    # The book indents the opening line of each victim's paragraph and sets the
    # rest of it flush, which is the ordinary indented paragraph and the
    # opposite of the roll-call hanging indent every roster registered before
    # this one uses.  Three columns is the floor rather than the measurement:
    # the indent is five to seven columns and the continuations sit at zero or
    # one, so anything in that gap separates them, and the lower value leaves
    # room for the four pages where the scanner shaved a column off.
    hanging_indent=False,
    first_line_indent=3,
    # This printer letterspaces for emphasis and the scanner spreads it
    # further, so a surname arrives as "З А Р И Ћ" and a whole clause of a
    # biography as "борац 2. з л а т и б о р с к е чете".
    spaced_capitals=True,
    # Four letters in five, for the surnames the scan damages in one letter:
    # "МИЈ1ОРАД" for МИЛОРАД, "ИЈ1ИЋ" and "ИЈТИЋ" for ИЛИЋ, "ПАВЈ1Е" for
    # ПАВЛЕ -- Л read as Ј followed by a figure one, which is this scan's
    # commonest error and can fall anywhere in the word.
    caps_threshold=0.8,
    anonymous=_NN_CYRILLIC,
    notes=(
        "Serbian in Cyrillic; civilian and prisoner deaths in the Užice "
        "district, arranged not alphabetically but by who did the killing, and "
        "each victim given a paragraph of prose rather than a line of fields: "
        "'ЈЕРЕМИЋ МИЛОРАД, опанчар из Косјерића. Под принудом немачке "
        "полицијске чете стрељали га српски жандарми на Буковима 17. јула "
        "1941, (АЈ, Државна комисија, дос. 4187).' -- name, trade, home, the "
        "circumstance of the death, and an archival citation for it. "
        "The prose is what makes the layout different from the brigade rolls. "
        "A life written in sentences cites organizations by initialism, so a "
        "continuation line beginning 'КПЈ, борац Ужичког партизанског одреда' "
        "has the exact shape of a surname followed by an occupation and no "
        "reading of the words will separate them. The paragraph indent "
        "separates them completely: of the lines that read as names, "
        "eighty-eight stand at columns 0 to 2 and fifteen hundred at columns 4 "
        "to 15, with nothing in between, and every one of the eighty-eight is "
        "a continuation. "
        "1,863 entries against the independent extraction's 1,860, of which 1,857 agree "
        "with it word for word. Four of the surplus are victims the "
        "independent extraction lost to a rule this stage does not have -- it required "
        "the second word of an entry to be another capitalized name, which the "
        "honorific in 'ПЕТРОВ др БОРИС РУС' and 'СОКОЛОВ др ДИМИТРИЈЕ' "
        "defeats, as does the maiden-name marker in 'МАРКОВИЋ рођ. "
        "СТЕВАНОВИЋ (Илије) РУЖА'. Two are running heads: this volume sets its "
        "title and the author's name in the head of every page, the scanner "
        "reads them as anything at all ('Г1К* / ИПЛ ЈС. У ИМ&НИМА'), and on "
        "two pages the wreckage lands inside the text block at an indent an "
        "entry could have. "
        "Two victims are lost, both to a mark the scanner put in front of the "
        "surname -- an asterisk before ВЕСЕЛИНОВИЋ Б. ЧЕДОМИР, a vertical rule "
        "before ЖИВКОВИЋ О. ЗДРАВКО ЖАРАН -- which leaves the first word of "
        "the line no letters to be capitals. "
        "This roster carries a third opinion the others do not, and it is the "
        "compiler's own: page 256 prints a table of how many victims each of "
        "his six groups contains. Set beside it, this stage reads 95, 97, "
        "1,088, 290, 253 and 40 where the table says 95, 97, 1,052, 312, 252 "
        "and 39, and the independent extraction reads 95, 97, 1,083, 293, 252 and 40. "
        "Two of the six agree exactly with the table and two are within one. "
        "What the other two are worth noticing for is the direction: in every "
        "section the two independent readings of the printed list fall on the "
        "same side of the table and close to each other, which is what one "
        "would expect if the table and the list disagree in the book. It is a "
        "small instance of the thing this corpus exists to measure, and it is "
        "recorded here rather than reconciled: a summary that does not match "
        "the list beneath it is a property of the source. "
        "One caveat on the section labels, which is a limit of the model and "
        "not of the reading: a section begins where a heading is printed, and "
        "a heading can stand halfway down a page. Page 178 carries the last "
        "victim of the Chetnik list above the heading that opens the renegade "
        "list, and this stage labels the page rather than the line, so that "
        "one man is filed under the section that starts beneath him."
    ),
))


_add("44", Layout(
    # The roster proper starts on page 25, under the heading ДРАГАЧЕВЦИ. The
    # twenty-four pages in front of it are the title page and the imprint, the
    # dedication, the compiler's polemical foreword, his essay on the manner of
    # the dying, and the history of the Banjica camp -- prose throughout, and
    # prose that names people, so it has to be excluded rather than left to the
    # tests below. It is also where the eight worst false entries in the book
    # were: a foreword set in capitals for emphasis reads as one long name.
    pages=(25, 498),
    furniture=(E.FOLIO_LINE,),
    # There is no margin to read in this book, which is why the tests that
    # follow do all the work. The compiler sets his victims' paragraphs around
    # inset photographs, so the measure changes inside a single entry: a life
    # can begin at column 6 on one line and run at column 21 on the next, and
    # the narrative that surrounds it is inset exactly as far. Neither the
    # hanging indent nor its inverse means anything here.
    hanging_indent=False,
    # The scan letterspaces, and not only for emphasis: it spreads a surname
    # ("Ж и в к а"), a place ("у Ч а ч к у") and the odd whole clause.
    spaced_capitals=True,
    # Four letters in five, for this scan's habit of reading Л as Ј followed by
    # a figure one -- "МЈ1АДЕНОВИЋ", "ПАВЈ10ВИЋ", "ДРАГОСЈ1АВ" -- which can
    # fall anywhere in a surname and would otherwise cost the entry.
    caps_threshold=0.8,
    # What is left, once the margin is gone, is the name itself, and the book
    # prints it in a fixed shape the narrative around it never takes: surname
    # in capitals, father's name in the genitive in title case, given name in
    # capitals again -- ЈОВАНОВИЋ Вељка ЉУБИСАВ. Two capitalized words, and the
    # count is made in front of the comma or semicolon, because behind it the
    # life is full of them: a paragraph naming the KPJ, the NOP and the SKOJ
    # reaches any number one likes.
    caps_words=2,
    # Forty-five characters, which is what separates a name from a chapter
    # title in this book. The volume interleaves narrative chapters with its
    # lists and titles them in the same capitals it sets surnames in, running
    # the title straight on into the prose beneath, so the extracted line reads
    # "ХРАБРОСТ МАЈКЕ ДРАГИНЕ Била је Маја - Драгина, храбра, ..." and
    # satisfies every other test here. Of the 122 lines this bound rejects,
    # about 110 are those titles, the running heads, the table of contents and
    # the colophon.
    #
    # It was forty until roster 144 showed that a line ending in a broken word
    # may not be excused this test unless it is short enough to be a name (see
    # :func:`~acquire.znaci.entries.reads_as_a_name`). Six entries here run
    # their comma out to column 41 to 45 and were being admitted by that
    # excuse rather than by the bound -- "ПЕТКОВ ПАНТО из Добриње (Горњи
    # Милановац), стра-" is one -- so the bound was widened to where they
    # actually are. The two readings were compared entry by entry and are
    # identical: 2,581 people, the same 2,581.
    name_ends_within=45,
    notes=(
        "Radisav S. Nedović's memorial volume for the Čačak district: 498 "
        "pages served as fifteen separate files, with victim entries in "
        "fourteen of them rather than gathered into an appendix. It is the "
        "hardest book registered here, and it is hard for one reason: it is a "
        "narrative monograph and a nominal roll printed in the same types, on "
        "the same pages, one after the other. "
        "A victim is a paragraph -- 'ЈОВАНОВИЋ Вељка ЉУБИСАВ, земљорадник, "
        "рођен 1907. у Ђераћу; ухватили га Немци и отерали у Краљево, где су "
        "га стрељали 1942.' -- and so is a chapter of the surrounding prose, "
        "whose title is set in the same capitals as the surname and is not "
        "given a line of its own by the text layer. Nothing in the words "
        "separates them and there is no margin to appeal to, because the text "
        "wraps around inset photographs and an entry's own lines start at "
        "different columns. What separates them is where the name stops: a "
        "surname, a father's name and a given name are over inside forty "
        "characters and a chapter title followed by the opening of a sentence "
        "is not. See :attr:`~acquire.znaci.entries.Layout.name_ends_within`. "
        "2,581 entries. The independent extraction registers 2,555 for this file "
        "but its own output holds 2,585, and 2,585 is the comparable figure -- "
        "the registry records what its parser wrote and the file records what "
        "its extractor read. 2,530 of the independent extraction's entries are matched "
        "here once the two readings are compared through their OCR, and 2,338 "
        "agree character for character. The residue is roughly even and is the "
        "same residue on both sides: fifty-five entries there that this stage "
        "merged into a neighbor, fifty-one here that the independent extraction merged "
        "instead, and a dozen chapter titles surviving in each. "
        "The independent extraction reaches its "
        "figure with a vocabulary of biographical verbs -- рођен, стрељан, "
        "убијен, заклан -- and a list of words that may not be a surname; this "
        "stage reaches a figure half a percent away from it without knowing "
        "any Serbian at all. That the two agree so closely by such different "
        "means is the useful fact about this book, and neither reading is "
        "clean enough to be called the right one. "
        "The residue that is not headings is names the compositor broke across "
        "a column, 'ПАВЛИЋ Милосава РАДО-' above 'МИР - РАДЕ, поштански "
        "чиновник', which read as two lines is a victim followed by a second "
        "victim and counts one man twice. Twelve entries in the book are of "
        "that shape and all twelve are stitched: the hyphen the compositor "
        "left on the line above is not a guess about where the name ends, it "
        "is the printer's own statement that the word is not finished, and it "
        "is the one mark on the page this stage is entitled to read that way. "
        "See :func:`~acquire.znaci.entries.finishes_a_broken_word`."
    ),
))


_add("3kp", Layout(
    # The roster is the appendix, pages 4 to 126; page 3 is its title leaf and
    # the compiler's note on what the list covers, and pages 127 onward are the
    # table of contents, which is a page of capitalized chapter titles followed
    # by page numbers and would otherwise read as a hundred short people.
    pages=(4, 126),
    # Set in two columns, which is the whole difficulty of this book: read as
    # the text layer presents it, the first line of the left column and the
    # first line of the right one are a single line of text, and the two lists
    # are shuffled into each other a line at a time. The gutter is three
    # characters wide and wanders between columns 50 and 55 from page to page,
    # so it is found on each page separately.
    columns=2,
    furniture=(E.FOLIO_LINE,),
    # Nothing is indented. The compositor sets every line of an entry flush to
    # the column, continuations included, so the margin decides nothing here
    # and the name has to carry the whole of it.
    hanging_indent=False,
    # The scan letterspaces heavily, and not only the surnames: whole words of
    # the biography come out spread -- 'r o đ e n', 'z e m l j o r a d n i k',
    # 'p o g i n u o'. Only the capitals are rejoined, which is what this flag
    # governs; the lower-case spreading is left as the scan produced it,
    # because closing it up means deciding where the words were, and the entry
    # boundaries do not depend on it.
    spaced_capitals=True,
    # A fighter is 'ALEKSIĆ Lazara ĐURO' -- surname in capitals, father's name in
    # the genitive in title case, given name in capitals -- and the
    # continuation lines are the biography, which opens with a lower-case verb
    # or a date. Two capitalized words in front of the comma is what separates
    # them. It costs the five fighters the committee could name only one way,
    # 'ANTONIO, Italijan' and 'MILE »Crni«' among them; admitting one
    # capitalized word instead costs three hundred continuation lines, which
    # is the worse trade by two orders of magnitude.
    caps_words=2,
    # The one heading the book sets in the roster itself, over the fighters
    # decorated as People's Heroes. The scan breaks it after the J often
    # enough that the truncation has to be named beside it.
    not_surname=frozenset({"NARODNI", "RODNI"}),
    notes=(
        "The Third Krajina Proletarian Brigade's roll of its dead, printed as "
        "the appendix to the brigade's history and giving, for each fighter, "
        "surname, father's name and given name; year and place of birth with "
        "the district; occupation; nationality; the date he joined the "
        "movement and the date he joined the brigade; Party or Youth League "
        "membership; rank or duty; and the date, place and circumstances of "
        "his death, with the place of burial where it was known. "
        "2,285 entries against the independent extraction's 2,295, and the "
        "residue on both sides is small and legible. Fourteen of the "
        "independent extraction's entries are not matched here: four are fighters it "
        "could name only by a given name or a nom de guerre -- 'ANTONIO, "
        "Italijan', 'MILE »Crni«' -- which two capitalized words cannot admit, "
        "and the other ten are entries whose surnames this scan destroys -- "
        "'J u r f i L i v i L aorisava' for JURIŠIĆ Borisava -- and which "
        "the independent extraction repaired by hand from a table of corrections written "
        "for this one file. A wrecked surname does not open anything, so most "
        "of those ten are still on the page, read as part of the entry above "
        "them. Four entries here are unmatched there, and all four are the "
        "same kind of wreckage read the other way round. "
        "This is the first roster registered whose difficulty is geometry "
        "rather than vocabulary: nothing about the words of a line decides "
        "anything until the page has been cut apart at its gutter, and once it "
        "has been, three ordinary tests are enough."
    ),
))


_add("383", Layout(
    # "Pregled palih i umrlih boraca", pages 244 to 309: the nominal list at the
    # back of a brigade history whose first two hundred pages are narrative.
    pages=(244, 309),
    # Two columns, the gutter three or four characters wide and near the middle
    # of the measure on every page of the list but the first.
    columns=2,
    furniture=(E.FOLIO_LINE,),
    # Flush left throughout, continuations included.
    hanging_indent=False,
    # The scan letterspaces the capitals and only the capitals: "A R B A N A S
    # Nikole L J U B A N , 1925" is one line of this book. Rejoining them is
    # what makes the surname a word again.
    spaced_capitals=True,
    # One capitalized word, not two, although the book prints two. Where the
    # surname and the given name are both letterspaced and nothing stands
    # between them -- "B A J I Ć L J U B A N , 1922" -- the text layer leaves
    # a single space between the R and the L, exactly as it leaves one between
    # the letters of each word, and the two names are rejoined into one token.
    # Requiring two of them would delete every fighter set that way, about
    # eighty of them; requiring one costs the continuation lines that open with
    # an acronym, and those can be named.
    not_surname=frozenset({"KPJ", "SKOJ", "NOV", "NOP", "NOR", "NOO",
                           "AVNOJ", "ZAVNOH", "POJ", "NOVJ"}),
    notes=(
        "The Eighth Banija Assault Brigade's list of its dead and of those who "
        "died of their wounds, giving surname, father's name and given name "
        "with any nom de guerre; year of birth; village and kotar; occupation; "
        "nationality; Party or Youth League membership; the date he joined and "
        "the duty he held; and the date, place and battle he was killed in. "
        "1,075 entries against the independent extraction's 1,073, and every one "
        "of the independent extraction's is matched here; two of ours are unmatched "
        "there. "
        "Page 244 is the page this list was worth reading for. The "
        "letterspacing stretches its left-hand column so far that on a dozen "
        "lines it reaches the right-hand one, and the channel it leaves is "
        "printed through on twelve of the page's forty-seven lines, which for "
        "a long time read as no gutter at all and cost eleven entries. It is "
        "now cut where those twelve are set aside and the remaining thirty-"
        "five are measured, which is the same reading every other page of the "
        "list gets and needs only that the allowance be spent a line at a "
        "time. See "
        ":func:`~acquire.znaci.entries.split_columns`. "
        "The useful thing this book showed is what a compositor's hyphen is "
        "worth. It breaks a name across the fold of a column -- 'BABIĆ "
        "Miloša MILENKO LI-' at the foot of the left column, 'ČAN, 1923, "
        "Gornje Selište' at the head of the right -- and the second half is a "
        "capitalized word followed by a year and a place, which is what every "
        "entry in the book looks like. Nine fighters were being counted twice "
        "that way until the hyphen was read as what it says. See "
        ":func:`~acquire.znaci.entries.finishes_a_broken_word`."
    ),
))


_add("811", Layout(
    # Two lists, and the book itself names them: SEZNAM BORCEV heads page 827
    # and runs to 848, PADLI heads 849 and runs to 852. Page 853 opens
    # REGISTER KRAJEV, IMEN IN ENOT, the index of places, names and units,
    # which is a column of capitalized words followed by page numbers and would
    # otherwise read as several hundred very short people. The two lists are
    # kept apart because the book keeps them apart: it says in its closing note
    # that the fallen are deliberately not entered in the main roster, so a
    # reader who pooled them would not be double-counting, and one who did not
    # know that might think he was.
    sections=(("SEZNAM", 827, 848), ("PADLI", 849, 852)),
    # Two columns. This is the book that showed what a scanned column really
    # is: the right-hand column of page 836 sits seven characters further left
    # at the foot than at the head, so there is no such thing as its indent,
    # only its indent hereabouts. See
    # :func:`~acquire.znaci.entries.deskew`.
    columns=2,
    furniture=(E.FOLIO_LINE,),
    # 'Bole Vladko, 3. 5. 1921, Dolina — Trst': the Slovene books set their
    # names in title case, not in capitals, so the capitals test has nothing to
    # work on and the indent has to carry the entry boundary by itself.
    title_case=True,
    hanging_indent=True,
    # The roster ends in fifteen lines of the committee's apology for its
    # incompleteness, set across both columns at the foot of page 848 -- the
    # one page of the two lists that cannot be cut apart, because a note half
    # the page long leaves no gutter under it. The whole page is therefore
    # dropped, taking the eleven fighters above the note with it. This stop
    # line no longer has that page to act on and is kept for the reason it
    # would be needed again: the committee's prose is the only prose in either
    # list, and a page that did cut would otherwise read it as people.
    page_stop_lines=(re.compile(r"^\s*Odredovemu odboru"),),
    notes=(
        "The Istrian Detachment's monograph, whose two back-matter lists are "
        "the roster of its fighters and the roll of its dead. A fighter is "
        "given as name, date of birth and birthplace with its municipality "
        "after a dash; one of the dead is given as name, date and place of "
        "birth, and the date, place and manner of death -- killed in action, "
        "captured and shot, hanged, died in hospital, missing. "
        "1,188 entries in the roster and 79 among the dead, 1,267 in all, "
        "against the independent extraction's 1,193 and 83. Seventeen of its "
        "entries are unmatched here and eight of ours there, and they are "
        "of three kinds: the eleven fighters on page 848, which cannot be cut "
        "apart because the committee's closing note fills half of it and "
        "leaves no gutter, and which are dropped with the page rather than "
        "read shuffled together as the text layer presents them -- six of them "
        "would, read that way, match the independent extraction's entries under "
        "a fuzzy comparison while being, in fact, two people apiece; the "
        "scan's own wreckage, 'Pr ež elj Kri stina-Mar ij an a' for Preželj "
        "Kristina-Marijana; and entries at a place where the page is warped "
        "rather than merely tilted, where no reading of the left edge is right "
        "for both an entry and the line turned over beneath it, so that a "
        "second line is read as a person or a first is read as part of the "
        "person above. "
        "This is the roster the straightening was written for, and what it is "
        "worth can be read off that residue: leaving the columns as the "
        "scanner tilted them leaves fifty-one of the independent extraction's entries "
        "unmatched here, and straightening them leaves twelve."
    ),
))

_add("813", Layout(
    # Two lists again, and again the book heads them itself: SEZNAM stands over
    # page 509 and the roster runs to 517, PADLI V ŠERCERJEVI BRIGADI over 518
    # and the dead run to 523.  Page 524 opens KAZALO KRAJEV, IMEN IN ENOT, an
    # index of places, names and units, whose left-hand entries -- "Afrika --
    # 67, 118, 226, 324" -- are a capitalized word followed by figures and
    # would read as people.
    sections=(("SEZNAM", 509, 517), ("PADLI", 518, 523)),
    # Two columns, and the same title-case setting as roster 811: "Mlakar
    # Zvonimir, Železna Kapla", surname, given name, place, with the nom de
    # guerre attached to the given name by a hyphen where the fighter had one.
    columns=2,
    furniture=(E.FOLIO_LINE,),
    title_case=True,
    hanging_indent=True,
    # The PADLI list is not a list of people but a list of engagements, each
    # headed by the place and the date -- "PADEŽ NAD BOROVNICO / 13. oktobra
    # 1942", "MOKRC / 6. novembra 1942" -- with the men who died there beneath
    # it.  The heading is set in capitals and the entries are not, which is the
    # whole of the difference and is enough: the pattern allows the figures and
    # the punctuation a heading may open with and then demands two capitals in
    # a row, and no title-case name gives it two.
    #
    # These headings are dropped rather than kept, which loses the grouping the
    # independent extraction recorded as a third field.  It is a real loss and it
    # is taken deliberately: the segmenter's contract is a list of entries, and
    # a heading that applied to the six men under it is not an entry.  What it
    # says about them -- where and when they died -- is a parse-stage fact
    # about six records, and the stage that wants it can read it off the page
    # it is printed on.
    stop_lines=(re.compile(r"^[^a-zčćšžđ]*[A-ZČĆŠŽĐ]{2,}"),),
    # Slovene, and wrapped the same way as roster 163_10: "Kastelic Franc-Ivan,
    # Storovo" / "na Blokah", where the tail alone is a preposition and a
    # capitalized place and reads as a fighter.
    dangling_tail=_SLOVENE_DANGLING,
    # This compiler does not use N. N.  Where he is recording deaths he could
    # not put names to he says how many there were, in words -- "Dva neznana
    # borca", "dva neznana borca", "en neznan borec" -- and the number is the
    # only part of it that varies.  Matched case-insensitively because the book
    # capitalizes the phrase where it opens a group and not where it does not.
    anonymous=re.compile(r"(?i)^(en|dva|trije|štirje)\s+neznan"),
    # One below the default, and the whole of the reason is "Ule Franc": a
    # fighter of the Babno Polje engagement for whom the book has a surname and
    # a given name and nothing else, nine characters in all.  The floor exists
    # to drop fragments, and the fragments this book produces are the tails of
    # wrapped place names, which the dangling test catches on structure long
    # before a length test would see them.
    min_chars=9,
    notes=(
        "Šercerjeva brigada, the Slovene partisan brigade's own monograph. "
        "Two lists: a roster of the volunteers of the brigade's first months, "
        "from its founding on 6 October 1942 to the end of February 1943, and "
        "a list of those killed in it to the end of 1943, arranged under the "
        "engagement each man died in. "
        "An entry gives a surname, a given name, often a nom de guerre, and a "
        "place; it gives no date of birth, so this roster carries less than "
        "roster 811 does. "
        "538 entries in the roster and 200 among the dead, 738 in all, against "
        "the independent extraction's 538 and 199. The roster matches entry for "
        "entry. Among the dead one of the independent extraction's entries is unmatched "
        "here and two of ours there: 'Kowalski, Poljska', which is printed "
        "indented under a heading rather than at the margin, so that with no "
        "entry open above it there is nothing for an indented line to continue "
        "and it is dropped as heading wrap; and the scan's own wreckage, "
        "'Dragan j ih selih Ä' for Draganjih selih."
    ),
))

_add("767", Layout(
    # SEZNAM CANKARJEVCEV heads page 818 and the roster runs to 849; PADLI
    # heads 850 and the dead run to 864.  Page 865 opens KAZALO KRAJEV, ENOT
    # IN IMEN.
    sections=(("SEZNAM", 818, 849), ("PADLI", 850, 864)),
    columns=2,
    # The two section headings are the book's own, and the layout has already
    # said where they are: naming them here keeps them from being read as the
    # first person of each list, which is what a heading standing at the head
    # of a column otherwise becomes.
    furniture=(E.FOLIO_LINE, re.compile(r"^\s*(SEZNAM CANKARJEVCEV|PADLI)\s*$")),
    # 'Adamič Bojan, 1920, Brno' in the roster, 'Avsec Jože-Branko, Stružnica
    # 1921—1944' among the dead: surname, given name, nom de guerre where there
    # is one, and then either a year and a place or a place and the years of
    # birth and death.  Title case throughout.
    title_case=True,
    hanging_indent=True,
    dangling_tail=_SLOVENE_DANGLING,
    # 'Tomšič Ivan,' and 'Ule Viktor,' are printed with nothing after the
    # comma: the compiler had a name and no place, and both are twelve
    # characters or fewer once the trailing comma is stripped.
    min_chars=9,
    notes=(
        "Cankarjeva brigada, the Slovene partisan brigade's own monograph, and "
        "the largest of the Slovene rosters read here. Two lists: the "
        "brigade's members, with a year of birth and a home place, and its "
        "dead, with a home place and the years of birth and death. "
        "2,895 entries, 2,113 in the roster and 782 among the dead, which is "
        "the independent extraction's count in both lists exactly. Five entries "
        "in each list are unmatched in the other and one among the dead, "
        "eleven records out of two thousand nine hundred, and every one of "
        "them is a name the scan destroyed rather than a name either reading "
        "put in the wrong place. "
        "This roster is what showed what the margin tolerance was costing. An "
        "entry whose place name runs over is turned in by a single space here, "
        "which is inside the tolerance, so the tail read as a fresh person -- "
        "'Bregar Drago-Ludvik, 1914,' and then 'Potok pri Gor. Straži'. "
        "Tightening the tolerance is not the answer, because elsewhere on "
        "these same pages a genuine entry is itself turned in by a space; "
        "asking whether the line above had finished is, and it took this list "
        "from twenty-two spurious entries to none. See "
        ":func:`~acquire.znaci.entries.the_tolerance_is_carrying_it`. "
        "Page 850 is why this roster was worth the trouble. It is set so tight "
        "that the gutter is two characters wide and the ragged right edge of "
        "the left-hand column fills it on five lines out of thirty-nine, which "
        "read as five full-measure lines and made the page unreadable as "
        "columns; it is now cut because those five are scattered down the page "
        "rather than blocked at its head, which is what says they are the edge "
        "of a column and not printer's furniture. See "
        ":func:`~acquire.znaci.entries.split_columns`."
    ),
))

_add("782", Layout(
    # SEZNAM GUBČEVCEV heads page 980 and the roster runs to 1016; PADLI heads
    # 1017 and the dead run to 1028.  Page 1030 opens REGISTER IMEN, KRAJEV IN
    # ENOT.
    sections=(("SEZNAM", 980, 1016), ("PADLI", 1017, 1028)),
    columns=2,
    furniture=(E.FOLIO_LINE, re.compile(r"^\s*(SEZNAM GUBČEVCEV|PADLI)\s*$")),
    # 'Adamič Franc, 1922, Gabrovka'; among the dead, 'Ahlin Karel,
    # Gabrovka, 1901—1944'.  Title case throughout.
    title_case=True,
    hanging_indent=True,
    dangling_tail=_SLOVENE_DANGLING,
    # This committee wrote down what it had. Where that was a surname and
    # nothing else it wrote the surname -- 'Kosar', 'Moder', 'Stepec',
    # 'Zibic' -- and the independent extraction keeps every one of them, so a
    # two-word rule would delete about a dozen fighters from a list whose whole
    # point is that it is the unit's own count of itself.
    min_words=1,
    min_chars=5,
    notes=(
        "Gubčeva brigada, the Slovene partisan brigade's own monograph. Two "
        "lists: the brigade's members, with a year of birth and a home place "
        "given as village and municipality, and its dead, with the same and "
        "the years of birth and death. "
        "3,004 entries, 2,375 in the roster and 629 among the dead, against "
        "the independent extraction's 3,011. Seventeen of its entries are "
        "unmatched here and ten of ours there. "
        "The residue is almost all one page. On page 1015 the scan is warped "
        "rather than tilted, and a block of eight entries in the middle of the "
        "left-hand column stands two characters further right than the entries "
        "above and below it; read against the page's margin they are turned-"
        "over lines, so eight fighters are read into the one above them. "
        "Straightening handles a column that leans -- see "
        ":func:`~acquire.znaci.entries.deskew` -- and cannot handle a column "
        "that buckles, because there is then no single edge to straighten to. "
        "This roster is what showed that the dangling-tail list was being "
        "asked the wrong question about half its own contents: the abbreviated "
        "forms in it -- 'Sv.', 'Zg.', 'Gor.', 'Dol.' -- had their full stops "
        "stripped before the lookup and so could never match, and it prints "
        "enough of them for the failure to be visible. See "
        ":data:`~acquire.znaci.entries._STRIP_FROM_DANGLING`."
    ),
))


_add("825", Layout(
    # SEZNAM V GRADNIKOVI (GORIŠKI) BRIGADI PADLIH BORCEV heads page 840 and
    # the dead run to 848.  Page 849 opens SEZNAM DRUGIH BORCEV GRADNIKOVE
    # (GORIŠKE) BRIGADE, which is the whole brigade and not a casualty list;
    # the independent extraction stopped at 848 and so does this.
    sections=(("PADLI", 840, 848),),
    # Three, not two.  The only roster registered here set that way, and the
    # narrowest: the gutters are about two characters, which is why the
    # least-allowance walk in `split_columns` matters to this book.
    columns=3,
    furniture=(E.FOLIO_LINE,
               re.compile(r"^\s*(SEZNAM V GRADNIKOVI|BORCEV)")),
    # 'Arh Anton 1908' and then 'Labinje' on the line beneath.  Title case,
    # and no punctuation at all -- not even a comma between the year and the
    # place.
    title_case=True,
    hanging_indent=True,
    dangling_tail=_SLOVENE_DANGLING,
    # 'Lah Alojz' is nine characters and is a person.  Below nine this book
    # gains nothing: dropping to four recovers three bare surnames the
    # compiler printed without a given name and admits a fragment in exchange,
    # for a net of one entry either way.
    min_chars=9,
    notes=(
        "Gradnikova (Goriška) brigada, the Slovene partisan brigade's own "
        "monograph. One list is taken from it, the brigade's dead, each entry "
        "a name, sometimes a year of birth, and a home place on the line "
        "beneath. "
        "806 entries against the independent extraction's 798. Twenty-one of its "
        "entries are unmatched here and twenty-nine of ours there. "
        "The residue is the scan's character grid rather than the book. "
        "`pdftotext` reports a position in whole characters, so on a sheet "
        "that lies a degree out of true the rounding tips over partway down "
        "the page and every measurement taken from the edge moves by one. "
        "Page 844 comes back with its continuations one character in where "
        "the book sets them two, and pages 840 and 842 come back with entries "
        "one character in where the book sets them flush -- the same "
        "displacement, in the same book, meaning opposite things. The margin's "
        "tolerance is what lets an entry stand where the scan put it, and it "
        "cannot be granted to one page and refused to the other, because "
        "nothing on the line distinguishes them: this book prints no commas, "
        "so the one piece of evidence that settles the matter elsewhere is "
        "absent. See "
        ":func:`~acquire.znaci.entries.the_tolerance_is_carrying_it`, whose "
        "docstring records what else was tried. "
        "The tolerance is left granted, which is the cheaper mistake: a "
        "turned-over place name read as a person of its own leaves a fragment "
        "in the list and the person above it intact, where refusing the "
        "tolerance joins two people into a single record and destroys both. "
        "A further four entries are lost on page 845, where the third column "
        "leans far enough left to cross into the second."
    ),
))


_add("d1pb", Layout(
    # POPIS BORACA IZ DALMACIJE U PRVOJ PROLETERSKOJ NOU BRIGADI heads page 2
    # and the biographies run to 285.  DODATNI SPISAK heads 286 and runs to
    # 289, where BILJEŠKA AUTORA closes the book.
    sections=(("MAIN", 2, 285), ("DODATNI", 286, 289)),
    columns=3,
    furniture=(E.FOLIO_LINE,),
    # A life here is a paragraph of continuous prose that runs from one column
    # into the next and from one page into the next, and it is set justified to
    # a narrow measure, so its lines all begin at the same place. There is no
    # margin to read: the opening line is indented three characters and so is
    # nothing else, but the indent survives the column cut only where the cut
    # falls exactly, and it does not always.
    hanging_indent=False,
    # The supplementary list letterspaces names for want of anything to put
    # between them -- 'B R A J K O V I Ć Lovre J U R E', 'Ž U P A N I Ć . . .
    # MILICA' -- and the main list does it under pressure at the end of a line.
    spaced_capitals=True,
    # Surname in capitals, father's name in the genitive in title case, given
    # name in capitals: 'ANIĆ Ivana SREĆKO'. In the supplementary list the
    # father's name was not known and the compiler set an ellipsis in its
    # place, 'ALEBIĆ . . . STRAHINJA', which leaves the two capitalized words
    # standing where they were.
    caps_words=2,
    # Deliberately not `name_ends_within`. It is what roster 44 needs to keep a
    # chapter title out of the roll, and this book has no chapter titles: it is
    # a roll and nothing else. Imposing it here costs 236 entries, because the
    # measure is narrow enough that an opening line often ends before the name
    # does -- 'ANTUNOVIĆ Jovana MIĆO' fills the line and the comma that would
    # have closed the name falls on the next one.
    notes=(
        "Dalmatians in the First Proletarian Brigade: a biographical roll, "
        "one paragraph a fighter, giving father's name, year and place of "
        "birth, occupation, and then the man's war from unit to unit and "
        "battle to battle -- by a long way the richest prose of any roster "
        "registered here. A supplementary list on the last four pages carries "
        "the fighters whose details reached the editors too late, in a couple "
        "of lines apiece. "
        "1,199 entries, 978 in the main roll and 221 in the supplement, "
        "against the independent extraction's 1,295 and 161. "
        "This is the one roster where the independent extraction's reading is better than "
        "this one, and the reason is in the extraction and not the "
        "segmentation. It read the PDF through PyMuPDF and had every glyph's "
        "coordinates; this project reads `pdftotext -layout`, which reports a "
        "position in whole characters. Three columns to a page leaves the "
        "gutters about two characters wide, and on sixty-nine of the two "
        "hundred and eighty-eight pages two of the three come back a single "
        "space apart or with no white between them at all. Twenty-nine of "
        "those are read anyway, at a one-character gutter, which is granted "
        "only where a two-character one cannot be found and only where the "
        "widths it produces are three columns rather than two columns and a "
        "sliver. The remaining forty are dropped whole, which is where most "
        "of the missing entries are: reading them costs more than it recovers, "
        "manufacturing people who are the left half of one life and the right "
        "half of another. "
        "See :func:`~acquire.znaci.entries.split_columns` and "
        ":func:`~acquire.znaci.entries.the_columns_are_of_a_measure`. "
        "The supplement runs the other way: 221 entries here against 161 "
        "there, because its lines are short and its names are set with an "
        "ellipsis where the father's name is missing, which the independent extraction's "
        "own name test did not expect."
    ),
))


_add("803", Layout(
    # The front of the book is a regional history of the war; the roll begins
    # on page 165 and runs to 468, where a bibliography closes it.  The
    # independent extraction read the same range.
    pages=(165, 468),
    columns=2,
    # 'Poginuli borci', 'Žrtve fašističkog terora' and 'Spomen obilježja' are
    # running heads and not section openings: the book takes one village at a
    # time and gives it all three in turn, so they come round again and again
    # and cannot be page ranges.  Taken out as furniture rather than left to
    # be swept into whichever biography was open at the foot of the page
    # before.  It costs one entry and cleans a hundred.
    furniture=(E.FOLIO_LINE,
               re.compile(r"^\s*(Poginuli borci"
                          r"|Žrtve fašističkog terora"
                          r"|Spomen obilježja)\s*$")),
    # 'ANTE RADIĆ pok. Mate rođen je 1907. godine u Cisti Provo.
    # Zemljoradnik. Hrvat.' and then several sentences of what he did and how
    # he died -- a paragraph apiece, set flush, with nothing between one and
    # the next but the capitals the next one opens with.
    hanging_indent=False,
    caps_words=2,
    # Deliberately not `name_ends_within`: this book punctuates nothing in the
    # opening line.  The name is followed by the father's, in the genitive
    # after 'pok.' for the dead father, 'ž.' for a wife, or bare as a
    # patronymic, and then 'rođen je' with no comma anywhere.
    #
    # The memorial matter is where the village's monuments and plaques are
    # described, and it is prose set under headings in full capitals -- SPOMEN
    # PLOČA, SPOMEN GROBNICA -- which read as names and open entries that then
    # swallow the paragraph under them.  It always opens with the local branch
    # of the veterans' association naming itself, so the page is stopped
    # there.  That is what a page stop is for and it is enough: 22 false
    # entries go and not one real one, the count of the independent extraction's entries
    # left unmatched standing where it was.
    page_stop_lines=(re.compile(r"^\s*(MJESNO UDRUŽENJE|OPĆINSKI ODBOR)\b"),),
    notes=(
        "Imotska krajina in the war: a regional volume whose second half is a "
        "roll of the dead, village by village, each village given its fallen "
        "fighters, then its victims of fascist terror, then its monuments. An "
        "entry is a paragraph -- name, father, date and place of birth, "
        "occupation, nationality, and then how the person joined and how they "
        "died -- and it is the fullest prose of any two-column roster here. "
        "940 entries against the independent extraction's 949. Seventeen of ours "
        "are unmatched there and twenty-six of theirs here. "
        "Eleven of our seventeen are people the independent extraction missed, and they "
        "are all missed for the same reason: its name test wanted 'rođen je' "
        "and the scan gave it 'rođen ie', 'rcđen je', 'roaen je'. Two more "
        "are the opening lines of the two poems the book prints among the "
        "graves. "
        "The twenty-six it has and this does not are on the ninety-two pages "
        "of the three hundred that cannot be cut into columns at all. This is "
        "the most tightly set book registered here: its gutter is one "
        "character of the text layer on twenty-nine pages and none at all on "
        "those ninety-two, where the ragged right edge of the left-hand "
        "column runs into the right-hand column's margin. Such a page is "
        "dropped rather than read as one column, because read as one column "
        "every line of it is two people's lines printed end to end. See "
        ":func:`~acquire.znaci.entries.the_columns_are_of_a_measure`, which "
        "this roster is what settled."
    ),
))

#: A letter of the alphabet standing alone on its line.
#:
#: Every roster set alphabetically prints these, and they are headings rather
#: than names.  They cost nothing at the head of an entry -- one letter is not
#: two capitalized words -- but at the foot of one they are swept in as a
#: continuation, so the last person under A ends with a stray B.
#:
#: Any letter, in any alphabet and either case.  The case is not a test worth
#: making: a divider is one character standing by itself on a line, and four of
#: roster 144's ten come out of the scanner lower-cased -- ``c`` for Č, ``s``
#: for Š, ``z`` and ``t`` for Z and Ž -- because a single glyph has no word
#: around it to tell the recognizer which case it is looking at.  Nothing else
#: in these books is one letter alone on a line, so the wider pattern costs
#: nothing: it leaves roster 160_110, the only other roster that asks for it,
#: at exactly the 8,907 entries it read before.
_SECTION_LETTER = re.compile(r"^\s*[^\W\d_]\s*$")

_MONOGRAPH_ROLL = Layout(
    # The brigade monograph's own roll of the dead, at the back of the volume;
    # 381 is its table of contents.
    sections=(("POGINULI-MONOGRAFIJA", 327, 380),),
    furniture=(E.FOLIO_LINE, _SECTION_LETTER),
    # Set the other way round from the two separate-title files: one column to
    # the page, the name flush and the rest of the biography indented five.
    hanging_indent=True,
    caps_words=2,
    spaced_capitals=True,
    # The compositor did not keep one left margin down the volume: pages 374 to
    # 377 set the entries flush, 378 indents every one of them two characters,
    # and a fixed margin read from the first page of the span therefore takes
    # the whole of 378 for continuation and returns nothing from it.  That is
    # where twenty-one of the twenty-eight VUKELIĆ entries were: the surname
    # is a village's worth of one family from Ljubovo and Bunić, and losing the
    # page lost them together, which is what made the loss visible.
    auto_margin=True,
)

_add("160_110", Layout(
    # Three PDFs, in the order `Roster.parts` states them, 382 global pages.
    # 110_7 (1-133) and 110_8 (134-320) are the two halves of a separate
    # nominal-roll title; 321-326 are the table of contents of the memoir
    # volume the third file comes from, and 327-380 are that volume's own roll.
    sections=(("POGINULI", 1, 133), ("PREŽIVJELI", 134, 320)),
    columns=2,
    furniture=(E.FOLIO_LINE, _SECTION_LETTER),
    # 'BOGDANOVIC MILE MILE rođen 1914. u Gainama - D. Lapac. U NOB-1941. ...',
    # set flush with a blank line between one person and the next.
    hanging_indent=False,
    caps_words=2,
    # The text layer breaks a good many of these names into single letters --
    # 'KOVAČI J 0 2 EF', 'MILOJKOVIĆ TIHÖ m, r a MILOVAN' -- and a name so
    # broken does not read as two capitalized words.  Closing the runs up
    # recovers six entries and costs none.
    spaced_capitals=True,
    bound_with=(_MONOGRAPH_ROLL,),
    notes=(
        "The 2nd Lika Proletarian Brigade, and the first roster here whose "
        "parts are set differently enough to need two layouts. The two files "
        "of the separate nominal roll are in two columns with the entries "
        "flush; the third file is the brigade monograph, one column with the "
        "biographies indented under the name. There is no single reading that "
        "serves both, so the second is stated in `bound_with`. "
        "8,907 entries -- 2,814 fallen and 4,571 surviving from the separate "
        "title, 1,522 fallen from the monograph -- against the independent "
        "extraction's 8,896, which it emitted as 8,899 lines: 2,811 and 4,561 "
        "from the two files of the separate title and 1,527 from the "
        "monograph. The comparison below is against those lines. "
        "Twenty-four of theirs are unmatched here and thirty-two of ours "
        "there. Twenty-six of our thirty-two are people the independent "
        "extraction missed for reasons of its own: ten have surnames the text layer "
        "letterspaces -- 'PE TRO VIC SAVO', 'MA RI NO VIC PETRA MARKO' -- "
        "which its name test could not read, seven are entries the book "
        "itself cuts short -- 'LAKIĆ VESELIN nema drugih podataka.' -- which "
        "it read as too little to be a person, and the other nine are ordinary "
        "OCR damage that happened to fall on the two projects differently. "
        "Six of the thirty-two are ours to answer for. This book separates "
        "one person from the next by a blank line and nothing else, and the "
        "text layer now and then puts a blank line inside a biography as "
        "well; where the half below it happens to open with two capitalized "
        "words -- 'NOB-1941. Borac 3. bataljona. RVI penzioner' -- it is read "
        "as a person. Six of eight thousand nine hundred, and the obvious "
        "repair, refusing a first word with a digit in it, was measured "
        "across every roster registered here and is much worse than the "
        "disease: the scan gives 'VUL0V1Ć' and 'M1LANKA' for real surnames, "
        "and the rule loses 186 entries to save 6."
    ),
))

_add("bs", Layout(
    # Twenty-three PDFs and one unit apiece: every file of this roster opens on
    # its own divider page -- a title in full capitals and a paragraph of the
    # unit's strength -- and the labels below are those titles.  Pages 1-3 are
    # the poem, the decree and a paragraph of prose about who served on the
    # Supreme Staff; the roll proper begins on page 4.
    sections=(("VRHOVNI-STAB", 4, 27),
              ("UMETNICI-BORCI", 28, 36),
              ("STAB-1-PROL-DIV", 37, 50),
              ("STAB-2-PROL-DIV", 51, 59),
              ("STAB-3-UDARNE-DIV", 60, 69),
              ("STAB-7-BANIJSKE-DIV", 70, 78),
              ("1-PROLETERSKA", 79, 188),
              ("2-PROLETERSKA", 189, 261),
              ("3-PROLETERSKA-SANDZACKA", 262, 325),
              ("4-PROLETERSKA", 326, 423),
              ("5-PROLETERSKA-CRNOGORSKA", 424, 505),
              ("6-ISTOCNOBOSANSKA", 506, 548),
              ("10-HERCEGOVACKA", 549, 625),
              ("3-KRAJISKA", 626, 713),
              ("7-BANIJSKA", 714, 754),
              ("1-DALMATINSKA", 755, 821),
              ("8-BANIJSKA", 822, 861),
              ("2-DALMATINSKA", 862, 945),
              ("3-DALMATINSKA", 946, 1018),
              ("16-BANIJSKA", 1019, 1047),
              ("7-KRAJISKA", 1048, 1104),
              ("1-MAJEVICKA", 1105, 1130),
              ("CENTRALNA-BOLNICA", 1131, 1170)),
    columns=2,
    furniture=(
        E.FOLIO_LINE,
        # The running head, in every spelling the scan gives it.
        re.compile(r"Viktor\s*Ku[čc]an"),
        # The divider title.  A line of nothing but capitals, spaces and stops
        # is a heading in this book and never an entry: an entry's first line
        # always reaches the comma that ends the name and goes on in lower
        # case.  Matched over the whole volume it picks out exactly the
        # twenty-three divider titles and nothing else. Without it the title
        # opens an entry and the strength paragraph beneath it -- a page of
        # prose -- is filed as that person's life.
        re.compile(r"^\s*[A-ZČĆŠŽĐ][A-ZČĆŠŽĐ. ]{7,}$"),
    ),
    hanging_indent=True,
    # 'ANĐELKOVIĆ Mihajla ČEDOMIR, borac 2. čete 3. bataljona, rođen 1923, ...'
    # -- surname, father in the genitive, given name, then the life.
    caps_words=2,
    # This printer letterspaces every surname, and the recognizer mis-reads the
    # white in both directions on the same page: 'Ž U N I Ć' comes back as six
    # words and 'ĐUKIĆLabudaSVETOZAR' as one.  Both repairs are wanted, and in
    # that order.
    spaced_capitals=True,
    fused_names=True,
    notes=(
        "Viktor Kučan's roll of those who fought at the Sutjeska, and by a long "
        "way the largest roster registered here: 1,170 pages served as 23 PDFs, "
        "one per unit, 21,328 entries against the independent extraction's 19,501. "
        "It is also the only one that can be checked against the book instead of "
        "against the independent extraction. Each unit's divider page states that unit's "
        "strength -- 'brigada je u svom sastavu imala ukupno 1934 boraca' -- and "
        "twenty-one of the twenty-three do so. Read against those figures: "
        "20,812 entries where the book claims 21,538, which is 96.6 percent, "
        "and no section above the stated figure by more than 0.2 percent. The "
        "shortfall is largest in the 16th Banija (-8.1) and the 1st Dalmatian "
        "(-7.0) and smallest in the 3rd Dalmatian (-0.6); it is a shortfall "
        "everywhere, which is what a segmenter that loses entries looks like and "
        "not what one that invents them looks like. "
        "That check also settles `caps_words`. At 2 the reading is 21,328; at 1 "
        "it is 23,275, which is 8 percent above what the book says it contains, "
        "so 1 is admitting lines that are not people. "
        "The comparison with the independent extraction runs the other way from every other "
        "roster here -- 1,827 more entries -- and the reason is in its "
        "extraction rather than its parsing: its own source notes record whole "
        "pages whose two columns were merged into single lines, which it "
        "repaired by hand for four of them. This project cuts the columns before "
        "reading them, so those pages are read rather than repaired."
    ),
))

_add("186_2", Layout(
    # 229 pages in one PDF; the roll runs from page 4 to the end, alphabetical
    # А-Ш throughout, two columns, and every person begins at the left margin
    # with a blank line above him.  Pages 1-3 are the half-title and the
    # editorial note.
    pages=(4, 229),
    columns=2,
    furniture=(E.FOLIO_LINE,),
    # Continuations are set flush, exactly like the names, so the indent can
    # decide nothing here; the blank line is the only separator the book has.
    hanging_indent=False,
    blank_line_between=True,
    # One capitalized word, and it has to be one: this printer letterspaces the
    # lower case as well as the capitals, so a name arrives as
    # 'А Н Т И Ћ  И Л И Ј А ,' with a single space at every gap and
    # nothing whatever distinguishes the space inside the surname from the one
    # after it.  `collapse_letterspacing` therefore returns the whole name as
    # one token and no line in the book has two capitalized words to offer.
    caps_words=1,
    spaced_capitals=True,
    # The other half of the same repair.  Where a father's name in title case
    # stands between the two capitalized ones the collapse fuses all three --
    # 'ГАЈИЋМитраНЕДЕЉКО' -- and the case boundaries put the spaces back.
    # This alone is worth fourteen hundred entries here.
    fused_names=True,
    # What `caps_words=1` lets in, named.  Each is the head of a continuation
    # line and not a surname: 'У НОБ-и од 1942' collapses to 'УНОБ-' or, where
    # the line breaks after the preposition, to 'НОБ-'; 'VНОБ' is the same word
    # with the scan's Latin V for the Cyrillic У.  Between them these eight
    # words account for 126 of the 157 lines the blank-line rule could not
    # refuse, and none of them is a name anybody bears.
    not_surname=frozenset({"НОБ", "УНОБ", "VНОБ", "КПЈ", "СКОЈ",
                           "ПОГИНУО", "ПОГИНУЛА", "СССР"}),
    notes=(
        "The Seventh Krajina Brigade, volume 2: the recollections of the "
        "fighters and the brigade's own nominal roll, in Cyrillic. 4,076 "
        "entries against the independent extraction's 4,119, with 72 of theirs "
        "unmatched here and 29 of ours there. "
        "This is the first roster registered here that letterspaces its lower "
        "case as well as its capitals, and it is worth saying what that costs, "
        "because the cost is not in the reading but in the repair. The scan "
        "gives 'А Н Т И Ћ  И Л И Ј А , р о ђ е н 1921.' with one space "
        "at every gap, so the space between the surname and the given name is "
        "not distinguishable from the spaces inside either of them; "
        "`collapse_letterspacing` closes the whole run up and hands back "
        "'АНТИЋИЛИЈА'. Read that way the book has no line with two "
        "capitalized words in it and yields 2,011 entries of its four "
        "thousand. Parting the fused token at its case boundaries recovers the "
        "names that carry the father's in title case between them "
        "('ГАЈИЋМитраНЕДЕЉКО') and takes the reading to 3,412; the rest "
        "are the names with no father's name printed, where surname and given "
        "name are both capitals and no boundary exists to find. Those can only "
        "be had by asking for one capitalized word instead of two, which on "
        "its own admits every continuation line in the book and gives 5,631. "
        "The blank line the book prints between one person and the next is "
        "what makes the weaker test safe: required, it brings the same setting "
        "to 4,204, and naming the eight acronyms that open a continuation "
        "line brings it to 4,076. "
        "The 29 entries unmatched in the independent extraction are people rather than "
        "fragments: their surnames are the ones the scan renders half in "
        "Latin ('HOBAKOBИЋ' for НОВАКОВИЋ, 'OBPAAOBИЋ' for ОБРАДОВИЋ), which "
        "its name test read as neither one alphabet nor the other."
    ),
))

# ===========================================================================
# THE NUMBERED TABLES
# ===========================================================================
# The four rosters below are not hanging-indent lists at all.  Each prints its
# roll as a ruled table, one person to the printed line, with a serial number
# in the first column and the rest of the person spread across the measure in
# fields: surname, father, given name, year of birth, place of birth, year and
# place of death.  ``pdftotext -layout`` gives such a page back as one line per
# person with runs of spaces where the rules were.
#
# Nothing in the segmenter had to change for them, and that is the point worth
# recording.  A table of this shape is simply a list in which the printed
# number is the entry opener, so ``entry_number`` carries every decision and
# ``hanging_indent`` is turned off, since the compositor's field positions and
# not an indent decide where the ink falls.  What each of these four cost was
# not a new field but an honest reading of what the scan does to the number:
# it letterspaces it ('1 1 1 ,'), sets a comma for the stop ('138,'), a hyphen
# for it ('31-'), or an apostrophe after it ("319. '").
#
# Two of the four are also where this module's refusals are stated: 287 will
# not join its facing data pages, and 148 leaves its unnumbered command-cadre
# appendix to the module that will suit it.

_add("835", Layout(
    # 32 pages in one PDF.  Pages 1-18 are the odred's history in prose and
    # 23-32 its photographs and notes; the roll of the fallen is the ruled
    # table on 19-22, headed 'POGINULI BORCI TUROPOLJSKO-POSAVSKOG ODREDA'.
    pages=(19, 22),
    # '64. MARKOVIĆ MILAN, rođ. 1922. Buševec, poginuo 1944.' -- the serial
    # number, printed with a stop, opens every one of the 115 rows and is the
    # only thing on these pages that does.
    entry_number=re.compile(r"^\d{1,3}\s*\.\s+"),
    furniture=(E.FOLIO_LINE,),
    # The compositor sets the fields at fixed positions; no row is indented
    # under another, and a continuation is a row whose measure overran.
    hanging_indent=False,
    # Pages 19-21 print the names in full capitals and page 22 in title case.
    # `is_title_token` accepts both, so this one setting reads the whole table;
    # `title_case` rather than `caps_line` is the honest description of a book
    # that changes its mind halfway down its own roll.
    title_case=True,
    # What follows the table on page 22, and neither is a person: the key to
    # the abbreviations used in it, and the heading of a second short list
    # that this layout does not claim.
    stop_lines=(re.compile(r"^\s*\*?\s*LEGENDA"),
                re.compile(r"STRIJELJANI I UMRLI")),
    notes=(
        "The Turopolje-Posavina Partisan Detachment, in Latin script and the "
        "smallest roster registered here. 113 entries against the "
        "independent extraction's 115, and the whole of the difference is two "
        "printed lines the scan destroyed: number 64 comes back as "
        "'f it.dIVIMnMVJ' and number 80 as 'RD RAnnNIC Mil AM' -- MARKOVIC "
        "MILAN and RADONIC KOVAC MILAN in the book. Neither line has a "
        "readable number left in it, so neither can open an entry, and no "
        "setting of this layout recovers them; they are lost in the "
        "extraction and not in the segmentation. Every other row of the "
        "table is read."
    ),
))

_add("148", Layout(
    # 656 pages in one PDF: a brigade monograph whose back matter carries
    # several separate lists.  The one registered here is the roll of the
    # fallen on 504-610, headed 'ПОГИНУЛИ ОД 1942. ДО 1945. ГОДИНЕ', which is
    # also the scope the independent extraction read.
    sections=(("POGINULI-1942-1945", 504, 610),),
    # '1. АНДРИЋ Марков ВОЈО, 1921, Пљевља, погинуо 1944.' The number is
    # what opens a row, and the pattern is wider than it looks for four
    # measured reasons, each worth entries: the scan letterspaces the digits
    # ('1 1 1 ,', '6 0 8 .') because `collapse_letterspacing` deliberately
    # does not close up runs of digits; it reads the stop as a comma ('138,',
    # '469,', '707,'); it reads it as a hyphen ('31-'); and now and then it
    # drops the separator entirely. Narrowing this to r"^\d{1,4}\.?\s+" costs
    # 81 people of the two thousand.
    entry_number=re.compile(r"^\d(?:\s?\d){0,3}\s*[-.,]?\s+"),
    furniture=(E.FOLIO_LINE,),
    hanging_indent=False,
    # This printer letterspaces the capitals, and the recognizer mis-reads the
    # white in both directions on the same page, so both repairs are wanted
    # and in this order -- the same pair, and for the same reason, as 186_2.
    spaced_capitals=True,
    fused_names=True,
    notes=(
        "The Fourth Proletarian Montenegrin Brigade, in Cyrillic. 2,087 "
        "entries against the independent extraction's 2,091, with 5 of theirs "
        "unmatched here and 1 of ours there. "
        "The reading was built one measured step at a time and each step is "
        "worth stating, because together they are the argument that a ruled "
        "table needs no machinery of its own. A plain numbered reading gives "
        "2,006; setting the entries flush instead of hanging gives 2,025; "
        "parting the fused names at their case boundaries gives 2,064, "
        "because this book letterspaces its lower case as well as its "
        "capitals and hands back 'ЂУРОВИЋМарковВОЈО'; admitting the comma "
        "the scan prints for the stop gives 2,082; and admitting the "
        "letterspaced digits and the hyphen gives 2,087. "
        "The five rows still missing are rows whose serial number the scan "
        "lost outright -- ГОЛУБОВИЋ Ђоков МИЛЕНКО, МИЛИЋ Радованов "
        "МИЛИВОЈЕ, БОЖОВИЋ Јове ЂОРЂЕ, БОЖОВИЋ Лазе МИРКО, ЈОКИЋ Ј. ПЕТАР -- "
        "and with no number there is nothing to open an entry on, so each is "
        "read as the tail of the man above him. The one entry of ours the "
        "independent extraction does not have is number 389, whose line the scan "
        "damaged in a different place ('руођен' for 'рођен'), which its own "
        "test refused. "
        "WHAT IS NOT CLAIMED HERE. This volume also prints an unnumbered "
        "command-cadre appendix on 612-629 and a НАРОДНИ ХЕРОЈИ section on "
        "632-634. Both are set differently from the roll -- no serial "
        "number, a rank or a decoration where the table has a birth year -- "
        "and reading them with this layout would either return nothing or "
        "return posts as people. They belong with the command rosters, and "
        "are left for the module that will suit them."
    ),
))

_add("287", Layout(
    # 609 pages in one PDF. The roll is the table on 507-586, and it is set
    # ACROSS THE OPENING: the odd pages carry 'Редни број / Презиме, очево име
    # и име / Дужност / Мјесто рођења' and the even pages facing them carry
    # 'Година рођења / Занимање / Члан-кандидат КПЈ-СКОЈ-а / Примједба'.
    pages=(507, 586),
    # Only the name side is read. See the notes: the two halves of a row are
    # on two different pages and cannot be put back together from this
    # extraction, so the even pages are skipped rather than read as people.
    skip_pages=frozenset(range(508, 587, 2)),
    entry_number=re.compile(r"^\d{1,4}\s*[.,]?\s+"),
    furniture=(E.FOLIO_LINE,),
    hanging_indent=False,
    # The battalion headings inside the table -- '3. БАТАЉОН', '5. БАТАЉОН'
    # and the sub-heading 'ШТАБ БАТАЉОНА' under them -- carry a serial number
    # of their own and so open an entry exactly as a fighter does. The scan
    # breaks the word in two ('3. БАТАЉО Н'), which is why both the whole word
    # and the truncation are named: what the test sees is the first token.
    not_surname=frozenset({"БАТАЉО", "БАТАЉОН"}),
    notes=(
        "The Fourth Proletarian Brigade, volume 2 of the collected "
        "recollections, in Cyrillic. 1,004 entries against the independent "
        "extraction's 1,011; compared on surnames alone, 9 of theirs are "
        "unmatched here and 2 of ours there. "
        "WHAT IS REFUSED HERE, AND WHY. This table is set across the opening: "
        "a fighter's name, post and birthplace are on the odd page and his "
        "birth year, trade and party standing are on the even page facing it. "
        "Joining them needs the row on the left and the row on the right to "
        "be the same row, and in this extraction they are not: "
        "``pdftotext -layout`` returns each page as its own sequence of "
        "lines, the two sequences are of different lengths, and the offset "
        "between them is not constant -- index 6 on page 507 answers to index "
        "7 on 508, and the gap changes again further down. Recovering the "
        "correspondence needs the vertical coordinate of each line, which is "
        "the glyph information this pipeline deliberately does not take (see "
        "`acquire.znaci.extract`), and it is the same ground on which roster "
        "499 is left unregistered altogether. "
        "The difference is that here the name side stands on its own. A "
        "guessed join would put a birth year on the wrong man and assert it "
        "of him by name, which is a worse fault than a missing field; so the "
        "even pages are skipped, and what this roster contributes to the "
        "linkage is names, posts and birthplaces without years."
    ),
))

_add("193", Layout(
    # 471 pages served as 22 PDFs. Pages 1-13 are the front matter and 470-471
    # the table of contents; the roll is one uniform table from 14 to 469 and
    # is by a long way the largest table registered here.
    pages=(14, 469),
    # '319. Радовић М. Драгољуб  1922. Ријека Марсенића  1944. Колашин'
    # The apostrophe in the class is not decoration: the scan reads the ruled
    # line between the number column and the name column as a quote mark on
    # some pages ("319. '   Радовић"), and admitting it is worth three
    # people and costs none.
    entry_number=re.compile(r"^\d(?:\s?\d){0,3}\s*[-.,]{0,2}\s*['\u2019\"]?\s+"),
    furniture=(
        E.FOLIO_LINE,
        # The running header, which this book prints on all 456 pages of the
        # table and in three lines: 'Ред / број', the wide line 'Презиме име
        # оца и име  Год.  Мјесто рођења  Мјесто погибије', and 'Год. /
        # смрти'. Each is matched on the fragment that survives the scan in
        # every variant seen -- the wide line is letterspaced on many pages
        # ('П р е з и м е име оца и име'), so it is matched on 'и име Год',
        # which is set solid throughout. Without these the header is read as
        # the tail of the last entry on the page above.
        re.compile(r"^\s*[РP][ес]д\b"),
        re.compile(r"^\s*[б6]рој\b"),
        re.compile(r"и\s+име\s+Год"),
        re.compile(r"^\s*смр"),
        re.compile(r"^\s*Го[дл]\s*[.,1]?\s*$"),
    ),
    hanging_indent=False,
    # The book sets the names in title case, unlike most of the Cyrillic
    # rosters here.
    title_case=True,
    notes=(
        "The memorial book of Montenegrin anti-fascists, served as 22 PDFs "
        "and the largest table registered here: 18,520 entries against the "
        "independent extraction's 18,571, which is 99.7 percent. "
        "The comparison is not a plain multiset one. The independent extraction emitted "
        "the columns of the table separately, so its record of a person is "
        "the name alone, while an entry here is the whole printed row -- "
        "name, years and places. Theirs was therefore matched when its name "
        "key is a PREFIX of one of ours, which is what the two shapes allow "
        "and no more. On that test 63 of theirs are unmatched here and 12 of "
        "ours there. "
        "The 63 were read on the page one by one and are five separate "
        "accidents of the scan, none of them systematic and none worth a "
        "field: the serial number printed alone on its line with the name on "
        "the next ('397.' / 'Пејовић Крстов Илија', and the same for 330 and "
        "331); a letterspaced name whose number the scan dropped altogether "
        "('Ш а ш и ћ Н. Богдан'); a stray letter standing before the number "
        "('Д   81.  Даковић М. Јагош'), which the leading-mark strip will not "
        "skip because Д is a word character; and an artifact line ('4-') "
        "above a row that then reads as its continuation. Sixty-three rows in "
        "eighteen and a half thousand."
    ),
))


# ===========================================================================
# THE SPECIALS
# ===========================================================================
# What is left after the six families are books that each answer to their own
# description, and are taken one at a time. The first of them is the easiest
# roster in the whole collection, because it never passed through a scanner.


# The unit headings this roster sets between its blocks of men: 'ŠTAB
# BRIGADE', 'PRVI BATALJON', 'PRATEĆI VOD'. They are printed in capitals and
# in nothing else, so a line that carries no lower-case letter at all is a
# heading and not a person. Digits and punctuation are admitted to the class
# because some of the headings carry a quoted honorific name ('DRUGI BATALJON
# "MLADEN STOJANOVIĆ"'); word characters that are not capitals are refused,
# which is the whole of the test.
_ALL_CAPITALS_LINE = re.compile(r"^[A-ZČĆŠŽĐ\d\W]+$")

_add("31", Layout(
    # Served as one HTML page, not as a scan. There is no OCR damage anywhere
    # in this file, no folio lines, no running header and not one blank line
    # in its 1,354; the text is as the site typed it. That is why this layout
    # is three lines long while the scanned rosters need thirty: everything
    # the other books spend their fields repairing simply is not wrong here.
    # It also means the layout claims nothing about the printed page, because
    # the printed page is not what was read.
    hanging_indent=False,
    # Every man is one line, flush left, and so is every heading, so the
    # indent carries no information at all and the capitals carry all of it.
    furniture=(_ALL_CAPITALS_LINE,),
    # 'LUKIĆ Ilije Neđo borac, rođen 1920, Vrtoče, Bos. Petrovac, Srbin,
    # zemljoradnik.' / 'NOB od 1942, poginuo 1944. i sahranjen u rodnom
    # mestu.' -- one record of the file is broken across two lines by the
    # source itself, and the tail begins 'NOB od 1942', which would
    # otherwise read as a surname NOB and open an entry for a man who is the
    # second half of the man above him. Refusing the one token is exact: NOB
    # (narodnooslobodilačka borba) is an abbreviation this roster prints in
    # nearly every record and is never anybody's name.
    not_surname=frozenset({"NOB"}),
    notes=(
        "The recollections volume of the Third Krajina Brigade, whose roll of "
        "members this reads: 1,312 entries against the independent extraction's "
        "1,312, agreeing on all but one on each side. "
        "Ours misses 'Radaković Vida Mihailo', the one man in the roll whose "
        "surname the source sets in title case where the file sets every "
        "other surname in capitals -- the name test refuses a single "
        "title-case token as an opener, and that refusal is what earns the "
        "other eleven hundred, so it is not worth unpicking for one row. "
        "Ours has one the independent extraction does not, the heading 'TREĆl BATALJON "
        "\"ZDRAVKO ČELAR\"', in which the source typed a lower-case l for the "
        "I of TREĆI; the heading test therefore does not see capitals and "
        "reads it as a man. Both are single typing slips in the source and "
        "neither is a rule. "
        "TITLE CASE WAS MEASURED AND REJECTED. Setting title_case does "
        "recover Radaković, and gives 1,318, but of the six entries it adds "
        "only that one is a person: the other five are the volume's own title "
        "line, 'Sastav 3. krajiške proleterske brigade polovinom novembra "
        "1942.', and four continuation lines torn off the records above them "
        "('Poginuo 1942. na Bihaću.'). It damages those four records twice "
        "over, since each also loses the tail it should have kept. Five false "
        "people to recover one real one is the wrong trade, and the wrong "
        "kind of trade -- a false entry asserts a person who is not there, "
        "while a missed one only fails to assert a person who is."
    ),
))


# A line of roster 698 that carries no lower-case letter at all: the village
# headings the book sets between its blocks of names, 'ТРБУШАНИ', 'БАЛУГА
# (ЗАБЛАЋКА)', 'ОВЧАР БАЊА'. The test is the reverse of the one used for
# roster 31, because here it is the *people* who are set in mixed case --
# 'МАРКОВИЋ Миљка ЉУБИША, земљорадник, рођен 1920. у Београду' -- so a line with
# no lower case in it is not a person.
#
# The class is written out rather than expressed as "no lower-case letter",
# because Python's `re` has no Unicode category escape. It spells the Latin
# lower case, the Croatian diacritics and the whole Cyrillic lower-case block
# from а (U+0430) to џ (U+045F), which covers the Serbian letters ђ ј љ њ ћ џ
# that sit above я and would be missed by a range stopping at ш.
_NO_LOWER_CASE = re.compile(r"^[^a-zà-öø-ÿšđčćž\u0430-\u045f]+$")

_add("698", Layout(
    # Five districts of the Čačak region, each opening on a divider page that
    # carries the district name and nothing else, and each closing before the
    # next divider. The pages between 319 and the end are the book's summary
    # tables and are not a roll.
    #
    # The label rides on every entry because it is the compiler's own division
    # of his subject: the same surname in Trnavci and in Čačani is two records
    # from two village rolls, not one record read twice.
    sections=(
        ("DRAGACEVCI", 7, 65),
        ("LJUBICANI", 67, 148),
        ("TAKOVCI", 150, 236),
        ("TRNAVCI", 238, 281),
        ("CACANI", 283, 318),
    ),
    # Each record is set with its first line indented and its continuations
    # flush, which is the opposite of a hanging indent and is what carries the
    # decision in this book: the indent histogram over the whole roll is
    # cleanly bimodal, about 4,400 lines at columns 6 to 12 and about 10,000
    # at columns 0 to 2, with almost nothing in between. Four is the threshold
    # and not the measured indent, because the indent drifts across the page
    # as the scan skews.
    first_line_indent=4,
    hanging_indent=False,
    furniture=(E.FOLIO_LINE, _NO_LOWER_CASE),
    # This scan has all three of the letterspacing faults at once, which is why
    # it was left until last. See `split_first_letter`, which was written for
    # it; roster 1pb, read afterward, turned out to need it too.
    spaced_capitals=True,
    split_first_letter=True,
    caps_words=2,
    notes=(
        "The Čačak region's roll of fallen fighters and victims, the largest "
        "of the specials and the worst-printed roster registered here: 4,574 "
        "entries against the independent extraction's 4,623, which is 99.0 per "
        "cent, with nothing on our side that is not on theirs. "
        "WHAT THE THREE FLAGS ARE WORTH, MEASURED IN ORDER. The layout "
        "without `split_first_letter` reads 3,842, missing 786; adding it "
        "reads 4,579, missing 49. Every one of those 737 is a record whose "
        "surname the scan opened with a space -- 'Ц АРЕВИЋ', 'П РТЕЊАК', 'И "
        "ВАНОВИЋ' -- and which therefore began with a one-letter token, which "
        "is refused as a surname by design. The village headings then "
        "accounted for the last five entries of ours the independent extraction did not "
        "have, and the heading pattern removes them exactly. "
        "THE FORTY-NINE THAT REMAIN ARE NOT A RULE. They were read on the "
        "page one at a time. They are pages where the text layer has broken "
        "down altogether rather than merely spaced out -- 'СОј^Ип д р а ш љ "
        "у о а Д ј^агО јЛА', 'ЧЕК&^гЧиВлц РАДИВОЈЕ', 'М л Р К О В И Ћ — П Е т Р О "
        "В И Ћ ВИДА' -- and there is no reading of them that is reading "
        "rather than guessing. The rest are single accidents of the same "
        "kind and no two alike: a stray mark set in front of the name (\"' М "
        "ИЋАНОВИЋ Владимира МИЛОШ\"), a capital the scan returned as its "
        "lower-case twin so that the surname no longer reads as one ('јА Н К "
        "О В И Ћ', 'М илОВАНОВИЋ'), a given name printed in capitals but "
        "scanned in title case ('НИКОЛИЋ Радована Б ош ко'), and one record "
        "whose surname is not on the page at all ('Д РАГУТИ Н , поткивач, "
        "рођен 1918'). The independent extraction has them because it "
        "worked from a different rendering of the same file, not because it "
        "solved anything this does not."
    ),
))


_add("1pb", Layout(
    # Two lists, each under its own heading: the main roll, and after it on
    # page 1065 a "Dopunski spisak pripadnika Prve proleterske ... brigade",
    # 93 names in an alphabet of their own that starts again at B. They are
    # one roll of one brigade and are read as one, but a name printed in a
    # supplement was gathered differently from one printed in the main list,
    # so which list it came from rides on the entry rather than being
    # flattened away.
    sections=(("OSNOVNI", 9, 1064), ("DOPUNSKI", 1065, 1071)),
    hanging_indent=True,
    furniture=(E.FOLIO_LINE,),
    # The roll is set flush left on almost all of its 1,063 pages, but on 23
    # of them the scan has drifted and the whole block stands four columns
    # in: on the page that opens DERMANOVIC every surname is at column 4 and
    # every continuation at column 6, and a margin fixed at zero refuses all
    # fourteen men on it. Twenty-three pages is 165 men, which is more than
    # every other defect in this book put together. Measuring the margin per
    # page rather than per book costs nothing, because on the pages that did
    # not drift the measurement returns zero, which is what a fixed margin
    # would have said anyway.
    auto_margin=True,
    # Continuation lines that open "NOB od ..." or "KPJ od ...", which the
    # scan produces when the "u " or "clan " in front of them is lost at a
    # line break. Both are capitals followed by a life, which is what an
    # entry looks like, so without this each of them starts a person whose
    # surname is a political organization. OZNE, SUP and SKOJ occur in the
    # same position but are not listed: adding all three recovers one entry
    # between them and would refuse the real Dalmatian surname SUPE.
    not_surname=frozenset({"NOB", "KPJ"}),
    # The four PDFs this roster is bound from overlap: the first page of the
    # second file reprints the last page of the first, and likewise for the
    # third. Both duplicates were confirmed on the page -- 309 and 310 both
    # carry printed folio 311, 664 and 665 both carry 665, and the folio
    # sequence is otherwise unbroken -- and each was reproducing about
    # fourteen men twice. The fourth file does not overlap, so 1064 to 1065
    # is a real page turn and is not skipped. This is a fact about how the
    # volume was cut into files, not about the printing.
    skip_pages=frozenset({310, 665}),
    # Six Italian surnames are printed with an apostrophe the scan drops
    # without closing the gap -- "D ALESSANDRO", "D ALO", "D ALONZO",
    # "D ALTO", "D ANGELO", "D ARRIGO" -- and four more are broken after
    # their first letter for no reason but the scan: BJELOVUK, DOKMANOVIC,
    # DALILOVIC, FABRIZI. Exactly ten lines in the 1,071 pages match the
    # rule, and all ten are people. This book is where the flag pays for
    # itself a second time, having been written for roster 698.
    split_first_letter=True,
    notes=(
        "The First Proletarian Brigade's roll, and the largest roster in the "
        "collection: 14,190 entries against the independent extraction's 14,214, "
        "which is 99.8 percent. The book itself gives only a round number -- "
        "its cataloguing note says the volume prints 'spiskovi imena preko "
        "14.000 boraca' -- so there is no third count to check either reading "
        "against, and the 14,190 splits 14,097 in the main list and 93 in the "
        "supplement. "
        "WHAT THE FLAGS ARE WORTH, MEASURED IN ORDER. Sections and furniture "
        "alone read 14,103, missing 192; `auto_margin` reads 14,256, missing "
        "39, and every one of the 153 it adds is on one of the 23 drifted "
        "pages; `not_surname` "
        "removes 48 records whose surname was NOB or KPJ; `split_first_letter` "
        "adds the ten broken surnames; `skip_pages` removes the 28 men the "
        "two overlapping files were reading twice. `caps_words=2` was "
        "measured and is wrong for this book -- it reads 14,057, missing 162 "
        "-- because the compilers set the father's name in title case between "
        "the surname and the given name and the given name in capitals after "
        "it, so the run of capitals in front of the first comma is one word "
        "for most men and three for a man with two given names. "
        "THE THIRTY-TWO THAT REMAIN, READ ON THE PAGE ONE AT A TIME. Fourteen "
        "are not people at all: the independent extraction filed a continuation line as "
        "a record of its own, so that 'III bataljon, VI bataljon, desetar, "
        "poginuo 19. 01. 1945' and the bare word 'SUP' stand in its list "
        "where a man should. Of the eighteen that are people, eight had their "
        "line opened by a speck of dirt the scan read as a mark -- "
        "'* BOGDANOVIC Ivana MATIJA', '. TOMASIC Hugo MILOS', '- TRENTI "
        "SALVATORE' -- so the line does not begin with a word and cannot "
        "begin a person; four are set at the continuation indent rather than "
        "at the margin, which is the one thing this layout reads and cannot "
        "be overruled without reading every continuation as a person; four "
        "are here in both readings but too damaged to compare equal, ours "
        "having 'KOVAC FftANC' where the independent extraction has 'KOVAC FRANC'; one, "
        "BAJALO, follows a line the scan ended 'borac-', which is the mark "
        "that says a word was broken and the next line finishes it; and one "
        "is 'dr BRANKO', whom the book prints with no surname at all. "
        "On the other side, two of the eight entries the independent extraction does not "
        "have are false -- 'LEA' and 'OZNE, Beograd', both continuation lines "
        "the scan left at the margin -- and the other six are real men under "
        "damaged names: three whose surname the scan broke in more than one "
        "place, so that 'FAB RIZI Angelo GIOVANNI' is one person read "
        "under a name no index will match, and three that are the other half "
        "of the four misses just described. "
        "None of these is a rule. The speck is the largest class and it is "
        "still a speck: it is not a fact about how this book is set, and a "
        "layout that admitted any mark in front of a capital would be reading "
        "the scanner rather than the page."
    ),
))


_add("69_14", Layout(
    # Pages 1 to 3 are the title, the compiling committee's account of how the
    # list was made, and its tally of where the brigade lost its men. The roll
    # begins on page 4 under a single letter A standing over the left-hand
    # column, and each letter of the alphabet is set the same way. No rule is
    # needed for them: a lone letter is one letter, and one letter is never a
    # surname.
    pages=(4, 109),
    columns=2,
    hanging_indent=True,
    furniture=(E.FOLIO_LINE,),
    notes=(
        "The Thirteenth Proletarian Brigade's roll of fallen and surviving "
        "fighters: 8,273 entries against the independent extraction's 8,265. "
        "Every one of the 8,273 is a real man or woman of this brigade and "
        "none of them is invented, but 162 of them carry a truncated surname, "
        "and that is a fact about this book worth stating plainly rather than "
        "hiding inside a matched total. "
        "WHY. The compositor set two columns and left a gutter, but the text "
        "layer does not preserve it: where a left-hand line runs long, "
        "`pdftotext -layout` squeezes the right-hand column left to fit, so "
        "the page's first line reads '... Nestao 18.11944. ANTIC Josipa "
        "MARKO, 1919. Bribir, Crikveni-' with a single space between two "
        "people. On page 5 the widest channel blank on every line is three "
        "characters at column 46, while the right-hand column actually begins "
        "at column 42 on one line, 45 on another and 49 on a third. There is "
        "no cut that is right for all three, and `split_columns` takes the "
        "documented trade: the scattered obstructing lines are cut with "
        "everything else, so those entries lose the head of the surname and "
        "read 'NIJEVIC Dragoljuba ALEKSANDAR' where the book prints "
        "'ANTONIJEVIC Dragoljuba ALEKSANDAR'. "
        "WHAT WAS TRIED INSTEAD. The page is A4 and the gutter is at about "
        "304 points, so the two columns can be lifted separately by "
        "geometry -- `pdftotext -x 0 -W 304` and `-x 304` -- and on page 5 "
        "that is exact, every line of both columns whole. Over the whole "
        "roster it is much worse: 7,601 entries, missing 1,819, because the "
        "sheets are not square in the scanner and one x for the book clips "
        "the surnames off whole pages of the right-hand column. A cut found "
        "per page from the word coordinates would work, and that is a "
        "different reader from this one -- see the note at the head of "
        "`entries.py` about the books that need one. "
        "THE RESIDUAL, EXACTLY. Of the 170 entries the independent extraction does not "
        "have, 162 end in a reference record's own last forty characters, "
        "which is to say they are that record with its surname cut short; "
        "they answer one for one to the 162 the independent extraction has and this does "
        "not. The remaining eight are the same people under a name the "
        "scanner damaged in the ordinary way -- 'MILANlC Milutina DOBROSAV' "
        "for MILANIC, an l for an I. Nothing here is a person who was not in "
        "the brigade."
    ),
))


#: The two lines of the supplement's heading on page 1058 of roster 394, which
#: is the only place in the volume either of them is printed.  Both are set in
#: capitals and both are centered, so both clear the paragraph indent and both
#: read as surnames; naming them is the same device roster 163_10 needs for the
#: same words.  The second line is anchored at both ends, because the brigade
#: names itself in the running prose of the first five hundred pages as well
#: and a loose match there would cut a sentence in half.
_TRECA_SUPPLEMENT = (
    re.compile(r"^\s*DOPUNA\s+SPISKA"),
    re.compile(r"^\s*TRE[ĆC]E\s+PROLETERSKE\s+KRAJI[ŠS]KE\s+BRIGADE\s*$"),
)


_add("394", Layout(
    # The volume is a book of recollections with the roll at the back. Pages 1
    # to 579 are the memoirs; page 580 carries the heading "S P I S A K /
    # BORACA I I I PROLETERSKE KRAJIŠKE BRIGADE ..." and, under it, the
    # compilers' own account of what the two earlier volumes printed and why
    # this list is still incomplete, which runs on to page 581; the roll begins
    # on page 582 under a letter A. Page 1057 is blank but for two specks, the
    # supplement is headed on 1058 and ends on 1074, and 1075 is the contents.
    sections=(("OSNOVNI", 582, 1056), ("DOPUNA", 1058, 1074)),
    furniture=(E.FOLIO_LINE,),
    # This book indents the first line of an entry and sets the continuations
    # flush, so `hanging_indent` would read the roll exactly backward.
    hanging_indent=False,
    first_line_indent=2,
    # The compositor also leaves a blank line between entries, and it is
    # tempting to read the book on that instead. It is measurably worse: with
    # every other flag below in place, the blank line reads 5,968 against the
    # indent's 6,262, and the three hundred it loses are people whose blank
    # line the scan simply did not reproduce. Three of the fifteen ALEKSIĆs go
    # that way -- JOVO and LAZAR are printed hard against the man above them at
    # the foot of page 590, RADE against the man above him on 591 -- and the
    # rule the blank line states would delete all three outright rather than
    # mis-file them. The indent is on every entry in the book.
    #
    # Letterspacing, and all three of the ways it goes wrong here.
    #
    # The surnames are letterspaced throughout -- "A L E K S I Ć Mile J O V O"
    # -- which alone is worth 791 entries.
    spaced_capitals=True,
    # And on eighteen pages the compositor letterspaced the lower case too, so
    # `collapse_letterspacing` is handed a line spaced from end to end and
    # closes up the whole of it: "Đ U K I C C e d o m i r a J A N K O" comes
    # back as "ĐUKICCedomiraJANKO", one token that is three names. That is the
    # failure roster 186_2 documents, and the repair is worth another 171 here.
    # Those pages are visible in the per-page counts before the flag is set --
    # 677 to 680 and 884 to 899 yield two to six entries where the book's own
    # median is twelve -- which is what sent us to look at them.
    fused_names=True,
    stop_lines=_TRECA_SUPPLEMENT,
    # One continuation line opens an entry that is not one: page 1070 is set
    # four columns in, so "NOB i brigadi od oktobra 1944, borac." clears the
    # paragraph indent and reads as a surname followed by prose. Refusing the
    # abbreviation is the same answer roster 1pb needs, and here it costs
    # nothing: NOB is not a surname on any page of this book.
    not_surname=frozenset({"NOB"}),
    notes=(
        "The Third Krajina Proletarian Brigade's roll, printed at the back of "
        "the third volume of its fighters' recollections: 6,262 entries "
        "against the independent extraction's 6,279, which is 99.7 percent, and "
        "6,047 of them in the main roll with 215 in the supplement the "
        "compilers added on page 1058. "
        "WHAT THE FLAGS ARE WORTH, MEASURED IN ORDER. The sections, the folio "
        "and the paragraph indent alone read 5,303; `spaced_capitals` reads "
        "6,094; `fused_names` reads 6,265; the two stop lines remove the two "
        "lines of the supplement's heading, and `not_surname` the one "
        "continuation that opened an entry. "
        "THE RESIDUAL, EXACTLY. Twenty-five entries the independent extraction has key "
        "to nothing of ours and eight of ours key to nothing of theirs, and "
        "every one of the thirty-three is the same person in both readings "
        "under a name the scanner damaged differently: each of the 25 ends in "
        "one of our own records' last forty characters and each of the 8 in "
        "one of theirs. The damage is the ordinary kind -- 'GLlGlC Petra "
        "RADOMIR' against GLIGIC, 'šOBOT' against 'OBOT' where the scan kept "
        "or lost the initial Š, '.NOVAKOVIĆ' where a speck opened the line. "
        "So the two readings agree about who is in this book and disagree "
        "only about how five hundred pages of worn type came out of the "
        "scanner, and no entry here is a person the brigade did not have."
    ),
))


#: A folio set as a page number with a full point after it, which is how roster
#: 94_5 numbers its pages -- "419." alone on a line, ranged left on the verso
#: and right on the recto.  :data:`E.FOLIO_LINE` does not reach it, because a
#: bare number and a number with a point are different claims: the point is
#: what the compositor puts after an ordinal, and a line that is an ordinal and
#: nothing else is either a folio or a heading in every book here.
#:
#: Three digits and not four, which is not a limit on how long a book may be
#: but a refusal to eat a year.  These volumes wrap a person's last clause on
#: to a line of its own often enough that "1943." stands alone at the paragraph
#: indent twenty-three times in roster 206_3 and six times in 94_5, and a
#: four-digit pattern would strike each of those out of the entry it belongs
#: to.  No folio in either book reaches 999 -- 94_5 runs 323 to 426 and 206_3
#: runs 459 to 573 -- and a book paginated past 999 that also numbered its
#: folios this way would need its own pattern, and should say so.
_FOLIO_WITH_POINT = re.compile(r"^\s*\d{1,3}\.\s*$")

#: The compilers' footnote at the foot of the first page of roster 94_5's roll,
#: hung on an asterisk in its heading.  It says what the list was made from --
#: the registers of wounded, killed, dead and missing of the 5th Krajina
#: Division and of this brigade, held in the archive of the Military History
#: Institute -- and that even so some of the dead may not be in it.
#:
#: A page stop rather than a line stop, and for the reason roster 446 needs the
#: same shape: the footnote's own continuations are set flush left, so
#: "НОУ бригаде направљен је на основу књига рањених ..." is a capitalized
#: abbreviation followed by lower-case prose and reads as a surname followed by
#: an occupation.  Stopping the line would leave those lines to open entries of
#: their own.  It is the only asterisked line in the hundred and four pages of
#: the roll.
_KRAJISKA_COMPILERS_NOTE = re.compile(r"^\s*\*\s*\S")


_add("94_5", Layout(
    # PDF pages 2 to 105 of 131. Page 1 is the half-title, "СПИСАК /
    # ПОГИНУЛИХ БОРАЦА", and page 2 repeats it in full over the first entries;
    # pages 106 to 128 are the photographic plates, several of them blank in
    # the text layer, and 129 to 131 the contents.
    pages=(2, 105),
    furniture=(E.FOLIO_LINE, _FOLIO_WITH_POINT),
    page_stop_lines=(_KRAJISKA_COMPILERS_NOTE,),
    # One page in the hundred and four drifted in the scanner: on page 98 the
    # whole block stands two columns in, entries at column 2 and continuations
    # at column 5, and a margin fixed at zero refuses all sixteen men on it.
    # Measuring per page costs nothing on the other hundred and three, where
    # the measurement returns the zero a fixed margin would have assumed.
    auto_margin=True,
    notes=(
        "The Fourth Krajina NOU Brigade's roll of its killed, dead and "
        "missing, printed at the back of Rade Zorić's history of it: 1,669 "
        "entries against the independent extraction's 1,666. "
        "HOW THE TWO READINGS WERE COMPARED, WHICH HERE IS NOT OBVIOUS. This "
        "book is set in Cyrillic and the independent extraction's file is in Latin "
        "script, so the character-level key every other roster is checked with "
        "compares nothing: transliterating closes most of the gap but not the "
        "part of it that matters, because the scan of this Cyrillic type "
        "confuses Ћ with Б and with Е in a good half of the surnames -- "
        "'АЧИБ' for АЧИЋ, 'ЕЕШИЕ' for ЋЕШИЋ -- and the independent extraction read the "
        "same page more cleanly. The two lists were therefore matched on their "
        "four-digit years, which are the one field both readings render the "
        "same way and which are specific enough to identify a record: a birth "
        "year and one or two dates of death. "
        "WHAT THE FLAGS ARE WORTH, MEASURED IN ORDER. The page range and the "
        "bare folio read 1,654, with 24 year-signatures of the independent extraction's "
        "unmatched and 12 of ours; the folio with its point takes those to 21 "
        "and 9; the compilers' footnote takes them to 21 and 8 and removes the "
        "two false entries it was being read as; `auto_margin` reads 1,669, "
        "and 4 and 7. "
        "THE RESIDUAL, EXACTLY. All eleven were read on the page and every one "
        "of them is the same person in both readings. Four -- ALIĆ Alita "
        "IMLIJA, BOŽOVIĆ Milorada MILOŠ, KRSTIĆ ILIJA, ZEKIĆ S. LJUBO -- "
        "stand in our output word for word; ANTONIĆ Mladena MOMČILO, BURSIĆ Dane "
        "DANICA and ЋИРИЋ Miloša UROŠ stand in the independent extraction's. They fail to "
        "pair only because a year signature is a weak key: two men of the same "
        "birth year killed on the same day carry the same one, and one damaged "
        "digit is enough to move a record out of its own bucket. "
        "THE ONE REAL DEFECT, WHICH IS NOT A RULE. At the turn from page 102 "
        "to 103 the scan gives ЗЕЉКОВИЋ as 'ЗЕЉКОВШг' -- a surname ending in "
        "a lower-case letter -- so he fails the capitals test and is read as "
        "the closing sentence of the man above him. Nothing about the page "
        "says so; only the name is wrong, and admitting surnames with "
        "lower-case tails would cost far more than the one man it recovers."
    ),
))


_add("133_15", Layout(
    # PDF pages 3 to 65 of 70. Page 1 is the half-title, page 2 the compilers'
    # account of how the roll was made, pages 66 to 69 the contents and 70 the
    # colophon. The roll proper runs from page 3 to page 64 and closes at Ž;
    # page 65 restarts the alphabet at A and runs to Ž again in eleven entries,
    # with no heading of any kind over it -- the compositor simply set a second
    # list. It is named a section here rather than folded into the first so
    # that a reader of the output can see that those eleven were added late,
    # which is the same treatment rosters 394 and 1pb give their supplements.
    sections=(("OSNOVNI", 3, 64), ("DOPUNSKI", 65, 65)),
    furniture=(E.FOLIO_LINE,),
    # THE DUPLICATED OPENING, AND WHY THESE TWO PAGES AND NOT THE OTHER TWO.
    # Four consecutive scanned pages carry two printed leaves: pages 56 and 58
    # both open "ŠARIĆ Jove NIKOLA, rođen 1927, u Vranjskoj" and pages 57 and
    # 59 both open "TOMIĆ Stojana BJELAN, rođen 1916, u Piskavici", so the
    # content order is 466, 467, 466, 467. The printed folios say the same:
    # page 55 is 465, page 56 is 466, page 58 gives 466 damaged to "166", page
    # 59 is 467, page 60 is 468 broken into scraps and page 61 is 469, while
    # page 57 has no folio left at all. Skipping 57 and 58 therefore keeps the
    # reading order -- 466 at page 56, then 467 at page 59 -- and keeps the
    # copy the scanner read better in each pair: page 56 has "ŠARlC" against
    # page 58's " ARIC", and page 59 has its dates where page 57 lost them.
    # Left in, the two pages are worth 49 duplicate entries.
    skip_pages=frozenset({57, 58}),
    # THE MARGIN. The scan shaves the left edge on about a third of the pages,
    # so an entry that should stand flush begins one to four columns in, and
    # frequently loses its first letter into the bargain. The indentation
    # histogram over the roll has two clean clusters -- 1,198 lines at column
    # 0 and 210, 135, 43 and 58 at columns 1 to 4, against 465, 1,104, 472 and
    # 237 at columns 5 to 8 -- so the valley is at 3 to 4 and a tolerance of 4
    # is where the book's own geometry puts it. It is worth 169 entries. Five
    # is measurably wrong: it reaches into the continuations and opens 29
    # further entries that are the middles of sentences.
    #
    # `auto_margin` was tried and does nothing here, which is the useful
    # finding: the drift is not a whole page sliding sideways, as it is on
    # page 98 of roster 94_5, but individual blocks within a page standing off
    # a margin the rest of the page still keeps, so the per-page measurement
    # returns the zero a fixed margin would have assumed.
    margin_tolerance=4,
    # The book letterspaces its lower case throughout -- "r o đ e n", "p o g i
    # n u o" -- as well as the surnames, so it needs both halves of the
    # letterspacing repair, in the shape roster 186_2 documents.
    spaced_capitals=True,
    fused_names=True,
    # Two continuation lines begin with the abbreviation, "NOB od 1942, u
    # brigadi od ..." and "NOB od oktobra 1944, ...", where the compositor
    # broke the line before it; both clear the margin and both read as a
    # surname followed by prose. NOB is not a surname on any page of this
    # book, and refusing it is the answer rosters 1pb and 394 need for the
    # same word.
    not_surname=frozenset({"NOB"}),
    notes=(
        "The Second Krajina Assault Brigade's roll of its fallen, printed at "
        "the back of Milorad Gončin's history of it: 1,508 entries against "
        "the independent extraction's 1,566, which is 96.3 percent, and 1,497 "
        "of them in the main roll with 11 in the unheaded second alphabet on "
        "page 65. "
        "WHAT THE FLAGS ARE WORTH, MEASURED IN ORDER. The sections and the "
        "folio alone read 1,387, of which 49 are the duplicated leaves; "
        "`skip_pages` reads 1,337 with no false entry left; the margin "
        "tolerance reads 1,506; `spaced_capitals` 1,509; `fused_names` "
        "1,510; `not_surname` removes the two false entries and reads 1,508. "
        "THE RESIDUAL, EXACTLY, AND IT IS ONE THING. All 58 entries the "
        "independent extraction has and this reading does not are surnames whose first "
        "letter the scanner cut off the edge of the page, leaving a "
        "lower-case stray in its place: the independent extraction's own file prints "
        "them as 'iLIĆIĆ', 'iNDRIĆ', 'iIŠČEVIĆ', 'vJKOVIĆ', '[VKOVIC', "
        "'3 VA NO VIC'. A head that begins in lower case fails the capitals "
        "test, so each of the 58 is read as the closing sentence of the "
        "person above and the two records are output fused. Nothing on the "
        "page distinguishes such a line from a genuine continuation, and the "
        "rule that would admit them -- a surname may begin with any "
        "character -- would open entries in the middle of every sentence in "
        "the book. The 58 are lost rather than invented, which is the trade "
        "this project takes everywhere: no entry here is a person the "
        "brigade did not have."
    ),
))


#: Roster 144's second list: the civilian victims, pages 293 to 361.
#:
#: A separate layout rather than a second section of the first, because the two
#: lists are set in different types and there is no reading that serves both.
#: The fighters are headed in capitals -- "HADŽIĆ, ALIJA AGA (Salih i
#: Fata)" -- and the victims in title case -- "Kabiljo, Blanka (Isak i
#: Rifka)" -- and `caps_line` and `title_case` are the two readings, which the
#: class refuses to be given at once and rightly.
#:
#: The two lists are separate assertions in the compilers' own terms as well:
#: the first is who from the Tuzla district was killed fighting and the second
#: is who was killed by the terror, and the independent extraction kept them apart
#: too, tagging its 891 and its 587 records with different words.
_TUZLA_VICTIMS = Layout(
    sections=(("ŽRTVE TERORA", 293, 361),),
    furniture=(E.FOLIO_LINE, _SECTION_LETTER),
    blank_line_between=True,
    title_case=True,
    # In a title-case book the capitals cannot tell a name from a life: the
    # entry reads "Kabiljo, Juda" and the paragraph under it reads "Rođen je
    # 1908. godine", and both are one title-case word followed by more. What
    # separates them is that the compiler closes the name with a comma and does
    # it at once -- the surname is the first word and the mark is behind it --
    # whereas the first comma of a biography is fifty or sixty characters in,
    # after a date and a trade. Eighteen characters is the widest surname in
    # the list with its comma; it admits every head and rejects every
    # paragraph, and it is what takes this list from 481 entries to 561.
    name_ends_within=18,
)

_add("144", Layout(
    # PDF pages 8 to 361 of 362, in two lists. Page 1 is the contents, 2 to 6
    # the editors' account of how the book was made and 7 the historian's
    # foreword; the fallen fighters run from 8 to 292 and the victims of the
    # terror from 293 to 361; 362 is the sources and the bibliography.
    #
    # The printed folios do not map onto the PDF by a constant: page 255 is
    # printed 262 and page 65 of the second list is printed 371, but the front
    # matter is short of several leaves, so the spans here were fixed by
    # reading the pages rather than by arithmetic.
    sections=(("POGINULI BORCI", 8, 292),),
    furniture=(E.FOLIO_LINE, _SECTION_LETTER),
    # A fighter is a headword in capitals with a blank line above it and a
    # blank line below, and a life of two to five paragraphs beneath that. The
    # paragraphs are not separated from each other, so the blank line is the
    # whole of the structure and there is nothing else to read the book on.
    blank_line_between=True,
    # The compositor letterspaces given names at will -- "AVDIĆ, M U J O
    # (Ahmet)", "ALAGIĆ, M E H M E D MEHO (Huso)" -- and a name so broken
    # is not a capitalized word.
    spaced_capitals=True,
    # THE MARGIN, WHICH IN THIS BOOK IS NOT ONE. Where the editors had a
    # photograph of the man they set his portrait at the left and ran the
    # headword and the first paragraphs across the remaining measure, so the
    # name is centered over a half-width column. Measured over the 285 pages,
    # the headwords stand at columns 0 to 3 -- 665 of them -- or at columns 19
    # to 43 -- 219 of them -- with nothing whatever in between. The gap is the
    # width of a portrait. There is therefore no margin to test and the
    # tolerance is set past the far cluster to say so; the blank line above and
    # the capitals carry the whole decision, and they carry it cleanly, because
    # widening the tolerance from 1 to 45 adds 222 people and not one false
    # entry.
    margin_tolerance=45,
    bound_with=(_TUZLA_VICTIMS,),
    notes=(
        "The Tuzla district's memorial book, and the second roster here whose "
        "parts are set differently enough to need two layouts: 1,454 entries "
        "-- 884 fallen fighters and 570 victims of the terror -- against the "
        "independent extraction's 1,478, which is 98.4 percent, and which that "
        "project also kept in two lists, of 891 and 587. The two are compared "
        "separately below, because a fighter and a victim are different "
        "assertions and a total that agreed by canceling two errors would "
        "prove nothing. "
        "THE FIGHTERS: 884 against 891, with 8 of theirs unmatched here and 1 "
        "of ours unmatched there. Ours is real -- PETROVIĆ, NENAD NEŠO "
        "(Dušan i Milka), born 14 March 1924 in Tuzla, whom the independent "
        "extraction read under damage of its own. Of their 8, four were read on the page "
        "and fused into the person above because the scan dropped the blank "
        "line that separates them -- DŽANKOVIĆ HUSEIN stands hard against "
        "DŽAFIĆ IZET, HALILOVIĆ MUJESIRA against HALILOVIĆ IBRAHIM -- and "
        "four have surnames the scanner broke past recognition: 'S EJ RAN "
        "IĆ', 'S KVAR I CA', and KAPETANOVIĆ SEAD, whose line the recognizer "
        "opened with four carets. "
        "THE VICTIMS: 570 against 587, with 18 of theirs unmatched here and 1 "
        "of ours. Five of the 18 are not people and are left out deliberately: "
        "the compilers head five records 'Porodica dr. Klein Ede', 'Porodica "
        "Weiss Dragutina', 'Član uže porodice Dr. Frank Hermana' and so "
        "on, and print under each the fate of a whole household. A family is "
        "not a person, and admitting one as a person would put a name in this "
        "corpus that the book does not claim is a name. The other 13 are the "
        "dropped blank line again. "
        "WHAT READING IT REQUIRES. This book is why "
        "`reads_as_a_name` does not excuse a line the whole of "
        "`name_ends_within` merely because it ends in a broken word: the "
        "victims' biographies are justified and hyphenated, and 78 of them "
        "break a word at the first line and would be read as people. The "
        "same book is why `_SECTION_LETTER` admits a lower-case letter: "
        "four of its ten alphabet dividers came out of the scanner in lower "
        "case, and each of the four would otherwise cost the first name "
        "printed under it."
    ),
))

_add("206_3", Layout(
    # THE SECTIONS ARE THE YEARS THE BOOK DIED IN. This roll is not one list
    # but four, each headed "SPISAK POGINULIH I UMRLIH BORACA ... U 194x.
    # GODINI" under a roman numeral, and each numbering its people from 1
    # again. The restarts were read off the page rather than off the headings
    # -- the printed numbers run 1..134, then 1..585, then 22..320, then
    # 1..335 -- and they fall at PDF pages 14, 61 and 86.
    #
    # Section III has no heading in this scan and starts at 22 because two
    # printed leaves are missing from it: the folios run 516, 517, 518, 519 on
    # PDF pages 57 to 60 and then 522 on page 61, so printed 520 and 521 were
    # never scanned. They carried the heading and that section's first
    # twenty-one people, who therefore cannot be read from this file at all
    # and are not counted as a fault of the reading.
    #
    # Page 1 is the compilers' note on how the roll was assembled and is left
    # out; the roll itself runs to the last page of the volume.
    sections=(("1942", 2, 13), ("1943", 14, 60),
              ("1944", 61, 85), ("1945", 86, 112)),
    # Two folio styles, because the compositor set the number bare at the fold
    # on 7 pages and with a full stop after it on 106. See
    # `_FOLIO_WITH_POINT` for why the second is capped at three digits.
    #
    # The roman numerals over the section headings need no furniture of their
    # own: each stands on the first page of the section it opens, where no
    # entry is yet in hand, and a lone "I" carries none of the running numbers
    # `entry_number` demands.
    furniture=(E.FOLIO_LINE, _FOLIO_WITH_POINT),
    # The book's own number for each person, at the margin with the biography
    # turned over under it. It is the whole of the structure here: the name is
    # in capitals but the life that follows it is not, so this is not a
    # caps-line book, and the number is what says where a record begins.
    entry_number=re.compile(r"^\d{1,4}\s*\.\s+"),
    hanging_indent=True,
    # The compositor letterspaces a surname when he feels like it -- "Ж И В К О
    # В И Б Станка ДАНИЦА", "К О С Т И Б Драга БОРКА" -- fifteen times in the
    # roll. Most of those are repaired anyway by the collapse that runs behind
    # every numbered book, but one line is letterspaced end to end, entry 77's
    # "М И Л О В И К Р А Д А , народни херој", and this is what mends it.
    spaced_capitals=True,
    notes=(
        "The third volume of the Third Proletarian Sandžak Brigade's "
        "recollections: 1,345 entries against the independent extraction's "
        "1,354, which is 99.3 percent, with not one entry of ours that the "
        "independent extraction does not also have. "
        "ALL NINE OF THE DIFFERENCE ARE SCANNER DAMAGE, and of a kind no "
        "structural rule may be built on. Six are surnames with a lower-case "
        "letter dropped into the middle of them where the print has Љ or Ž -- "
        "'МИЛзАК Луке РАДЕ', 'ЏЕЛзИЋ Шерифа СЕЛМО', 'МИЛОСАВЛаЕВИЕ "
        "ЗОРИЦА' -- so the head word is no longer a word in capitals. Two "
        "lost their running number to the recognizer: entry 33 comes out as "
        "'ЗЗ.' with Cyrillic Зs for the threes, and one line has no number at "
        "all. Reading any of the eight would mean keying on the shape of a "
        "particular misreading, which would admit far more people who are not "
        "there than it recovered. The ninth is entry 22 of section III, whose "
        "leaves are missing from the scan. "
        "WHAT WAS FIXED TO READ IT. This book is why `finishes_a_broken_word` "
        "is now overruled by `carries_the_running_number`: the scan reads the "
        "full stop closing 'на Златибору.' as a second hyphen, and the "
        "compositor's-hyphen rule then folded the person numbered 201 into "
        "the person numbered 200. No word is ever broken across a book's own "
        "running number. The same fix separates two more pairs of people in "
        "roster 193 and changes nothing anywhere else."
    ),
))


# The running head of roster 707_1: the signature number, the book's short
# title and the folio, all on one line at the head of every sixteenth page.
# Matched on the title and not on the shape, because the shape -- a number, a
# lot of white and another number -- is also the shape of a folio set at the
# fold, and this line is the only place in the volume where the words stand
# with a roman II behind them.
_FIFTH_BRIGADE_RUNNING_HEAD = re.compile(r"Пета\s+пролетерска\s+II")

_add("707_1", Layout(
    # PDF pages 2 to 64 of 79. Page 1 is the half-title; 65 onward are the
    # brigade's decorations, its roll of national heroes and fifteen pages of
    # statistical tables, which are counts and not people.
    pages=(2, 64),
    # Surname in capitals at the margin, the life turned over beneath it at
    # four spaces, and no number anywhere: the indent is the whole structure.
    hanging_indent=True,
    # The scan wanders: the same page sets its entries at column 0 and its
    # continuations at 4, but the block that follows a heading is shifted, and
    # measuring the margin page by page is worth 20 people over the roll.
    auto_margin=True,
    # THE FAULT THAT COSTS MOST HERE. The recognizer puts a space after the
    # first letter of a surname whenever that letter is wide -- "Ш АРАНОВИЋ",
    # "Ж ИВКОВИЋ", "Ђ УКАНОВИЋ", "Љ ЕШКОВИЋ" -- and a surname so broken opens
    # with a one-letter word, which is not a name. Rejoining the letter takes
    # this roll from 1,093 entries to 1,111 and every one of the 18 is a
    # person the independent extraction also has.
    split_first_letter=True,
    # The unit headings: 'ШТАБ БРИГАДЕ', 'ПРВИ БАТАЉОН', 'САНИТЕТ И БОЛНИЦА',
    # 'ПЕТИ (ЗИЈАМЕТСКИ) БАТАЉОН'. They stand at the margin, as the entries do,
    # and they are capitalized, as the surnames are, so nothing but the
    # capitals themselves separates them: a heading carries no lower-case
    # letter and a person's line always does, because the trade and the
    # birthplace follow the name on the same line. The same test serves roster
    # 698 for the same reason.
    #
    # It is safe here against the one class of entry that has no biography at
    # all -- the ten children under ten, listed on page 10 by name only -- and
    # safe because those are set 'ВУКОВИЋ Митрова ДАРА', with the father's
    # name in lower case between the surname and the child's.
    furniture=(E.FOLIO_LINE, _NO_LOWER_CASE, _FIFTH_BRIGADE_RUNNING_HEAD),
    notes=(
        "The Fifth Montenegrin Proletarian Brigade's second volume of "
        "recollections, whose appendix lists the brigade as it stood when it "
        "was formed in June 1942: 1,101 entries against the independent "
        "extraction's 1,102, which is 99.9 percent, with no entry of ours that "
        "the independent extraction does not also have. "
        "THE ONE DIFFERENCE is ĐUROVIĆ Stankov DUŠAN on page 20, whose "
        "surname the scanner opens 'ТаУРОВИЋ': it read the Ђ as a Т and an "
        "а, so the head word is no longer a word in capitals and the man is "
        "read as part of the woman above him. Nothing structural can recover "
        "that without admitting every mid-sentence capital in the book. "
        "WHAT IS KNOWN TO BE IMPERFECT. The book divides each battalion into "
        "'Штаб батаљона', 'Прва чета', 'Друга чета' and so on, and sets those "
        "sub-headings in a spaced title-case face at the margin. They cannot "
        "open an entry, because they are not in capitals, but they are at the "
        "margin and so they are not continuations either, and about twenty "
        "records therefore end with a few words of heading attached. The "
        "count and the names are unaffected; the tail is disclosed rather "
        "than removed, because every rule that removed it would have been "
        "written around the particular way the scanner broke those particular "
        "words."
    ),
))


# Where roster 544's roll stops and its compiler starts explaining himself.
# Matetić closes the list with four paragraphs on which archives he used and
# whom he has to thank, set in the same measure as the entries and opening at
# the paragraph indent; the first of them is anchored here.  A stop is needed
# rather than a shorter page range because the note begins in the middle of
# page 264, under the last man on it.
_PRIMORSKA_COMPILERS_NOTE = re.compile(r"^\s+Istražujući dokumenta")

_add("544", Layout(
    # PDF pages 227 to 264 of 270: the roll of the fallen, which the book
    # prints as an appendix behind its narrative history. Page 265 is a second
    # list -- the brigade's commanders and commissars, with their dates -- and
    # is left out, because it is a table of appointments rather than a roll of
    # the dead and the independent extraction does not carry it either.
    pages=(227, 264),
    hanging_indent=True,
    # 'Maričić Andrija, rođen 1911, u s. Grižane Crikvenica, borac 3. bataljona'
    # -- the surname is set in title case like every other word in the line,
    # so the capitals carry nothing and the indent carries everything.
    title_case=True,
    furniture=(E.FOLIO_LINE,),
    page_stop_lines=(_PRIMORSKA_COMPILERS_NOTE,),
    notes=(
        "The Fourteenth Primorje-Gorski Kotar Brigade, compiled by one of its "
        "own officers: 690 entries against the independent extraction's 692 "
        "distinct records, which is 99.7 percent, with no entry of ours that "
        "the independent extraction does not also have. Its file holds 693 lines because "
        "the book itself prints Tomašić J. Ivan of Podhum twice on page 250, "
        "and both printings are read here, since what is transcribed is what "
        "the page carries. "
        "THE THREE DIFFERENCES are all the same fault: the scanner cuts the "
        "first letter off a surname and leaves it standing alone -- 'F "
        "erjančić J. Rudolf', 'L en ac Augustin', 'S ir ola Josip' -- so the "
        "line opens with a one-letter word. The repair that mends this in "
        "rosters 698, 1pb and 707_1 cannot be used, because it puts a lone "
        "capital back only in front of more capitals; in a title-case book "
        "the same rule would glue every sentence-opening initial to the word "
        "behind it. Three people is the price of that containment. "
        "WHAT IS KNOWN TO BE IMPERFECT. This is the most heavily tracked scan "
        "in the collection: the recognizer reports the justified lines with "
        "their spacing intact, so a great many entries read 'borac 4. b a t a "
        "l j o n a' where the page says bataljona. It disfigures the text of "
        "perhaps a third of the records and it changes none of their "
        "boundaries, because the fault is inside the line and never at its "
        "head. It is left as the scan gives it."
    ),
))


# A line that begins past column 20 in a book set to a narrow measure.
#
# Rosters 183_15 and 140_14 both print their rolls in a text block that starts
# within a dozen columns of the left edge, and both put everything that is not
# the roll out to the right of it: unit headings centered at columns 22 to 55,
# and the folio numbers the recognizer drops at columns 52 to 78. Neither kind
# of line can be read by the layout, which knows only about first lines and
# continuations, so a heading becomes the tail of the man above it.
#
# The rule is positional and says nothing about what the line contains, which
# is the point: it removes the folios as readily as the headings it was written
# for, and a new heading in a form nobody anticipated is removed too. Twenty is
# the column because both books' text blocks stop well short of it -- 183_15's
# widest opening line begins at 11 and 140_14's at 10 -- and because the
# nearest thing above it, 183_15's '2. PROLETERSKA BRIGADA' at column 22, is
# display matter. It is stated once and used by both books rather than being
# written out twice, because it is one claim about how a narrow measure is set.
_SET_OUT_TO_THE_RIGHT = re.compile(r"^\s{20,}\S")

# The book's own foot-line, printed once inside the roll's pages: '41 Ofanziva
# proleterskih brigada                     705'. It stands at column 0, so the
# rule above cannot see it, and it is a continuation by the layout's reckoning,
# which glued it to the last man on page 8. It is matched on the short title
# because that is the part of a running head that does not change.
_OFANZIVA_RUNNING_FOOT = re.compile(r"Ofanziva\s+proleterskih\s+brigada")

# Where the roll's own footnote begins, at the foot of page 1 under the title.
# It is Leković explaining which units he counted and warning that the list is
# probably incomplete -- the compiler's caveat, not a record. It is set in the
# measure of the text block and its continuations stand at column 0, so without
# a stop it is read as the tail of the last man above it. The asterisk is the
# footnote's own mark and appears nowhere else in the fourteen pages.
_OFANZIVA_FOOTNOTE = re.compile(r"^\s+\*\s")

_add("183_15", Layout(
    # The whole file is the roll: PDF pages 1 to 14, opening under a title
    # block that names the four brigades and the dates of the offensive.
    pages=(1, 14),
    # This book is set the other way about from every other roster here. The
    # first line of an entry is indented and the continuations return to the
    # left edge:
    #     '       Bulatović Anka, 1923, Tušinja kod Boana, domaćica, član Skoja, pogi-'
    #     'nula u Šćitu, kod Prozora, 9. jula 1942.'
    # so the indent marks the opening of a record rather than the carrying-on
    # of one, and the two flags have to be set to say that.
    hanging_indent=False,
    first_line_indent=6,
    # 'Bulatović Anka', 'Čolak Svetozar' -- the surname is set in title case, so
    # only the indent tells an opening line from a continuation.
    title_case=True,
    furniture=(
        E.FOLIO_LINE,
        # 'POGINULIH I NESTALIH U TOKU OFANZIVE' stands at column 9, inside the
        # text block, and reads as a name because every word in it is
        # capitalized. It is the second line of the title block and the only
        # part of that block that the indent does not already exclude.
        _NO_LOWER_CASE,
        _SET_OUT_TO_THE_RIGHT,
        _OFANZIVA_RUNNING_FOOT,
    ),
    page_stop_lines=(_OFANZIVA_FOOTNOTE,),
    notes=(
        "The fallen of the 1st to 4th Proletarian Brigades in the summer 1942 "
        "offensive, printed as an appendix to Leković's history: 354 entries "
        "against the independent extraction's 352, with nothing in the "
        "independent extraction that is missing here. "
        "THE TWO EXTRA RECORDS ARE PEOPLE, not false entries. They are "
        "'Antić M ; lorad' on page 4 and 'Pavlović Drago je' on page 9, "
        "both of them men whose surnames the scanner broke in the middle, and "
        "the independent extraction's parser dropped them for that reason. The "
        "line's damage is inside the name and not at its head, so the indent "
        "still opens the record and the person is kept, spelling and all. "
        "WHAT THE FLAGS ARE WORTH. Without the furniture the roll reads 356 "
        "entries, two of them lines of the title block; and eighteen records "
        "end in a battalion heading and one in the book's running foot, "
        "because a heading set out to the right is neither an opening line nor "
        "a continuation and the reader has no third thing to do with it. "
        "Without the footnote stop the last man on page 1 carries 1,100 "
        "characters of Leković's caveat behind his date of death. "
        "WHAT IS KNOWN TO BE IMPERFECT. The recognizer letterspaces scattered "
        "words in the middle of entries -- 'r a n j e n', 'k r a j e m' -- as "
        "it does in roster 544. It disfigures the text and moves no boundary, "
        "and it is left as the scan gives it."
    ),
))


# The source note for roster 140_14's one footnote, at the foot of page 8.
# It cites the archive box the supplementary data came out of, and it is set
# in the measure of the entries and capitalized like a name, so it opens a
# record of a Belgrade institution unless the page is stopped at it. Nothing
# but the folio follows it on that page.
_SESTA_FOOTNOTE_SOURCE = re.compile(r"^\s+Архив Војноисторијског института")

# Roster 140_14's second list, and it is set differently from the first, which
# is why it is a part of its own rather than more pages of the same range.
# Page 20 gives the men whose place and date of death were never established,
# and having nothing to say about them it gives one line each, flush at the
# margin, with no indent anywhere on the page.
_SESTA_UNPLACED = Layout(
    pages=(20, 20),
    hanging_indent=True,
    # The scan reports the whole page one column in. Measuring the margin
    # rather than assuming it is column 0 is what makes these twelve men
    # twelve records: read against a margin of 0 every line after the first
    # is inside the tolerance, and every line ends in a comma, so
    # `the_tolerance_is_carrying_it` reads the entire page as one person.
    auto_margin=True,
    title_case=True,
    furniture=(E.FOLIO_LINE, _NO_LOWER_CASE, _SET_OUT_TO_THE_RIGHT),
)

_add("140_14", Layout(
    # PDF pages 8 to 19 of 29: the roll, headed 'ПРЕГЛЕД ПОДАТАКА ЗА 213
    # БОРАЦА БРИГАДЕ ЧИЈИ ПОДАЦИ НИСУ ОБЈАВЉЕНИ У КЊИЗИ „БОРБЕНИ ПУТ 6.
    # ПРОЛЕТЕРСКЕ БРИГАДЕ"'. Pages 1 to 7 are the compilers' statistical
    # summary of the brigade -- how many fighters came from which republic,
    # how many were Party members -- which names nobody, and pages 21 to 29
    # are an afterword, the table of contents and the colophon.
    pages=(8, 19),
    # 'Антонијевић Александар, рођен у с. Гривац, Кнић, у НОБ' is indented
    # and 'ступио 1944., борац, погинуо 11. децембра 1944. у с. Дворови код'
    # is not, so this book is set like roster 183_15 and unlike the rest.
    hanging_indent=False,
    # Three columns and not five: the scan wanders, and pages 12 and 15 open
    # some of their records at column 3 where the rest of the book opens at 5
    # or 6. Three is safe because the deepest continuation anywhere in the
    # twelve pages stands at column 2, on page 14, which the recognizer has
    # shifted bodily to the right.
    first_line_indent=3,
    # 'Бошковић Слободан, роћен у Пожаревцу' -- title case throughout.
    title_case=True,
    furniture=(E.FOLIO_LINE, _NO_LOWER_CASE, _SET_OUT_TO_THE_RIGHT),
    page_stop_lines=(_SESTA_FOOTNOTE_SOURCE,),
    bound_with=(_SESTA_UNPLACED,),
    notes=(
        "The Sixth Proletarian East Bosnian Brigade's supplement: the "
        "fighters left out of the brigade's 1977 roll and gathered afterward "
        "from the military archive and the veterans' associations. 233 "
        "entries against the independent extraction's 235, which is 99.1 per "
        "cent, with no entry of ours that the independent extraction does not have. "
        "THE TWO DIFFERENCES are the same fault. Aleksa Andrić on page "
        "8 and Čedomir Marković on page 17 have their opening lines set "
        "flush at the margin by the scanner, and in a book where the indent "
        "is the whole of the evidence for a new record there is then nothing "
        "left to read: each is absorbed by the man above him. Nothing can be "
        "done about it that does not cost more than two people. "
        "THE SECOND LIST. Page 20 carries twelve men 'for whom the place and "
        "time of death has not been established', one line each, and it is "
        "read as a bound-in part because its setting has nothing in common "
        "with the twelve pages before it. "
        "WHAT IS KNOWN TO BE IMPERFECT. Page 8 prints Aleksa Andrić "
        "twice, once at the margin and once indented; the indented printing "
        "is kept and the flush one is absorbed, which is the right count by "
        "accident rather than by judgment."
    ),
))
