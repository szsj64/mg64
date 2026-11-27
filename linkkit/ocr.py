# -*- coding: utf-8 -*-
"""OCR repair helpers shared by the segmenter and the table parsers.

Nothing here guesses: every function either applies a substitution that is
unambiguous in context, or returns the alternatives and lets the caller decide
against external evidence (the table of contents, the document's own stated
count, the numbering sequence).  Raw strings are preserved everywhere they are
used, so a reader can always see what the scan actually said.

The confusion classes below were observed in these three volumes specifically:
a 1980s offset print scanned at moderate resolution, with Serbo-Croatian
diacritics (\u010d \u0107 \u017e \u0161 \u0111) that the OCR frequently drops or
substitutes.
"""

from __future__ import annotations

import re
import unicodedata
from typing import List, Optional, Set

# ---------------------------------------------------------------- digits

# letters that the OCR produces in place of digits (and vice versa)
LETTER_TO_DIGIT = {
    "I": "1", "l": "1", "|": "1", "i": "1", "!": "1",
    "O": "0", "o": "0", "Q": "0", "D": "0",
    "S": "5", "s": "5",
    "B": "8",
    "Z": "2", "z": "2",
    "G": "6", "b": "6",
    "g": "9", "q": "9",
    "T": "7", "?": "7",
    "A": "4",
}
_ROMAN = re.compile(r"^[IVXLC]+$")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman_to_int(s: str) -> Optional[int]:
    s = s.upper()
    if not _ROMAN.match(s):
        return None
    total, prev = 0, 0
    for ch in reversed(s):
        v = _ROMAN_VALUES[ch]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total or None


def digit_readings(raw: str) -> List[int]:
    """All plausible integer readings of an OCR'd number token.

    "II" is genuinely ambiguous in these volumes -- it appears both as the
    Roman numeral 2 and as a misread "11" -- so both are returned and the
    caller resolves the ambiguity against the surrounding sequence.
    """
    raw = raw.strip().strip(".,;:")
    if not raw:
        return []
    out: List[int] = []
    seen: Set[int] = set()

    def add(v):
        if v is not None and v not in seen:
            seen.add(v)
            out.append(v)

    if raw.isdigit():
        add(int(raw))
    mapped = "".join(LETTER_TO_DIGIT.get(c, c) for c in raw)
    if mapped.isdigit():
        add(int(mapped))
    add(roman_to_int(raw))
    return out


# ---------------------------------------------------------------- text

_DITTO_CHARS = "\u201e\u201c\u201d\u00bb\u00ab\u2033\u2019\u2018"
_DITTO_ONE = (rf"(?:[{re.escape(_DITTO_CHARS)}]{{1,2}}|,,|''|\"\"?|-\"-|>>|<<)")
# A cell holding nothing but repeat marks is a repeat mark, however many of them
# the printer set and however the column clustering merged them: a narrow ditto
# column next to another one can arrive here as a single cell ("\u00bb \u201e"), and
# reading that as a value would copy it down the rest of the column as if it
# were a fate or a nationality.
DITTO = re.compile(rf"^\s*{_DITTO_ONE}(?:\s*{_DITTO_ONE})*\s*$")
# The same marks, matched wherever they stand rather than as a whole cell, for
# a caller that wants to *remove* them.  :mod:`analysis.spot_audit` does: it
# looks for a parsed line in a second, independent extraction of the same page,
# and the two extractors disagree about this glyph more than about anything
# else -- one drops it, the other renders it ">>".  Nothing about which page a
# line is on can turn on that, and the list of forms is this one, not a second
# list that would drift away from it.
ANY_DITTO = re.compile(_DITTO_ONE)
# A dash in a cell is the printer saying the value is *not known*, which is the
# opposite of a ditto: copying the line above onto it would invent data.
BLANK = re.compile(r"^\s*[-\u2013\u2014]{1,3}\s*$")


# Scanning noise attaches itself to a repeat mark -- "_\u201e", "*\u201e", "\u201e." are all
# the same printed sign, and none of these characters says anything on its own
# in these tables -- so it is peeled off before the test.  The fallback keeps
# the mark itself when stripping would consume the whole cell.
_DITTO_NOISE = " \t.,;:_*"


def is_ditto(cell: str) -> bool:
    """True for the repeat marks used in the tables (\u201e, \u00bb, ,, -\"-)."""
    if not cell or not cell.strip():
        return False
    return bool(DITTO.match(cell.strip(_DITTO_NOISE) or cell.strip()))


