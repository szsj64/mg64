# -*- coding: utf-8 -*-
"""Stage 3a -- cut a roster's text into one entry per person.

This is the half of parsing that is the same in book after book, separated out
from the half that is not.  Nothing here reads a name, a date or a place; it
decides only where one person's text stops and the next one's begins, and which
page of the scan that text was printed on.

WHY THE SPLIT IS WORTH MAKING
-----------------------------
Forty-six books were each given their own extractor by the independent extraction,
and a good half of those extractors are the same forty lines with different
constants.  The books in question all print a person as a paragraph that opens
with the surname in capitals and runs on, indented, for as many lines as it
needs::

    KOVAČIĆ Mile ANĐELKO, rođen 1921. u Bosanskoj Krupi, zemljo-
        radnik, poginuo 9. VII 1943. na Zelengori.
    KOVAČIĆ Nikole BRANKO, rođen 1920 ...

What differs between them is not the idea but the dressing: which page range
the roster occupies, what the running head looks like, which capitalized words
are headings rather than surnames, and which glyphs this particular scanner got
wrong.  Every one of those is a fact about a printed book, so every one of them
is expressed here as data on a :class:`Layout` and not as code.

The alternative -- forty-six near-copies -- was tried by the independent
extraction, and its cost is visible in the result: a fix made in one of them, such
as tolerating a lower-case ``l`` where the scanner should have read a capital
``I``, was never propagated to the other forty-five.

WHAT AN ENTRY CARRIES THAT THE INDEPENDENT EXTRACTION'S DID NOT
----------------------------------------------------
Its page.  The independent extraction's extractors emitted a flat list of strings, so a
record could be checked against the book only by searching the whole scan for
it.  Stage 2 built a page map for exactly this, and every :class:`Entry` here
records the page its *first* line was printed on -- the first and not the last,
because that is where a reader looking the person up will find the name.  Where
the roster is served in parts, that page number is global to the roster and
:func:`acquire.znaci.extract.page_source` turns it back into the file and page
a reader can actually open.

WHAT IS DELIBERATELY NOT HANDLED HERE
-------------------------------------
Books set in two or three columns, books whose entries are numbered rows of a
table, and books whose entry boundaries can only be found from word
coordinates.  Those are real layouts and they need real machinery; bending this
module to cover them by adding another flag would produce something that
handles none of the four well.  They get their own modules.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence, Set, Tuple

#: U+00AD.  ABBYY FineReader emits it at a line-break hyphenation on the
#: Slovene volumes, where it is invisible in a text editor and therefore
#: survives every eyeball check.  It is stripped, never rendered.
SOFT_HYPHEN = "\u00ad"

#: The one piece of page furniture every book in this family has, so the one
#: worth naming here rather than copying into each layout: a line that is
#: nothing but a folio, optionally preceded by the printer's signature mark.
#:
#: The mark is a numeral and a symbol at the far left of the first page of each
#: gathering, with the folio at the far right of the same line -- ``16*`` and
#: ``243`` sixty columns apart, which ``pdftotext -layout`` renders as one line
#: because that is what the page is.  Books set it as ``*``, ``»`` or ``"``
#: according to the printer, and the scanner reads whichever it likes.  It is
#: worth catching for the same reason the folio is: a signature mark that
#: survives is filed inside somebody's place of death.
#:
#: The line has to be *entirely* this to match, so no entry can be caught by
#: it: every entry in this family opens with a surname.
FOLIO_LINE = re.compile(r'^\s*\d{1,4}\s*[»"*]?\s*\d{0,4}\s*$')

#: The same idea stated as widely as it can honestly be stated: a line with no
#: letters on it at all.
#:
#: Available because :data:`FOLIO_LINE` enumerates the signature marks it has
#: seen, and enumeration is the wrong shape for a scanner error.  The Slovene
#: brigade volumes set the mark with an apostrophe (``54'`` beside folio 851)
#: and one folio in roster 788 comes off the scan as ``65(;`` -- neither of
#: which any list of expected punctuation was going to contain, and both of
#: which are obviously not people.
#:
#: It is the stronger claim of the two and only a book whose entries are each
#: one printed line may make it: where entries run on, a continuation may
#: legitimately be nothing but a house number and a date.
LETTERLESS_LINE = re.compile(r"^[\W\d_]+$")

#: An entry shorter than this is a fragment -- a stray heading word, a footnote
#: marker that escaped the furniture filter -- and not a person.  The value is
#: a floor and not a judgment: the shortest real entry seen in this corpus is
#: a Slovene one-liner of about thirty characters, so ten leaves ample room.
MIN_ENTRY_CHARS = 10


# --------------------------------------------------------------- the caps test

#: Substitutions applied to a token *before* it is tested for being all-capitals.
#: Each is a scanner error, not a spelling.  ABBYY FineReader, which produced
#: the text layer on most of these volumes, reads a capital ``I`` as a
#: lower-case ``l``; renders ``Ž`` as ``2`` and ``B`` as ``3`` inside surnames
#: (``BRATU2``, ``KRI2MANČIČ``); and -- the one that costs entries rather than
#: characters -- sets an accented capital in lower case in an otherwise
#: capitalized surname (``JURIšEVIC``, ``KERžAN``, ``ORAžEN``, ``PODPEčAREN``).
#: That last is worth its own sentence because of what it does downstream: the
#: surname fails the all-capitals test, so the line does not open an entry, so
#: it is swept into the *previous* person's biography and two people become one
#: record.  It is the five accented letters and not the twenty-five plain ones
#: that suffer it, which is what one would expect: ``Š`` and ``Č`` are the rare
#: glyphs in these fonts and the ones the recognizer is least sure of.
#:
#: Applying these here and nowhere else is deliberate.  The repaired token is
#: used to *decide* whether a line opens an entry, and is then thrown away; the
#: text kept is the text the page carries.  A parser that silently improved its
#: input would make the scan and the record disagree with no way for a reader
#: checking one against the other to tell which of them was wrong.
CAPS_OCR_FIXES: Tuple[Tuple[str, str], ...] = (
    ("l", "I"),
    ("č", "Č"),
    ("ć", "Ć"),
    ("đ", "Đ"),
    ("š", "Š"),
    ("ž", "Ž"),
    ("2", "Ž"),
    ("3", "B"),
)

#: The marks stripped off a word before it is asked whether it is a surname.
#:
#: No name in any of these books begins or ends with punctuation, so a mark
#: standing against one is either the compiler's -- the asterisk and the
#: guillemets are his -- or the scanner's, and either way it is not part of the
#: word.  The bullet is in the list for the second reason rather than the
#: first: roster 544's page 231 carries a column of specks down its left edge
#: that the recognizer reports as "(", ":" and "\u2022" in front of six
#: surnames, and the first two were already being stripped by this class while
#: the third was not, which left those six men inside the entry above them.
#: What is stripped here is a class of marks and not a list of misreadings:
#: the token is repaired only to *decide* whether the line opens an entry, and
#: the text kept is the text the page carries.
_STRIP_FROM_TOKEN = ".,()'\"»«:;-*\u2022"


def _fold(token: str, fixes: Sequence[Tuple[str, str]]) -> str:
    for a, b in fixes:
        token = token.replace(a, b)
    return token


def is_title_token(token: str, *,
                   fixes: Sequence[Tuple[str, str]] = CAPS_OCR_FIXES) -> bool:
    """Does this token look like a surname printed in title case?

    The Slovene brigade rosters set ``Arko Ivan`` where the Bosnian and
    Croatian ones set ``ANTIĆ JOVO``, and no threshold on the share of
    capitals can express the difference: a title-case surname is one capital in
    six letters, which is also what an ordinary word is.  What separates them
    is *position* -- the capital has to be the first letter -- and that makes
    this a different test rather than a setting of the other one.

    It is a weaker test, and the layouts that use it say so.  Any capitalized
    word passes, so a book read this way needs its continuations to be
    recognizable some other way; in these two that other way is that a
    continuation begins with a lower-case preposition or a dagger.

    The caps fixes are applied for two reasons here.  The scanner sets an
    otherwise correct surname in lower case often enough that ``šuštar Ivan``
    appears in both books, and folding ``š`` to ``Š`` recovers it; and it sets
    a leading ``Ž`` as ``2`` often enough that eleven of roster 108_21's
    fighters -- ``2idić``, ``2unić``, ``2uvela`` -- would otherwise be filed
    inside the person above them.  Because Ž is the last letter of the
    alphabet those eleven are consecutive, at the very end of a roll that is
    ordered by surname, which is how a defect of this shape hides: the loss is
    half a percent of the book and all of it is in one place.

    That is why the "is this a word at all" test is made twice over.  The
    token has to carry two letters as the page prints it, which is where
    :func:`is_caps_token` makes the same test and for the same reason: two of
    the fixes turn a digit into a letter, and a count taken after them would
    find words in arithmetic.  And the repaired token has to *open* with two
    letters, which is what separates a surname from a reference.  Both
    ``2idić`` and ``(2.UB.)`` carry two letters and begin with the scanner's
    ``2``; only one of them is a word, and what says so is the point standing
    where the surname's second letter would be.
    """
    core = token.strip(_STRIP_FROM_TOKEN)
    if sum(1 for c in core if c.isalpha()) < 2:
        # Not a word at all: a unit code in brackets, a source reference, a
        # bare number.  These open continuation fragments in both books.
        return False
    folded = _fold(core, fixes)
    return folded[:2].isalpha() and folded[0].isupper()


def is_caps_token(token: str, *,
                  fixes: Sequence[Tuple[str, str]] = CAPS_OCR_FIXES,
                  threshold: float = 1.0) -> bool:
    """Does this token look like a surname printed in capitals?

    ``threshold`` is the share of the token's letters that must be upper case.
    It is 1.0 by default -- a surname is set entirely in capitals and anything
    less is a scanner artifact -- but two of these books are scanned badly
    enough that a strict test loses real entries, and for those the caller
    lowers it.  Lowering it is not free: at 0.7 a title-case word of four
    letters with one lower-case letter passes, so the threshold is a per-book
    decision made against that book's own page and recorded on its layout.

    A token of fewer than two letters is never a surname.  That rules out the
    initials and the ordinals that open a great many lines in these volumes --
    and it is tested on the token *as printed*, before the fixes are applied,
    because two of the fixes turn a digit into a letter.  Without that, the
    number opening a footnote ("2.365 predstavlja samo ...") folds to ``Ž.B65``
    and reads as a two-letter surname in capitals, and a paragraph of the
    editor's prose is filed as a person.
    """
    core = token.strip(_STRIP_FROM_TOKEN)
    if sum(1 for c in core if c.isalpha()) < 2:
        return False
    letters = [c for c in _fold(core, fixes) if c.isalpha()]
    if len(letters) < 2:
        return False
    upper = sum(1 for c in letters if c.isupper())
    return upper >= len(letters) * threshold


#: Fewer letters than this on a line and it is not a name, whatever their case.
#:
#: Three, which is the shortest surname printed anywhere in this corpus plus
#: nothing: the books that give a line to the name give the whole name, so the
#: line carries a surname and a given name and rarely fewer than a dozen
#: letters.  The floor is there for the debris a scan leaves at the head of a
#: line -- ``I``, ``KP``, a lone ``Ž`` the recognizer split off a surname --
#: and not to make a judgment about how short a name may be.
MIN_NAME_LETTERS = 3


#: Where a compiler stops printing the name and starts printing the life.
#:
#: A comma in most of these books and a semicolon in some -- roster 44 sets
#: "ĐORĐEVIĆ RANKO iz Slatine; streljan u logoru na Banjici 1942." and its
#: neighbors set the same sentence with a comma -- and the choice is the
#: house style of the volume rather than anything about the person, so both
#: are read as the one mark they both are.  Used by
#: :attr:`Layout.name_ends_within` and by :attr:`Layout.caps_words`, which
#: have to agree about where the name ends or they are measuring two
#: different strings.
_NAME_ENDS = re.compile(r"[,;]")

#: What a compositor leaves at the end of a line to say the word is not
#: finished: the hyphen he sets when he breaks it, in the three codepoints
#: this corpus's scans produce for it.
#:
#: A line that ends this way has not finished its name either, so it cannot be
#: asked where the name ends -- the mark that would answer is on the next
#: line.  Roster 44 breaks a name across a column often enough to matter:
#: "MILOVANOVIĆ Branka RATOMIR-RA-" is a victim whose given name is
#: completed beneath him, and a rule that read the broken line as a heading
#: would delete him.
_BROKEN_WORD = ("-", "\u2010", "\u00ad")


def is_caps_line(line: str, *,
                 fixes: Sequence[Tuple[str, str]] = CAPS_OCR_FIXES,
                 threshold: float = 1.0) -> bool:
    """Is this whole line printed in capitals, and long enough to be a name?

    The test :func:`is_caps_token` makes of the first word, made of every word
    instead.  It is the right test for the books that give the name a line of
    its own with the biography beneath it, and it is stronger than the other
    one in both directions.

    It rejects more.  In those books a biography line often *opens* with
    capitals -- the organizations they cite are initialisms, and this printer
    letterspaces them, so ``K P J od 1941. Poginuo ...`` arrives with its first
    token collapsed to ``KPJ`` and reads as a surname followed by a life.  The
    first-word test admits every one of those; asking about the rest of the
    line disposes of them without knowing what KPJ stands for.

    It also accepts more, which is the less obvious half.  When the test is on
    the first word alone, that word has to survive intact, so a surname the
    scanner split -- ``Ž IVKOVIC MIRKO``, ``J OVIĆ VIDOJE`` -- fails on a
    first token one letter long and the fighter is filed inside the man above
    him.  Pooling the letters of the line makes the split irrelevant: the line
    is in capitals whether or not the recognizer found the word boundaries.

    ``threshold`` is again the share of letters that must be upper case, and
    the reason a book lowers it is different here.  Applied to one word it
    tolerates a scanner error in that word; applied to a line it tolerates a
    lower-case word standing *beside* the name, which is what an honorific is:
    these rosters print ``RADOJKOVIĆ dr MILAN`` and ``MILOSAVLJEVIĆ proto
    JOVAN``, and a rule that insisted on capitals throughout would drop
    the doctors and the archpriests as a class.
    """
    letters = [c
               for tok in line.split()
               for c in _fold(tok.strip(_STRIP_FROM_TOKEN), fixes)
               if c.isalpha()]
    if len(letters) < MIN_NAME_LETTERS:
        return False
    return sum(1 for c in letters if c.isupper()) >= len(letters) * threshold


#: A surname whose letters the scanner spaced out: ``B E Š I Ć  ADIL``.  Only a
#: *leading* run of single-character tokens is collapsed, and only two or more
#: of them, so that a genuine initial (``M. PETROVIĆ``) is left alone.
#:
#: The separator is one *or more* spaces, and that ``+`` is load-bearing rather
#: than defensive.  A book that letterspaces its surnames sets a wider gap
#: before the given name than between the letters, so the run reads ``Ć  ADIL``
#: at its end; matching a single space there stops the collapse one letter
#: short and yields ``BEŠI Ć ADIL``, whose surname is wrong and whose second
#: token is a lone ``Ć`` -- in the field the linkage blocks on first.
_SPACED_CAPS = re.compile(r"^((?:[^\W\d_] +){2,})(?=\S)")

#: The same run of letterspaced characters, wherever on the line it falls.
#:
#: Used only by the books whose layout asks for it: see
#: :attr:`Layout.spaced_capitals`.  Two things narrow it against the pattern
#: above, and both were established from the page.
#:
#: The run must begin at a word boundary, so that a word the scanner spaced out
#: only from its third letter ("четН И Ц И") is repaired as far as the boundary
#: and no further; gluing a fragment to the token before it would be inventing
#: a word rather than reading one.
#:
#: The letters must be *capitals*.  Away from the head of a line the alternative
#: is not a surname but any word at all, and in Serbian a good many real words
#: are one letter long: "терали у Брајиће и у село Ба" carries the adjacent
#: prepositions ``и`` and ``у``, which a rule that counted lower-case letters
#: would fuse into ``иу``.  Nothing distinguishes those from letterspacing
#: except case, and case is enough because what these books letterspace --
#: initials of an organization, a nom de guerre, a given name -- they set in
#: capitals.  The case is tested in :func:`collapse_letterspacing` rather than
#: written into the class, because Python's ``re`` has no Unicode category
#: escape and spelling out the Cyrillic lower case by hand invites the next
#: alphabet to be forgotten.  Because the case is tested afterward the run
#: matched here may have picked up a lower-case letter at either end -- the
#: Serbian one-letter prepositions again, this time standing next to something
#: that really was letterspaced -- and :func:`collapse_letterspacing` trims
#: them off rather than abandoning the run they touch.
#:
#: Every letter of the run, the last one included, has to be followed by white
#: space, and that is what keeps a father's initial out of the surname in front
#: of it.  The book sets "Б О Ј И Н О В И Ћ А. МИЛОШ"; the ``А`` is a single
#: capital in the same rhythm as the letterspacing, and the only thing that
#: says it is an initial rather than the last letter of the name is the point
#: that follows it with no space in between.
#:
#: The gap between the letters is one space or several: ``pdftotext -layout``
#: reproduces the printer's tracking, and the printer's tracking is not a
#: constant.
_SPACED_CAPS_ANYWHERE = re.compile(r"(?:(?<=\s)|^)((?:[^\W\d_] +){2,})(?=\S)")

#: How many capitals in a row make a letterspaced word rather than a coincidence.
#:
#: Two, which is what :data:`_SPACED_CAPS` asks for at the head of a line, and
#: it is worth saying why two is safe away from the head as well: a genuine
#: string of initials carries its stops -- "М. П. ЈОВИЋ" -- and so is never a
#: run of bare single characters at all.
_MIN_SPACED_CAPITALS = 2

#: Ink to the left of a running number.  Roster 242_36 sets entry 653 as
#: ``' 653. RADOVIĆ ...`` -- an apostrophe the printer never put there, from a
#: speck on the gutter of a bound page -- and a pattern anchored on the digit
#: then finds no number, so the entry is swept into 652 and one man's death is
#: recorded inside another's.
#:
#: Skipping it is a general claim and not a repair of one scan: in a book that
#: numbers its entries the number is the compiler's and anything printed to the
#: left of it on the same line is the scanner's, because there is nowhere on
#: such a page for a mark of the compiler's own to go.  Only the *decision* uses
#: the skip; the text kept is still the text the page carries, mark and all.
_LEADING_MARKS = re.compile(r"^[^\w]*", re.UNICODE)


def _past_the_number(stripped: str,
                     entry_number: Optional[re.Pattern]) -> Optional[str]:
    """What follows the book's running number, or ``None`` if there is none."""
    body = stripped[_LEADING_MARKS.match(stripped).end():]
    numbered = entry_number.match(body)
    return None if numbered is None else body[numbered.end():]


