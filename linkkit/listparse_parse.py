# -*- coding: utf-8 -*-
"""Part of :mod:`linkkit.listparse`, which documents it and
re-exports every name defined here.  Split out of that module verbatim on
2026-09-29 (refactor phase 2); read its docstring first.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from . import declared_lists, fate, ocr, segment, tables
from .schema import Person, add_flag, is_usable

try:
    from .scnorm import genitive_to_nominative
except Exception:                                        # pragma: no cover
    def genitive_to_nominative(x):
        return x
from .scnorm import place_to_nominative
from linkkit.listparse_detect import (  # noqa: F401
    _BARE_YEAR,
    _FATE_DATE,
    _FATE_NOTE,
    _FATE_WORD,
    _GENITIVE_ORIGIN_FLAGS,
    _INLINE_AGE,
    _INLINE_BORN,
    _INLINE_FATE,
    _NOTE_DATE,
    _SAME_AS_ABOVE,
    _SEX,
    _TRAILING_DATE,
    _inline_born_year,
    _inline_origin,
    _is_source_footnote,
    _names_a_document,
    _sections_by_locality,
    _survivor_footnotes,
    expected_count,
    find_rows,
    prose_birth_place,
    set_prose_birth_place,
)


# ---------------------------------------------------------------- parsing

def _page_of(line_index: int, page_breaks: List[int], start_pdf_page: int) -> int:
    """Which PDF page a document-relative line index falls on."""
    page = start_pdf_page
    for k, brk in enumerate(page_breaks):
        if line_index >= brk:
            page = start_pdf_page + k + 1
        else:
            break
    return page


def parse_document(book, seg, doc_lines: List[str], page_breaks: List[int],
                   printed_pages: Optional[List[Optional[int]]] = None
                   ) -> Tuple[List[Person], dict]:
    """Parse one document's nominal list. Returns (records, report).

    ``printed_pages[i]`` is the page number printed on PDF page ``i + 1``: the
    map ``segment.printed_page_map`` interpolates from the document anchors in
    stage 3.  It is what makes an individual row citable: the longest list
    here runs over fifty printed pages, so the document's own first page --
    which is all the table of contents gives -- is the wrong page for all but
    the first few hundred of its names.

    Column geometry is resolved **per printed page**, not per document: the
    scans are not registered to a common left margin, so a column that sits at
    character 32 on one page sits at 35 on the next, and clustering the whole
    document at once smears four real columns into eleven.  Semantics --
    column types, ditto inheritance -- are then resolved *across* pages on the
    typed values, which is where they actually belong: a ditto mark at the top
    of a page repeats the last value from the previous page.
    """
    reg = find_rows(doc_lines)
    if not reg.lines:
        return [], {"rows_detected": 0, "row_density": 0.0, "mode": reg.mode,
                    "name_order_reversed": False, "fate_notes": 0, "layout": [],
                    "records": 0, "usable": 0,
                    "expected_count": expected_count(seg.title)}

    # What the document says about where its people were held, and what the
    # parser is entitled to write down as a result.  The title is asked first
    # and the chapter heading only if the title names no camp at all: a title
    # that names two has answered the question, and answered it with two names,
    # so falling through to the chapter would replace a document's own two-camp
    # statement with a section heading's one-camp one.
    #
    # ``default_camp`` is then None both when nothing is named and when several
    # things are -- see :func:`linkkit.tables.camp_from_title`.  Thirteen titles
    # name more than one camp and fourteen more documents inherit a multi-camp
    # chapter heading, and until this was written the first pattern tested won,
    # which put a particular camp into 1,311 people's records on no evidence
    # about those people at all.  Leaving it empty is not a loss of information,
    # because ``camps_named`` still carries both; it is a refusal to state one
    # of them as though the document had.
    named = (tables.camps_from_title(seg.title) or
             tables.camps_from_title(seg.chapter or ""))
    default_camp = named[0] if len(named) == 1 else None
    camps_named = "; ".join(named)

    # Locality and date headings are only looked for *inside* the list: the
    # document's own title is set in capitals too, and would otherwise be
    # attached to every row as if it were a place of origin.
    first, last_row = reg.lines[0][0], reg.lines[-1][0]
    ctx_by_line = {}
    for i in range(first, last_row + 1):
        c = tables.is_context_line(doc_lines[i])
        if c:
            ctx_by_line[i] = c
    # A locality heading set directly above the first row ("BATINJANI:" over
    # the Daruvar list's rows 1-13) is inside the list for this purpose: the
    # search above starts AT the first row and so missed it.  Only the three
    # lines above the first row are looked at, which reaches past a blank line
    # but not up to the document's title.
    # A title or caption above the list is not one: only a heading closed by a
    # colon, as the appendices set their village headings, is taken.
    for i in range(max(0, first - 3), first):
        c = tables.is_context_line(doc_lines[i])
        if c and not _names_a_document(c) and doc_lines[i].rstrip().endswith(":"):
            ctx_by_line[i] = c
    # A year standing alone on a line ("1942.") inside a list is the date of
    # the row above, wrapped by the layout, and not a section heading.  Kept
    # as a heading it ended the village section it fell in, and 481 of the
    # Daruvar list's people lost their village (measured 2026-09-28).
    for i in [k for k, c in ctx_by_line.items() if _BARE_YEAR.match(c)]:
        del ctx_by_line[i]

    # ---- fate notes set on their own line, attached to the entry above.
    # The note's own indentation is kept: on a two-panel page both panels print
    # onto the same physical lines, so the column the note starts in is the only
    # thing that says which of the two entries above it the note belongs to.
    row_lines = {i for i, _ in reg.lines}
    notes: Dict[int, Tuple[int, str, Optional[str]]] = {}
    owner = None
    for i in range(first, last_row + 1):
        if i in row_lines:
            owner = i
            continue
        m = _FATE_NOTE.match(doc_lines[i])
        if m and owner is not None and owner not in notes:
            d = _NOTE_DATE.search(m.group(2))
            col = len(doc_lines[i]) - len(doc_lines[i].lstrip())
            notes[owner] = (col, m.group(1).rstrip("."),
                            d.group(0).strip() if d else None)

    # ---- footnotes that are themselves rosters of survivors
    footnotes = _survivor_footnotes(doc_lines, reg.lines)

    # ---- group the detected rows by the printed page they sit on
    by_page: Dict[int, List[Tuple[int, List[tables.Cell]]]] = defaultdict(list)
    for i, line in reg.lines:
        by_page[_page_of(i, page_breaks, seg.start_pdf_page)].append(
            (i, tables.tokenize(line)))

    # ---- the table's own column captions, grouped the same way
    # Thirty-one of these tables print a header.  It is collected here, not in
    # `find_rows`, which only has to know that a caption line is not a person;
    # what the caption *says* is the one statement in the document about what
    # each column holds, and it is read below against the column geometry the
    # data rows produced.  A header repeats at the top of every printed page, so
    # it is kept per page: a page whose header the OCR lost still gets the
    # pooled reading, and a page whose header sits half a column to the left
    # does not drag the other pages with it.
    hdr_by_page: Dict[int, List[List[tables.Cell]]] = defaultdict(list)
    for i in range(0, last_row + 1):
        if tables.is_header_line(doc_lines[i]):
            hdr_by_page[_page_of(i, page_breaks, seg.start_pdf_page)].append(
                tables.tokenize_caption(doc_lines[i]))

    # ---- pass 0: is the printed table split into panels, and where
    # Each page answers for itself, because the boundary is a column position
    # and the indentation of the print moves it from page to page.  But whether
    # the table is split at all is a property of the table, and a page that is
    # simply too short to reach :data:`tables.PANEL_MIN_ROWS` is not evidence
    # that it is not.  That is what the last page of a two-column list is: seven
    # documents in the corpus have pages that disagree about the panel count,
    # and in every one of the seven the page that disagrees is the short one.
    #
    # So the short pages are asked a second time, with the lower bar, and only
    # in a document where a full page has already carried the question.  What is
    # carried over is the answer "this table is in two columns"; the boundary is
    # still read off the short page's own cells, which is what keeps volume
    # III's Br. 90 whole -- see :data:`tables.PANEL_MIN_ROWS_CONTINUED`.
    #
    # Restricting the second ask to pages shorter than the bar is what stops it
    # widening into a general relaxation.  A page with rows enough and no split
    # found has failed on its columns, not on its length, and lowering a row
    # count cannot answer it; asking it again could only cut it up on a column
    # of three or four chance alignments.  Volume II's Br. 293 shows both sides
    # at once: it is a letter with a two-column roster on two of its pages, and
    # the pages that stay unsplit under this are the letter's own -- the date
    # line, the four officers named in the body, the caption under the facsimile
    # -- none of which reaches three aligned rows.
    panels_by_page = {p: tables.detect_panels([c for _, c in by_page[p]])
                      for p in sorted(by_page)}
    if any(len(v) > 1 for v in panels_by_page.values()):
        for p, found in panels_by_page.items():
            if len(found) == 1 and len(by_page[p]) < tables.PANEL_MIN_ROWS:
                panels_by_page[p] = tables.detect_panels(
                    [c for _, c in by_page[p]],
                    min_rows=tables.PANEL_MIN_ROWS_CONTINUED)

    # ---- pass 1: per page, split panels and discover the column geometry
    blocks = []
    for page in sorted(by_page):
        rows = by_page[page]
        panels = panels_by_page[page]
        for pi, (lo, hi) in enumerate(panels):
            sub = [(i, [c for c in cells if lo <= c.col < hi]) for i, cells in rows]
            sub = [(i, cs) for i, cs in sub if cs]
            if not sub:
                continue
            anchors = tables.cluster_columns([c for _, c in sub])
            # The caption cells are cut to the panel and mapped onto the same
            # anchors as the data, which is what makes them comparable at all.
            #
            # Where two captions of one line land in the same column, only the
            # first speaks for it, and the rest are dropped instead of being
            # joined to it.  Joining is right for a data row -- a shifted line
            # puts a surname and a given name in one column and they are one
            # name -- but two captions in one column are two columns of the
            # printed table that the data rows failed to separate, and a
            # heading is set at the left edge of the column it labels, so the
            # first of them is the one that belongs there.  Volume III's
            # Prilog 2 heads eleven columns over the seven its data rows
            # produce; its last column reads "rod. Narod. Datum Logor OPASKA",
            # and joined it declared itself a nationality column and put a
            # repeat mark or a date into the nationality of fifty-eight people.
            hdr = []
            for cells in hdr_by_page.get(page, []):
                hs = [c for c in cells if lo <= c.col < hi]
                if not hs:
                    continue
                row: Dict[int, str] = {}
                for c, j in zip(hs, tables.column_of(hs, anchors)):
                    row.setdefault(j, c.text)
                hdr.append(row)
            blocks.append({
                "page": page, "panel": pi, "span": (lo, hi), "anchors": anchors,
                "declared": tables.header_types(hdr, len(anchors)),
                "rows": [(i, cs, tables.assign_columns(cs, anchors))
                         for i, cs in sub],
            })

    # ---- column *types* are a property of the table, not of the page
    # Geometry has to be read page by page, but the semantics do not change
    # between two pages of the same printed table, and a single page is often
    # too thin to type a column at all: a column of ditto marks with two
    # spelled-out values on the page carries almost no evidence, while the same
    # column pooled over twenty pages is unmistakable.  Pages are pooled by
    # (panel, number of columns), which is the shape of the table they show.
    pooled = defaultdict(list)
    for blk in blocks:
        pooled[(blk["panel"], len(blk["anchors"]))].extend(
            a for _, _, a in blk["rows"])
    # the repeat marks have to be recognized before the vote, or a column of
    # dittos votes for whatever the OCR made of them
    vocab_for = {key: tables.ditto_vocabulary(rows, key[1])
                 for key, rows in pooled.items()}
    for blk in blocks:
        vocab = vocab_for[(blk["panel"], len(blk["anchors"]))]
        blk["rows"] = [(i, cs, tables.apply_ditto_vocabulary(a, vocab))
                       for i, cs, a in blk["rows"]]
    pooled = defaultdict(list)
    for blk in blocks:
        pooled[(blk["panel"], len(blk["anchors"]))].extend(
            a for _, _, a in blk["rows"])
    # The captions are pooled over the same key, and for the same reason: one
    # page's header is one reading of the table, and where the OCR shifted it
    # the other pages outvote it.  A column is taken as captioned only when the
    # commonest reading of it is a caption rather than a blank.
    declared_for: Dict[Tuple[int, int], List[Optional[str]]] = {}
    for key in pooled:
        cols = [Counter() for _ in range(key[1])]
        for blk in blocks:
            if (blk["panel"], len(blk["anchors"])) != key:
                continue
            for i, d in enumerate(blk["declared"]):
                if d and i < key[1]:
                    cols[i][d] += 1
        declared_for[key] = [c.most_common(1)[0][0] if c else None for c in cols]
    types_for = {key: tables.type_columns(rows, key[1], declared_for[key])
                 for key, rows in pooled.items()}

    # Does this document print a residence column of its own?  A document-level
    # question, asked once, and the answer decides whether the locality-heading
    # fallback near the end of `_build_person` is allowed to run at all.  A
    # table that asks every person where they came from has already answered
    # the question for every row, and its section headings are therefore doing
    # something else -- so reading them as residences can only invent one.
    has_origin_column = any("origin" in types for types in types_for.values())

    # And does it divide its list by locality?  The other half of the same
    # question, asked once for the same reason; see `_sections_by_locality`.
    sections_by_locality = _sections_by_locality(ctx_by_line,
                                                 [i for i, _ in reg.lines])

    # ---- pass 2: typed rows
    typed_rows: List[Tuple[int, int, int, Dict[str, str],
                           List[tables.Cell], List[str]]] = []
    layout = []
    for blk in blocks:
        types = types_for[(blk["panel"], len(blk["anchors"]))]
        for i, cs, row in blk["rows"]:
            # The semantic type of the column each cell of this row stands in,
            # in the same order as the cells.  `_to_typed` throws the positions
            # away -- that is its job -- but one question downstream is about a
            # cell's *position* and not its value: a repeat mark at the head of
            # a row means "same surname as above" only where the column holding
            # it has no field of its own to repeat.  See `_build_person`.
            cell_types = [types[j] if j < len(types) else "other"
                          for j in tables.column_of(cs, blk["anchors"])]
            typed_rows.append((blk["page"], blk["panel"], i,
                               _to_typed(row, types), cs, cell_types))
        lo, hi = blk["span"]
        layout.append({"pdf_page": blk["page"], "panel": blk["panel"],
                       "span": [lo, hi if hi < 10 ** 6 else None],
                       "columns": blk["anchors"], "types": types,
                       "declared": declared_for[(blk["panel"],
                                                 len(blk["anchors"]))],
                       "rows": len(blk["rows"])})

    typed_rows.sort(key=lambda r: (r[1], r[2]))       # panel, then reading order

    # widest column span each panel occupies, used to decide which panel a
    # free-standing note belongs to
    span_by_panel: Dict[int, Tuple[int, int]] = {}
    for blk in blocks:
        lo, hi = blk["span"]
        a, b = span_by_panel.get(blk["panel"], (lo, hi))
        span_by_panel[blk["panel"]] = (min(a, lo), max(b, hi))

    # ---- ditto inheritance on typed values, across page breaks
    records: List[Person] = []
    last_by_panel: Dict[int, Dict[str, str]] = defaultdict(dict)
    ctx_keys = sorted(ctx_by_line)
    running = None
    ctx_pos = 0
    cur_panel = None
    # the survivor footnote in force, and the page and serial it last stood on
    foot: Optional[Tuple[str, int, Optional[int]]] = None
    for page, panel, line_index, typed, cells, cell_types in typed_rows:
        if panel != cur_panel:
            # the rows are walked panel by panel, so each panel restarts at the
            # top of the document and has to re-read the headings from there;
            # without this the second panel would inherit the *last* heading
            # the first panel saw and never see any of its own
            cur_panel, running, ctx_pos = panel, None, 0
            foot = None
        while ctx_pos < len(ctx_keys) and ctx_keys[ctx_pos] < line_index:
            running = ctx_by_line[ctx_keys[ctx_pos]]
            ctx_pos += 1
        last = last_by_panel[panel]
        resolved = {}
        for k, v in typed.items():
            if k == "name" and ocr.is_ditto(v):
                # A mark in the name column repeats the SURNAME, never the
                # whole name: `_build_person` strips it and takes the surname
                # from the row above.  Resolving it here to the last value the
                # column held gave a whole name from however far back that
                # was -- volume II's Br. 356 prints "2769. „ Risto, Spasoja"
                # with the name beside the mark in the next column, and the
                # row was exported as "Spasoje, son of Blagoja", read off a row
                # dozens of lines up; nineteen records took one stale name
                # (found by the inquiry of 2026-09-28).  The name printed
                # beside the mark is the row's own, wherever the column
                # detector filed it.
                resolved[k] = v + _name_beside_the_mark(cells, cell_types)
            elif ocr.is_ditto(v):
                if k in last:
                    resolved[k] = last[k]
            elif ocr.is_blank(v):
                pass          # a dash states that the value is unknown
            elif k == "fate" and not _FATE_WORD.match(v):
                pass          # not a fate, so not evidence of one (see above)
            elif k == "nationality":
                # The same guard, for the column next to it, and for the same
                # reason -- a nationality column is voted by majority too, and
                # the repeat marks the OCR mangled land in it just as they do in
                # the fate column.  See `tables.read_nationality`, which also
                # explains why a cell it refuses is withdrawn rather than made
                # to inherit.
                nation, rest = tables.read_nationality(v)
                if nation is not None:
                    resolved[k] = last[k] = nation
                    # "Srbin ubijen": two adjacent columns the scan ran
                    # together.  The fate half is handed on only where the row
                    # has no fate cell of its own, so a document that prints
                    # both keeps what its own fate column said, and it is put
                    # through `_FATE_WORD` on the way because the remainder of a
                    # joined cell is as likely to be a page number as a fate.
                    if (rest and typed.get("fate") is None
                            and _FATE_WORD.match(rest)):
                        resolved["fate"] = last["fate"] = rest
            elif k == "group":
                # The third column with this shape.  Volume II's Br. 356 dittoes
                # the *label* rather than the value -- see
                # `tables.read_work_group` -- and where the scan ran the mark
                # and the unit into one cell the mark was stored with it and
                # inherited from there.  The same guard, refusing rather than
                # resolving, for the same reason.
                unit, rest = tables.read_work_group(v)
                if unit is not None:
                    resolved[k] = last[k] = unit
                # "V. (Likvidiran 5.XI.44.)" is a unit and a fate in one cell,
                # and some rows print the outcome with no unit beside it at all,
                # so the fate half is read whether or not the unit half was.  It
                # is admitted only where the row has no fate cell of its own,
                # and only where `linkkit.fate`'s own vocabulary -- the one
                # every analysis in the package reads this field with --
                # recognizes what it says.  A remainder it does not recognize is
                # left in `row_raw`: this column also holds trades
                # ("(Krojac)"), places ("St. Gradiska"), a dagger and a date,
                # and scanning debris, and none of those is a fate.
                #
                # `abbreviations=False` because this is the doubtful-field case
                # that switch exists for: the remainder of a work-group cell is
                # a fate only if it says so in words, and this very document
                # numbers eight of its groups `U-` -- see `linkkit.fate.classify`.
                if (rest and typed.get("fate") is None
                        and fate.classify(rest, abbreviations=False) != fate.UNKNOWN):
                    resolved["fate"] = last["fate"] = rest
            else:
                resolved[k] = v
                last[k] = v
        printed = None
        if printed_pages and 1 <= page <= len(printed_pages):
            printed = printed_pages[page - 1]
        p = _build_person(book, seg, line_index, page, printed, cells, resolved,
                          panel, running, default_camp, last, has_origin_column,
                          sections_by_locality, cell_types)
        if p is None:
            continue
        # A per-document constant, so it is set here rather than threaded
        # through `_build_person` as a further argument that every row would
        # carry and no row would use.
        p.camps_named = camps_named
        p.profile = f"columnar/{reg.mode}"
        if reg.mode == "unnumbered":
            # the list prints no running number, so anything that reads as one
            # is a footnote marker or a stray figure, not this person's serial
            p.serial = p.serial_raw = None
        # ---- is this row inside a survivor footnote?
        #
        # :func:`_survivor_footnotes` says where such a block opens; this says
        # where it closes, and it has to be said here rather than there because
        # the answer is a property of the records.  Two things close it, and
        # between them they close all four correctly.
        #
        # A page break closes it because a footnote belongs to the page it is
        # printed at the foot of: Prilog 9's survivors end with Zavrnik on PDF
        # page 646 and the victim list resumes overleaf, and there the numbering
        # gives no signal at all -- the footnote's last serial is 13 and the
        # first victim overleaf is 14, so read as figures the two lists join
        # seamlessly.  Only the page says otherwise, and the page is right.
        #
        # A serial that does not continue the footnote's own count closes it
        # because a footnote set in the middle of a page ends where the victim
        # list picks its numbering back up: Prilog 13's seven returning
        # villagers are numbered 1 to 7 and the row under them is 50, which is
        # where the column above them had got to.  Prilog 12 and Prilog 14 need
        # neither test, their footnotes running to the end of the document.
        if line_index in footnotes:
            foot = (footnotes[line_index], page, None)
        if foot is not None:
            heading, foot_page, prev_serial = foot
            if page != foot_page or (prev_serial is not None
                                     and p.serial != prev_serial + 1):
                foot = None
            else:
                foot = (heading, foot_page, p.serial)
                p.list_context = heading
                add_flag(p, "survivor_footnote")
        if line_index in notes and not p.fate:
            col, word, date = notes[line_index]
            lo, hi = span_by_panel.get(panel, (0, 10 ** 6))
            if lo <= col < hi:
                p.fate = word
                if date:
                    p.fate_date = date
                add_flag(p, "fate_from_note")
        records.append(p)

    reversed_order = _fix_name_order(records)

    report = {
        "name_order_reversed": reversed_order,
        "rows_detected": len(reg.lines),
        "row_density": round(reg.density, 3),
        "mode": reg.mode,
        "fate_notes": len(notes),
        "layout": layout,
        "records": len(records),
        "usable": sum(1 for p in records if is_usable(p)),
        "expected_count": expected_count(seg.title),
    }
    return records, report


# The Serbo-Croatian patronymic surname suffixes, in two strengths, because the
# two questions asked of them below tolerate error very differently.
#
# _SURNAME_SUFFIX also accepts the ending with its diacritic lost, which is the
# commonest single thing these scans do to a name.  It is used for the
# *document's* order: a majority over hundreds of rows, counted on both sides
# and carried by three to one, in which a stray hit costs a fraction of a vote
# while refusing the flattened spellings costs the vote its evidence.
# Requiring the diacritic there put volume III's Br. 156 below the threshold,
# and the rows of it whose own ending says nothing were left reversed.
#
# _SURNAME_ENDING requires the diacritic, and decides a single row alone.
# There is no majority to absorb an error, and there is a given name in this
# corpus that ends in a bare -ic: Moric, the Sephardi form of Moritz, borne by
# a great many of the men in these volumes.  The permissive pattern read
# "Kohen Moric" -- surname first, exactly as printed -- as a reversed row,
# and filed 122 people under the surname *Moric*, one in every seven rows it
# moved.  It is also the pattern that keys on the scan rather than on the page,
# which is the thing this parser is not allowed to do: -ic is not a
# Serbo-Croatian ending, it is -i\u0107 photographed badly.
_SURNAME_SUFFIX = re.compile(r"(?:i[c\u0107]|vi[c\u0107]|ski|ska)$", re.I)
_SURNAME_ENDING = re.compile(r"(?:i\u0107|vi\u0107|ski|ska)$", re.I)


def _ending_marks_given_field(surname: str, given: str) -> Optional[bool]:
    """Does the ending say the *given-name* field is holding the family name?

    ``True`` if it does, ``False`` if it says the surname field is holding it,
    ``None`` where it says nothing -- both fields carry the ending, or neither
    does, and the row has to be decided by something else.

    The rule is stated once and asked in two places, which is the point of the
    function.  :func:`_fix_name_order` asks it of a finished record and swaps
    the fields; :func:`_build_person` asks it of the record a repeat mark
    points back at, before handing a surname down to the row below.  Those two
    have to agree, and they used not to: the reversal is a pass over the
    finished list while the inheritance happens as the list is being read, so
    a row that inherited from "Zivko \u0110uri\u0107" was handed *Zivko* -- the given
    name -- and kept it, because the swap that put \u0110uri\u0107 in the surname field
    ran afterward and had no reason to revisit the rows below.
    """
    if not surname or not given:
        return None
    on_surname = bool(_SURNAME_ENDING.search(surname))
    on_given = bool(_SURNAME_ENDING.search(given))
    if on_surname == on_given:
        return None
    return on_given


def _set_in_capitals(field: str) -> bool:
    """Did the printer set this name field in capitals?

    Some of these lists mark the surname by case instead of by position, and
    then print it second: volume II's Br. 293 sets "Katica FERENC", "Mira
    GRUBI\u0160A", "\u0110uro MATI\u0106" for sixty-five people.  Case is the only thing on
    the page that says which of the two words is the family name, so it has to
    be read, and reading it is reading the *printing* and not the scan -- a
    better photograph of the same page still shows a word in capitals.

    A majority of the letters is enough, and has to be, because these scans
    lose one capital out of a word set wholly in them with some regularity:
    "RUP\u010cI\u0106" comes back as ``RUPClC`` and "FILIPOVI\u0106" as ``FILIPOVlC``, the
    tall letters being read as a lowercase l.  Demanding every letter would
    refuse a quarter of Br. 293 and leave those people reversed inside a list
    the rest of which had been put right.  Being wrong in the other direction
    costs little, because this test never decides a row by itself: see
    :func:`_fix_name_order`, where it is asked only of documents that have
    already been shown to mark their surnames this way.

    A Roman numeral is excluded outright.  These lists set the month in Roman,
    and a column that spills leaves "IX" and "VII" standing in a name field;
    ``LIC`` is refused with them, which costs nothing, because refusing the
    evidence only means the row is decided by something else.
    """
    letters = [c for c in field if c.isalpha()]
    if len(letters) < 2 or ocr.roman_to_int(field) is not None:
        return False
    return sum(1 for c in letters if c.isupper()) * 2 > len(letters)


def _declared_order(p: Person) -> Optional[Tuple[bool, bool]]:
    """What :data:`declared_lists.NAME_ORDER` says of this row, if anything:
    ``(printed given name first, said of this row by serial)``."""
    declared = declared_lists.name_order(p.book, p.document_key)
    if declared is None:
        return None
    order, exceptions, _why = declared
    given_first = order == "given"
    if p.serial in exceptions:
        return (not given_first, True)
    return (given_first, False)


def _fix_name_order(records: List[Person]) -> bool:
    """Swap the two name fields where the list printed "Given Surname".

    Most of these rosters print the surname first, and the splitter assumes it.
    A few do not -- volume III's Prilog 15 ("Grubic\u0301 D. Ana" is set as
    "Ana Grubi\u0107"), volume I's Br. 138 ("Jula Bo\u017ei\u0107, doma\u0107ica") -- and
    there the two fields come out swapped, which is silently fatal for linkage:
    the surname is the field everything blocks on.

    The evidence is the patronymic ending.  Where exactly one of a row's two
    name fields carries it, that field is the surname and the row is ordered
    accordingly whatever the rest of the document does; where both carry it or
    neither does, the row falls back to the order the document as a whole is
    printed in, decided by the same margin as before -- the ending has to
    appear on at least two fifths of the given names and at least three times
    as often there as on the surnames.  The two tests do not read the ending
    with the same strictness, and the comment above says why.

    Where the ending says nothing about either field, the *case* is asked next,
    but only of a document that has first been shown to mark its surnames that
    way: a list can carry the distinction in capitals instead of in position,
    and volume II's Br. 293 does exactly that for sixty-five people ("Katica
    FERENC", "Mira GRUBI\u0160A", "\u0110uro MATI\u0106").  It is the only such list in the
    corpus, and reading it moves 53 records that no other evidence reaches --
    these are Croatian and Hungarian surnames with no patronymic ending between
    them.  See :func:`_set_in_capitals` for what counts as capitals.

    Reading the row first, and the document only as a fallback, is the whole
    change.  The order is a property of the printed *line*, and these lists do
    not hold to one: volume III's Prilog 13 sets thirteen entries as "Jovan
    Pavkovi\u0107" and then, from item 39 on the same page, "Mari\u0107 Stojana Nada".
    A single verdict for the document is wrong for one of the two groups by
    construction.  It was also wrong more often than that in the other
    direction, because the document-wide margin is deliberately wide: volume
    II's Br. 277 ("Martin Kova\u010devi\u0107, bio u Kamni\u010dkom partizanskom odredu"),
    volume I's Br. 188 ("Ru\u017ea Stankovi\u0107") and volume I's Br. 145 are printed
    given-name-first throughout and none of them reached it.  Measured over the
    corpus the row-level reading moves 370 records in twenty-three documents
    that the document-level rule left reversed, and puts back 11 that it had
    reversed wrongly -- eight in Prilog 15, where "Radenkovi\u0107 Boja" and four of
    her family are set surname-first inside a list that is otherwise not.

    Every record that is swapped says so in ``flags``, so nothing here is
    hidden from a reader checking the corpus against the page.  The returned
    flag reports the *document's* order, which is what the per-document report
    has always meant.
    """
    pairs = [p for p in records if p.surname and p.given_name]
    document_reversed = False
    marks_by_case = False
    if len(pairs) >= 10:
        on_surname = sum(1 for p in pairs if _SURNAME_SUFFIX.search(p.surname))
        on_given = sum(1 for p in pairs if _SURNAME_SUFFIX.search(p.given_name))
        document_reversed = (on_given >= 0.4 * len(pairs) and
                             on_given >= 3 * max(1, on_surname))
        # A document can also mark its surnames by case instead of by position,
        # and the same margin decides whether this one does.  Volume II's Br.
        # 293 is the only one in the corpus that does: 53 of its 65 rows set the
        # second name field in capitals and one sets the first.  The margin is
        # what keeps the lists that print *both* fields in capitals out --
        # volume I's Br. 103 and Br. 180 and volume III's Prilog 11 are set that
        # way and their two sides tie, so case tells nobody anything there.
        caps_on_surname = sum(1 for p in pairs if _set_in_capitals(p.surname))
        caps_on_given = sum(1 for p in pairs if _set_in_capitals(p.given_name))
        marks_by_case = (caps_on_given >= 0.4 * len(pairs) and
                         caps_on_given >= 3 * max(1, caps_on_surname))
    for p in records:
        swap = document_reversed
        # A document whose order a person has read and declared (see
        # :data:`declared_lists.NAME_ORDER`) takes that order in place of the
        # margin; a row declared by its serial takes it outright.  A row whose
        # surname came down from a repeat mark already holds the surname in the
        # surname field -- the hand-down below reads the declaration too -- and
        # is not swapped.
        declared = _declared_order(p)
        by_declaration = False
        if declared is not None:
            swap, by_declaration = declared[0], True
            if "surname_inherited" in (p.flags or "").split(","):
                swap = False
        if declared is not None and declared[1]:
            pass
        elif p.surname and p.given_name:
            by_ending = _ending_marks_given_field(p.surname, p.given_name)
            if by_ending is not None:
                swap, by_declaration = by_ending, False
            # The ending is the stronger evidence and is consulted first: it is
            # a fact about the name, while case is a fact about the typesetting
            # of one list, and where the two disagree the name wins.
            #
            # The case reading is applied row by row even though the document
            # decided it, and only where exactly one of the two fields carries
            # the capitals.  That is not caution but accuracy: the rows of Br.
            # 293 that carry no capitals at all are the ones where the surname
            # never reached a name field -- "Slavko MIKULIC \u2014 Jasenovac" was cut
            # at the dash and left holding a camp -- and swapping those would
            # move a place name into the field the linkage blocks on.
            elif marks_by_case and (_set_in_capitals(p.given_name) !=
                                    _set_in_capitals(p.surname)):
                swap = _set_in_capitals(p.given_name)
                by_declaration = False
        if swap:
            p.surname, p.given_name = p.given_name, p.surname
            add_flag(p, "name_order_reversed")
            if by_declaration:
                add_flag(p, "name_order_declared")
    return document_reversed


def _to_typed(row: Dict[int, str], types: List[str]) -> Dict[str, str]:
    """Collapse a positional row into ``{semantic type: value}``.

    Several columns can share a type (two name fragments, a fate word and its
    date); they are joined in reading order, which is how the line reads.  A
    ditto mark is dropped from such a join -- "„ IX" is a repeat sign belonging
    to one column standing next to a value belonging to another, not a value in
    its own right -- unless every fragment is a ditto, in which case one is kept
    so that the inheritance step downstream still fires.

    The name is the one type the mark is kept in, in the place it was printed.
    A list that gives the surname and the given name a column each marks the
    repeated surname in its own column, so the two fragments arrive here as
    "„ And\u0111a" or as "Goja „" -- and which of the two it is says which half of
    the name was repeated.  :func:`_build_person` reads exactly that, on either
    side (see the loop above ``raw_name = ocr.despace(...)``), and then strips
    the mark itself; dropping it here left that reading nothing to read, so a
    lone given name was filed as a surname and refused for want of the other
    half.  Three documents are printed this way and between them they were
    losing 146 people: volume I's Br. 188, Br. 223, and Br. 231.
    """
    out: Dict[str, List[str]] = defaultdict(list)
    for ci in sorted(row):
        text = row[ci].strip()
        if not text:
            continue
        t = types[ci] if ci < len(types) else "other"
        out[t].append(text)
    typed = {}
    for k, vals in out.items():
        if k == "name":
            typed[k] = " ".join(vals).strip()
            continue
        real = [v for v in vals if not ocr.is_ditto(v)]
        typed[k] = " ".join(real).strip() if real else vals[0]

    # "ubijen 08. 1942." is a fate and a date set in one cell.  Separating them
    # here rather than in the row builder matters: the fate cell of the next
    # twenty lines is a ditto, and if the date traveled with the fate it would
    # be copied down onto rows whose own date column says something else.
    m = _FATE_DATE.match(typed.get("fate", ""))
    if m:
        typed["fate"] = m.group(1)
        typed.setdefault("date", m.group(2))
    return typed


#: Column types in which a repeat mark can be a statement about the *surname*.
#:
#: A ditto says the printer did not set this column again, so which column it
#: stands in is what says which field it repeats.  Three column types can carry
#: a mark that means the surname, and they are here:
#:
#: * ``name`` -- the mark is in the name column itself, which is the plain case;
#: * ``other`` -- a narrow column the table gives no other use, printed for no
#:   purpose but to hold the mark (volume II's Br. 355 and Br. 356 set the
#:   surname against the running number and the repeats in such a column);
#: * ``serial`` -- the same, where the mark was printed close enough to the
#:   running number that the geometry read the two as one column.  A running
#:   number is never itself repeated, so a mark there is not about the number.
#:
#: Every other column type names a field of its own -- a status or rank, a work
#: group, a nationality, a father, a place, a year, a date, a fate -- and a mark
#: standing in one of those repeats *that* field and says nothing about the
#: name.  Volume III's Br. 154, the Stara Gradiska dental day-book, is the case
#: that made the distinction necessary: it prints
#: ``serial | date | status | name | procedure`` and dittoes the *status*, so
#: every marked row was being handed the surname of the row above.  Where the
#: name cell printed two tokens the guard further down canceled it again, but
#: where the day-book printed a bare surname -- ``Pinto``, ``Juras``,
#: ``Grubesic`` -- nothing did, and the bare surname was filed as a given name
#: under a fabricated one.
#:
#: The test is on the table's own column types and not on what the mark looks
#: like, so a re-OCR that reads the marks better changes how often it fires and
#: not what it decides.
_MARK_MAY_MEAN_THE_SURNAME = frozenset({"name", "other", "serial"})


def _name_beside_the_mark(cells, cell_types) -> str:
    """The name printed right after a repeat mark in the name column, or "".

    " Risto, Spasoja" for ``['2769.', '„', 'Risto, Spasoja', '„ V.']`` typed
    serial, name, group, group: the name stands in the cell after the mark and
    the column detector filed it with the work group.  Only the one cell
    directly after the mark, only if it reads as a name and is not itself a
    mark; otherwise nothing, and the row names no one rather than someone else.
    """
    types = list(cell_types or [])
    for j, cell in enumerate(cells):
        if j < len(types) and types[j] == "name" and ocr.is_ditto(cell.text):
            if j + 1 < len(cells):
                text = cells[j + 1].text.strip()
                # after a repeated surname the given name alone is a whole
                # entry ("116. " Josip"), so one name word is enough here
                if (text and not ocr.is_ditto(text.split(" ", 1)[0])
                        and (_looks_like_name(text)
                             or (" " not in text and tables.is_name_token(text)))):
                    return " " + text
            return ""
    return ""


def _stands_left_of_the_name(cell_types: Optional[Sequence[str]],
                             kind: str) -> bool:
    """Did this row's ``kind`` cell come from a column left of the name's?

    ``cell_types`` is the semantic type of the column each of the row's cells
    stands in, in printed order, as `parse_document` assembles it; `_to_typed`
    keeps only the types and throws the order away, so this is the one thing
    that can still be asked about *where* on the line a value was set.

    False whenever the row does not print both, which is the honest answer: a
    row with no name cell states no name for the value to stand before or
    after, and a row the caller did not hand types for cannot be asked at all.
    """
    types = list(cell_types or [])
    if kind not in types or "name" not in types:
        return False
    return types.index(kind) < types.index("name")


def _build_person(book, seg, line_index, pdf_page, printed_page, cells, typed,
                  panel, context, default_camp, last,
                  has_origin_column: bool = False,
                  sections_by_locality: bool = True,
                  cell_types: Optional[Sequence[str]] = None
                  ) -> Optional[Person]:
    row_text = ocr.squeeze(" ".join(c.text for c in cells))
    # This panel is the document's own provenance footnote, so no part of it
    # names one of the document's people.  Tested before anything is read out
    # of the row: the citation carries a registration number and a date, and
    # those would otherwise be stored -- and, being stored, inherited by every
    # dittoed row beneath.
    #
    # `find_rows` now drops such a line before it gets here, and across the
    # three volumes this test no longer fires: it is reached 14,651 times and
    # is true none of them.  It is kept because it is not the same test.  That
    # one is anchored to the start of the whole line, so on a two-panel page it
    # would leave a footnote set beside a name alone -- rightly, since dropping
    # the line would take the name with it.  Here the panels have been
    # separated and each is judged on its own, which is the only place that
    # arrangement can be caught.  No page in this corpus is set that way; the
    # cost of being ready for one is this comment and one comparison per row.
    if _is_source_footnote(row_text):
        return None
    p = Person(
        book=book.id, volume=book.volume,
        document_key=seg.key, document_number=seg.number,
        document_series=seg.series, document_title=seg.title,
        # the page this row is printed on, not the page the document opens on
        printed_page=printed_page if printed_page is not None else seg.printed_page,
        pdf_page=pdf_page,
        archival_signature=seg.signature,
        panel=panel, list_context=context, camp=default_camp,
        row_raw=row_text,
        profile="columnar",
    )

    serial_text = typed.get("serial", "")
    if serial_text:
        m = tables._SERIAL.match(serial_text) or tables._SERIAL_INLINE.match(serial_text)
        p.serial_raw = serial_text
        if m:
            p.serial = int(m.group(1))

    # A column is typed by majority vote, so some of its cells hold something
    # else, and stripping the punctuation out of those manufactures a number
    # that was never printed: a full birth date in an age column ("27.IX.1921.")
    # became the age 271921, and a stray "1872. g. 5" in a year column became
    # the birth year 18725.  Read the year out of such a cell if there is one
    # and otherwise record nothing; the cell as printed is still in ``row_raw``.
    if "year" in typed:
        p.birth_year = _birth_year(typed["year"])
        if p.birth_year is None:
            add_flag(p, "year_not_a_year")
        # Volume III's Prilog 15 sets its prose in the column the vote calls
        # the year -- "Ro\u0111en 1909. godine u Grabovcima op\u0161tina Ruma, oteran
        # ..." -- so the place the sentence names after the year is read here,
        # on the terms of _PROSE_BIRTH_PLACE, where the participle is printed
        # and stands in front of the very year the column gave.
        m = _INLINE_BORN.search(typed["year"])
        if (m and p.birth_year and _inline_born_year(m)[0] == p.birth_year
                and not p.birth_place):
            born_in = prose_birth_place(typed["year"][m.end():])
            if born_in:
                set_prose_birth_place(p, born_in)
    if "age" in typed:
        digits = re.sub(r"[^\d]", "", typed["age"])
        if digits and int(digits) <= 120:
            p.age = digits
        else:
            p.birth_year = p.birth_year or _birth_year(typed["age"])
            add_flag(p, "age_not_an_age")
    if "regno" in typed:
        p.camp_reg_no = typed["regno"]
    if "group" in typed:
        # Already cut down to the unit by `tables.read_work_group` in the
        # resolver above, which is where it has to happen: a cell this branch
        # rejected would still have been handed to the rows below as the thing
        # their repeat marks inherit.
        p.work_group = typed["group"]
    if "nationality" in typed:
        p.nationality = typed["nationality"].strip(" .")
    if "fate" in typed:
        text = typed["fate"].strip(" .,")
        m = _TRAILING_DATE.search(text)
        if m:
            p.fate_date = m.group(1).strip(" .,")
            text = text[:m.start()].strip(" .,")
        p.fate = text or None
    if "date" in typed:
        # a date column of the row's own outranks anything inherited with the
        # fate word
        if p.fate:
            p.fate_date = typed["date"].strip(" .")
        else:
            p.entry_date = typed["date"].strip(" .")
    if "place" in typed:
        # see tables.looks_like_place: a place column holds repeat marks and
        # stray initials too, and storing those as a birth place puts "tt" and
        # "11" into a linkage field
        if not tables.looks_like_place(typed["place"]):
            add_flag(p, "place_column_not_a_place")
        elif _stands_left_of_the_name(cell_types, "place"):
            # A birth place is printed *after* the name.  Every list in these
            # volumes sets the line as running number, then name, then the
            # particulars, and the place of birth is one of the particulars;
            # nothing is set before the name but the number that counts the
            # lines and the mark that repeats the one above.  So a cell in a
            # column standing to the left of the name column is not a birth
            # place however much it is shaped like one, and it is withheld and
            # flagged rather than guessed at -- the printed line is still in
            # `row_raw`.
            #
            # A lone capitalized word is shaped exactly like a place, which is
            # why the column vote calls these columns `place` in the first
            # instance, and the vote has no way to know better: it sees the
            # shape and not the position.  Volume II's Br. 293 is a letter
            # whose body lists the officers the partisans offered in exchange,
            # setting each man's rank in the genitive against his name --
            # "Nadsatnika BUDANlC Berislava", "Satnika NOVOSELlC Vladimira",
            # "Poru\u010dnika SABLJlC Branka", "Narednika MATETlC Ivana" -- and all
            # four ranks were being asserted as places of birth.  Volume III's
            # Br. 205, a daily strength return that counts women by religion,
            # sets "Rimokatolici", "Grkokatolici" and "Muslimani" in the same
            # position and had them read the same way.
            #
            # The test is on the table's own columns, so a re-OCR that reads
            # these pages better changes how often it fires and not what it
            # decides.  It is deliberately made here, where a *field* is
            # populated, and not in `tables.type_columns`, where the column
            # would be retyped: retyping changes which cells the row builder
            # reads and so which rows survive at all, and in Br. 205 it admits
            # fourteen rows of a statistical table as people.  Refusing the
            # field leaves every other decision about the row exactly as it
            # was.
            add_flag(p, "place_column_left_of_the_name")
        else:
            p.birth_place = typed["place"]
    if "occupation" in typed:
        # Read before either test below, because both of them end in the cell
        # being withheld and the age is printed in it.  See _INLINE_AGE: the
        # sentence Br. 103 sets in this column opens with the man's age, and the
        # page has no age column to read it from.  Stored only where no column
        # has already given one, for the reason _INLINE_BORN is: a document that
        # prints both keeps what its own table said.
        m = _INLINE_AGE.search(typed["occupation"])
        if m and not p.age:
            p.age = m.group(1)
            add_flag(p, "age_from_prose_row")
        # And where the man lived, read from the same sentence and on the same
        # terms.  See _inline_origin for the tests: 54 of Br. 103's rows state
        # it, the value is a last residence and not a birthplace, and it is
        # stored as printed.
        _, place = _inline_origin(typed["occupation"])
        if place and not p.origin_place:
            p.origin_place = place
            add_flag(p, "origin_place_from_prose_row")
        # A clinical day-book has no occupation column.  Volume I's Br. 154 is
        # the dental clinic of Stara Gradi\u0161ka, and what it prints beside each
        # name is the patient's camp status or military rank -- "zatoc.",
        # "vodnik", "ust. du\u017enos." -- and then the procedure performed:
        # "pregl.", "extr.", "bru\u0161enje", "plomb.".  `cell_type` files both
        # under `occupation` because that is where any lower-case cell it
        # cannot otherwise place ends up, so 822 of the document's 826 people
        # were exported with a trade none of them is recorded as having;
        # eighty-five of them were "zatoc. pregl."
        #
        # Withheld rather than refiled.  This parse has no field for a camp
        # status and none for a dental procedure, and inventing two for one
        # document would be worse than leaving the words in `row_raw`, which is
        # where they still are.  It is the rule `_HEADER_TYPES` already states
        # for a caption there is no field for -- a fabricated occupation is
        # worse than a dropped citizenship -- applied to a document that prints
        # no caption at all.
        #
        # The test is the edition's own title for the document rather than the
        # document's key, so it says what kind of record this is instead of
        # naming one file, and a re-scan cannot change its answer.
        #
        # The second test is the per-cell one every other typed column already
        # has (see tables.looks_like_occupation): the column vote speaks for the
        # column and not for each of its cells, and where the cell reads as a
        # work group, a place, a patronymic or as nothing at all, it is that and
        # not a trade.  Both tests raise the same flag because both say the same
        # thing -- the column was read and what stood in it was not an
        # occupation -- and neither refiles the value, for the reason above.
        # A column with no caption that states what happened to the person is a
        # fate column, whatever the cell vote made of it.  Volume III's Prilog
        # 16 is a village SUBNOR's list of the victims of fascist terror from
        # Adasevci, and beside forty-eight of its hundred and fifty-four names
        # it prints "str. u Jasen." -- set once in the first row and dittoed
        # down.  `cell_type` files it under `occupation` for the reason it files
        # everything lower-case it cannot otherwise place, so those forty-eight
        # were exported with a trade nobody has and with the fate the page
        # states left empty: the document said the person died and the record
        # did not.
        #
        # Refiled here rather than withheld, which is the opposite of what Br.
        # 154's camp statuses got two branches down, and the difference is that
        # there *is* a field for this one.  Withholding was right there because
        # the parse has no field for a dental procedure; inventing one for a
        # single document would have been worse than leaving the words in
        # `row_raw`.  `fate` already exists, is already read by every analysis
        # that asks whether a source records a death, and is exactly what the
        # column holds.
        #
        # The text is stored as printed.  "str." is either *streljan* or
        # *stradao* and the page does not say which; :func:`linkkit.fate.classify`
        # decides only what the two agree on, and the abbreviation stays visible
        # in the field so that a reader can see what was and was not read.  See
        # :data:`linkkit.fate.DEATH_MARKERS` for why the choice is not idle.
        #
        # `opens_with_death` and not `classify` because a cell may hold two
        # things: Prilog 2's "trg- \u201e Umro u Splitu" states a death *after* a
        # shortened trade, and refiling that whole cell would destroy the trade
        # to record the death. Only a cell that begins with the fate is one.
        #
        # `not p.fate` because a document that prints both a fate column and a
        # fate keeps what its own fate column said; this fills a silence, it
        # does not overrule a statement.
        if fate.opens_with_death(typed["occupation"]):
            if not p.fate:
                p.fate = typed["occupation"].strip()
                add_flag(p, "fate_from_occupation_column")
            else:
                add_flag(p, "occupation_column_not_an_occupation")
        elif tables.type_from_title(seg.title) == "infirmary day-book":
            add_flag(p, "occupation_column_not_an_occupation")
        elif tables.looks_like_occupation(typed["occupation"]):
            p.occupation = typed["occupation"]
        else:
            add_flag(p, "occupation_column_not_an_occupation")
    # Types only a printed caption can produce.  No vote over cell shapes can
    # tell a father's name from a person's name, a last residence from a place
    # of birth, or a religion from a nationality; where the table says which it
    # is, the value goes to the field the table named and nowhere else.
    if "origin" in typed:
        # Same test, and here it also lets the locality heading below stand in:
        # a document that prints both a heading and an unreadable residence
        # column keeps the heading rather than the column's debris.
        if tables.looks_like_place(typed["origin"]):
            p.origin_place = typed["origin"]
        else:
            add_flag(p, "origin_column_not_a_place")
    if "religion" in typed:
        p.religion = typed["religion"].strip(" .")
    if "sex" in typed:
        # A column captioned "Spol" does not always hold one.  Volume III's
        # Br. 21 prints marital status under that heading -- "o\u017eenjen",
        # "udata", "udovica" -- and every one of those does fix the person's
        # sex in Serbo-Croatian, which is exactly why it must not be recorded
        # here: reading it off the grammatical gender is an inference about the
        # person, and this field is defined as what the source states.  What
        # does not name a sex is dropped and flagged; the line is in ``row_raw``.
        p.sex = _SEX.get(typed["sex"].strip(" .").lower())
        if p.sex is None:
            add_flag(p, "sex_column_not_a_sex")

    raw_name = typed.get("name", "")
    if not raw_name and _looks_like_name(typed.get("other", "")):
        raw_name = typed["other"]
    # The name column is not always holding a name, and where what it holds is
    # the *label* of another column the value has to go before the join below,
    # not after it.  See `tables.is_group_label` for the page and the count.
    # Dropped rather than moved to `work_group`: a label states no unit, so
    # there is nothing in it to move, and the row's own group cell has already
    # been read by the time this runs.
    if tables.is_group_label(raw_name):
        raw_name = ""
        add_flag(p, "name_column_not_a_name")
    # "12. Babić" against the number and "Ivan" in the next column are one name
    # printed in two places; so is "12. Abeles David" on its own.
    tail = tables.serial_tail(serial_text)
    if tail:
        # Unless what the name column holds opens with a repeat mark.  A mark
        # is a statement that a value was not set again, and it can only be
        # that about the column it stands in; where the serial cell has already
        # carried the whole name, the column it stands in is some other one and
        # what follows the mark belongs to that column too.  Br. 356 serial
        # 3423 reads "Weiss Valter, Moritza" against the number and "» I ." in
        # the misplaced caption column beside it, and joining the two produced
        # "Weiss Valter, Moritza » I" -- a name nobody had, and one that then
        # cost the patronymic, because "Moritza » I" is not a patronymic.
        # Twelve records in the corpus join a mark this way and no record loses
        # anything real by the join being refused: the strip loop below takes a
        # mark off either end of a name, and this is the same rule for the one
        # place a mark can hide from it, the middle of a join.
        #
        # "the serial cell has already carried the whole name" has to be tested
        # for, not assumed from `tail` being non-empty.  Br. 231 sets "81. --"
        # against the number and "„ Milorad" beside it: the tail is the
        # printer's dash, the name column is carrying the only name there is,
        # and refusing it would delete the person.
        head = raw_name.split(" ", 1)[0].strip(" '\u2019")
        if (head and ocr.is_ditto(head)
                and any(c.isalpha() for c in tail)):
            raw_name = ""
            add_flag(p, "name_column_not_a_name")
        raw_name = f"{tail} {raw_name}".strip()

    # a leading "12. Surname Given" cell carries both the serial and the name
    m = tables._SERIAL_INLINE.match(raw_name)
    if m and p.serial is None:
        p.serial = int(m.group(1))
        p.serial_raw = m.group(0).strip()
        raw_name = raw_name[m.end():].strip()

    # A ditto standing where the surname should be means "same surname as the
    # line above".  It is looked for in the row's own cells rather than only at
    # the head of the name column, because the printer sets the first line of a
    # run as one piece ("Kohen Moric, Jakoba") and gives only the repeats a
    # mark of their own -- which then sits in a narrow column to the left of the
    # given names, and so never reaches the name column at all.
    #
    # Which column the mark stands in is therefore asked as well, because that
    # is what says *which field* it repeats.  See `_MARK_MAY_MEAN_THE_SURNAME`.
    head_cells = [c.text for c in cells]
    head_types = list(cell_types or [])
    head_types += ["other"] * (len(head_cells) - len(head_types))
    if head_cells and (tables._SERIAL.match(head_cells[0]) or
                       tables._SERIAL_INLINE.match(head_cells[0])):
        head_cells = head_cells[1:]
        head_types = head_types[1:]
    inherit = (bool(head_cells) and ocr.is_ditto(head_cells[0])
               and head_types[0] in _MARK_MAY_MEAN_THE_SURNAME)
    # "1. \u2014 Petrovac Mile": the dash is the printer separating the running
    # number from the name.  It is neither part of the name nor a repeat mark.
    while raw_name and ocr.is_blank(raw_name.split(" ", 1)[0]):
        _, _, raw_name = raw_name.partition(" ")
        raw_name = raw_name.strip()
    # The mark can stand on either side of what is printed.  Most lists set
    # "Surname Given" and mark the repeated surname on the left, but some --
    # volume I's Br. 188 among them -- set the given name first and mark the
    # repeated surname on the right ("65  Goja  \u201e  20").  Either way the mark
    # is not a name: left unstripped it was being stored as the given name of
    # forty people.
    while raw_name:
        head, sep, rest = raw_name.partition(" ")
        if ocr.is_ditto(head.strip(" '\u2019")):
            inherit = True
            raw_name = rest.strip()
            continue
        rest, sep, tail_tok = raw_name.rpartition(" ")
        if sep and ocr.is_ditto(tail_tok.strip(" '\u2019")):
            inherit = True
            raw_name = rest.strip()
            continue
        break

    raw_name = ocr.despace(ocr.squeeze(raw_name))
    m = _INLINE_FATE.search(raw_name)
    if m:
        raw_name = raw_name[:m.start()].strip()
        if not p.fate:
            p.fate = m.group(1).rstrip(".")
            p.fate_date = ocr.squeeze(m.group(2)).strip(" .,")
            add_flag(p, "fate_from_name_cell")
    # See _INLINE_BORN.  Tested after the fate, because on a cell that carries
    # both the fate is set last and cutting at the birth year first would take
    # it with it.  The cut is made whether or not the year is stored, since what
    # follows the word is a sentence about the person and not the person's name;
    # the year is stored only where no column has already given one, so a
    # document that prints both keeps what its own table said.
    #
    # Two more of the printer's words are read here, on the same terms and for
    # the same reason: two documents set their list as one prose sentence per
    # person and print the age and the last residence inside that sentence,
    # where no column can reach them.  Volume III's Br. 248 -- the exhumation
    # report from Stara Gradi\u0161ka -- sets "1. Petrovi\u0107 Du\u0161an, 26 god., iz
    # Zemuna", and volume II's Br. 277 sets "2. Ilija Pavlovi\u0107, star 18 godina
    # iz Drenovaca".  Between them 45 stated ages and 263 stated residences were
    # on the page and in none of the exports.
    #
    # All three searches run on the same string and the cut is made once, at the
    # earliest of them, because the words come in no fixed order: Br. 277 prints
    # "ro\u0111en 1920, iz Balatuna", so cutting at "ro\u0111en" first would take the
    # residence away before it could be read.
    cut = len(raw_name)
    m = _INLINE_BORN.search(raw_name)
    if m:
        cut = m.start()
        year, abbreviated = _inline_born_year(m)
        if not p.birth_year:
            p.birth_year = year
            add_flag(p, "birth_year_from_name_cell")
            if abbreviated:
                add_flag(p, "birth_year_after_abbreviation")
        # And the place the sentence goes on to name, on the same terms: only
        # where no column gave one.  See _PROSE_BIRTH_PLACE.
        born_in = prose_birth_place(raw_name[m.end():])
        if born_in and not p.birth_place:
            set_prose_birth_place(p, born_in)
    m = _INLINE_AGE.search(raw_name)
    if m:
        cut = min(cut, m.start())
        if not p.age:
            p.age = m.group(1)
            add_flag(p, "age_from_name_cell")
    # The same reader the trade column's prose rows go through; see it for the
    # tests.  Here the cut is made only where the clause was accepted, unlike
    # the two above, because "iz" is a word of two letters and a match this
    # reader rejected is as likely to be a bad scan of something else as a real
    # preposition: nothing is thrown away on the strength of a match that was
    # not good enough to store.
    start, place = _inline_origin(raw_name)
    if place is not None:
        cut = min(cut, start)
    else:
        # And where the sentence says only "the same", the place the sentence
        # above named.  See :data:`_SAME_AS_ABOVE` for the two tests; the cut is
        # made on a match whether or not there turns out to be anything to
        # inherit, because unlike "iz" this match is not in doubt and the word is
        # no part of anybody's name.  Eighty-five of these rows were exported
        # with "isto" filed as the father's name and refused there.
        #
        # What is inherited is the row *directly* above, which is the whole of
        # what the word claims.  The carry below is therefore reset on every row,
        # including the rows that state no place at all -- Br. 277's 250th entry,
        # "Vukeli\u0107 Jela, oterana pre 1 god. u Jasenovac", names none -- so that
        # the word can never reach past a silent entry to one further up and
        # attribute to a person a village the page does not connect them with.
        # Where the row above said nothing the back-reference resolves to
        # nothing, and the record is left without a residence and flagged, on
        # the same terms as an unresolved surname ditto two screens down.
        m = _SAME_AS_ABOVE.search(raw_name)
        if m:
            cut = min(cut, m.start())
            place = last.get("_inline_origin") or None
            add_flag(p, "origin_place_back_reference" if place
                     else "origin_place_back_reference_unresolved")
    # The carry itself.  Set from the inline reading alone and on every row, for
    # the reason above; a place that reached the record from a column or from a
    # locality heading is not something the compositor's "isto" was pointing at.
    last["_inline_origin"] = place or ""
    if place is not None and not p.origin_place:
        # Flagged as read from the name cell in both cases, an inherited value
        # as much as a stated one: the flag's job is to record that the value is
        # a GENITIVE and so to withhold ``origin_place_nom`` (see
        # `_GENITIVE_ORIGIN_FLAGS`), and inheriting a genitive does not make it a
        # nominative.  Which of the two it was is the flag beside it.
        p.origin_place = place
        add_flag(p, "origin_place_from_name_cell")
    # What the rest of Br. 277's sentence says is where the person was *at the
    # time of writing* -- "nalazi se u Sr. Mitrovici", "oteran 1942. u
    # Jasenovac", "bio u Kamni\u010dkom partizanskom odredu" -- and it is left
    # unread on purpose.  There is a `camp` field it would fit, and putting it
    # there would be wrong three ways: the first of those clauses names a prison
    # and the third a partisan detachment, neither of which is a camp; the
    # construction is a sentence rather than a value, so reading it means
    # deciding case by case what counts; and the document is a partisan staff's
    # report of where its comrades were believed to be, which is a different
    # kind of statement from a camp register's entry and would be indexed here
    # as though it were the same one.  It stays in ``row_raw``, where a reader
    # can see it.
    if cut < len(raw_name):
        raw_name = raw_name[:cut].strip(" .,")
    # A printed name never ends in a figure.  Where the age or a date column
    # bleeds into the name cell ("Vid Toma\u0161i\u0107  23") the number is read as the
    # given name and the real given name is filed as a patronymic instead, so
    # trailing tokens with no letter in them are peeled off before the split.
    while True:
        head, sep, tail_tok = raw_name.rpartition(" ")
        if not sep or any(c.isalpha() for c in tail_tok):
            break
        raw_name = head.strip()
    if not raw_name or _is_prose(raw_name) or _is_field_label(raw_name):
        return None
    # A ditto stands for something the printer did not set again, and it is only
    # evidence about the *surname* when the name cell is short of one.  A cell
    # that prints two name tokens prints both parts of the name; the mark beside
    # it belongs to the next column -- the place of origin, almost always --
    # which either the cell rule's tolerance of single spaces or the serial's
    # habit of running into the name had put within reach of the tests above.
    #
    # Read the other way round it did real damage, because it does not merely
    # add a surname: it overwrites the printed one with whatever the line above
    # yielded and files the printed one as a given name.  Volume I's Br. 145
    # sets "2. Fazlagi\u0107 Ethem" against a dittoed "Kami\u010dani" and the row came out
    # as a Fazlagi\u0107 with the surname of somebody three lines up.  2,527 of the
    # 3,533 records that carried ``surname_inherited`` came out of the guard
    # with a different name, a different surname, or both.  What
    # is left are the cells that really are short -- volume I's Br. 106 sets
    # "34) Gizela \u201e" under "33) Roza Klinghofer" -- and those still inherit.
    if inherit and tables.printed_name_tokens(raw_name) > 1:
        inherit = False
    # The converse case: the surname repeats and the printer marked it by
    # setting nothing, so there is no mark for the tests above to find.  What
    # is left on the page is a name cell that begins at the father's initial,
    # and since a surname is never abbreviated that is itself the statement
    # that the surname was not set again.  See `tables.opens_with_fathers_initial`;
    # volume III's Br. 158 prints an unmarked repeat and a marked one three
    # lines apart, which is what settles that the two mean the same thing.
    if not inherit and tables.opens_with_fathers_initial(raw_name):
        inherit = True
    p.name_raw = raw_name
    # The document's own title decides which of the two three-token name
    # conventions this cell follows; see :func:`tables.split_name`.  It is read
    # here rather than resolved once in :func:`parse_document` and threaded
    # down, because the answer is a compiled-pattern search over one short
    # string and `seg` is already in hand -- the cheaper call would cost an
    # argument on a function that has ten of them and one more thing for a
    # reader to trace.
    parts = tables.split_name(raw_name, has_surname=not inherit,
                              women_only=tables.is_women_only_list(seg.title))
    p.surname = parts["surname"]
    p.given_name = parts["given_name"]
    p.father_name = parts["father_name"]
    p.father_initial = parts["father_initial"]
    for f in parts["flags"]:
        add_flag(p, f)

    # A name component with no letter in it is not a name but a figure or a
    # scanning artifact that the column geometry dropped into the name cell.
    # Keeping it would put "302" in a surname field; dropping it usually leaves
    # the record without both parts, and `is_usable` then keeps it out of the
    # export rather than exporting a person who was never printed.
    for f in ("surname", "given_name"):
        v = getattr(p, f)
        if v and not any(c.isalpha() for c in v):
            setattr(p, f, None)
            add_flag(p, "name_component_not_a_name")

    if inherit:
        prev = last.get("_surname")
        if prev:
            p.surname = prev
            add_flag(p, "surname_inherited")
        else:
            add_flag(p, "surname_ditto_unresolved")
    elif p.surname and p.given_name:
        # Both halves, because a repeat mark says "the same as the line above"
        # and a line that did not name a person is not a line there is anything
        # to repeat.  `schema.is_usable` is the test for naming a person and
        # this is the same test; a record that will not be exported must not
        # decide what the records under it are called either.  Br. 188 line 492
        # reads "23 * Saja 3 »", where the surname is marked and the mark is one
        # the scanner rendered as an asterisk.  With the surname cell empty,
        # "Saja" stands alone; a lone token is filed as a surname, so the row
        # ends with half a name and is dropped -- and was handing "Saja" down to
        # the two Cančars below it, whose surnames really are marks, in place of
        # the "Cančar" printed above.
        #
        # Which of the two fields is handed down is asked here and not taken
        # from `p.surname`, because the name order of this row has not been
        # settled yet -- `_fix_name_order` is a pass over the finished list --
        # and a list printed given-name-first would otherwise hand its given
        # names down as surnames.  See `_ending_marks_given_field`.
        by_ending = _ending_marks_given_field(p.surname, p.given_name)
        # And where the ending says nothing, or a person has read the row, the
        # declared order (see `_declared_order`), so that "34) Gizela „" under
        # "33) Roza Klinghofer" inherits Klinghofer and not Roza.
        declared = _declared_order(p)
        if declared is not None and (declared[1] or by_ending is None):
            by_ending = declared[0]
        last["_surname"] = p.given_name if by_ending else p.surname

    # A column captioned "Ime oca" outranks anything the name splitter inferred
    # from the name cell, because the splitter is reading a shape and this is
    # reading a heading.  Only the text before the first comma is taken: the
    # commonest form of this caption is "Ime oca i majke" and the cell then
    # holds both parents ("Avram, Rifka r. Pinto"), so everything after the
    # comma is the mother, for whom this parse has no field.  A cell with no
    # comma states one parent and does not say which -- volume III's Br. 35
    # prints "Justina r. Kremer" where the father is unknown -- so nothing is
    # recorded from it rather than a mother being filed as a father.
    declared_father = typed.get("father", "")
    if declared_father:
        head, sep, _ = declared_father.partition(",")
        head = head.strip(" .")
        if sep and tables.is_patronymic(head):
            p.father_name = head
        else:
            p.father_name = None
            add_flag(p, "father_column_not_a_name")

    # additive normalization; the printed forms above are never overwritten
    if p.father_name:
        nom = genitive_to_nominative(p.father_name)
        p.father_name_nom = nom if nom else None
    # Place names are NOT case-normalized.  These are column values answering a
    # printed heading ("Mjesto ro\u0111enja"), so the source already gives them in
    # the nominative, and the oblique->nominative converter just applied to the
    # father's name is built for personal names.  Run over the places it invents
    # forms: measured over the corpus it would rewrite 132 of the 606 stated
    # birth places, turning Fo\u010da into "Fo\u010d", Rogatica into "Rogatic" and Pale
    # into "Pala".  The ``_nom`` fields therefore carry the printed form, so that
    # linkage code can read one field for every source whether or not that
    # source needed converting.
    # The one exception is a place read from a prose sentence, which is printed
    # in the locative and has had its nominative set beside it already (see
    # `set_prose_birth_place`).
    if p.birth_place and "birth_place_from_prose" not in (p.flags or ""):
        p.birth_place_nom = p.birth_place
    # A locality heading fills the residence of everyone printed under it, and
    # the flag records that this is where the value came from.  The two routes
    # into ``origin_place`` are not the same kind of evidence and a consumer has
    # to be able to tell them apart: a value read from a column captioned
    # *Odakle* or *Iz mjesta* is the page saying something about *this person*,
    # while a value taken from the heading is one string repeated down a list --
    # the same relation ``death_place`` has to the document title, and read the
    # same way.  Equality with ``list_context`` will not serve as the test,
    # because a residence column may of course print the same locality the
    # heading names; only the parser knows which branch it took, so only the
    # parser can say.
    #
    # `has_origin_column` is the guard this fallback previously lacked, and its
    # absence was doing real damage.  The origin *column* is checked against
    # `tables.looks_like_place` before anything is stored; the heading was
    # checked against nothing at all, which is backward -- the column has a
    # printed caption asserting that it holds residences and the heading asserts
    # nothing.  So every section heading that was not a locality became one.
    # Volume I's Br. 48 groups its dead by religion and by arrival batch and
    # prints "KATOLICI I GRUPA" and "KATOLICI II GRUPA" over the groups; 45
    # people were recorded as having last lived in a place of that name.  Volume
    # III's Prilog 11 is worse: the scan collapsed its "PREZIME OBITELJI" column
    # into stacked lines, so a family name came to stand alone on a line of its
    # own, was read as a heading, and gave six people a residence called
    # a family name of the page -- of the form "MARKOVIC IVO".
    #
    # The test is the document and not the string, because no test on the string
    # works.  `looks_like_place` passes all six of those values -- it asks only
    # for a capitalized word of three letters, and they have one.  `cell_type`
    # rejects them, but it also rejects the real two-word villages this corpus
    # prints, calling "BASTAJSKI BR\u0110ANI", "GORNJA VRIJESKA" and "MALI MILETINAC"
    # names.  What actually separates the two cases is not how the heading looks
    # but whether the table needed it: a document that asks every person where
    # they came from has already answered the question row by row, and its
    # headings are grouping the list by something else.
    #
    # Measured over the corpus this one fires in exactly the two documents named
    # above and in no others, drops exactly 52 values, and every one of the 52 is
    # one of the six strings quoted here.  Being a fact about which columns the table
    # has, it is not an OCR artifact and a re-scan cannot change it -- except in
    # Prilog 11's favor, where a scan that reads the name column correctly stops
    # manufacturing the heading in the first place.
    #
    # `sections_by_locality` is the other half of the same question and was
    # missing for longer.  A document with no residence column passed the guard
    # above whether or not it had anything to inherit from, and twelve documents
    # that print no locality heading at all were inheriting their own letterhead,
    # caption or dateline: 826 of the 1,253 residences this branch produced were
    # of that kind.  See `_sections_by_locality` for what a document has to
    # demonstrate and for the 427 that stand.
    if (context and p.origin_place is None and not has_origin_column
            and sections_by_locality
            and not tables._DATE_LINE.match(context)):
        p.origin_place = context          # headings are printed in the nominative
        add_flag(p, "origin_place_from_heading")
    # Every route into this field but two delivers the nominative, because place
    # columns and locality headings are printed in it.  The prose sentence is
    # the exception, whichever cell it was set in: "iz Zagreba" governs the
    # genitive, so a value read from one gets no `_nom` rather than a wrong one.
    # Leaving the field empty says the nominative is not known; filling it with
    # the genitive would say it is "Zagreba", and every comparison downstream
    # reads `_nom` in order to be able to read one field for all ten sources
    # without asking which of them needed converting.
    if p.origin_place and not _GENITIVE_ORIGIN_FLAGS & set(p.flags.split(",")):
        p.origin_place_nom = p.origin_place
    if context and tables._DATE_LINE.match(context) and p.entry_date is None:
        p.entry_date = context

    # Identity is positional, not by serial number.  A page that prints two
    # panels side by side runs two independent series of serials, and several
    # lists restart their numbering part way through, so the printed number is
    # not unique within a document.  The line the record was read from is.
    p.record_id = f"{book.id}/{seg.key}/L{line_index}.{panel}"
    p.confidence = tables.score_row(p)
    return p


def _looks_like_name(text: str) -> bool:
    return bool(tables._NAMEISH.match(text)) and " " in text


def _is_prose(name: str) -> bool:
    """True for a line of running text that reached the name cell.

    A numbered paragraph is shaped exactly like a numbered row, and in a short
    report the paragraphs are dense enough to pass the list test: volume I's
    Br. 52 is four sentences beginning "1) Od 24. do 30. I. 1942. upu\u0107no je u
    Jasenovac 185 \u017eitelja ...", each of which was exported as a person
    (surname "Od", given name "gr\u010dko-").  Volume III's Br. 160 is a probate
    form, and contributed "Da li je ostavio oporuku:".

    Two tests, and the second is what keeps the first honest.  A cell of five
    or more words most of which are lower case reads as a sentence -- but so
    does a perfectly good entry in the lists that annotate each person in prose
    ("Breyer Mirko, knji\u017eevnik i knji\u017ear."), and those must be kept.  What
    separates them is where the capitalized words are: an entry opens with the
    name, so its first two words are both name-shaped, and a sentence's are not.
    The exemption asks the first of those two to be a word rather than a single
    letter, or "U Zapovjedni\u0161tvu mjesta se jo\u0161 nalaze ..." reads as a person
    called U Zapovjedni\u0161tvu.

    The lower-case share is taken over the *alphabetic* words only.  Counting
    the figures too was enough to let a sentence through: "Od 24. do 30. I.
    1942. upu\u0107no je u Jasenovac 185 \u017eitelja gr\u010dko-" is six lower-case words in
    nine, but only six in thirteen once its five numbers are counted as if they
    were capitalized.

    Separately, a run of four or more words with no lower case in it is a
    heading ("SRBA SA PODRU\u010cJA VI\u0160EGRADA, CAJNICA, ROGATICE").  The rosters
    that do set their names in capitals set two or three words, never four.
    """
    toks = [t for t in (x.strip(".,;:()") for x in name.split()) if t]
    if len(toks) >= 4 and not any(c.islower() for c in name):
        return True
    words = [t for t in toks if t[:1].isalpha()]
    if len(toks) < 5 or sum(1 for t in words if t[:1].islower()) < 0.6 * len(words):
        return False
    # the title these lists print between the surname and the given name is
    # part of the name, not the sentence that would disqualify the row
    head = [t for t in toks if not tables.TITLE.match(t)][:2]
    return (len(head) < 2 or len(head[0]) < 2
            or not all(tables.is_name_token(t) for t in head))


def _is_field_label(name: str) -> bool:
    """True for a printed form field rather than a person.

    A numbered *form* is shaped exactly like a numbered roster, and one is
    printed here: volume III's Br. 160 is the death certificate of a single
    man, Zvonimir Bradi\u0107, set out as ``1) Ime i prezime umrloga: Bradi\u0107
    Zvonimir``, ``2) zanimanje: Graver``, ``3) godine \u017eivota: 24 godine``,
    down to ``20) Ima li znatnih tereta:``.  Every one of those twenty lines
    passed the row test and eleven of them reached the name splitter, which
    filed a person surnamed *zanimanje:* and another surnamed *Punodobna*.
    The one real person in the document -- the man the certificate is for --
    was among them only by accident, as the tail of his own field's label.

    The test is the colon.  A printed personal name does not contain one:
    across the corpus as parsed, twelve name cells hold a colon, and they are
    the eleven form fields of Br. 160 and one footnote of volume I's Br. 112
    that opens ``Objavljeno:``.  The colon is what the compositor set to
    separate a label from its value, so the rule is about the printed page and
    not about the scan: a cleaner OCR of these pages reads the same colons.

    What the rule cannot do is recover the value beside the label.  Br. 160's
    Zvonimir Bradi\u0107 is dropped along with the form he is described by, and is
    the one person this change removes who did exist.  Reading him out of the
    field would mean teaching the parser this form's vocabulary, and that is a
    different kind of rule -- one keyed to a document rather than to a layout.
    """
    return ":" in name


_YEAR_IN = re.compile(r"\b(1[89]\d{2})\b")


def _birth_year(cell: str) -> Optional[str]:
    """The birth year a cell states, or None if it does not state one."""
    m = _YEAR_IN.search(cell or "")
    return m.group(1) if m else None
