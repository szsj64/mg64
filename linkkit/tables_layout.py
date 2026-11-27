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
    Cell,
    _SERIAL,
    _SERIAL_INLINE,
    cell_type,
)


# ---------------------------------------------------------------- panels

_HAS_LETTERS = re.compile(r"[^\W\d_]{2,}", re.UNICODE)


def serial_tail(text: str) -> str:
    """What a numbered cell says after its number: "12. Bakić" -> "Bakić"."""
    m = _SERIAL_INLINE.match(text or "")
    return text[m.end():].strip() if m else ""


def _serial_value(text: str) -> Optional[int]:
    m = _SERIAL.match(text) or _SERIAL_INLINE.match(text)
    return int(m.group(1)) if m else None


def _running_index_score(values: List[int]) -> float:
    """How much a column of numbers behaves like a printed running index.

    A serial column counts upward, almost always in steps of one, and restarts
    only at a new sub-list.  A year column, an age column or a registration
    number does none of that.  The score is the share of consecutive pairs that
    step forward by exactly one.

    Fewer than four values score zero rather than being scored on one or two
    steps, where the share can only be 0, 0.5 or 1 and says nothing.  Both
    callers already refuse a column that short before asking --
    :func:`detect_panels` requires ``min_rows`` values, eight by default, and
    :func:`type_columns` tests ``len(vals) < 4`` first and short-circuits --
    so the floor is unreachable through either and exists for anyone calling
    this directly.  Note that the two ask for different scores, 0.55 and 0.5;
    they are separate judgments about different questions and neither is a
    copy of the other.

    Zero is also the conservative answer in both places: it reports "not a
    running index", which leaves a column typed as it was and suppresses a
    panel split rather than inventing one, and an invented split shreds a table.
    """
    if len(values) < 4:
        return 0.0
    steps = sum(1 for a, b in zip(values, values[1:]) if b - a == 1)
    return steps / (len(values) - 1)


#: How many rows a *page* must supply before it is allowed to report a panel
#: split, and how many it must supply when the split is not in question.
#:
#: Panels are found page by page, because the boundary between them is a column
#: position and that moves from page to page with the indentation of the print.
#: The row count is a different thing: it is the evidence that the page is split
#: at all, and eight rows is a bar set so that a handful of coincidentally
#: aligned cells cannot cut a single-column roster in half.
#:
#: The bar is right for a page asked in isolation and wrong for the last page of
#: a table whose earlier pages have already answered the question -- a printed
#: table does not stop being two columns because the last page of it is short.
#: :func:`linkkit.listparse.parse_document` therefore re-asks the *short* pages
#: of a document that has already shown a split, with the lower bar, and takes
#: the boundary from those pages' own columns rather than carrying one forward.
#: Carrying the boundary would be the wrong repair and not merely a cruder one:
#: volume III's Br. 90 sets its split at column 52 on the page in question and
#: at column 33 on the page that proved it, and the earlier boundary applied to
#: the later page would move the left-hand man's camp registration number onto
#: the right-hand man.
#:
#: Three is not a free parameter.  It is the support
#: :func:`_cluster_positions` already demands before it will call a run of cells
#: a column, so the relaxed bar asks for exactly what the geometry asks for and
#: nothing less: below three there is no column to find a boundary in.
PANEL_MIN_ROWS = 8
PANEL_MIN_ROWS_CONTINUED = 3