def collapse_spaced_capitals(line: str,
                             entry_number: Optional[re.Pattern] = None) -> str:
    """Rejoin a surname the scanner spaced out, leaving the rest of the line.

    This runs on the line as printed, before any test, because a spaced-out
    surname fails every entry-start test there is: its first token is one
    letter long.  The collapse is confined to the start of the *name* for the
    same reason the caps fixes are confined to the caps test -- a run of single
    letters in the middle of a line is as likely to be an abbreviation as an
    accident, and the Serbian volumes prove the point by letterspacing whole
    words of the biography ("И Н Ж Е Њ Е Р") as readily as the surname.

    Where the name is not the start of the line the caller says so by passing
    the book's ``entry_number`` pattern, and the run is looked for after the
    number instead.  Roster 242_36 needs it: it prints "53. Б О Ј О В И Ћ
    А. МИЛОШ", where anchoring at column 0 finds nothing, the surname stays one
    letter long, and Bojović is filed inside Bogdanović.  A line that carries no
    number in such a book is a continuation and is left alone.
    """
    lead = line[:len(line) - len(line.lstrip())]
    rest = line.lstrip()
    prefix = ""
    if entry_number is not None:
        after = _past_the_number(rest, entry_number)
        if after is None:
            return line
        prefix, rest = rest[:len(rest) - len(after)], after
    m = _SPACED_CAPS.match(rest)
    if not m:
        return line
    return (lead + prefix + m.group(1).replace(" ", "")
            + " " + rest[m.end():].lstrip())


#: The characters a compositor sets tight against the word in front of them,
#: and the empty string for the end of the line.  Used by
#: :func:`collapse_letterspacing` to decide whether the space it consumed in
#: front of the next character was a word space it must restore, or the wider
#: gap letterspacing leaves before the punctuation that closes the word.
#:
#: Stated as the closing marks rather than as "punctuation" because the two
#: halves of a bracketed pair behave oppositely: ")" belongs to the word before
#: it and "(" to the word after, so the space before ")" is letterspacing and
#: the space before "(" is a word space.  The straight quote is left out of the
#: set for the same reason it is hard: these books use one glyph for both ends
#: of a quotation, so it cannot be classified, and treating it as a word space
#: is the harmless reading -- an extra space inside a quoted phrase, rather
#: than two words fused in front of one.
_SET_TIGHT_AFTER = frozenset(",.;:!?)]}»“”…-\u2013\u2014\u00ad") | {""}