def is_blank(cell: str) -> bool:
    """True for a cell the source leaves explicitly empty (a dash)."""
    return not (cell or "").strip() or bool(BLANK.match(cell.strip()))


# Words the OCR splits or fuses.  Only the fusion case is repaired
# automatically, and only at a lower->Upper boundary inside a token that has no
# space, e.g. "Babi\u0107Branko" -> "Babi\u0107 Branko"; this pattern does not occur in
# legitimate Serbo-Croatian orthography.
#
# The boundary is not enough on its own.  What runs the two words together is a
# missing space, so the thing on the left of the boundary has to be a *word* --
# and a single minuscule standing between two majuscules is not one.  Inside a
# run of capitals such a letter is a mis-read capital: these volumes set the
# rosters of Br. 157 and Br. 293 in caps, and "RUP\u010cI\u0106" comes off the page as
# "RUPClC", "KOVA\u010cEVI\u0106" as "KOVACEViC", "MI\u0160KI\u0106" as "MiSki\u0107".  Splitting
# there does not repair a fusion, it destroys a surname: "Fanika RUPClC" became
# surname *Fanika*, given name *C*, and the surname is the field linkage blocks
# on.  39 name cells in seven documents were being read that way.
#
# So the letter before the boundary must not itself be preceded by a capital.
# The rule is about the shape of a printed word, not about this scan: it only
# ever declines to split, and a cleaner scan renders these tokens with no
# lower-case letter in them at all, at which point it has nothing to decline.
_FUSED = re.compile(
    r"(?<![A-Z\u010c\u0106\u017d\u0160\u0110][a-z\u010d\u0107\u017e\u0161\u0111])"
    r"(?<=[a-z\u010d\u0107\u017e\u0161\u0111])"
    r"(?=[A-Z\u010c\u0106\u017d\u0160\u0110])")


def split_fused(token: str) -> str:
    return _FUSED.sub(" ", token)


#: The capitals of this orthography, as a character class.
_CAPITAL = "A-Z\u010c\u0106\u017d\u0160\u0110"

#: A token made of letters and the digit ``2`` and nothing else, with at least
#: one ``2``.  Anything with a second kind of digit in it, or with punctuation
#: welded to it, is out: see :func:`restore_z_caron` for why the shape has to be
#: this narrow.
_Z_TOKEN = re.compile(r"^(?=(?:[^\W\d_]|2)*2)(?:[^\W\d_]|2)+$", re.UNICODE)

#: The token must also carry two letters of its own.  Every form in the census
#: does; requiring it keeps the rule off the short alphanumeric codes these
#: lists are full of, where a ``2`` really is a 2 -- a block ``B2``, a wing
#: ``K2``.  One letter is not a word, and the shortest thing this repairs
#: (``2RO``, ``2id``) still has two.
_Z_MIN_LETTERS = 2

#: A ``2`` that opens a token or follows a capital.  Every occurrence in these
#: volumes is one or the other; a ``2`` after a minuscule is left alone.
_Z_MARK = re.compile(rf"(?:^|(?<=[{_CAPITAL}]))2")