def detect_panels(rows: Sequence[List[Cell]], min_rows: int = PANEL_MIN_ROWS,
                  min_index_score: float = 0.55,
                  min_separation: int = 18) -> List[Tuple[int, int]]:
    """Find the column ranges of side-by-side numbered panels.

    Returns a list of (start_col, end_col) spans, one per panel; a single span
    covering the whole width means the page is not split.

    A second panel is only reported when some column *both* holds enough
    numbers and behaves like a running index (see ``_running_index_score``).
    Counting bare numbers is not enough: birth years, ages and camp
    registration numbers are all numeric columns, and treating them as panel
    boundaries shreds the table.

    Where that finds nothing the page may still be split, because not every
    list these volumes print is numbered; :func:`_name_panels` is the second
    test, and it reads the names instead of the numbers.
    """
    by_col: Dict[int, List[int]] = defaultdict(list)
    for cells in rows:
        for c in cells:
            v = _serial_value(c.text)
            if v is not None:
                by_col[c.col].append(v)
    if not by_col:
        return _name_panels(rows, min_rows, min_separation)

    # merge nearby positions: the print wobbles by a couple of characters
    merged: Dict[int, List[int]] = {}
    for pos in sorted(by_col):
        for c in list(merged):
            if abs(pos - c) <= 4:
                merged[c].extend(by_col[pos])
                break
        else:
            merged[pos] = list(by_col[pos])

    centers = sorted(c for c, vals in merged.items()
                     if len(vals) >= min_rows
                     and _running_index_score(vals) >= min_index_score)

    # Two panels are two physically separate sub-tables.  A serial column that
    # sits a few characters from another one is the same column shifted by
    # page indentation, not a second panel, so require real horizontal
    # separation and a name-bearing cell inside each candidate span.
    keep = []
    for c in centers:
        if keep and c - keep[-1] < min_separation:
            continue
        keep.append(c)
    centers = keep
    if len(centers) > 1:
        named = []
        for i, c in enumerate(centers):
            lo = c
            hi = centers[i + 1] if i + 1 < len(centers) else 10 ** 6
            # a panel lists people, so it has to contain words, not only the
            # running number and further figures
            if any(lo <= cell.col < hi and _HAS_LETTERS.search(cell.text)
                   for cells in rows for cell in cells):
                named.append(c)
        centers = named if len(named) > 1 else centers[:1]

    if len(centers) <= 1:
        return _name_panels(rows, min_rows, min_separation)

    # The boundary sits just left of the *next* panel's running number, not
    # midway between the two: everything the left-hand panel prints -- its
    # names, ages, places -- lies to the right of its own number and can reach
    # almost to the next one, so a midpoint would cut the left panel in half.
    spans = []
    for i, c in enumerate(centers):
        lo = 0 if i == 0 else max(centers[i - 1] + 1, c - 4)
        hi = (10 ** 6 if i == len(centers) - 1
              else max(c + 1, centers[i + 1] - 4))
        spans.append((lo, hi))
    return spans


def _name_panels(rows: Sequence[List[Cell]], min_rows: int,
                 min_separation: int) -> List[Tuple[int, int]]:
    """Side-by-side panels on a page that prints no running number.

    :func:`detect_panels` can only see a split where a column counts, and five
    of these lists do not count: volume I's Br. 7, 12 and 77, and volume II's
    Br. 293 and 309 set two unnumbered columns of names beside each other --
    Br. 7 under the two headings ``\u017dIDOVI`` and ``GRKO-ISTO\u010cNI``, one
    column of twenty Jews and one of thirty Serbs.  Unsplit, every printed line
    became one record whose surname was taken from the left-hand person and
    whose given name was taken from the right-hand one: ``Katica FERGEC
    Dragica HOTKO`` was filed as *Katica HOTKO*, a person who does not exist,
    and the two who do were lost.  156 records across the five documents were
    composites of this kind.

    The test is that the block is *nothing but* columns of complete names.
    Every column the page attests must hold a full name -- surname and given
    name, which is what :func:`cell_type` calls ``name`` -- on at least
    ``min_rows`` lines and on more than half of its filled cells.  A table that
    splits one name across two columns fails this, because the column holding
    the bare given name is a single capitalized word and types as a place; and
    a table with any further field at all -- a year, an age, a registration
    number, a place of birth -- fails it on that field's column.  Both are what
    keeps the test from cutting a genuine roster in half: over the whole corpus
    it fires on six blocks, which are the six pages of those five documents,
    and on nothing else.  Volume III's Br. 35 and Br. 191, the two tables that
    do carry two name-bearing columns, are rejected on their other columns.

    The rule is about the printed layout and not about the scan, so a better
    OCR of these pages reaches it too: it would read the same two columns of
    names in the same two places, only more of them cleanly.
    """
    positions = _cluster_positions(rows, tol=5, min_support=3)
    if len(positions) < 2:
        return [(0, 10 ** 6)]
    total: Counter = Counter()
    named: Counter = Counter()
    for cells in rows:
        for cell in cells:
            # every cell speaks for the column it is nearest to, so that a
            # stray fragment counts against that column rather than being
            # quietly ignored
            pos = min(positions, key=lambda q: abs(q - cell.col))
            total[pos] += 1
            if cell_type(cell.text) == "name":
                named[pos] += 1
    if any(named[p] < min_rows or named[p] <= 0.5 * total[p] for p in positions):
        return [(0, 10 ** 6)]
    if any(b - a < min_separation for a, b in zip(positions, positions[1:])):
        return [(0, 10 ** 6)]

    # the same boundary rule as for numbered panels: just left of the next
    # panel's own column, never midway between the two
    spans = []
    for i, c in enumerate(positions):
        lo = 0 if i == 0 else max(positions[i - 1] + 1, c - 4)
        hi = (10 ** 6 if i == len(positions) - 1
              else max(c + 1, positions[i + 1] - 4))
        spans.append((lo, hi))
    return spans