def collapse_letterspacing(line: str) -> str:
    """Rejoin every letterspaced word on the line, not only the surname.

    See :attr:`Layout.spaced_capitals` for which books ask for this and why it
    is not the default.
    """
    def joined(m: "re.Match") -> str:
        letters = m.group(1).split()
        # The run is trimmed to its capitals rather than rejected for touching
        # a lower-case letter, because in Serbian the letter it touches is
        # usually a preposition: "у Ж И В О Ј И Н а" is the one word the page
        # letterspaced with the one-letter word in front of it, and rejecting
        # the whole run would leave the name spelled out a letter at a time.
        first, last = 0, len(letters)
        while first < last and not letters[first].isupper():
            first += 1
        while last > first and not letters[last - 1].isupper():
            last -= 1
        if last - first < _MIN_SPACED_CAPITALS:
            return m.group(0)
        # The pattern stops one character short of the next word, so the space
        # that separated the run from it was consumed and has to be put back --
        # unless what follows is a mark the compositor sets tight against the
        # word before it, because the gap the scanner left in front of the
        # printer's semicolon ("saradnik N O P ;") is part of the letterspacing
        # and not a word space.
        #
        # Which is why it is the *closing* marks that suppress the space and
        # not punctuation as a class.  A bracket that opens is set tight
        # against the word after it and separated from the word before, so the
        # space in front of it is a real one: the Serbian victim registers
        # print the father's name in parentheses, and swallowing that space
        # turns "Ш А Р И Ћ (Драгомира) СЛОБОДАН" into a first token of
        # "ШАРИЋ(Драгомира)", which is neither all capitals nor a surname, so
        # the line stops opening an entry and Slobodan Šarić is read as part
        # of the man above him.
        after = m.string[m.end():m.end() + 1]
        return " ".join(letters[:first]
                        + ["".join(letters[first:last])]
                        + letters[last:]) + (
                            "" if after in _SET_TIGHT_AFTER else " ")

    return _SPACED_CAPS_ANYWHERE.sub(joined, line)


#: One capital standing alone at the head of a line, and the capitalized word
#: it was cut from.  See :attr:`Layout.split_first_letter`.
#:
#: Anchored at the head, and only at the head, because that is the only place
#: the claim can be made.  Away from the head a lone capital between two words
#: is as likely to be a father's initial or the last letter of a letterspaced
#: name, and both of those belong where they are.
#:
#: The following word must be two letters or more, so that this rule never
#: competes with :func:`collapse_letterspacing`: a lone letter followed by
#: another lone letter is letterspacing, is a run of the kind that function
#: exists for, and is left to it.
_SPLIT_FIRST_LETTER = re.compile(r"^(\s*)([^\W\d_]) +([^\W\d_]{2,})")


def rejoin_split_first_letter(line: str) -> str:
    """Put back the first letter of a surname the scan cut off from it.

    See :attr:`Layout.split_first_letter` for which book asks for this and why
    the case test carries the whole of the decision.
    """
    m = _SPLIT_FIRST_LETTER.match(line)
    if m is None or not (m.group(2).isupper() and m.group(3).isupper()):
        return line
    # The line is rebuilt rather than substituted so that everything after the
    # gap -- including any further damage inside the same word -- is carried
    # through untouched; only the one space is taken out.
    return m.group(1) + m.group(2) + line[m.end(2):].lstrip()


# A token that is two or three names with the spaces between them lost -- the
# opposite failure to `collapse_letterspacing`, and its companion in the same
# book.  A compositor who letterspaces his surnames gives the recognizer a page
# of wide white, and where it puts a space that is not there it also, now and
# then, refuses one that is: roster bs prints "ĐUKIĆ Labuda SVETOZAR PECO" and
# the text layer returns "ĐUKIĆLabudaSVETOZAR PECO", whose first token is
# neither all capitals nor a surname, so the line does not open an entry and the
# man is read as the last sentence of the person above him.  In the books that
# letterspace their lower case as well the fusing is not the scan's doing but
# this module's: `collapse_letterspacing` is handed a line that is spaced out
# from end to end, joins the whole run, and returns "ГАЈИЋМитраНЕДЕЉКО".
# Either way the line arrives here as one token that is three names.
#
# What counts as a lost space is a case boundary of the kind a name has and a
# word does not: a capital that begins a title-case run, or a lower-case letter
# followed by a capital, inside a token that itself opens with two capitals.
# That last condition is what keeps the repair off ordinary prose --
# "Sarajevo-Višegrad", "Bos.Grahovo" and every other place name in these books
# begins with one capital and goes on in lower case, so none of them is offered
# to it at all.
#
# Case is read with `str.isupper` and `str.islower` rather than from a character
# class, for the reason given at `_SPACED_CAPS_ANYWHERE`: Python's `re` has no
# Unicode category escape, and a hand-written Latin class would have quietly
# done nothing at all on the Cyrillic books, where every one of 186_2's four
# thousand people depends on the boundary being found.


#: How far into a line a lost space is repaired: up to the first comma.
#:
#: Every one of these books stops printing the name at a comma and starts
#: printing the life, so that is where the repair stops too.  It has to stop
#: somewhere, because the same case boundary occurs honestly further along the
#: line -- ``AVNOJ-a``, ``SKOJ-a``, ``NOB`` beside a place -- and because a
#: continuation line is all life and no name and has nothing to gain from it.
_UP_TO_THE_NAME = re.compile(r"^[^,;]*")


def _opens_in_capitals(token: str) -> bool:
    """Two capitals at the head of a token: what a surname printed in capitals
    looks like, and what a place name or an ordinary word does not."""
    return len(token) > 1 and token[0].isupper() and token[1].isupper()


def _part_at_case_boundaries(token: str) -> str:
    """One token, with a space put back wherever its case says a name ended."""
    out = [token[:1]]
    for i in range(1, len(token)):
        before, here = token[i - 1], token[i]
        after = token[i + 1] if i + 1 < len(token) else ""
        if before.isalpha() and here.isalpha() and (
                (before.islower() and here.isupper())
                or (before.isupper() and here.isupper()
                    and after.isalpha() and after.islower())):
            out.append(" ")
        out.append(here)
    return "".join(out)


def separate_fused_names(line: str) -> str:
    """Put back the spaces the text layer lost inside a name.

    Only the head of the line is touched, and only a token that opens with two
    capitals.  See :func:`_part_at_case_boundaries` for what counts as a lost
    space and :attr:`Layout.fused_names` for which books ask for this.

    The line's own white space is left exactly as it was, because the segmenter
    reads a person's place in the book off the indentation and this repair is
    about the letters.

    >>> separate_fused_names("ĐUKIĆLabudaSVETOZAR PECO, borac 2. čete")
    'ĐUKIĆ Labuda SVETOZAR PECO, borac 2. čete'
    >>> separate_fused_names("ГАЈИЋМитраНЕДЕЉКО, рођен 1921.")
    'ГАЈИЋ Митра НЕДЕЉКО, рођен 1921.'
    >>> separate_fused_names("na komunikaciji Sarajevo-Višegrad, 17. juna")
    'na komunikaciji Sarajevo-Višegrad, 17. juna'
    """
    def repair(head: re.Match) -> str:
        return _NOT_SPACE.sub(
            lambda w: (_part_at_case_boundaries(w.group())
                       if _opens_in_capitals(w.group()) else w.group()),
            head.group())

    return _UP_TO_THE_NAME.sub(repair, line, count=1)


#: One word, taken as the scan gives it -- used to walk a line word by word
#: without touching the spaces between the words.
_NOT_SPACE = re.compile(r"\S+")


# --------------------------------------------------------------- the layout