def restore_z_caron(text: str) -> str:
    """Read the digit ``2`` as the capital \u017d where it stands among letters.

    The plate wears the crossbar of \u017d into the bowl of a 2 and the OCR takes it
    for the digit, so \u017dUTI\u0106 comes off the page as ``2uti\u0107`` and BURUD\u017dIJA as
    ``BURUD2IJA``.  A token with a digit in it is not a name, so the splitter
    refused these surnames outright -- and blocking is on the surname, which is
    the one field a record cannot be linked without.

    **Why this is not the diacritic guessing the module refuses.**  The note
    below :func:`fold` declines to turn ``Milic`` into ``Mili\u0107``, and that
    refusal stands: there the scan read a *letter*, both spellings are real
    surnames, and choosing between them would invent a fact.  Here the scan read
    a *digit*, no name in any of these lists contains one, and there is exactly
    one letter the glyph can be.  The first is a guess between two readings; the
    second is reading the mark that is on the page.

    **The census the rule is written against.**  Every token in all three
    volumes that mixes letters with an inner or leading ``2``: 90 occurrences,
    35 distinct forms, and every single one is \u017d --- ``2idovi`` (\u017didovi),
    ``2UPU`` (\u017dUPU), ``2rtve`` (\u017drtve), ``2ivko`` (\u017divko), ``SLU2BE``
    (SLU\u017dBE), ``ORU2NI\u010cKOG`` (ORU\u017dNI\u010cKOG), ``TRIVUND2U``, ``RED2IC``,
    ``CARD2I\u0106``, ``BURUD2IJA``, ``2RO br.`` (\u017dRO, the \u017dupska redarstvena
    oblast).  Not one is a plain Z: an unaccented Z has no crossbar to lose and
    the scan reads it correctly.  There is no counter-case to weigh.

    **And why it always restores the capital.**  In all 90 the letter is a
    majuscule \u017d -- at the head of a word or inside a line set in capitals.  A
    minuscule \u017e keeps its crossbar clear of the bowl and does not produce this
    confusion, so a ``2`` following a lower-case letter is *not* repaired: in
    ``g2RO``, a fragment of a letter-spaced heading, the ``g`` is itself noise
    and repairing around it would dress the noise up as a word.

    Three shapes are deliberately left as printed, each because the evidence is
    too thin to read them:

    * ``GV02\u0110AR`` (GVO\u017d\u0110AR, a smith) -- the same ``2``, but a ``0`` for the O
      beside it.  ``0``/``O`` is the one confusion that genuinely cuts both ways
      here, because these lists are full of registration numbers, so the token
      keeps a digit and is still refused.  Three occurrences corpus-wide.
    * ``USTA5K0M`` (USTA\u0160KOM) -- ``5`` for \u0160, one occurrence.
    * ``F1\u0160MAN``, ``US1ASKOG`` -- ``1`` stands for I in the first and T in the
      second, which is the ambiguity this function does not have.

    A token carrying only one letter is left alone too, so that the short
    alphanumeric codes in these lists keep their digit: see
    :data:`_Z_MIN_LETTERS`.

    Applied per token so that a numeral standing on its own is never touched:
    Br. 021's ``Hrasno 48`` is a place and a house number, and the ``48`` is a
    separate token with no letter in it.
    """
    if not text or "2" not in text:
        return text
    out = []
    for token in text.split(" "):
        if (_Z_TOKEN.match(token)
                and sum(1 for c in token if c.isalpha()) >= _Z_MIN_LETTERS):
            token = _Z_MARK.sub("\u017d", token)
        out.append(token)
    return " ".join(out)


def despace(s: str) -> str:
    """Rejoin letter-spaced print: "\u010c u l e" -> "\u010cule".

    The compositor sets some names with wide letter spacing and the OCR reads
    each letter as a token of its own.  Left alone this shreds the name: the
    splitter reads "Markovi\u0107 \u010c u l e" as surname Markovi\u0107, given name "e".

    A run of two or more single *letters* is letter spacing and nothing else --
    the one-letter words of the language (u, s, k, o, a, i) are prepositions and
    conjunctions that never stand two in a row.  Runs are joined; anything else,
    including the source's own "V . . ." redactions of illegible names, is left
    exactly as printed.
    """
    out: List[str] = []
    run: List[str] = []

    def flush():
        if len(run) > 1:
            out.append("".join(run))
        else:
            out.extend(run)
        run.clear()

    for tok in (s or "").split(" "):
        if len(tok) == 1 and tok.isalpha():
            run.append(tok)
            continue
        flush()
        out.append(tok)
    flush()
    return " ".join(t for t in out if t)


# Diacritic restoration is *not* attempted: guessing "Milic" -> "Mili\u0107" would
# fabricate data.  Instead the matcher works on a diacritic-folded key, so a
# dropped diacritic costs nothing at linkage time.  Nothing in this package
# calls `fold`/`normkey` -- no folded key is written to the export, because a
# derived column would go stale against the raw one.  They are here because
# README section 5 names `ocr.fold` as the key the linkage step is to use, and
# that step must fold exactly the way this edition's own tests do.
_FOLD = str.maketrans({
    "\u010d": "c", "\u0107": "c", "\u010b": "c", "\u017e": "z", "\u0161": "s",
    "\u0111": "d", "\u010c": "C", "\u0106": "C", "\u017d": "Z", "\u0160": "S",
    "\u0110": "D",
})


def fold(s: str) -> str:
    """Diacritic-insensitive key: \u0107/\u010d->c, \u0161->s, \u017e->z, \u0111->d, then NFKD strip."""
    if not s:
        return ""
    s = s.translate(_FOLD)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def normkey(s: str) -> str:
    """Lower-cased, diacritic-folded, punctuation-stripped comparison key."""
    s = fold(s or "").lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def squeeze(s: str) -> str:
    return re.sub(r"[ \t]+", " ", (s or "")).strip()