# ---------------------------------------------------------------- columns

def _cluster_positions(rows: Sequence[List[Cell]], tol: int,
                       min_support: int) -> List[int]:
    counts = Counter(c.col for cells in rows for c in cells)
    centers: List[Tuple[int, int]] = []
    for pos, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        for i, (c, tot) in enumerate(centers):
            if abs(pos - c) <= tol:
                centers[i] = (c, tot + n)
                break
        else:
            centers.append((pos, n))
    return sorted(c for c, n in centers if n >= min_support)


def cluster_columns(rows: Sequence[List[Cell]], tol: int = 5,
                    min_support: int = 3) -> List[int]:
    """Find the column anchors of one printed page.

    The primary evidence is the *shape of a complete row*: take the widest
    cell count that enough rows on the page attest -- widest and not
    commonest, for the reason given at the ``max(wide)`` below -- and read the
    anchors off the rows that have it, as the median start position of each
    cell index.  Clustering raw start
    positions cannot do this job on its own, for two reasons -- it cannot
    separate two columns whose wobble overlaps (a fate column at 66-69 and a
    date column at 73-75 are five characters apart, which is inside the
    tolerance the wobble itself demands), and it does not know that two cells
    printed on the same line must belong to *different* columns.  The modal row
    shape knows both.

    Position clustering remains the fallback for pages with no dominant row
    shape, which is what ragged narrative tables look like.
    """
    rows = [r for r in rows if r]
    if not rows:
        return []
    shape = Counter(len(r) for r in rows)
    floor = max(min_support, 0.15 * len(rows))
    # the *widest* well-attested row shape, not the most common one: a missing
    # value shortens a row but nothing lengthens it, so the fullest rows are
    # the ones that show the whole layout
    wide = [k for k, n in shape.items() if 2 <= k <= 12 and n >= floor]
    if wide:
        k = max(wide)
        full = [r for r in rows if len(r) == k]
        anchors = [int(median(r[i].col for r in full)) for i in range(k)]
        if all(b - a >= 2 for a, b in zip(anchors, anchors[1:])):
            return anchors
    return _cluster_positions(rows, tol, min_support)


# cost, in characters of misalignment, of placing two cells of the same row in
# the same column: a printed line holds each field once, so a merge has to be
# clearly cheaper than the alternative before it is accepted
_MERGE_COST = 8.0


def column_of(cells: Sequence[Cell], anchors: Sequence[int]) -> List[int]:
    """The column each cell of a row belongs to, one entry per cell.

    Assigning each cell independently to its nearest anchor is wrong: when a
    row is shifted a few characters, two adjacent cells can both come out
    nearest to the same anchor and be concatenated while the neighboring
    column is left empty, which corrupts the column's type vote as well as the
    row.  Cells are printed left to right, so the assignment must be
    non-decreasing; this is a small dynamic program over that constraint.

    Two cells may still share a column, and for a data row that is the right
    answer often enough to be worth the cost of allowing it.  For a caption row
    it is not, which is why the assignment is available separately from the
    text it produces: see :func:`assign_columns`.
    """
    if not anchors:
        return list(range(len(cells)))
    m = len(anchors)
    prev: List[float] = []
    back: List[List[int]] = []
    for i, c in enumerate(cells):
        cur = [0.0] * m
        bk = [-1] * m
        for j in range(m):
            cost = float(abs(anchors[j] - c.col))
            if i == 0:
                cur[j] = cost
            else:
                arg = min(range(j + 1),
                          key=lambda j2: prev[j2] + (_MERGE_COST if j2 == j else 0.0))
                cur[j] = prev[arg] + (_MERGE_COST if arg == j else 0.0) + cost
                bk[j] = arg
        prev, _ = cur, back.append(bk)
    j = min(range(m), key=lambda j: prev[j])
    chosen = [0] * len(cells)
    for i in range(len(cells) - 1, -1, -1):
        chosen[i] = j
        j = back[i][j]
    return chosen