@dataclass(frozen=True)
class Layout:
    """Everything about one book that this segmenter needs to know.

    Every field is a fact about a printed volume, and each is documented on the
    entry that uses it in :mod:`acquire.znaci.layouts` with what was read off
    the page to establish it.
    """

    #: Inclusive span of roster pages, in the roster's own global numbering
    #: (see :mod:`acquire.znaci.extract`).  ``None`` means the whole file is
    #: roster.  This is the single most consequential field here: most of these
    #: volumes are narrative monographs with the nominal list as an appendix,
    #: and reading the narrative as roster produces hundreds of entries that
    #: look like people and are sentences.
    pages: Optional[Tuple[int, int]] = None

    #: Labeled page spans, for the books that print their roster more than
    #: once.  Mutually exclusive with ``pages``, which is the same thing
    #: without a label.
    #:
    #: Roster 788 prints its fighters twice, once for each of two periods of
    #: the war, and a great many of them appear in both.  Which list a name was
    #: found in is not decoration: the two are separate assertions about
    #: separate stretches of time, and a name in both is one person recorded
    #: twice by the same compiler, not two.  Dropping the label would leave the
    #: duplication looking like a corpus of two people, so the label rides on
    #: every :class:`Entry`.
    #:
    #: Each item is ``(label, first_page, last_page)``, inclusive.
    sections: Tuple[Tuple[str, int, int], ...] = ()

    #: Further layouts, for pages of this roster that are set differently.
    #:
    #: Seven of these rosters are served as several PDFs, and a part is not
    #: obliged to look like its neighbors.  Roster 160_110 is three files from
    #: two different books: the two that make up the separate title are set in
    #: two columns with the entries flush and a blank line between them, and
    #: the one taken from the brigade monograph is set in a single column with
    #: the continuations indented and the name closed by a comma.  There is no
    #: field that can be set to both readings at once, and there should not be
    #: -- they are two printers' decisions about two books, and the honest way
    #: to say so is two layouts.
    #:
    #: Each names its own pages, the spans are read in the order they are
    #: given, and the entries are numbered straight through as though one list.
    #: They do not nest: a layout given here may not itself carry more.
    bound_with: Tuple["Layout", ...] = ()

    #: Pages inside that span that are not roster at all.  Several of these
    #: volumes interleave their list with full-page plates, and a plate page
    #: carries a caption set in running prose: it opens no entry, so every line
    #: of it is swept into whichever person was left open at the foot of the
    #: page before, who ends up commemorated by a monument and survived by a
    #: sculptor.  Naming the page is the honest fix, because "page 287 is a
    #: photograph" is a fact a reader can check by opening the scan, whereas a
    #: list of the words captions happen to use is a fact about nothing.
    skip_pages: frozenset = frozenset()

    #: How many columns the book sets its roster in.
    #:
    #: A text layer is a picture of the page, not a reading of it: a
    #: two-column page comes out with the first line of the left column and the
    #: first line of the right one joined into a single line of text, so read
    #: top to bottom the two lists are shuffled into each other a line at a
    #: time and every second line of every entry belongs to somebody else.  No
    #: test on the words of a line can undo that, because each half is a
    #: perfectly good line of its own book.
    #:
    #: Set this and each page is cut apart at its gutter and the columns read
    #: in order before anything else looks at it.  See
    #: :func:`split_columns` for how the gutter is found, and why it is found
    #: on each page separately rather than once for the volume.
    columns: int = 1

    #: Capitalized words that open a line but are headings, not surnames.
    #: Needed because a section heading is typeset exactly like an entry.
    not_surname: frozenset = frozenset()

    #: Lines matching any of these are page furniture -- running heads, folios,
    #: signature marks -- and are dropped before segmentation, so they can
    #: neither start an entry nor be swept into one as a continuation.
    furniture: Tuple[re.Pattern, ...] = ()

    #: Lines that mark where the roster stops and something else starts: the
    #: editor's numbered footnote about how the list was compiled, a note on
    #: sources, a dedication.  Such a line closes whatever entry is open and
    #: suspends the segmenter until the next line that opens one, so the whole
    #: block goes nowhere instead of into the last person above it.
    #:
    #: This differs from ``furniture`` in what it governs.  Furniture is a
    #: line: match it, drop it, carry on, and the entry that was open stays
    #: open across it, which is what a folio in the middle of a biography
    #: requires.  A stop line governs everything after it, which is what a
    #: paragraph of prose requires, since only its first line is recognizable
    #: and the eight that follow it look like any other continuation.
    stop_lines: Tuple[re.Pattern, ...] = ()

    #: Lines after which nothing else on the *page* is roster.
    #:
    #: The third shape the interruptions take, after the line (``furniture``)
    #: and the page (``skip_pages``).  Both Slovene brigade volumes close each
    #: of their lists with the compiling committee's acknowledgment, set small
    #: at the foot of the page under a rule, and it names people: "v kateri sta
    #: najbolj prizadevno delala pokojni Albert Topolšek-Igor in Jana Strojan".
    #: Every one of those lines is a capitalized word followed by more words at
    #: the left margin, which is the entire definition of an entry in a book
    #: that sets its surnames in title case, so the committee is enrolled among
    #: the fighters it was thanked for listing.
    #:
    #: A plain ``stop_lines`` entry cannot save it, because that only suspends
    #: the segmenter until the next line that opens an entry and every line of
    #: this block opens one.  What rules the block out is not its wording but
    #: its position: it is printed below the last fighter on the page, so the
    #: rest of the page is not roster.  That is a fact about the page and
    #: survives any amount of OCR damage to the words themselves.
    page_stop_lines: Tuple[re.Pattern, ...] = ()

    #: Whether an entry must begin at the left margin.  True for the books that
    #: set continuations with a hanging indent, which is most of them and is
    #: much the strongest signal available.  False for the ones that do not
    #: indent, where the capitals have to carry the decision alone.
    hanging_indent: bool = True

    #: Does this book leave a blank line between one person and the next, and
    #: none inside a person?
    #:
    #: The other typographic separator, and in the books that do not indent
    #: their continuations it is the only one there is.  Where it holds, a line
    #: that does not follow white space cannot be the head of an entry however
    #: much it may look like one, and saying so is what makes a weak capitals
    #: test safe: roster 186_2 letterspaces its lower case as well as its
    #: capitals, so `collapse_letterspacing` returns whole names as one token
    #: and the book has to be read with ``caps_words=1``, which on its own
    #: admits every continuation line that opens with an acronym.  Read with
    #: the blank line required, the same setting yields 4,076 entries against
    #: 5,631 without it, and the fifteen hundred it refuses are continuations.
    #:
    #: Off by default, because most of these books indent instead and because
    #: the rule is unforgiving in the one direction that matters: a scan that
    #: drops the blank line before a person deletes that person outright rather
    #: than merely mis-filing him.  It is worth asking for only where the blank
    #: line is the book's own separator and the indent is not available.
    #:
    #: The first line of a page counts as following white space, since the page
    #: break is itself a break in the setting; so does the first line of each
    #: column, because :func:`split_columns` puts the columns one below another
    #: with the page's own blank lines between them.
    blank_line_between: bool = False

    #: How much leading whitespace still counts as the left margin.  One space
    #: is an ordinary scanning wobble on an otherwise flush line; two is an
    #: indent.  Raised only where a book's own margin is ragged.
    margin_tolerance: int = 1

    #: Find the left margin on each page instead of assuming column 0.
    #:
    #: Several of these volumes were scanned page by page off a bound copy, so
    #: the text block sits a few columns further right on one page than on the
    #: next -- and ``pdftotext -layout`` reproduces that faithfully, because
    #: reproducing the page is its whole job.  A fixed margin then reads a
    #: whole page as one continuation of the last entry on the page before it.
    #:
    #: The margin of a page is taken to be the smallest indent at which that
    #: page prints something that looks like the head of an entry (see
    #: :func:`page_margin`).  That is circular only in appearance: entries sit
    #: at the margin and continuations do not, so the leftmost surname on the
    #: page is at the margin by construction.  A page with no such line -- a
    #: page of plates, or one entirely taken up by a long biography -- has no
    #: margin to find, and column 0 is used, which is the same answer a book
    #: with a steady margin would give.
    auto_margin: bool = False

    #: The paragraph indent, in columns, of a book that sets an entry's *first*
    #: line further right than its continuations instead of the other way
    #: about.  Zero, the default, means the book does not do this; any other
    #: value replaces the hanging-indent test, which is the same fact read
    #: backward, and the two may not both be asked for.
    #:
    #: Typographically this is the ordinary indented paragraph, and the victim
    #: registers that print a life as a paragraph of prose use it rather than
    #: the roll-call hanging indent.  It is worth reading, because in those
    #: books the capitals cannot carry the decision alone: a life written out
    #: in sentences cites organizations by initialism, and a continuation line
    #: that happens to begin "КПЈ, борац Ужичког партизанског одреда" or "НОВЈ.
    #: После битке на Сутјесци" is a capitalized word followed by lower-case
    #: prose, which is precisely the shape of a surname followed by an
    #: occupation.  Nothing in the words tells them apart.  The indent does,
    #: and completely: measured over roster 112, the lines that read as names
    #: fall into eighty-eight at columns 0-2 and fifteen hundred at columns
    #: 4-15, with nothing in between, and every one of the eighty-eight is a
    #: continuation.
    #:
    #: The indent is also bounded above, by :data:`MARGIN_SEARCH_LIMIT`, and
    #: that bound earns its place on the same page: the running head of these
    #: volumes is set flush right, so on the four pages where the scanner left
    #: it looking like a name it arrives at column 46 or beyond.  A paragraph
    #: indent is a few ems; a line half a measure in is centered or ranged
    #: right, and in a roster it is furniture.
    first_line_indent: int = 0

    #: If set, an entry opens with the book's own running number and this
    #: pattern matches it, anchored at the start of the line.  The name tests
    #: below are then applied to what follows the number rather than to the
    #: line, and the number itself stays in the entry's text: it is the
    #: compiler's own count, and a parser that reads it back can check the
    #: segmentation against the book -- a run of numbers with a hole in it is
    #: an entry this stage lost, and it says so without anyone having to open
    #: the scan.
    #:
    #: A running number is much the strongest signal in this corpus, stronger
    #: than the capitals and stronger than the margin, because it is the one
    #: thing on the page that a continuation line cannot have.  What it is not
    #: is *simple*: these books number "270a." where a name was added in
    #: proof, restart the count at every company, and are scanned badly enough
    #: that "48." comes out "4-8.". So the pattern is per book, like every
    #: other fact about a printed page.
    entry_number: Optional[re.Pattern] = None

    #: Does this book letterspace words for emphasis, anywhere on the line?
    #:
    #: Letterspacing is a typographic device, not a scanner error: the printer
    #: of roster 242_36 sets a nom de guerre, an organization's initials and an
    #: occasional given name as "Ж И В О Ј И Н", "Н О П", "И Н Ж Е Њ Е Р".  A
    #: renderer that reads the page as a character grid, as ``pdftotext
    #: -layout`` does, reports the gaps it finds, so the word arrives here in
    #: pieces; closing them up is reading the page, not repairing it.
    #:
    #: It is off by default because the claim is only safe in a book that does
    #: this, and there it is very safe: a run of two or more *bare* single
    #: letters is letterspacing, whereas a genuine string of initials carries
    #: its stops ("М. П. ЈОВИЋ") and so is never a run of single characters at
    #: all.  The head of a line is collapsed in every book regardless -- see
    #: :func:`collapse_spaced_capitals` -- because a one-letter surname costs
    #: an entry rather than a word.
    spaced_capitals: bool = False

    #: Does this book's text layer lose the space between a surname and what
    #: follows it?
    #:
    #: The same printer's decision read the other way round.  Where the name is
    #: letterspaced the recognizer is deciding, letter by letter, how much white
    #: is a space, and it gets the decision wrong in both directions on the same
    #: page: "Ž U N I Ć" arrives as six words and "ĐUKIĆ Labuda SVETOZAR" as
    #: one.  Roster bs is set that way throughout and is where this was found;
    #: it recovers about five hundred people there, each of whom was being read
    #: as the closing sentence of the person printed above them.
    #:
    #: In a book that letterspaces its lower case as well, the fusing is this
    #: module's own doing rather than the scan's: :func:`collapse_letterspacing`
    #: is handed a line spaced out from end to end and closes the whole of it
    #: up.  Roster 186_2 is that book, and there the repair is worth fourteen
    #: hundred entries rather than five.
    #:
    #: Off by default, and it should stay off for any book whose names are not
    #: letterspaced, because in such a book a token running two capitals into a
    #: title-case word is far likelier to be one damaged word than two clean
    #: ones.  See :func:`separate_fused_names`.
    fused_names: bool = False

    #: Does this book's scan cut the first letter off the surname?
    #:
    #: The third way the same page can go wrong, and the one that costs most.
    #: Roster 698 is printed on paper that has aged badly and its text layer
    #: puts a space after the opening capital of a great many all-capitals
    #: surnames: "Ц АРЕВИЋ", "П РТЕЊАК", "И ВАНОВИЋ", "Ш ЕНДЕКОВИЋ".  Neither
    #: of the two repairs above reaches it.  :func:`collapse_letterspacing`
    #: wants a run of two or more bare letters and here there is exactly one;
    #: :func:`separate_fused_names` is the opposite failure.  And the line
    #: cannot be read as it stands, because a first token one letter long is
    #: refused as a surname by design -- see :func:`is_caps_token`.
    #:
    #: What makes the claim safe is not the position but the case of both
    #: pieces: a lone *capital* followed by a word in *capitals throughout*.
    #: The one-letter words of Serbian -- у, и, а, с, к -- are set lower case
    #: in running text, and where one of them does open a sentence the word
    #: after it is not in capitals.  The converse matters more here than the
    #: rule: excluding those letters from the class anyway, out of caution,
    #: was measured on this book and costs 132 people, because "И ВАНОВИЋ" and
    #: "У РОШЕВИЋ" are exactly the shape the caution would refuse.
    #:
    #: Off by default and deliberately not folded into
    #: :attr:`spaced_capitals`, although the two travel together in this book.
    #: Turning it on for every letterspaced roster was measured across all ten
    #: of them and does real damage: rosters 160_110 and d1pb print "U NOB" at
    #: the head of a continuation line -- a capitalized preposition in front of
    #: an acronym, in Latin script where the one-letter words are capitalized
    #: after all -- and gluing it writes "UNOB" into the text of 280 records
    #: and opens one entry for a person who is not there.  The flag is the
    #: containment.
    split_first_letter: bool = False

    #: If set, the entry's first line must reach :data:`_NAME_ENDS` -- the
    #: comma or semicolon the compiler puts between the name and the life --
    #: within this many characters.  Off (0) where the book's own format has
    #: no such mark.
    #:
    #: What it recognizes is a heading, and it recognizes one by the length of
    #: the run of words in front of the first mark rather than by any of the
    #: words in it.  That matters in the volumes that interleave narrative
    #: chapters with their lists, because those chapters are titled in the
    #: same capitals the victims' surnames are set in and the title runs
    #: straight on into the prose beneath it, so the extracted line reads
    #: "HRABROST MAJKE DRAGINE Bila je Maja - Dragina, hrabra, ponosita ..."
    #: -- three capitalized words, then a life.  Every test above admits it.
    #: The measurement that does not is where the first mark falls: a name is
    #: over within forty characters and a chapter title plus the opening of a
    #: sentence is not, and over roster 44 the two do not overlap.
    #:
    #: A line the compositor broke with a hyphen is exempt, because it has not
    #: finished its name and the mark that would end it is on the line
    #: beneath.  See :data:`_BROKEN_WORD`.
    name_ends_within: int = 0

    #: See :func:`is_caps_token`.
    caps_threshold: float = 1.0
    caps_fixes: Tuple[Tuple[str, str], ...] = CAPS_OCR_FIXES

    #: Read surnames as title case rather than capitals: see
    #: :func:`is_title_token`.  The Slovene brigade rosters are set this way.
    title_case: bool = False

    #: Does the name have a printed line to itself?  See :func:`is_caps_line`,
    #: which is then applied instead of :func:`is_caps_token`.  True for the
    #: volumes that set the name in capitals on its own line and run the
    #: biography on beneath it; mutually exclusive with ``title_case``, since
    #: a book cannot both print its surnames in capitals and not.
    caps_line: bool = False

    #: Words that, when they end the line above, mean this line finishes it.
    #:
    #: Only the title-case books need this, and it is their price for reading
    #: surnames so weakly.  A Slovene place name is often two or three words --
    #: ``Soteska pri Mozirju``, ``Ribnica na Pohorju`` -- and when one of them
    #: reaches the end of the printed line the rest goes to the next, where it
    #: is a capitalized word at the left margin and reads exactly like the next
    #: fighter.  Nothing about the fragment itself gives it away; what gives it
    #: away is the preposition left hanging above it.
    dangling_tail: frozenset = frozenset()

    #: How many words the head of an entry must carry.
    #:
    #: Two, in the books that print a surname and a given name for everybody:
    #: a lone capitalized word on a line is a heading, or a name whose given
    #: name wrapped, and reading it as a person splits one record into two.
    #:
    #: One, in the books compiled from a unit's own membership records rather
    #: than from a register of the dead.  Those record a fighter the committee
    #: could name only by surname, or only by nom de guerre, exactly as they
    #: hold him -- ``Hudopisk``, ``Jakec``, ``Jug`` -- and dropping him because
    #: the compiler knew less about him than about the man above him would
    #: delete precisely the records a linkage exists to resolve.
    min_words: int = 2

    #: How many words of the *name* the book sets in capitals.  One, the
    #: default, means only the surname is tested and everything after it is
    #: left alone.  Two means the given name is capitalized as well, and both
    #: have to be found before the line opens an entry.
    #:
    #: This is the test of last resort, for the books where neither the indent
    #: nor the first word can decide.  Roster 44 is the case: it sets its
    #: victims' paragraphs around inset photographs, so the text wraps and an
    #: entry can begin at column 6 on one line of a page and column 21 on the
    #: next, with the narrative that surrounds it indented exactly as much.
    #: There is no margin to read.  What is left is the name itself, and the
    #: book prints it in a fixed shape -- ``ЈОВАНОВИЋ Вељка ЉУБИСАВ``, surname in
    #: capitals, father's name in the genitive in title case, given name in
    #: capitals again -- which the narrative around it never takes.
    #:
    #: The count is made over the part of the line in front of
    #: :data:`_NAME_ENDS`, because that is where the book ends the name and
    #: begins the life, and the life is full of capitals: a paragraph that
    #: names the KPJ, the NOP and the SKOJ reaches any number of capitalized
    #: words one likes, and a rule that counted them would admit every
    #: continuation line in the book.
    caps_words: int = 1

    #: Shorter entries are dropped as fragments.
    min_chars: int = MIN_ENTRY_CHARS

    #: Must a person carry text below the line his name is printed on?
    #:
    #: The books that set a name in capitals on a line of its own and the
    #: biography underneath it have a problem the others do not: a unit heading
    #: -- ``STAB BATALJONA``, ``BRIGADNA INTENDANTURA``, ``2. ČETA`` -- is
    #: typeset exactly like a name and stands in exactly the same place, so
    #: nothing about the *line* tells them apart.  The independent extraction answered this
    #: by listing sixty words that head a unit rather than a person, which is an
    #: enumeration where a structure was wanted: it holds until the printer
    #: names a company something the list does not have, or until the scanner
    #: misreads one of the sixty, and the failure is silent either way.
    #:
    #: What does tell them apart is what is printed beneath.  Every fighter in
    #: these volumes carries at least a role and a year -- the compilers had a
    #: personnel file for each of them, and printed a bare name for nobody --
    #: whereas a heading is followed by white space and then the next name.  So
    #: an entry that turns out to be its own first line and nothing else was a
    #: heading, and dropping it needs no vocabulary at all.
    #:
    #: It also catches, at no extra cost, the fragments that survive the caps
    #: test by accident: a stray ``KPJ.`` left at the head of a line where the
    #: scanner broke a biography in the wrong place, an ``I`` that is a Roman
    #: numeral.  Those have no body under them either, and they are not people.
    #:
    #: Off by default, because in a book that prints one person per line the
    #: claim is exactly backward and would delete the whole roster.
    needs_body: bool = False

    #: The mark this compiler prints where he is recording a death but has no
    #: name for the dead, anchored at the start of the line.  A line that
    #: matches opens an entry without being asked any of the name questions
    #: below, because there is no name in it to ask them about.
    #:
    #: The convention across this literature is ``Н. Н.`` / ``N. N.``, and it is
    #: not a rarity to be tidied away: three hundred and nine of the eighteen
    #: hundred and sixty records the independent extraction read out of roster 112 are
    #: anonymous, one record in six.  Every name test there is rejects them --
    #: the first token is one letter -- so a segmenter that does not know about
    #: the mark does not merely lose them, it files each one inside the last
    #: named victim above it, which both deletes a death and corrupts a person.
    #:
    #: They are kept, and kept as records rather than as a footnote, because
    #: the register is asserting a death either way and it is not this stage's
    #: business to decide which assertions are useful downstream.  An
    #: unnameable record is also worth counting in its own right in a study of
    #: linkage: it is a victim who can never be matched to anybody, and how
    #: many of those a source carries is a property of the source.
    anonymous: Optional[re.Pattern] = None

    #: Free prose, printed by the pipeline, saying what was read off the page
    #: to justify the settings above.  Not optional in practice: a page range
    #: with no argument behind it is a number somebody will "correct".
    notes: str = ""

    def __post_init__(self):
        if self.caps_line and self.title_case:
            raise ValueError(
                "a book sets its surnames in capitals or in title case, not "
                "both; `caps_line` and `title_case` are the two readings and "
                "asking for both means one of them is left unread")
        if self.first_line_indent and self.hanging_indent:
            raise ValueError(
                "a book hangs its continuations or indents its first lines, "
                "not both; `first_line_indent` is the second reading and "
                "asking for it means saying `hanging_indent=False`")
        if self.pages and self.sections:
            raise ValueError(
                "a layout states its page range either as `pages` or as "
                "labeled `sections`, not both; two answers to the same "
                "question is one more than a later reader can act on")
        if any(part.bound_with for part in self.bound_with):
            raise ValueError(
                "`bound_with` does not nest: a roster's parts are a flat list "
                "of differently set books, and letting one carry another "
                "would make the reading order depend on how they were grouped")

    def spans(self, page_count: int) -> Tuple[Tuple[Optional[str], int, int], ...]:
        """The roster's page spans, labeled, however they were stated."""
        if self.sections:
            return self.sections
        return ((None,) + (self.pages or (1, page_count)),)


