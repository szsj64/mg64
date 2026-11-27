# -*- coding: utf-8 -*-
"""Part of :mod:`linkkit.tables`, which documents it and
re-exports every name defined here.  Split out of that module verbatim on
2026-09-29 (refactor phase 2); read its docstring first.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import median
from typing import Dict, List, Optional, Sequence, Tuple

from . import campplace, ocr
from .schema import Person

try:
    from .scnorm import genitive_to_nominative
except Exception:                                        # pragma: no cover
    def genitive_to_nominative(x):
        return x
from linkkit.tables_cells import (  # noqa: F401
    _ROMAN_STRICT,
)


# ---------------------------------------------------------------- names

_INITIAL = re.compile(r"^([A-Z\u010c\u0106\u017d\u0160\u0110])\.?$")

#: The same letter, but only where the printer set the abbreviating stop.
#:
#: :data:`_INITIAL` makes the stop optional because by the time it is consulted
#: the stop may already have been stripped.  :func:`opens_with_fathers_initial`
#: cannot afford that latitude: it reads the *first* token of a cell, and a
#: lone capital in that position is also what a bad scan leaves when it breaks
#: a name apart, and what volume I's Br. 48 prints when it redacts one
#: ("V . . . Fritz").  Neither of those carries a stop against the letter.
_INITIAL_STOP = re.compile(r"^[A-Z\u010c\u0106\u017d\u0160\u0110]\.$")

_PAREN = re.compile(r"\(([^)]*)\)")

#: The academic and professional titles the compositor sets inside a name cell.
#:
#: A closed vocabulary of six abbreviations -- doctor, engineer (in both the
#: Croatian and the Serbian spelling), magistar, professor, diplomirani -- and
#: it is closed because it is what these three volumes' printers used.  Each is
#: an abbreviation, so it carries a full stop; the stop is optional here because
#: :mod:`listparse` strips punctuation before it tests a token.
#:
#: A title is not a name and must not occupy a name field, but it sits exactly
#: where the splitter's shape rules expect one.  "Dr. Schreiber Israel" put *Dr.*
#: in the surname and pushed the surname into the patronymic; "Bauman Ing.
#: Miroslav" left the surname right and invented a father called *Ing.*; and in
#: volume II's Br. 356 a line whose surname was printed as a repeat mark,
#: "195. \u201e Ing. Ignjat, Ljudevita", counted *Ing.* as a printed name token,
#: so the repeat mark was never resolved and *Ing.* became the surname of that
#: row and of the five rows that inherited from it.
#:
#: The rule is about the printed page: the compositor's decision to set a title
#: is not a property of the scan, and a cleaner OCR of these pages reads the
#: same six words.
TITLE = re.compile(r"^(?:dr|ing|in\u017e|mr|prof|dipl)\.?$", re.I)

# A patronymic is a personal name: one capitalized, digit-free word, or two of
# them.  The test is needed because the two rules that feed ``father_name`` --
# "everything after the comma" and "everything between the surname and the
# given name" -- are right for a roster and disastrous for the lists that run
# their entries as sentences.  Left unchecked they filed "iz Adaševaca, u
# Jasenovcu", "bio u Kamničkom partizanskom odredu", "isto" and "domaćica" as
# fathers' names: 1,659 of 6,560 values, a field a linkage model would learn
# from.  What fails the test is dropped and flagged, never guessed at; the line
# as printed is still in ``row_raw``.
#
# The alphabet is every letter and not a listed one.  It was once ASCII plus
# the five Croatian letters, which is the alphabet of the Serbo-Croatian names
# and of nothing else these volumes print.  They also print the German-Jewish
# names of Zagreb and Osijek -- L\u00f6wy, F\u00fcrst, K\u00f6nig, M\u00fcller, B\u00fcchler,
# Eisenst\u00e4dter -- and every one of those failed a test that means "could be a
# name": 81 surnames and 54 given names, concentrated in volume I's Br. 48 and
# volume III's Prilog 3.  The consequences were not cosmetic, because this test
# gates four separate decisions: a German patronymic was dropped as not a name,
# a German surname standing last in a cell was peeled off as a trailing token,
# and both rules that count the printed parts of a name undercounted them.
#
# Being an uppercase letter is a separate question from being a letter, and
# Python's :mod:`re` cannot ask the first, so :func:`is_name_token` asks it.
# The capital is load-bearing: it is what keeps out the lowercase residue a
# scanned repeat mark leaves ("li", "it", "ji", "yt", "n") and the common nouns
# a prose list bleeds into the name column ("godine", "u\u010diteljica", "\u0161egrt").
_NAME_TOKEN = re.compile(r"^[^\W\d_](?:[^\W\d_]|['\u2019\-])*\.?$", re.U)


def is_name_token(token: str) -> bool:
    """Could this word be one word of a personal name, as printed?"""
    return bool(_NAME_TOKEN.match(token)) and token[:1].isupper()


#: Marks that stand at the edge of a printed name and are not part of it.
#:
#: Most of them are the *edition's own apparatus*.  Mileti\u0107 sets square
#: brackets round a reading he supplied or could not confirm -- volume III's Br.
#: 113 prints "[Eckhardt Aleksander 3884]", "[Rajković] Stanislav", "[Vrban]
#: Tomo" and, three lines from the last of those, "[ne\u010ditko]" for a name he
#: could not make out at all -- and a question mark for the same doubt in
#: prose-set lists, as Br. 156's "Brana Pavi\u0107?".  The rest are what a scan
#: leaves against a word: a guillemet, a bullet, a stray semicolon, a period
#: the serial's full stop drifted onto the following name.
#:
#: Either way the mark is not a letter of anybody's name, and leaving it on
#: costs a linkage the whole record: blocking is on the surname, so "[Rajković]"
#: and "Rajković" are two different people to every comparison in the pipeline.
#: 13 records across eight documents and all three volumes carry one.
#:
#: Only the *edges* of a token are read, and only where a letter survives, so
#: this repairs nothing and invents nothing -- "Gogi<5" and "Tra<m\u0161ek" have the
#: mark inside the word and are left exactly as scanned.
#:
#: The period is in neither class, at either end, and that exclusion is
#: load-bearing rather than an oversight.  Volume I's Br. 48 prints "Ast...",
#: "Rosenz...", "G . . .baum Franjo" and "G.. .wald Maks", where the *source*
#: withheld the middle or the end of a surname; stripping those dots would turn
#: a redaction into a complete name the page never printed, and because the
#: scan breaks the ellipsis across tokens at no fixed place it is a leading dot
#: as often as a trailing one.  Nothing in the shape of a token separates that
#: from the serial's full stop welded onto the name after it -- Br. 277's
#: ".Danilovi\u0107" -- so the one is left alone in order not to touch the other.
#: A hyphen and an apostrophe are in neither class for the ordinary reason,
#: being how "Kova\u010d-Horvat" and "D'Angelo" are set.
#:
#: An asterisk, a bullet and the low quotation mark are out of both classes for
#: a different reason.  They cannot be part of a name either, but in these
#: volumes they are what a scanned *ditto* leaves behind -- Br. 188's repeat
#: column comes through as "\u201e", "\u00bb", "\u2022t" and "i*" down the same page -- and
#: the ditto is read before this runs, by rules that recognize the mark.
#: Taking the mark off would turn a visible artifact into "t" and "i", which
#: read as name fragments and are no more use to a linkage than the artifact
#: was.  Nothing is gained and the evidence of what the scan did is lost.
#: (The guillemets are in the classes because they also occur welded to a
#: genuine name -- "Bui\u0107\u00ab", "Markov\u00bb" -- where a letter survives; a guillemet
#: standing alone as a ditto strips to nothing and so is returned untouched.)
_APPARATUS_OPEN = re.compile(r"^[\[\](){}<>?!\u00ab\u00bb;:]+")
_APPARATUS_CLOSE = re.compile(r"[\[\](){}<>?!\u00ab\u00bb;:]+$")


def strip_apparatus(token: str) -> str:
    """Take the edition's marks off the edge of one printed name token.

    Returns the token unchanged if stripping would leave nothing with a letter
    in it, because a token that is *nothing but* a mark is a ditto or a column
    rule that the rules downstream already know how to refuse, and silently
    deleting it would hide it from them.
    """
    out = _APPARATUS_CLOSE.sub("", _APPARATUS_OPEN.sub("", token))
    return out if any(c.isalpha() for c in out) else token


#: What the compositor set between a name and a note about the person: an em
#: dash, an en dash, or a hyphen with space around it.  A hyphen with no space
#: is left alone, because that is how a double-barreled surname is printed
#: ("Kova\u010d-Horvat") and it is inside a single word rather than between two.
_DASH_TAIL = re.compile(r"(?:[\u2014\u2013]|(?<=\s)-(?=\s))\s*(.+)$")


def is_patronymic(text: Optional[str]) -> bool:
    """Could this be the father's name these lists set after the name proper?

    The shape is one or two capitalized words, which is what a given name in
    the genitive looks like.  A camp is refused, because the same position
    after the comma is also where several of these lists put the place the
    person was sent to: "Mile \u0160imi\u0107, Jasenovac", "68. Nevenka Jurkovi\u0107,
    St. Gradi\u0161ka".  Nothing in the *shape* of those lines distinguishes them
    from "Almuli Albert, Morica", so the only thing that can tell them apart
    is knowing that Jasenovac is a camp and Morica is a man -- and the camp is
    the half of that the edition names often enough to be worth a vocabulary.

    Leaving it in was not merely untidy.  ``father_name`` is carried into the
    linkage, and a place read as a name is then *inflected* as one:
    "Gradi\u0161ka" came back through the Serbo-Croatian normalizer as
    ``father_name_nom='Gradi\u0161ko'``, a word that does not exist in the language
    and is not printed on any page.  Two of the four records are Mato and
    Nevenka Jurkovi\u0107, who appear in volume II's Br. 293 and again in volume
    III's Br. 156; the fabricated patronymics differed between the two
    printings and so put a disagreement between two records of one person.

    Nothing is lost by refusing it.  Where the edition states the camp it is
    read from the document's own title into ``camps_named`` -- Br. 156 already
    carries "Stara Gradi\u0161ka; Jasenovac" on both of those rows -- so the comma
    tail is a second, worse copy of a field the parser already fills properly.

    :func:`campplace.names_a_camp_in_a_camp_document` is the corpus's camp
    vocabulary as a camp document reads it (a bare "Gradiška" is the camp
    there), kept in the same module as the register's reading so the two
    cannot drift apart.  It already knows that Nova Gradi\u0161ka and Bosanska
    Gradi\u0161ka are different towns, and it folds diacritics and case endings, so
    this reads the *word* and not the scan of it: a re-OCR of the same line
    still says Jasenovac.
    """
    toks = (text or "").split()
    if not toks or len(toks) > 2 or not all(is_name_token(t) for t in toks):
        return False
    return not campplace.names_a_camp_in_a_camp_document(text)


def printed_name_tokens(raw: str) -> int:
    """How many parts of the *name proper* a name cell prints.

    The question this answers is whether a cell is short of a surname, which is
    what decides whether a ditto beside it stands for one.  Only the tokens
    :func:`split_name` would read as a surname or a given name are counted, so
    the three things that ride along with a name are discounted first: the
    patronymic, which these lists set after a comma or in brackets, a father's
    initial, which is not a name in its own right, and a printed title, which
    is not one either.  ``Almuli Albert, Morica`` and ``Albert, Morica``
    differ by exactly the surname, and have to be counted differently;
    ``Ethem``, ``M. Santo`` and ``Ing. Ignjat`` do not print a surname and have
    to be counted the same.
    """
    stem = _PAREN.sub(" ", raw or "").partition(",")[0]
    return sum(1 for t in stem.split()
               if is_name_token(t) and not _INITIAL.match(t)
               and not TITLE.match(t))


def opens_with_fathers_initial(raw: str) -> bool:
    """Does this name cell begin where the father's initial begins?

    A surname is never abbreviated in these lists, so a cell that opens with a
    father's initial is a cell in which no surname was printed -- which is the
    same statement a repeat mark makes, made by leaving the column empty
    instead.  Volume III's Br. 158 makes the point on one page: it sets
    ``1. Abeles S. Albert``, then ``2.  A. Benjamin`` with nothing at all in
    the surname column, then ``3. " B. David`` with the mark.  Rows 2 and 3 say
    the same thing about the same man's surname; only row 3 was being read.

    Reading the empty column as printed matter put the initial in the surname
    -- the blocking field -- and, worse, made it the surname the rows beneath
    then inherited, so one unmarked repeat carried a letter down a whole run.

    The rule is about what a printer does and not about what a scanner
    produces, so it holds under a better OCR of the same pages: the mark that
    these lists lose is exactly the mark this rule does not need.  What it does
    need is the abbreviating stop (:data:`_INITIAL_STOP`) and a real name after
    it, which is what keeps a broken scan of ``Cvijetko`` and Br. 48's redacted
    ``V . . . Fritz`` out -- in neither is the capital an abbreviation.
    """
    toks = _PAREN.sub(" ", raw or "").partition(",")[0].split()
    return (len(toks) >= 2 and bool(_INITIAL_STOP.match(toks[0]))
            and is_name_token(toks[1])
            and not _INITIAL.match(toks[1]))


def split_name(raw: str, has_surname: bool = True,
               women_only: bool = False) -> Dict[str, Optional[str]]:
    """Split a name cell into surname / given / patronymic.

    Five conventions occur in these volumes:

      "Kohen Moric, Jakoba"     surname given, patronymic-in-genitive
      "Nikoli\u0107 Jove Stevo"      surname patronymic-in-genitive given
      "Abramović Marija Lav"    surname given patronymic-in-nominative
      "Abeles B. David"         surname father-initial given
      "Bili\u0107 Ivan (Marka)"      patronymic in parentheses

    The genitive patronymic is what disambiguates the first two: Serbo-Croatian
    genitives of masculine given names end in -a or -e, so a middle token in
    that shape is the father's name, not part of the given name.  Where the
    shape is ambiguous the token is left in ``given_name`` and the row is
    flagged rather than guessed.

    The third is the second read backward, and no test on the *shape* of the
    tokens can tell the two apart, because a feminine given name in the
    nominative has the ending a masculine one has in the genitive: Marija, Hava,
    Ru\u017eice and Ai\u0161e are indistinguishable from Jove, Petra and Mate.  What
    separates them is the document.  ``women_only`` is the editor's own printed
    statement that this roster is of women (:func:`is_women_only_list`), and in
    such a roster the middle token is the woman and the last token her father:
    "Abramovi\u0107 Marija Lav" is Marija Abramovi\u0107, daughter of Lav.  Read by the genitive
    rule it came out as a *man* called Lav Abramovi\u0107 with a father named Marije --
    a de-inflection of Marija, which is to say a patronymic that is in no
    language and on no page.  Two documents are printed this way, volume II's
    Br. 351 and volume III's Br. 146, and between them they were inverting 120
    women's names in the two fields the linkage reads first.

    Miletić's own commoner practice is to set the father off with a comma, and
    where he does the comma decides and neither rule is consulted: volume II's
    Br. 329 prints "Beli\u0107 Anka, Maks" and volume III's Br. 147 "Ba\u0161i\u0107
    Dragica, Adolf" in the same women's rosters, correctly, and always did.
    ``women_only`` is therefore asked only of a three-token cell that has no
    comma in it -- the one place the page leaves the question open.

    ``has_surname=False`` is for rows whose surname was printed as a ditto mark
    repeating the line above; the caller supplies the inherited surname and the
    remaining tokens are read as given name (and patronymic).

    Whatever ends up in ``father_name`` is finally held to ``is_patronymic``:
    the rules that fill it are shape rules, and in the lists that run their
    entries as sentences the shape is the same but the content is not a name.

    The name proper is held to :func:`_prints_a_capital` for the same reason.
    """
    out = _split_name(raw, has_surname, women_only)
    if out["father_name"] is not None and not is_patronymic(out["father_name"]):
        out["father_name"] = None
        out["flags"].append("patronymic_not_a_name")
    if has_surname and not _prints_a_capital(out):
        out["surname"] = out["given_name"] = None
        out["flags"].append("name_not_capitalized")
    return out


def _prints_a_capital(out: Dict[str, Optional[str]]) -> bool:
    """Did the cell print a capital letter anywhere in the name it yielded?

    The peel in :func:`_split_name` runs ``while len(parts) > 2``, so it stops
    with two tokens in hand and never asks whether *those* two could be a name.
    That is right for a name cell, where the last two tokens are the name; it
    is wrong for a line of prose that reached the row builder by some other
    route, because there the peel simply stops one clause short and hands out
    whatever two words it stopped on.

    A printed name carries a capital.  Every one of these lists sets its names
    that way -- in capitals throughout, in small capitals, or ordinarily with
    an initial capital -- and no convention in any of the three volumes prints
    a person's name entirely in lower case.  So a name none of whose surviving
    tokens is capitalized is not a name, and is refused rather than exported;
    the printed line is still in ``row_raw``.

    Both parts have to fail before anything is refused, and that is the whole
    of the difference between this and a rule that would do real damage.  Some
    fifty rows in the corpus print one capitalized part against one lower-case
    one -- ``n Jela`` and ``ladov Momčilo``, where a mangled repeat mark stands
    where the surname was; ``Kaj on`` and ``B erscher``, where the scan broke a
    surname in two; ``učiteljica Dobrila`` and ``šegrt Stanko``, where a trade
    column spilled left.  Those are four unrelated defects, they were examined
    together and declined in 2026-08 because no rule separates them without a
    per-document vocabulary, and half of them are people whose record is right
    but for the one field.  Refusing a half-lower-case name would throw all of
    them away to cure the thirteen rows that print no capital at all.

    Thirteen is what it does cure, and not one of the thirteen is a person:
    five continuation lines of prilog 14's numbered prose list, whose leading
    year is read as the running number and whose remaining words are
    *godine i streljana* -- "in the year, and shot"; three rows of volume I's
    Br. 188 for children the list counts but does not name (*jedno dete bez
    imena*, "one child without a name"); and five prose fragments and form
    fields -- *na erar. zemlj.*, *kuća od drveta*, *uhapšena u veljači)*.

    It is asked only of a cell that was meant to print the whole name, which
    is what ``has_surname`` says.  Where the surname was printed as a repeat
    mark the caller supplies it from the line above, this function never sees
    it, and the capital that would answer the question is in the part that is
    missing.  Two rows show what asking anyway would cost: volume II's Br. 356
    line 1106 dittoes *Jovanović* and prints the given name as ``2ivko``, the
    scan's reading of Živko with the caron folded into a 2, and volume III's
    prilog 16 line 152 dittoes *Šibalić* over a ``yučičević``.  Both are
    people, both would have been refused, and neither is what this rule is
    about.

    Being a test on the shape of a printed name, it fires less often as the
    scan improves and never differently.
    """
    parts = [p for p in (out["surname"], out["given_name"]) if p]
    return not parts or any(c.isupper() for p in parts for c in p)


def _split_name(raw: str, has_surname: bool,
                women_only: bool = False) -> Dict[str, Optional[str]]:
    out = {"surname": None, "given_name": None, "father_name": None,
           "father_initial": None, "flags": []}
    if not raw:
        return out
    # `restore_z_caron` runs first, and before the token assignments below,
    # because what it repairs is a token that is not a name *yet*: the scan
    # reads the crossbar of \u017d into the bowl of a 2, and a token with a digit
    # in it fails every name test there is, so \u017dUTI\u0106 and BURUD\u017dIJA were being
    # refused as surnames -- the one field a record cannot be linked without.
    #
    # The repair is flagged whenever it fires, and the flag is not a formality.
    # It is the one transformation in this function that puts a character into
    # the record which is not on the page: everything else here moves printed
    # tokens between fields or drops them.  `analysis.validate_parse` looks for
    # each exported value in the scanned line, and "\u017dUTI\u0106" is not there --
    # "2uti\u0107" is.  Unflagged, four perfectly well understood repairs would have
    # been counted as values the parse could not account for, which is the
    # column that is supposed to hold only the things nobody can explain.
    repaired = ocr.restore_z_caron(raw)
    if repaired != raw:
        out["flags"].append("name_z_caron_restored")
    s = ocr.squeeze(ocr.split_fused(repaired))

    m = _PAREN.search(s)
    if m:
        out["father_name"] = m.group(1).strip() or None
        s = _PAREN.sub(" ", s).strip()

    s = s.strip(" .,;")
    if not s:
        return out

    # "Given SURNAME -- Camp".  The dash is a boundary the way the comma below
    # is one, but it is not always the *end* of the name: volume I's Br. 7 sets
    # "Saboli\u0107 -- Markovi\u0107 Dragutin" and Br. 188 "Matijevi\u0107 -- Dujmovi\u0107
    # Milutin", where it joins two surnames of one man and the name goes on
    # after it.  Cutting at every dash would throw those given names away.
    #
    # So the cut is made only where what follows the dash is a camp, which is
    # the one tail this corpus proves is not part of a name: three rows of
    # volume II's Br. 293 read "Slavko MATULIC -- Jasenovac", and because the
    # dash was not a boundary at all the cell was read as three name tokens,
    # the first taken as the surname and the *last* as the given name -- so
    # MATULIC was dropped on the floor and the record went out as a man named
    # Slavko Jasenovac, with the camp standing in the field the linkage blocks
    # on.  Cutting there restores the surname and loses nothing: the camp is
    # still in ``row_raw``, and where the edition states it as a fact about the
    # person it is read from the document's own title into ``camps_named``.
    #
    # This is the rule :func:`is_patronymic` applies to the comma tail, at the
    # other position a camp is printed, and it asks the same shared vocabulary.
    m = _DASH_TAIL.search(s)
    if m and campplace.names_a_camp_in_a_camp_document(m.group(1)):
        s = s[:m.start()].strip(" .,;-")
        out["flags"].append("camp_after_the_name")
        if not s:
            return out

    # "Surname Given, Patronymic"
    if "," in s:
        head, _, tail = s.partition(",")
        tail = tail.strip(" .")
        if tail and out["father_name"] is None:
            out["father_name"] = tail or None
        s = head.strip()

    parts = [p for p in s.split() if p]
    if not parts:
        return out

    # A printed title occupies a slot the rules below read as a name, wherever
    # the compositor set it: in front of the surname, or between the surname
    # and the given name.  It is dropped rather than assigned, and the row says
    # so; the line as printed is still in ``row_raw``.  A cell that is nothing
    # but a title keeps it, because dropping it would leave no name at all and
    # an empty record is a worse reading of the page than a flagged one.
    kept = [p for p in parts if not TITLE.match(p)]
    if kept and len(kept) < len(parts):
        parts = kept
        out["flags"].append("name_title_dropped")

    # A name cell routinely absorbs whatever the printer set after the name:
    # the year and trade in "Begovi\u0107 Muhamed 1924. kom.", the dependants in
    # "\u0160abi\u0107 Sida sa djecom", a syllable the OCR broke off in "Kabiljo Maj er".
    # That matters because the rule below reads the *last* token as the given
    # name -- the commonest three-token form is "Surname Patronymic Given" --
    # so every one of those was exported as somebody's given name.  Tokens that
    # cannot be a personal name at all are therefore peeled off the end first.
    # Peeling stops at two tokens, so a surname and a given name always remain,
    # and what was peeled is still in ``row_raw``.
    #
    # The camp clause is there because :func:`is_name_token` says yes to
    # "Jasenovac": it is a perfectly well-formed word, and the test it applies
    # is about the shape of a token, not about what the token means.  So the
    # peel stopped dead at the camp and handed it to the rule below as the
    # given name -- volume III's prilog 14 sets a place column hard against the
    # name column and the two run together, giving "Milanski S. Kata VIII
    # Jasenovac", from which nine people went out with the camp standing in the
    # field the linkage blocks on.  One more, in volume II's Br. 319, came out
    # of "Gradi\u0161ki"; eleven rows corpus-wide had a camp in a name field, and the
    # eleventh is a locality heading read as a whole person, which is a
    # different defect and is not addressed here.
    #
    # What this claims is only that the camp comes out of the name, and on Br.
    # 319 that is all it does: the row is a column spill end to end, and the
    # token left standing after the peel is "N." -- not a name either, but no
    # longer a camp asserted of a person.  The test is per token, so the second
    # word of a two-word place is what matches and the first can survive; no
    # corpus row is in that position, and widening the test to the pair would
    # not help the ones that are, because it is exactly the bare "Gradi\u0161ka" the
    # vocabulary recognizes.
    #
    # This is not a new vocabulary and not a rule about prilog 14.  Two lines up
    # `_DASH_TAIL` already refuses a camp in the dash tail and
    # :func:`is_patronymic` already refuses one in the comma tail, both by
    # asking :func:`campplace.names_a_camp_in_a_camp_document`; the peel was the one position out
    # of the three that did not ask.  Making it ask is what closes the
    # inconsistency, and because all three go to the same shared vocabulary --
    # which reads the word, folding diacritics and case endings, and knows Nova
    # and Bosanska Gradi\u0161ka are other towns -- they cannot drift apart, and a
    # re-OCR of the same line is still answered the same way.
    #
    # The Roman numeral is refused for the same reason and cannot be left for
    # later, because taking the camp off without it makes the reading worse
    # rather than better.  Prilog 14's spill sets the month between the name and
    # the camp, so once "Jasenovac" is peeled the peel stops at "VIII", which
    # then goes out as the given name and pushes the real given name into
    # ``father_name`` -- and a patronymic is de-inflected on the way to
    # ``father_name_nom``, which turned Lela, Divna, Katica and Ljubica into
    # "Lel", "Divn", "Katic" and "Ljubic": words that are in no language and on
    # no page.  Fabricating four patronymics to un-fabricate nine camps is not a
    # trade this parser is allowed to make, so the two clauses go in together
    # and the cell reads out whole -- "Milanski S. Kata" is a surname, an
    # initial and a given name, which is a form the rules below already know.
    #
    # `_ROMAN_STRICT` rather than :func:`ocr.roman_to_int`, and the difference
    # is set out where the pattern is defined: the lenient reading is right for
    # a cell already known to hold a date and wrong for a name token, where it
    # would peel the given names Vili and Cvi.  The refusal itself is not new
    # either -- :func:`listparse._set_in_capitals` already declines to read a
    # Roman numeral as a name, and for exactly this cause, a spilled column
    # leaving "IX" and "VII" in a name field.
    #
    # Corpus-wide the numeral clause reaches five documents and not one of them
    # is prilog 14: volume I's Br. 48 gives back Avram and \u0110uro from under an
    # "IX", Br. 139 an abbreviation from under a "VII", volume II's Br. 319
    # Ignjac from under a "XII", and volume III's Br. 70 loses a patronymic
    # printed as "II", which is a Roman numeral telling two men of the same name
    # apart and never was a father.  Br. 70 also loses a row: "Stanje 30. VI.
    # 1942." is the dateline of the roster, and with the numeral gone what is
    # left of it fails the test for a person and is refused instead of being
    # exported as a man surnamed Stanje.  That is the one record the corpus
    # count drops by here, and it is a rejection and not a loss.
    trailing = []
    while len(parts) > 2 and (not is_name_token(parts[-1])
                              or campplace.names_a_camp_in_a_camp_document(parts[-1])
                              or (len(parts[-1]) > 1
                                  and _ROMAN_STRICT.match(parts[-1]))):
        trailing.append(parts.pop())
    if trailing:
        out["flags"].append("name_trailing_tokens")

    # The edition's marks come off here and not earlier, and the order is the
    # whole of the rule.  Until this point a bracket is *evidence*: it is how
    # Mileti\u0107 says that what it encloses is not simply a name he read off the
    # document, and the peel above is entitled to see it.  Volume III's Br. 248
    # sets "113. Erdeljac Lucija [Tuzla?]", where the brackets are round a
    # queried *place* in the trailing position this list uses for one; taking
    # them off first turns "[Tuzla?]" into "Tuzla", which passes
    # :func:`is_name_token`, survives the peel, and is then read as the given
    # name of a woman whose actual given name is filed as her father's.  So the
    # marks are read by every test that can use them and stripped only once
    # the tokens have been assigned to name or not-name.
    #
    # `_PAREN` above is the same principle at the other end: it reads a
    # *matched* pair as the father's name, so what is left for this to find are
    # the unmatched ones -- "(Fried Adolf", where the edition opened a bracket
    # the column width closed on the next line -- and the pairs that are round
    # the whole name rather than round a patronymic, "[Kramar Josip]".
    #
    # See :func:`strip_apparatus` for what is taken and what is left alone.
    # Compared token by token rather than as two strings, because `_PAREN.sub`
    # earlier leaves the run of spaces the patronymic used to occupy: a
    # whole-string comparison would report that "Babi\u0107 (Ivan) Petar" had had
    # apparatus taken off it, when what changed was the spacing.
    cleaned = [strip_apparatus(t) for t in parts]
    if cleaned != parts:
        out["flags"].append("name_apparatus_stripped")
        parts = cleaned

    if not has_surname:
        # The caller only clears ``has_surname`` for a cell that prints at most
        # one token of the name proper (:func:`printed_name_tokens`), so the
        # given name is the *first* token here and not the last -- the opposite
        # of the rule below, where a surname occupies that position.
        #
        # The exception is the father's initial, which does not count as a
        # printed name token and so can sit in front of the given name in a
        # cell that still qualifies: "M. Santo" under a dittoed surname.  Read
        # naively that files "M." as somebody's given name and the actual given
        # name as their father's.  267 of the 1,424 records carrying
        # ``surname_inherited`` were being read that way.
        #
        # The next token must itself look like a name before the first is taken
        # for an initial, because a single leading capital is also what OCR
        # leaves when it breaks a name apart -- "C vi jetko" for "Cvijetko",
        # three records here.  Those keep the old reading, which is no worse.
        if (len(parts) >= 2 and _INITIAL.match(parts[0])
                and is_name_token(parts[1])):
            out["father_initial"] = parts[0].rstrip(".")
            out["given_name"] = parts[1]
            rest = parts[2:]
        else:
            out["given_name"] = parts[0]
            rest = parts[1:]
        if rest and out["father_name"] is None:
            out["father_name"] = " ".join(rest)
        elif rest:
            out["flags"].append("name_extra_tokens")
        return out

    if len(parts) == 1:
        out["surname"] = parts[0]
        out["flags"].append("name_single_token")
        return out

    if len(parts) == 2:
        out["surname"], out["given_name"] = parts
        return out

    # three or more tokens: look for an initial or a genitive patronymic
    mid = parts[1:-1]
    if len(parts) == 3 and _INITIAL.match(parts[1]):
        out["surname"], out["given_name"] = parts[0], parts[2]
        out["father_initial"] = parts[1].rstrip(".")
        return out

    # In a roster the editor titled as one of women, the three-token cell reads
    # the other way round -- surname, the woman, her father -- and the test is
    # not asked at all, because there is nothing for it to decide.  It is put
    # here, above the genitive rule and below the initial one, for two reasons.
    #
    # It goes above the genitive rule because that rule would otherwise answer
    # first and answer wrongly: `_is_genitive` accepts Marija and Hava as
    # readily as Jove and Mate, so on these two documents it fires on nearly
    # every row.  Being asked and overruled is the same as not being asked, but
    # this way round the code says which convention it thinks the page follows
    # rather than repairing a reading it has already made.
    #
    # It goes below the initial rule because an initial is a fact about the
    # token and outranks a fact about the document: "M. Santo" is a father's
    # initial and a given name in a women's list exactly as it is anywhere
    # else, and the middle position that holds it is not the position this
    # convention fills.  Nothing in the corpus tests the precedence -- neither
    # affected document abbreviates a father -- and it is fixed here so that a
    # roster which does is read the way the page is set.
    #
    # The row says what happened.  The flag is not a defect report: it marks a
    # reading taken on the document's authority rather than the line's, which
    # is a thing a reader checking the corpus against the page is entitled to
    # see, and it is what makes the 122 affected rows findable in the export.
    #
    # Both tokens must open with a capital, which is the same guard
    # `_is_genitive` puts on the token it reads and is there for the same
    # cause.  Three printed tokens are not always three printed words: the scan
    # breaks one across a space often enough that the corpus has a name for it
    # (:func:`ocr.despace`), and volume III's Br. 192 sets *Stankov Vida* and is
    # read as "Stan kov Vida".  A women's list is exactly where that costs
    # most, because the convention would hand the fragment out as the given
    # name -- "kov" in place of Vida.  A printer setting a woman's name and her
    # father's capitalizes both; a fragment of a broken word does not, so the
    # test separates the two without asking anything of the OCR beyond the case
    # of a letter, and a re-scan that joins the word back up is read by the
    # two-token rule above and needs nothing from here.
    if (len(parts) == 3 and out["father_name"] is None and women_only
            and parts[1][:1].isupper() and parts[2][:1].isupper()):
        out["surname"], out["given_name"], out["father_name"] = parts
        out["flags"].append("name_order_from_womens_list")
        return out

    if len(parts) == 3 and out["father_name"] is None and _is_genitive(parts[1]):
        out["surname"], out["father_name"], out["given_name"] = parts
        return out

    # otherwise: first token surname, last token given, middle kept verbatim
    out["surname"], out["given_name"] = parts[0], parts[-1]
    if mid:
        if out["father_name"] is None:
            out["father_name"] = " ".join(mid)
        else:
            out["flags"].append("name_extra_tokens")
    out["flags"].append("name_multi_token")
    return out


def _is_genitive(token: str) -> bool:
    """Heuristic: a masculine given name in the genitive ends in -a or -e."""
    t = token.strip(".")
    if len(t) < 3 or not t[:1].isupper():
        return False
    if not t.lower().endswith(("a", "e")):
        return False
    # a nominative form recovered by the reference de-inflector that differs
    # from the input is strong evidence the token really was inflected
    return genitive_to_nominative(t) != t