def assign_columns(cells: Sequence[Cell], anchors: Sequence[int]
                   ) -> Dict[int, str]:
    """Map a row's cells onto column anchors, joining any that share one."""
    out: Dict[int, str] = {}
    for c, j in zip(cells, column_of(cells, anchors)):
        out[j] = (out[j] + " " + c.text).strip() if j in out else c.text
    return out


# types specific enough that a cell carrying one is stating a value, not
# repeating the line above
_MEANINGFUL = {"year", "date", "regno", "group", "nationality", "fate",
               "age", "name", "place"}


def ditto_vocabulary(table: Sequence[Dict[int, str]], n_cols: int,
                     min_repeats: int = 3, min_share: float = 0.35,
                     min_top_share: float = 0.15) -> List[set]:
    """Learn, per column, the strings that are acting as repeat marks.

    The printer's ditto is a low double quote, but the scans render it as
    ``„``, ``»»``, ``>>``, ``55``, ``tt``, a bare ``a`` and worse, and no fixed
    list of glyphs will survive the next volume.  It is far more reliable to
    read the mark off the column itself.

    Two questions are asked, in this order, and the thresholds answer only the
    first.  *Is this a repeat column?* -- yes, if some short strings that carry
    no recognizable value each recur ``min_repeats`` times, the commonest of
    them alone accounts for ``min_top_share`` of the column, and together they
    account for ``min_share`` of it.  *And which of its strings are the mark?*
    -- once the column is known, all of them that are short and carry no
    recognizable value, whether or not they recur, because one printed mark is
    scanned many ways and the rare way is not a different mark.  The exception
    is a string containing a digit, which may be a registration number and so
    must still have recurred; the body says why at the point where it matters.

    The column that could be mistaken for this is a column of ages: also
    short, also repetitive, and also typing as nothing meaningful.  What
    separates them is concentration.  A ditto column is one mark rendered a few
    ways, so its commonest form alone accounts for much of the column; ages
    spread themselves thinly over fifty different two-digit strings, and no
    single one of them comes close.

    Where that defense stops
    ------------------------
    It is a statement about these volumes, not a guarantee, and it is worth
    being exact about the difference.  ``cell_type`` types a bare number as
    ``serial``, which is deliberately not in :data:`_MEANINGFUL`, so nothing
    here rules a two-digit age out on its own account -- the three thresholds
    are the whole of the protection.  Feed this function a column of ages
    concentrated enough that its commonest value alone reaches ``min_top_share``
    and its handful of commonest values together reach ``min_share``, and it
    will return those ages as repeat marks; ``apply_ditto_vocabulary`` will
    then rewrite them, and every one of those people will inherit the age of
    the person above.  ``tests.test_names`` contains that column, so the limit
    is demonstrated rather than described.

    It cannot be fixed by consulting the column's type, because the type is not
    known yet: :mod:`linkkit.listparse` calls this function *before*
    :func:`type_columns`, and has to, since a column of unrecognized dittos
    votes for whatever the OCR made of them.  ``type_columns`` demotes a
    non-ascending ``serial`` column to ``age``, which is the check that would
    catch this, and it runs one step too late to.

    Measured on the corpus as parsed: the three substantial age columns in the
    three volumes hold 66, 79 and 725 stated ages over 27, 37 and 75 distinct
    values, with commonest shares of 14%, 6% and 4% against a
    ``min_top_share`` of 15%.  None of them is near the threshold, so the
    hazard is real and did not fire.  Narrowing the thresholds to close it
    would move the parse of every table in the corpus, which is a decision
    about the published figures and not a bug fix.
    """
    def could_be_a_mark(v: str) -> bool:
        """The shape half of the test, without the repetition half."""
        return (len(v) <= 3 and not ocr.is_blank(v)
                and cell_type(v) not in _MEANINGFUL)

    vocab: List[set] = [set() for _ in range(n_cols)]
    for j in range(n_cols):
        vals = [row[j].strip() for row in table if j in row and row[j].strip()]
        if not vals:
            continue
        counts = Counter(vals)
        cand = {v for v, n in counts.items()
                if could_be_a_mark(v) and n >= min_repeats}
        if (cand and max(counts[v] for v in cand) >= min_top_share * len(vals)
                and sum(counts[v] for v in cand) >= min_share * len(vals)):
            # The three thresholds have now answered one question -- *is this a
            # ditto column* -- and `min_repeats` did its work in answering it.
            # The question left is a different one, *which strings in this
            # column are the mark*, and there `min_repeats` is not protection
            # but a hole.  One printed ditto is scanned many ways and the ways
            # are not equally common: Br. 90's column reads `li` nine times and
            # `n` five, which qualify, and `yt`, `ji`, `JI`, `it` and `D` once
            # each, which do not.  Requiring a rendering to recur three times
            # is requiring the scanner to repeat itself, and the rare misread
            # -- being rare -- is the one left behind to be filed as a surname.
            # Once the column is known to be a ditto column, the shape test is
            # the right test on its own.
            #
            # Except for digits.  A short numeral in a qualifying column may be
            # a registration number rather than a mark, and consecutive ones
            # are the case that proves it: `430` and `431` stand one under the
            # other, three characters each, typing as nothing meaningful, and
            # neither is a repeat of anything.  A numeral is never taken here
            # on shape alone; it still has to have repeated.
            vocab[j] = cand | {v for v in counts
                               if could_be_a_mark(v)
                               and not any(c.isdigit() for c in v)}
    return vocab