# --------------------------------------------------------------- the entry

@dataclass(frozen=True)
class Entry:
    """One person's text, and where in the scan it was printed."""

    text: str
    #: Global page of the roster on which this entry's FIRST line appears.
    page: int
    #: Index within the roster, from 1, in printed order.  Not the book's own
    #: running number where it prints one -- that belongs to the parser, which
    #: can read it off the text and check it against this.
    index: int
    #: Which of the book's lists this entry was printed in, where the book
    #: prints more than one.  ``None`` for the books that print one.
    section: Optional[str] = None


# --------------------------------------------------------------- the join

#: A word broken across a line end.  Joined without a space, but only when a
#: lower-case letter follows: a hyphen before a capital is a real one, as in
#: the compound place names and double surnames these books are full of
#: ("Topčić-Polje", "Marković-Kos"), and joining those would invent a word.
#:
#: The ``\w`` before the hyphen is the other half of the same requirement, and
#: it is not decoration.  A hyphenation splits a word, so there is a word to
#: its left by definition; where there is not, the mark is punctuation that
#: happens to have fallen at the end of a line.  Roster 242_36 ends six of its
#: lines "odreda,-" -- the scanner's reading of a semicolon -- and without this
#: the comma is joined to the next word and the sentence loses its break.
_LINE_BREAK_HYPHEN = re.compile(r"\w-$")
_LOWER_START = re.compile(r"^[^\W\dA-ZČĆŠĐŽ_]", re.UNICODE)

_WHITESPACE = re.compile(r"\s+")


def _join(current: str, line: str) -> str:
    stripped = current.rstrip()
    tail = line.strip()
    if stripped.endswith(SOFT_HYPHEN):
        return stripped[:-1] + tail
    if _LINE_BREAK_HYPHEN.search(stripped) and _LOWER_START.match(tail):
        return stripped[:-1] + tail
    return stripped + " " + tail


def clean_entry(text: str) -> str:
    """Normalize an assembled entry to one line of single-spaced text.

    Soft hyphens that survived the join are removed rather than rendered:
    they are invisible, so a record containing one compares unequal to the
    same name without one for a reason no reader could see.
    """
    return _WHITESPACE.sub(" ", text.replace(SOFT_HYPHEN, "")).strip()


# --------------------------------------------------------------- the segmenter

def reads_as_a_name(stripped: str, layout: Layout) -> bool:
    """Does this line, ignoring where it starts, read as the head of an entry?

    Everything the segmenter can ask about a line except its indentation, kept
    separate from :func:`opens_an_entry` because :func:`page_margin` has to ask
    exactly these questions in order to work out what the indentation *means*.
    """
    if layout.entry_number is not None:
        after = _past_the_number(stripped, layout.entry_number)
        if after is None:
            return False
        # Everything below asks about the NAME, so the number is set aside
        # here rather than special-cased in each test.
        stripped = after

    words = stripped.split()
    if len(words) < layout.min_words:
        return False

    # Asked before the name tests rather than after them, because it is the
    # absence of a name that this is recognizing: every test below would
    # reject the mark, and correctly, since it is not a surname.
    if layout.anonymous is not None and layout.anonymous.match(stripped):
        return True

    first = words[0].strip(_STRIP_FROM_TOKEN)
    if first.upper() in layout.not_surname:
        return False

    # The OCR repairs are allowed only where the rest of the line corroborates
    # the reading.  They have to be, in a book that admits one-word records:
    # folding a lower-case initial up recovers the real ``šuštar Ivan`` and
    # ``šinkovec Jože``, but applied to a lone word it also promotes ``šnjicah``
    # -- the tail of a place name that ran off the line above -- into a
    # fighter.  A word standing by itself has nothing beside it to argue for
    # it, so it is admitted only as the page actually prints it.
    fixes = layout.caps_fixes if len(words) > 1 else ()
    if layout.caps_line:
        if not is_caps_line(stripped, fixes=fixes,
                            threshold=layout.caps_threshold):
            return False
    elif layout.title_case:
        if not is_title_token(words[0], fixes=fixes):
            return False
    elif not is_caps_token(words[0], fixes=fixes,
                           threshold=layout.caps_threshold):
        return False
    if layout.caps_words > 1:
        name = _NAME_ENDS.split(stripped, 1)[0]
        found = sum(1 for w in name.split()
                    if is_caps_token(w, fixes=fixes,
                                     threshold=layout.caps_threshold))
        if found < layout.caps_words:
            return False
    if layout.name_ends_within:
        # Measured with the word spaces collapsed, because the distance being
        # measured is a fact about the name and the printer's justification is
        # not part of it.  A book set in narrow columns stretches a short line
        # hard to fill its measure -- roster 3kp sets "STOJADINOVIĆ
        # Obrada          MILUTIN," and puts the comma at column 49 where the
        # name itself is 28 characters long -- so a bound read off the raw line
        # would reject the very entries the compositor had least room for.
        flat = _WHITESPACE.sub(" ", stripped)
        # A line that breaks a word at its end has not finished the name it may
        # be carrying, so it cannot be asked where that name ends: the mark
        # that would answer is on the next line.  But that excuse only holds
        # while the line is still short enough to BE a name.  Past the bound
        # the name has already failed to end, and a hyphen out there says a
        # word was broken, not that a name was left unfinished -- roster 144
        # sets its biographies in a justified measure and hyphenates seventy-
        # eight of them at the first line, each of which would otherwise clear
        # this test at column eighty-five and be read as a person.
        unfinished = (stripped.endswith(_BROKEN_WORD)
                      and len(flat) <= layout.name_ends_within)
        if not unfinished and not _NAME_ENDS.search(
                flat[:layout.name_ends_within]):
            return False
    return True