def apply_ditto_vocabulary(row: Dict[int, str], vocab: Sequence[set]
                           ) -> Dict[int, str]:
    """Rewrite a row's learned repeat marks to the canonical ditto glyph."""
    return {j: ("\u201e" if j < len(vocab) and t.strip() in vocab[j] else t)
            for j, t in row.items()}


#: What a column must look like for a printed caption naming it to stand.
#:
#: Some types have a shape.  Nothing about the appearance of "Sarajevo"
#: distinguishes a birthplace from a last residence, so a caption saying which
#: it is can only be taken on trust -- but a column captioned "Godina" holding
#: no year in any of its cells is not a year column whatever the caption says,
#: and the likeliest reason is that the OCR moved the caption off its column.
#: Volume I's Br. 157 does exactly that: its header is set over four lines, the
#: scan runs them together, and "Godina ... starosti" comes to rest over the
#: column of ages, where taking it would have destroyed sixty-six of them.
_DECLARED_SHAPES = {
    "year": lambda t: bool(re.search(r"\b1[89]\d{2}\b", t)),
    "age": lambda t: cell_type(t) in ("age", "serial"),
    "serial": lambda t: _serial_value(t) is not None,
    "date": lambda t: cell_type(t) in ("date", "year"),
    "regno": lambda t: cell_type(t) in ("regno", "serial"),
}

#: The rest of the captioned types name fields whose values are words.  No
#: shape test tells them apart, but every one of them is contradicted by a
#: column of bare numbers, which is the drift the shape test above catches for
#: the others.  Volume I's Br. 223 captions four columns of a six-column table,
#: so "odakle je" comes to rest over the ages and would otherwise have filed
#: eleven people as living in the place "65".
_WORD_TYPES = {"name", "father", "place", "origin", "occupation"}

#: Captioned types whose columns say the same few things over and over.  A
#: nationality, a religion and a sex are drawn from a vocabulary of two or
#: three words, and a column that never repeats itself is not one of them
#: however it is captioned.  Volume III's Prilog 2 heads eleven columns over
#: the seven its data rows produce, so its remarks column -- dates, repeat
#: marks, "Umro u Splitu" -- comes to rest under "Narod." and would otherwise
#: have stated a nationality for fifty-eight people that the page does not.
#: The share is the same one: the commonest stated value has to account for at
#: least that much of the column.
_CATEGORY_TYPES = {"nationality", "religion", "sex"}

#: Share of a column's stated cells that must fit its caption.  Low on purpose:
#: these columns are half repeat marks and half OCR damage, and the question
#: being asked is only whether the caption is over the right column at all, not
#: whether the column is clean.
_DECLARED_SHARE = 0.25


def _caption_stands(table: Sequence[Dict[int, str]], i: int, t: str) -> bool:
    """Whether column ``i``'s values leave a caption of type ``t`` standing.

    The test is one-sided by design: a caption falls only when the column
    positively contradicts it.  A column that states nothing -- every cell a
    repeat mark, which on these pages is common -- contradicts nothing, and
    there the caption is the only evidence there is.
    """
    vals = [v for v in (row.get(i, "") for row in table)
            if v.strip() and not ocr.is_ditto(v) and not ocr.is_blank(v)]
    if not vals:
        return True
    if t in _CATEGORY_TYPES:
        top = Counter(v.strip(" .,").lower() for v in vals).most_common(1)[0][1]
        return top >= _DECLARED_SHARE * len(vals)
    if t in _DECLARED_SHAPES:
        fits = _DECLARED_SHAPES[t]
    elif t in _WORD_TYPES:
        def fits(v):
            return any(c.isalpha() for c in v)
    else:
        return True
    return sum(1 for v in vals if fits(v)) >= _DECLARED_SHARE * len(vals)