#: A fragment longer than this is a whole record, not the tail of a place name
#: that ran off the end of the line above.  Both books that need the dangling
#: test wrap at most a two-word place, and the cap is what keeps a genuine
#: fighter whose entry happens to follow a hanging preposition from being
#: swallowed by the person above him.
DANGLING_MAX_WORDS = 2

#: The punctuation stripped from a hanging word before it is looked up.
#:
#: Everything :data:`_STRIP_FROM_TOKEN` strips except the full stop, because
#: half the hanging words these compilers print are abbreviations and the stop
#: is part of them: ``Sv.``, ``Zg.``, ``Gor.``, ``Dol.``.  Stripping it turns
#: each into a word the list does not hold, which is a silent failure -- the
#: entry is not lost, it is merged into the person above -- and it went
#: unnoticed until roster 782 printed enough of them to show.
_STRIP_FROM_DANGLING = _STRIP_FROM_TOKEN.replace(".", "") + "\u00ad"


def continues_the_line_above(line: str, above: str, layout: Layout) -> bool:
    """Is this short capitalized fragment the tail of the place name above it?

    See :attr:`Layout.dangling_tail`.  Three things have to hold at once, and
    each is doing work: the line above has to end in a word that cannot end a
    record, this line has to be short enough to be a place rather than a
    person, and it must not carry the birth marker that opens every biography
    in these books.
    """
    if not layout.dangling_tail or not above:
        return False
    tail = above.split()[-1].strip(_STRIP_FROM_DANGLING)
    return (tail in layout.dangling_tail
            and "*" not in line
            and len(line.split()) <= DANGLING_MAX_WORDS)


def finishes_a_broken_word(above: str) -> bool:
    """Did the line above stop in the middle of a word?

    The compositor's hyphen is the one mark on the page that says outright
    that what follows is not a new anything, and it is the same mark in every
    one of these books, so no layout has to ask for this.  It matters most at
    the foot of a column, where a name broken across the fold looks exactly
    like a name: roster 383 sets "BABIĆ Miloša MILENKO LI-" at the bottom
    of the left column and "ČAN, 1923, Gornje Selište" at the top of the
    right, and read as two lines the second is a capitalized word followed by
    a year and a place, which is what every entry in the book looks like.  One
    man becomes two, and neither of the two is the man.

    A hyphen standing on its own is not this mark -- the compilers use a
    spaced dash to introduce a nom de guerre -- so the hyphen has to be
    attached to the word it broke.
    """
    return bool(above) and bool(_LINE_BREAK_HYPHEN.search(above.rstrip()))


def carries_the_running_number(line: str, layout: Layout) -> bool:
    """Does this line open with the book's own number for the next record?

    Asked only of lines that :func:`opens_an_entry` has already accepted, so
    the number has been shown to stand in front of a name and not in front of
    a date.  What it is for is the compositor's hyphen: that mark says the
    line beneath finishes a word, and normally that settles the matter, but no
    word is ever broken across a book's own running number.  A compositor does
    not hyphenate at the foot of one record and complete the word with "201."
    at the head of the next.

    So where the number is there, the hyphen above was not the compositor's.
    Roster 206_3 wraps "на Златибо-" / "ру." and the scan reads that closing
    full stop as a second hyphen; without this the person numbered 201 is
    swallowed by the person numbered 200.  The number is the book's own
    assertion that a new record starts here, which is a stronger claim than
    anything a stray mark can make against it.
    """
    return (layout.entry_number is not None
            and _past_the_number(line.strip(),
                                 layout.entry_number) is not None)


def the_tolerance_is_carrying_it(line: str, above: str, layout: Layout,
                                 margin: int = 0) -> bool:
    """Is this line at the margin only by the margin's own slack?

    :attr:`Layout.margin_tolerance` exists because a flush line does not always
    come back flush: a character of white gets in, and a line that the
    compositor set hard against the margin is reported one column in.  The
    slack is granted to every line, which means it is also granted to the
    turned-over line the compositor set two columns in and the scanner reported
    at one -- roster 782 prints "Kova\u010di\u010d Rozalija-Rozi, 1926," and then its
    place "Kotrede\u017e \u2014 Zagorje" at a single space, where every other
    continuation on the page stands at two.

    So where the slack is the only thing admitting a line, the line above is
    asked whether it had finished.  A comma says it had not: these entries are
    one sentence apiece -- name, year, place -- and a sentence that has just
    printed a comma is going on.  The test is deliberately confined to lines
    the slack is carrying, because a line standing at the margin proper is
    evidence in its own right and outweighs the punctuation above it; a book
    whose biographies run to paragraphs ends a line with a comma constantly and
    would lose entries wholesale if the comma were read this way everywhere.

    A comma is the only evidence taken, and it is worth saying what was tried
    and refused.  Where the slack carries a line, the line above standing
    further left looks like the same claim made geometrically -- indented
    against its own neighbor is what a turned-over line is -- and it reads the
    unpunctuated roster 825 almost perfectly.  It is wrong all the same, and
    measurably: applied everywhere it merges thirty entries of roster 767,
    twenty-three of 782, nineteen of 137_34.  Those books set entries at the
    margin one after another with nothing between, so an entry the scanner
    pushed a character in is indented against the entry above it in exactly the
    way a continuation is, and the geometry cannot tell them apart.  The comma
    can, which is why the comma is what is asked.  Nor does a page-level
    statistic separate them: the ratio of slack lines to plain continuations is
    0.67 on the page of 825 where the slack lines are continuations and 1.31 on
    the page of 767 where they are entries.
    """
    if not layout.hanging_indent or layout.first_line_indent:
        return False
    leading = len(line) - len(line.lstrip())
    return (margin < leading <= margin + layout.margin_tolerance
            and above.rstrip().endswith(","))


#: An indent past this many columns is not a wandering margin, it is a second
#: column or a centered heading, and letting such a line set the page's margin
#: would move the margin out past every entry on the page.
MARGIN_SEARCH_LIMIT = 30


def page_margin(lines: Sequence[str], layout: Layout) -> int:
    """The column at which this page prints its entries.

    ``lines`` are the page's lines with the furniture already removed, still
    carrying their leading whitespace.  See :attr:`Layout.auto_margin` for why
    the smallest indent among the name-like lines is the right answer, and for
    what a page with none of them gets instead.
    """
    candidates = [len(l) - len(l.lstrip())
                  for l in lines
                  if l.strip() and len(l) - len(l.lstrip()) < MARGIN_SEARCH_LIMIT
                  and reads_as_a_name(l.strip(), layout)]
    return min(candidates) if candidates else 0


#: The narrowest blank channel that can be a gutter between two columns.
#:
#: One blank character is the space between two words, and a page that
#: happened to align a word space down twenty lines would be cut in half at it.
#: Two is what the printers of these volumes actually leave: the narrowest
#: gutter measured over the column-set rosters is three characters of the text
#: layer, and no page in them has an interior channel of two that is not one.
MIN_GUTTER = 2

#: The narrowest channel a page will be cut at rather than not cut at all.
#:
#: A scan does not always give back the gutter the printer left.  Rosters 803
#: and d1pb are set tight, and on twenty-nine pages apiece the text layer
#: reports the gutter as a single character -- which is to say, as a word
#: space, indistinguishable by width from the gap between any two words on the
#: page.  Such a page is not dropped whole.
#:
#: It is read, but only after a two-character gutter has been looked for
#: and not found, and only if the cut it gives passes
#: :func:`the_columns_are_of_a_measure`, which is what makes the reading safe:
#: a word space that happened to align down a column would cut that column in
#: two and leave a page of three unequal parts, and the widths say so before a
#: line is moved.  The measurement that settled it: over rosters 803 and d1pb
#: together the fall-back recovers a hundred and fifty entries, and the share
#: of records carrying two names -- the signature of two people read as one --
#: goes down rather than up, from 5.1 percent to 4.9.  A page that cannot be
#: cut even at one character is still dropped.
NARROW_GUTTER = 1

#: White inside a channel wider than the space between two words.
#:
#: Deliberately not tied to :data:`MIN_GUTTER`.  This one is about what a word
#: space is, which is one character in any book; the other is about what this
#: reader is willing to cut at, which is a judgment and has moved.
_GUTTER_GAP = re.compile(r"\s{2,}")


#: How many lines may stand in a gutter before the page is looked at harder.
#:
#: A page of a column-set roster is not always columns and nothing else: it can
#: carry a heading over the top of both columns, and the ragged right edge of
#: the left-hand column can reach a character into the white.  Both are a line
#: or two, and allowing a line or two is safe on its own terms, because a
#: channel that survives that allowance is still blank on forty lines out of
#: forty-two.  This is where the search for a gutter begins, not where it
#: stops: see :func:`split_columns`.
MAX_LINES_IN_THE_GUTTER = 3

#: What share of a page may stand in its gutter before there is no gutter.
#:
#: Some pages carry more than a heading: roster 811 ends its roster with eleven
#: lines of apology for its incompleteness, set across both columns, which is a
#: quarter of that page, and page 850 of roster 767 is set so tight that the
#: left-hand column reaches into the gutter on five lines out of thirty-nine.
#: A page has to be allowed those or it cannot be cut at all.
#:
#: A third is the point past which the claim stops being about a few lines and
#: starts being about the page: a channel that two lines in three print through
#: is not a gutter that has been obstructed, it is not a gutter.
MAX_OBSTRUCTED_SHARE = 3


#: How much narrower than the widest the narrowest column may be.
#:
#: A third, which is far outside anything a printer does and far outside
#: anything the scans show.  Measured over every column-set roster registered
#: here, the narrowest column of a correctly cut page is never below 0.62 of
#: the widest and is usually above 0.82; the mis-cuts this refuses are all
#: below 0.07.  Nothing whatever falls in between, so the exact figure is not
#: doing any work -- it only has to sit in the gap.
NARROWEST_COLUMN_SHARE = 3


def the_columns_are_of_a_measure(lines: Sequence[str],
                                 channels: Sequence[Tuple[int, int]]) -> bool:
    """Would cutting here give columns, or one column and a sliver?

    A page set in columns is set in columns of about one width: that is what
    setting a page in columns is.  So the widths the cut would produce are
    themselves evidence about the cut, and cheap evidence, because they are
    known before a single line is moved.

    The test is needed because the ragged right edge of the last column is
    full of channels that look like gutters.  One long line overhangs the
    rest, and the white in front of it -- blank on every other line of the
    page, and so blank on the strictest reading there is -- has ink on both
    sides of it and passes every other test :func:`column_channels` makes.
    Roster 803 is set tight enough for that to decide the page: its true
    gutter narrows below the width the reader will cut at on thirty-four
    pages, leaving a two-character notch inside the right margin as the widest
    channel on the page.  Cut there, an eighty-eight character page comes back
    as a column of eighty-five and a column of three, which is to say it comes
    back whole, and every line of it is two people's lines printed end to end.

    Roster d1pb fails the same way and worse.  Nine of its pages are cut into
    thirty-seven, sixty-five and four characters: two of its three columns
    have been read as one, and the reading looks perfectly well-formed until
    the widths are set beside each other.
    """
    measure = max((len(line) for line in lines), default=0)
    edges = ([0] + [start + width for start, width in sorted(channels)]
             + [measure])
    widths = [far - near for near, far in zip(edges, edges[1:])]
    return bool(widths) and min(widths) * NARROWEST_COLUMN_SHARE >= max(widths)


def column_channels(lines: Sequence[str], count: int,
                    crossing: int = 0,
                    narrowest: int = MIN_GUTTER) -> List[Tuple[int, int]]:
    """The widest blank channels down this page, as ``(start, width)`` pairs.

    A gutter is a run of character positions that is blank on every line of the
    page, which is what a printer's gutter is: he leaves a channel of white
    down the page and sets nothing in it.  The ``count - 1`` widest such runs
    are returned, in the order they were found, widest first.

    Blankness is required outright rather than in the great majority, because
    the cut has to fall where no line has ink or it falls through the middle of
    a word.  ``crossing`` relaxes that to allow a stated number of lines to
    print in the channel; it is meant only for finding a channel that a heading
    is standing in the way of, and the caller is expected to take those lines
    out and ask again strictly.  ``narrowest`` is the width below which a
    channel is not offered at all.  See :func:`split_columns` for both.
    """
    if count < 2:
        return []
    width = max((len(l) for l in lines), default=0)
    printers: List[Set[int]] = [set() for _ in range(width)]
    for index, line in enumerate(lines):
        for column, char in enumerate(line):
            if not char.isspace():
                printers[column].add(index)

    runs: List[Tuple[int, int]] = []
    start: Optional[int] = None
    blockers: Set[int] = set()
    for column in range(width + 1):
        # The imaginary column past the right edge closes whatever run is open
        # when the page runs out, so that it is judged like any other.
        here = printers[column] if column < width else {-1}
        if column < width and len(blockers | here) <= crossing:
            if start is None:
                start, blockers = column, set()
            blockers |= here
        else:
            # A run that reaches column 0 is the left margin and a run that
            # reaches the right edge is the right margin: neither is a gutter,
            # because a gutter has a column of text on both sides of it and
            # these have text on one side only.  The right-hand margin has to
            # be said as well as the left, because with any allowance at all
            # the ragged right edge of the last column is the widest channel
            # on the page and would be taken for the gutter every time.
            if (start is not None and start > 0 and column < width
                    and column - start >= narrowest):
                runs.append((start, column - start))
            # The column that ended the run may still open one of its own: what
            # exhausted the allowance was the lines above taken together with
            # this one, and on its own this one may be well inside it.  Roster
            # 811 needs exactly that, its gutter narrowing by a character at a
            # time as the ragged right edge of the left-hand column runs out.
            if column < width and len(here) <= crossing:
                start, blockers = column, set(here)
            else:
                start, blockers = None, set()

    runs.sort(key=lambda r: (-r[1], r[0]))
    return runs[:count - 1]


def column_cuts(lines: Sequence[str], count: int) -> List[int]:
    """The character columns at which this page's text columns begin.

    Each channel found by :func:`column_channels` is reported as the column its
    *far side* starts at, so that a column cut out of the page arrives flush
    against its own margin exactly as the first one does.  That matters to
    every test that reads an indent: cut at the near side instead and the whole
    second column would come away wearing the gutter as a four-space indent,
    and a hanging-indent book would read all of it as continuation.
    """
    return sorted(start + width
                  for start, width in column_channels(lines, count))


def stands_in_the_gutter(line: str,
                         channels: Sequence[Tuple[int, int]]) -> bool:
    """Does this line print inside a channel that would otherwise be blank?

    This is the test for what is keeping a gutter from being found, and it asks
    nothing more than that, so it catches the heading set over both columns
    together with the long line of the left-hand column that reaches a
    character or two into the white.
    """
    return any(line[start:start + width].strip() for start, width in channels)


def crosses_the_measure(line: str, channels: Sequence[Tuple[int, int]]) -> bool:
    """Is this line set to the full width of the page rather than to a column?

    Such a line prints straight through a gutter and out the other side, which
    is the one thing no line of a column can do.  Straight through is the whole
    of the test: a line of the left-hand column can reach into the channel, and
    the right-hand column will be printing on that same line of the page, so
    ink on both sides of the channel and ink inside it are between them no
    evidence at all.  What a full-measure line does that neither column can is
    leave no white in the channel wider than the space between two words.

    A line that reaches into the channel and stops there, and a heading centered
    over the gutter but no wider than it, are both wholly inside the first
    column once the cut is made, and cutting takes nothing away from either.
    Only a line that would be sliced through has to be kept whole.
    """
    for start, width in channels:
        inside = line[start:start + width]
        if (len(inside) == width and not _GUTTER_GAP.search(inside)
                and line[:start].strip() and line[start + width:].strip()):
            return True
    return False


def _cut_around_obstructions(
        body: Sequence[str], count: int, allowance: int,
        narrowest: int = MIN_GUTTER
) -> Optional[Tuple[List[Tuple[int, int]], List[str]]]:
    """Find a gutter that ``allowance`` lines of the page are standing in.

    Returns the channels and the lines set to the full measure, or ``None`` if
    the page does not read as columns under that allowance.  The channels are
    re-measured with every obstructing line taken out, so the cut itself is
    made where nothing at all is printed however loose the search that found
    it.

    A line that prints straight through the channel is read whole only where
    such lines are a block at the head of the page or at its foot, because that
    is where a printer sets a heading and a note and nowhere else.  Where they
    are scattered down the page instead they are not furniture at all: on the
    tightest pages the gutter is two characters wide, and the ragged right edge
    of the left-hand column fills two characters as easily as a full-measure
    line does.  Those are cut with everything else, which is the right answer
    for them and, if the reading were wrong after all, the recoverable one --
    a mis-cut line loses the tail of a place name, where a line wrongly kept
    whole joins two people into one record.
    """
    loose = column_channels(body, count, allowance, narrowest)
    if len(loose) != count - 1:
        return None
    crossing = [i for i, l in enumerate(body) if crosses_the_measure(l, loose)]
    rest = [i for i in range(len(body)) if i not in set(crossing)]
    if not rest:
        return None
    clear = [l for l in body if not stands_in_the_gutter(l, loose)]
    channels = column_channels(clear, count, narrowest=narrowest)
    if len(channels) != count - 1:
        return None
    if not the_columns_are_of_a_measure(body, channels):
        return None
    if rest != list(range(rest[0], rest[-1] + 1)):
        return channels, []
    return channels, [body[i] for i in crossing]


#: How many lines to either side a column's left edge is measured over.
#:
#: Wide enough that a turned-over line always has an entry beginning near it --
#: in these lists an entry is one line or two, so two lines either way reaches
#: two of them -- and no wider, because the width of the window is the distance
#: over which the reading assumes the edge is straight, and on a warped page it
#: is not straight for long.  Measured against roster 811: two either side
#: leaves twelve of the independent extraction's 1,276 entries unmatched, three leaves
#: fifteen, four leaves seventeen and eight leaves twenty-two.  One is too few
#: -- the edge is then measured over three lines and follows the text instead
#: of the page, which leaves sixteen unmatched and invents forty-six.
SKEW_WINDOW = 2


def deskew(lines: Sequence[str]) -> List[str]:
    """Straighten a column whose left edge drifts down the page.

    A page of a book is square and a scan of one is not.  Laid a degree out of
    true on the glass, a page comes back rotated, and because the text layer
    reports a character's position and not the printer's intention, the whole
    of a column leans: roster 811 sets the right-hand column of its page 836
    seven characters further left at the foot than at the head.  Nothing on the
    page has moved relative to anything else on it, but every measurement taken
    from the edge of the sheet -- and the left margin is the one such
    measurement the segmenter makes -- is wrong by a different amount in every
    part of the page.

    So each line is moved left by the smallest indent among the lines beside
    it.  The column's own margin then comes out at zero wherever the scanner
    happened to put it, and the indent the compositor gave a turned-over line
    survives, because it is measured against its neighbors rather than against
    the page.
    """
    indents = [len(l) - len(l.lstrip()) if l.strip() else None for l in lines]
    out: List[str] = []
    for index, line in enumerate(lines):
        near = [i for i in indents[max(0, index - SKEW_WINDOW):
                                   index + SKEW_WINDOW + 1] if i is not None]
        # min(near) can never exceed this line's own indent, because this
        # line's own indent is one of the values it is the minimum of, so no
        # amount of straightening can cut into the text.
        out.append(line[min(near):] if near else line)
    return out