def type_columns(table: Sequence[Dict[int, str]], n_cols: int,
                 declared: Optional[Sequence[Optional[str]]] = None
                 ) -> List[str]:
    """A semantic type per column, from the printed caption or from the cells.

    ``declared`` is what :func:`header_types` read off the table's own column
    captions, with ``None`` for a column the table did not caption.  Where a
    caption exists and :func:`_caption_stands` finds it uncontradicted, it is
    taken over the vote and none of the repair rules below is applied to that
    column, because every one of them exists to reconstruct a layout that was
    not stated and here it was stated.  The reasoning is not that the caption
    is always right, but that the printer knew what the column held and the
    vote is only guessing from what it happens to contain, which on these pages
    is largely ditto marks.
    """
    votes = [Counter() for _ in range(n_cols)]
    for row in table:
        for i, text in row.items():
            if i < n_cols:
                votes[i][cell_type(text)] += 1
    types = []
    for i, v in enumerate(votes):
        v.pop("other", None)
        types.append(v.most_common(1)[0][0] if v else "other")
    declared = list(declared or [])
    declared += [None] * (n_cols - len(declared))
    fixed = {i for i, d in enumerate(declared)
             if d and _caption_stands(table, i, d)}
    for i in fixed:
        types[i] = declared[i]
    # A bare number is shaped like a running index whatever it means, so a
    # column voted "serial" that does not actually count upward is something
    # else.  The unnumbered rosters print the man's age in that position, and
    # ages are two-digit and heavily repeated; a registration number is neither.
    for i, t in enumerate(types):
        if t != "serial" or i in fixed:
            continue
        vals = [v for v in (_serial_value(row[i]) for row in table if i in row)
                if v is not None]
        # `_running_index_score` scores too few values as 0, so a column with
        # three rows in it would always be demoted on no evidence at all
        if len(vals) < 4 or _running_index_score(vals) >= 0.5:
            continue
        # An age is two digits and shared by dozens of people; a camp
        # registration number is issued once and belongs to one man only.
        small = sum(1 for v in vals if 1 <= v <= 99) >= 0.9 * len(vals)
        repeats = len(set(vals)) <= 0.5 * len(vals)
        types[i] = "age" if small and repeats else "regno"

    # A printed line states each field once.  The leftmost claimant keeps the
    # type; a second running number is a registration number, and a second
    # four-digit year is a date (these lists print birth year first and the
    # year of death last), which is where the row builder will put it.
    for dup, demote in (("serial", "regno"), ("year", "date")):
        seen = False
        for i, t in enumerate(types):
            if t == dup:
                if seen and i not in fixed:
                    types[i] = demote
                seen = True

    # Some lists set the surname against the running number and the given name
    # in a column of its own.  A lone capitalized word is shaped exactly like a
    # place, so the column votes "place"; what distinguishes the two cases is
    # that here the number column carries a *bare surname*, with no given name
    # after it.  Only then is the next such column read as part of the name.
    if "name" not in types and "place" in types and "serial" in types:
        si = types.index("serial")
        tails = [t for t in (serial_tail(row[si]) for row in table if si in row) if t]
        if tails and sum(1 for t in tails if " " not in t) >= 0.8 * len(tails):
            for j in range(si + 1, len(types)):
                if types[j] == "place":
                    if j not in fixed:
                        types[j] = "name"
                    break

    # A ditto in the name column says that the *surname* repeats, and nothing
    # more: the given name still has to be printed, and the printer sets it in
    # a column of its own, where a lone capitalized word is indistinguishable
    # from a place of birth.  What identifies it is that it is filled on
    # exactly the rows whose name cell is a repeat mark.
    if "name" in types:
        ni = types.index("name")
        repeats = [r for r in table if ocr.is_ditto(r.get(ni, ""))]
        for j in range(ni + 1, len(types)):
            if types[j] != "place":
                continue
            if (j not in fixed and len(repeats) >= 4
                    and sum(1 for r in repeats
                            if r.get(j, "").strip()) >= 0.8 * len(repeats)):
                types[j] = "name"
            break
    return types