def _channels_of(body: Sequence[str], count: int, narrowest: int
                 ) -> Optional[Tuple[List[Tuple[int, int]], List[str]]]:
    """Read this page as columns whose gutter is at least ``narrowest`` wide.

    The strict reading is tried first -- a channel blank on every line of the
    page -- and the obstruction walk only if that fails.  ``None`` means the
    page does not read as columns at this width; :func:`split_columns` then
    asks again for a narrower one.
    """
    channels = column_channels(body, count, narrowest=narrowest)
    if (len(channels) == count - 1
            and the_columns_are_of_a_measure(body, channels)):
        return channels, []
    # A heading is always allowed, however short the page: on a page of nine
    # lines a third of it is three lines anyway, and on one of five the share
    # would otherwise forbid what the heading rule grants.
    ceiling = max(MAX_LINES_IN_THE_GUTTER, len(body) // MAX_OBSTRUCTED_SHARE)
    for allowance in range(MAX_LINES_IN_THE_GUTTER, ceiling + 1):
        found = _cut_around_obstructions(body, count, allowance, narrowest)
        if found is not None:
            return found
    return None


def split_columns(page: str, count: int) -> Optional[str]:
    """Re-set a column-printed page as one column, in reading order.

    ``None`` is returned where the page cannot be cut at all, and it is a
    different answer from returning the page untouched.  A page of a book the
    layout says is set in columns has nothing on it that is a line of the book:
    every line of it is the left-hand column's line and the right-hand
    column's line printed end to end, and the two belong to different people.
    Handing that back as though it were text makes records that read as one
    life and are two, which is the one failure this stage is not allowed to
    have -- a lost person can be found again in the book, an invented one is a
    claim about somebody who did not exist.  So the caller is told, and drops
    the page.

    The gutter is found on the page itself rather than once for the whole
    volume because it moves: these are scans, the page sits a little
    differently in the machine each time, and over roster 3kp the gutter of the
    text layer wanders between columns 50 and 55 from one page to the next.  A
    single figure for the book would cut several hundred pages in the wrong
    place, and cutting in the wrong place is worse than not cutting, because it
    takes the first word of every right-hand line and gives it to the left.

    A heading standing over both columns closes the gutter under it, and by the
    strict reading such a page has no gutter at all -- roster 811 heads its
    roster ``SEZNAM BORCEV`` and its casualty list ``PADLI``, and those two
    words alone would have left two of its twenty-six pages unread.  So a page
    that yields no gutter is asked again allowing lines to print in it; the
    lines that do, and that go on printing past it, are set to the full
    measure, and with them taken out the page is asked again, strictly.  They
    are then kept whole and read where they stand, ahead of the columns when
    they head the page, which is where the printer put them.

    Past the heading the allowance is spent one line at a time and the first
    reading that holds is taken, rather than granting the whole of it at once
    and taking whatever comes back.  This matters because the widest channel
    and the true gutter are not the same thing: on page 850 of roster 767 five
    lines print in the gutter, and asked to tolerate five the page answers with
    the gutter, but asked to tolerate thirteen it answers with a seven-
    character channel inside the ragged right edge of the left-hand column,
    which is not a gutter and would cut every line of the page in the wrong
    place.  Spending the allowance a line at a time takes the reading that
    needs the least excusing, which is the reading that assumes least about the
    page.

    The whole of that search is made twice, at :data:`MIN_GUTTER` and then at
    :data:`NARROW_GUTTER`, because a scan does not always give back the gutter
    the printer left: rosters 803 and d1pb both have pages whose text layer
    reports it as a single character, which is the width of a word space.  The
    wider reading is taken wherever there is one, so no page that already cut
    is cut differently, and the narrow one only rescues pages that would
    otherwise be dropped.

    A page whose gutter cannot be found even so gives ``None``, and is dropped
    rather than read as one column.  Roster d1pb is what settled that: three
    narrow columns of continuous prose, and forty of its two hundred and
    eighty-eight pages have no channel down them at any width the reader will
    cut at.  Read as one column those pages manufacture people who are two
    halves of two other people.
    """
    lines = [l.rstrip() for l in page.split("\n")]
    body = [l for l in lines if l.strip()]
    found = None
    for narrowest in (MIN_GUTTER, NARROW_GUTTER):
        found = _channels_of(body, count, narrowest)
        if found is not None:
            break
    if found is None:
        return None
    channels, full_measure = found

    channels.sort()
    edges = ([0] + [start + width for start, width in channels]
             + [max((len(l) for l in lines), default=0)])
    out: List[str] = []
    for column in range(count):
        cut: List[str] = []
        for line in lines:
            if line in full_measure:
                # Read once, where it stands, and only in the first column.
                if column == 0:
                    cut.append(line)
            else:
                cut.append(line[edges[column]:edges[column + 1]].rstrip())
        out.extend(deskew(cut))
    return "\n".join(out)


def opens_an_entry(line: str, layout: Layout, margin: int = 0) -> bool:
    """Does this physical line, indentation and all, begin a new person?

    The tests are applied cheapest-first and each one is a claim about the
    printed page; a line has to survive all of them.  ``margin`` is the column
    the page's entries start at, which is 0 unless the layout asked for it to
    be measured.
    """
    if not line.strip():
        return False

    # 1. The left margin.  A continuation is indented; an entry is not --
    # unless the book indents its paragraphs, in which case it is the other way
    # about and the same measurement answers the question with the comparison
    # turned round.
    leading = len(line) - len(line.lstrip())
    if layout.first_line_indent:
        if not (margin + layout.first_line_indent
                <= leading < MARGIN_SEARCH_LIMIT):
            return False
    elif layout.hanging_indent:
        if leading > margin + layout.margin_tolerance:
            return False

    return reads_as_a_name(line.strip(), layout)


def segment(pages: Sequence[str], layout: Layout) -> List[Entry]:
    """Cut a roster's pages into entries.

    ``pages`` is what :func:`acquire.znaci.extract.load_pages` returns: index
    ``i`` is global page ``i + 1``.  Only the pages the layout names are read,
    and the page recorded on each entry is the global one, so an entry's page
    number means the same thing whether or not a range was set.

    The spans are walked in the order the layout states them rather than in
    page order, because for a book that prints two overlapping lists the
    entries of each belong together; ``index`` therefore runs through the first
    list and then through the second.  A roster whose parts are set
    differently states the further readings in
    :attr:`Layout.bound_with`, and those are walked after this one's, in the
    order given, for the same reason and to the same effect.
    """
    read: List[Entry] = []
    for part in (layout,) + layout.bound_with:
        read.extend(_read_one_way(pages, part))
    # Numbered here and not in the reading, because a part does not know how
    # many people were read before it and an index that restarted at each
    # part would not be an index of the roster.
    return [Entry(e.text, e.page, index, e.section)
            for index, e in enumerate(read, 1)]


def _read_one_way(pages: Sequence[str], layout: Layout) -> List[Entry]:
    """Read every span of one layout.  See :func:`segment`."""
    entries: List[Entry] = []
    current: Optional[List[str]] = None
    current_page = 0

    for label, first_page, last_page in layout.spans(len(pages)):
        for page in range(first_page, min(last_page, len(pages)) + 1):
            if page in layout.skip_pages:
                # A skipped page does not close the entry open across it: a
                # plate is bound into the middle of a sentence as readily as
                # between two people, and the roster resumes on the far side.
                continue

            # Furniture is dropped before anything else looks at the page, and
            # dropped outright rather than skipped over: a folio that is merely
            # "not an entry start" gets appended to whatever entry happens to
            # be open, which is how a page number ends up inside a person's
            # birthplace.  Removing it first also keeps it out of the margin
            # measurement, where a right-aligned folio would otherwise be a
            # line of text starting at column 60.
            # The columns are cut apart first of all, because until they are
            # the page's lines are not the book's lines and every test below
            # would be asked about a line that halves of two entries share.
            text = pages[page - 1]
            if layout.columns > 1:
                cut = split_columns(text, layout.columns)
                if cut is None:
                    # Dropped in the same way a skipped page is dropped, and
                    # for the same reason: whatever entry is open ran on to
                    # the next page as well as this one, and closing it here
                    # would break a person in half to no purpose.
                    continue
                text = cut

            # Each kept line is remembered with whether white space stood above
            # it, because in a book that separates its people that way the
            # blank line is evidence and dropping it silently would throw the
            # evidence away.  See :attr:`Layout.blank_line_between`.  The page
            # opens as though a blank line had just been read: the page break
            # is a break in the setting.
            kept_lines = []
            after_blank = []
            blank_above = True
            for raw in text.split("\n"):
                if not raw.strip():
                    blank_above = True
                    continue
                if any(f.search(raw) for f in layout.furniture):
                    # Furniture is not the book's own setting, so a folio
                    # standing between two lines neither makes a break nor
                    # closes one: the flag is left exactly as it was.
                    continue
                # Before the collapse, so that this rule always sees the line
                # as the page gave it.  The two read the same white space and
                # their claims are disjoint by construction -- one lone letter
                # against a run of two or more -- but the collapse rewrites the
                # line, and a rule that must know where the head of the line is
                # is better run on the line nothing has rewritten yet.
                if layout.split_first_letter:
                    raw = rejoin_split_first_letter(raw)
                if layout.spaced_capitals:
                    raw = collapse_letterspacing(raw)
                # After the collapse and not before it: a name the scan gave
                # as "Ž I V I ĆMileMILAN" has both faults at once, and the
                # separation can only see the second once the first is undone.
                if layout.fused_names:
                    raw = separate_fused_names(raw)
                # A line is offered to the head collapse only where a
                # spaced-out run at its head could be a surname at all: at the
                # left margin, or -- in a numbered book, whose entries are
                # indented and whose continuations are not -- after the book's
                # own running number.
                if layout.entry_number is not None or not raw[:1].isspace():
                    raw = collapse_spaced_capitals(raw, layout.entry_number)
                kept_lines.append(raw)
                after_blank.append(blank_above)
                blank_above = False

            margin = page_margin(kept_lines, layout) if layout.auto_margin else 0

            for raw, blank_before in zip(kept_lines, after_blank):
                if any(s.search(raw) for s in layout.page_stop_lines):
                    if current is not None:
                        entries.append(Entry("\n".join(current), current_page,
                                             len(entries) + 1, label))
                    current = None
                    break
                if any(s.search(raw) for s in layout.stop_lines):
                    if current is not None:
                        entries.append(Entry("\n".join(current), current_page,
                                             len(entries) + 1, label))
                    current = None
                elif (opens_an_entry(raw, layout, margin)
                      and (blank_before or not layout.blank_line_between)
                      and not (current is not None
                               and (continues_the_line_above(
                                   raw.strip(), current[-1], layout)
                                    or (finishes_a_broken_word(current[-1])
                                        and not carries_the_running_number(
                                            raw, layout))
                                    or the_tolerance_is_carrying_it(
                                        raw, current[-1], layout, margin)))):
                    if current is not None:
                        entries.append(Entry("\n".join(current), current_page,
                                             len(entries) + 1, label))
                    current = [raw.strip()]
                    current_page = page
                elif current is not None:
                    current.append(raw)
                # A line before the first entry start, or after a stop line, is
                # heading wrap or prose: there is no entry for it to belong to
                # and it is dropped.

        # A section is a list in its own right and does not run on into the
        # next one, however the last entry of it happens to end.
        if current is not None:
            entries.append(Entry("\n".join(current), current_page,
                                 len(entries) + 1, label))
            current = None

    kept: List[Entry] = []
    for e in entries:
        # Tested on the block before it is assembled, because assembling it is
        # what destroys the evidence: a heading and a person both come out of
        # `_assemble` as one line of text.
        if layout.needs_body and "\n" not in e.text:
            continue
        text = clean_entry(_assemble(e.text))
        if len(text) < layout.min_chars:
            continue
        # Renumbered after the drop so that the indices of what survives are
        # contiguous; an index with holes in it invites the reader to go
        # looking for the missing person.
        kept.append(Entry(text, e.page, len(kept) + 1, e.section))
    return kept


def _assemble(block: str) -> str:
    """Join an entry's physical lines, de-hyphenating across the breaks."""
    lines = block.split("\n")
    out = lines[0].strip()
    for line in lines[1:]:
        out = _join(out, line)
    return out
