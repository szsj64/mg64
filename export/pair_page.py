# -*- coding: utf-8 -*-
"""One page per linkage: the same rows as the workbook, every address a link.

    python3 -m export.pair_page -d out/ -v
    python3 -m export.pair_page -d out/ --linkage zbl__jms romano__mg64

:mod:`export.pair_workbook` writes one ``.xlsx`` per linkage.  This writes one
``.html`` per linkage, from the same rows, through the same
:func:`export.pair_workbook.cell`, with the same columns in the same order
taken from the same :func:`export.pair_workbook.columns_for`.  The two cannot
describe different builds, for the same reason :mod:`export.html_workbook` and
:mod:`export.workbook` cannot: one row builder feeds both.

Nothing here is committed to the repository.  The files this writes contain the
names of people who were killed, taken from lists whose rights are not ours,
and they are produced locally by whoever already holds those sources.  See
:mod:`export` for the whole of that argument.

Why the page exists beside the workbook
---------------------------------------
**Every address is a link, and on the largest linkages the workbook's are
not.**  A worksheet holds 65,530 hyperlinks; a linkage of more than 32,765 pairs
exceeds that, so its workbook writes the addresses as plain text
(see :data:`export.pair_workbook.HYPERLINK_CAP`).  A page has no such cap.
That matters most for the per-person addresses -- the ones
:mod:`export.sourcelink` returns as exact, which land on the individual rather
than on the volume -- and those are exactly the rows the cap was eating.

**And where the build has the scan, the page itself is here.**  Beside the
publisher's address, a second link opens the cited page in the viewer written
in a ``scans`` folder next to this file (:mod:`export.pdfview`), at the line
the record was read from, offline.  Both sides of every pair get one, through
:func:`export.pdfview.attach_pairs`.  The publisher's address stays first: it
is the document of record and the one that still resolves when the folder is
gone.

**It opens anywhere.**  No program that reads ``.xlsx``, no habit of using
one; one search box over every row of every table at once, diacritics folded.

What it deliberately does not add
---------------------------------
No verdict column, and no notes column -- the workbook's two ``"reader"``
columns are dropped here.  A static page cannot keep what is typed into it,
and a column that looks writable and silently loses the work is worse than no
column at all.  The notice at the top says so, in whichever of the four
languages is being read, and points at the workbook beside it.

The three tables
----------------
``pairs``, ``near misses`` and ``review zone``, in that order and under those
meanings, are the workbook's three row sheets
(:data:`export.pair_workbook.SHEETS`).  A page cannot hide one behind a tab, so
each is a table under its own heading, each carrying a count of its own rows
beside that heading as well as contributing to the total -- a reader who
filters for a surname wants to know how many pairs matched it and how many
near misses did, not only how many rows are left altogether.  An empty table
is written as a sentence saying it is empty, never left out: an absent review
zone and an empty one are different things, and the size of the undecided zone
is the last thing that should be able to go missing.

The filters
-----------
The largest linkages run to tens of thousands of rows.  A reader who opens
one of those for a particular kind of pair -- the ones where the two records
name different places, which is what this study is about -- has no way to get
to them but to scroll.  So the search box is joined by a row of ``<select>``
filters, handled by the generic mechanism in :mod:`export.htmlkit`: each names
a column and narrows the rows to those whose value in it is the one chosen.

**The death-place filter is on every linkage and opens narrowed.** Its column
is already there on every row (:data:`export.pairbook.RELATIONS`); the default
is the two relations under which the two records name different places, which
is the same reading :mod:`analysis.adjudicate` uses.  The count beside each
heading says how many rows that leaves, and the first option restores all of
them, so nothing is hidden without saying so.

Two things about it are worth stating plainly, because a reader comparing this
page with the workbook beside it will meet both.  It is **one control over
every table on the page**, so it narrows the near misses as well; the workbook
leaves its near-miss sheet unfiltered instead, on the ground that a pair the
rule declined is not a pair whose two places were compared.  Neither hides
anything: each table here carries its own tally, which says how many of its
rows the filter left.  And on a linkage where **no** pair's two records name
different places -- ``pizzuti__jms`` and ``pizzuti__mg64`` on this build -- the
control is still written but opens on *any*, because a page that opened with
every row hidden would read as broken rather than as an answer.

**The other two are on the principal linkage only, and only add a question.**
They read the sidecar :mod:`export.variants` writes -- at which birth-year
tolerances the linkage still forms the pair, and what the Fellegi-Sunter model
made of it -- and are written only where that sidecar exists.  They *narrow*;
neither can add a row.  A pair that only a wider birth-year window forms is not
in this build's pair file and so is not on this page at all, which is a real
limit and is why the tolerance filter asks about stability ("also formed at
every tolerance", "formed at no other") rather than pretending to widen.

**Two more are on every linkage, and open on everything.**  The published
rule forgives a field that either record leaves blank.  *Which blanks are
forgiven* offers the sensitivity
analysis's two stricter rules -- only the left record's blanks, or none -- and
keeps the pairs the stricter rule would still form, read per row by
:func:`export.pairbook.blank_rule` from the pair as formed; nothing is
re-linked, and on the principal linkage the two counts are
``sensitivity_stats.json``'s to the unit (``tests/test_blank_filters.py``).
It narrows the formed pairs only: a near miss is listed under every option.
*A field only one record states* narrows to pairs where one of the two is
silent on a given field, or on any, or on none.  The column beside them now
says which record is the silent one, in the workbook's words.
"""

from __future__ import annotations

import argparse
import html
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import corpus as corpus_module, link_all
from analysis.paths import Paths
from linkkit import keys as link_keys

from export import (grid, htmlkit, i18n, manifest, pairbook, pair_workbook,
                    pdfview, variants)

#: The scope :func:`export.pair_workbook.columns_for` gives the two columns a
#: reader fills in.  Dropped here; see the module docstring.
NOT_SHOWN = "reader"

#: The three tables, in order: ``(id, heading key, empty-note key)``.  The ids
#: are the ``data-tally`` targets the script in :mod:`export.htmlkit` looks up,
#: and they are also the fragment a reader can link a colleague straight to.
TABLES: Tuple[Tuple[str, str, str], ...] = (
    ("pairs", "pairs_heading", "pairs_none"),
    ("misses", "misses_heading", "misses_none"),
    ("review", "review_heading", "review_none"),
    ("wider", "wider_heading", "wider_none"),
)

#: Columns holding a list of field names, which are named in
#: :data:`export.i18n.FIELD_NAMES` and are translated the same way.  The
#: "fields only one states" column is not one of them any more: it names the
#: record that states each field as well (:func:`export.htmlkit.one_sided_span`).
FIELD_LIST_COLUMNS = ("corroborating", "via_alternative")

#: The blank-rule filter's row codes (:attr:`export.pairbook.Row.blank_rule`),
#: plus one for a row that is not a formed pair.  Such a row -- a near miss, or
#: the review zone -- is listed under every option, so the filter narrows the
#: pairs formed and leaves the rest as they are: a near miss was declined by
#: the published rule and would be by any stricter one, and hiding them all the
#: moment a stricter rule was chosen would say nothing the reader did not know.
NOT_FORMED = "-"
BLANKS_LEFT = ",".join((pairbook.BLANK_NONE, pairbook.BLANK_LEFT, NOT_FORMED))
BLANKS_NONE = ",".join((pairbook.BLANK_NONE, NOT_FORMED))

#: The field filter's row attribute: ``+`` and each one-sided field, or ``-``
#: for a pair whose two records state the same fields.  Read under
#: ``data-mode="has"``, so ``+`` is "any field" and a field name that field.
ONE_SIDED_NONE, ONE_SIDED_ANY = "-", "+"

#: Written on a row whose pair the probabilistic pass did not score.  A code
#: and not the empty string, because an empty attribute is what an unfiltered
#: option means and the two must not collide.
UNSCORED = "-"

#: The whole birth-year sweep, as the sidecar writes a mask of it.
EVERY_TOLERANCE = "".join(str(width) for width in variants.TOLERANCES)

#: The death-place relation a row carries, as a code rather than as the phrase
#: itself.  The phrase runs to fifty-eight characters and every row of the two
#: largest linkages would carry one; on ``jms__mg64`` that is five megabytes of
#: a file already too large, spent on a string the reader never sees, because
#: the relation is *also* printed in its own column on the same row.  The code
#: is this attribute's alone and is never shown.
RELATION_CODE: Dict[str, str] = {
    value: "r%d" % index
    for index, value in enumerate(pairbook.RELATION_VALUES)}

#: What the death-place filter opens on: the two codes of
#: :data:`export.pairbook.DIFFERING`, which the script reads as alternatives.
DIFFERING_CODES = ",".join(RELATION_CODE[value] for value in pairbook.DIFFERING)


#: One ``<select>`` over a row attribute.  It was written here, for the three
#: filters below; :mod:`export.overview` needs the same control over different
#: attributes, so it moved to :mod:`export.htmlkit` with the rest of the
#: chrome and is kept under its old name because that is what this module's
#: three calls read as.
_filter = htmlkit.filter_select


def _cell(row: pairbook.Row, scope: str, key: str) -> str:
    """One cell: the workbook's text, except where the page can do better.

    Five kinds of cell are written as what they mean rather than as the
    English the workbook prints, so that the browser can put them into the
    language being read: an address, a fixed phrase about what a document
    states, the death-place relation, the inside/outside answer, and a list of
    field names.  Everything else is a value read from a source and is printed
    exactly as :func:`export.pair_workbook.cell` prints it.
    """
    if scope in ("left", "right"):
        side = row.left if scope == "left" else row.right
        if key == "link":
            return htmlkit.link_cell(side.link, side.here)
        if key == "statement":
            return htmlkit.says_span(side.statement_parts)
        if key == "death_place_kind":
            return (f'<span data-kind='
                    f'"{html.escape(side.death_place_kind, quote=True)}">'
                    f'{html.escape(pair_workbook.PLACE_KIND_TEXT[side.death_place_kind])}'
                    f'</span>')
    elif scope == "pair":
        if key == "not_weighed":
            return htmlkit.one_sided_span(row.one_sided)
        if key in FIELD_LIST_COLUMNS:
            return htmlkit.fields_span(getattr(row, key))
        if key == "death_place_relation":
            # Keyed on the English phrase, which is what
            # :func:`export.i18n.relations` keys its table on -- the phrase is
            # the value the workbook prints, so there is no separate token to
            # key on and inventing one would be a third name for one thing.
            return (f'<span data-rel='
                    f'"{html.escape(row.death_place_relation, quote=True)}">'
                    f'{html.escape(row.death_place_relation)}</span>')
        if key in ("relaxed", "name_part"):
            if not getattr(row, key):
                return ""
            return (f'<span data-i18n="yes">{html.escape(i18n.t("yes"))}'
                    f'</span>')
    return htmlkit.text_cell(pair_workbook.cell(row, scope, key))


def blank_filters(name: str, note_key: str = "narrow_blanks_note"
                  ) -> List[str]:
    """The two filters on what the records leave blank, for any linkage.

    Which blanks the rule forgives: both sides' (the published rule, and the
    option the page opens on), only the left record's, or none -- the two
    stricter rules of :mod:`analysis.sensitivity`, read per row from the pair
    as formed (:func:`export.pairbook.blank_rule`); nothing is re-linked.  On
    the principal linkage the sides are "the list" and "the register"; on
    every other the options name the two source tags.

    And which field, if any, only one of the two records states.
    """
    left, right = name.split("__")
    if name == pairbook.PRINCIPAL:
        left_only = (BLANKS_LEFT, "data-i18n", "narrow_blanks_list")
    else:
        left_only = (BLANKS_LEFT, "data-i18n", "narrow_blanks_left",
                     f"{left}|{right}")
    return [
        _filter("data-fblank", "narrow_blanks",
                [("", "data-i18n", "narrow_blanks_both"), left_only,
                 (BLANKS_NONE, "data-i18n", "narrow_blanks_none")]),
        _filter("data-fone", "narrow_one_sided",
                [("", "data-i18n", "narrow_one_sided_all"),
                 (ONE_SIDED_ANY, "data-i18n", "narrow_one_sided_some"),
                 (ONE_SIDED_NONE, "data-i18n", "narrow_one_sided_none")]
                + [(field, "data-fields", field)
                   for field in link_keys.CORROBORATING_FIELDS],
                mode="has"),
        f'<span class="quiet" data-i18n="{note_key}">'
        f'{html.escape(i18n.t(note_key))}</span>',
    ]


def filter_controls(has_variants: bool, any_differ: bool = True,
                    name: str = pairbook.PRINCIPAL
                    ) -> Tuple[List[str], List[str]]:
    """The toolbar's filters, opening narrowed, and the notes under them.

    The death-place filter is written on every linkage; the tolerance and
    model filters only where :mod:`export.variants` has a sidecar to write them
    from, because a control that filters on a value no row carries would hide
    every row and look like a broken page.

    That last is why ``any_differ`` exists: on a linkage where no pair's two
    records name different places, the death-place filter is written but opens
    on *any*, because opening on the two differing relations would empty the
    table.  An empty table is an answer the page should state, not one the
    reader has to infer from a control they did not set.

    Two more are over values every row already carries as columns: which
    fields both records state and agree on (``fcor``), and how the pair was formed (``fhow``: a contested reading,
    one part of a double name, the relaxed pass).
    """
    controls = [_filter(
        "data-frel", "narrow_death_place",
        [("", "data-i18n", "narrow_place_any"),
         (DIFFERING_CODES, "data-i18n", "narrow_place_differ")]
        # Each relation on its own as well, labeled by the phrase itself --
        # which the page already knows how to translate -- so that the two the
        # filter opens on are an offered selection and not the only one
        # reachable.
        + [(RELATION_CODE[value], "data-rel", value)
           for value in pairbook.RELATION_VALUES],
        chosen=DIFFERING_CODES if any_differ else "")]
    blank = blank_filters(name)
    controls.extend(blank[:2])
    notes = [blank[2]]
    controls.append(_filter(
        "data-fcor", "narrow_corroboration",
        [("", "data-i18n", "grid_cor_any"),
         ("n0", "data-i18n", "grid_cor_n0"),
         ("n1", "data-i18n", "grid_cor_n1"),
         ("n2", "data-i18n", "grid_cor_n2"),
         ("n3", "data-i18n", "grid_cor_n3")]
        + [(f"+{field}+", "data-fields", field)
           for field in link_keys.CORROBORATING_FIELDS],
        mode="has"))
    controls.append(_filter(
        "data-fhow", "narrow_formed",
        [("", "data-i18n", "grid_how_any"),
         ("v", "data-i18n", "grid_how_v"),
         ("p", "data-i18n", "grid_how_p"),
         ("x", "data-i18n", "grid_how_x"),
         (HOW_NONE, "data-i18n", "grid_how_none")],
        mode="has"))
    # No "birth year" filter beside the tolerance selector any more: every
    # published pair forms at every tolerance up to five (a wider window only
    # adds pairs), so "formed at no other tolerance" would always be empty and
    # "formed at every tolerance" always everything.
    if has_variants:
        controls.append(_filter(
            "data-ffs", "narrow_model",
            [("", "data-i18n", "narrow_model_any"),
             ("E", "data-i18n", "narrow_model_e"),
             ("R", "data-i18n", "narrow_model_r"),
             ("B", "data-i18n", "narrow_model_b"),
             (UNSCORED, "data-i18n", "narrow_model_none")]))
        notes.append(f'<span class="quiet" data-i18n="narrow_note">'
                     f'{html.escape(i18n.t("narrow_note"))}</span>')
    return controls, notes


def filters_html(has_variants: bool, any_differ: bool = True,
                 name: str = pairbook.PRINCIPAL) -> str:
    """The filters as one block."""
    controls, notes = filter_controls(has_variants, any_differ, name)
    return '<div class="filters">' + "\n".join(controls + notes) + "</div>"


#: The ``fhow`` code of a pair formed in none of the three special ways.
HOW_NONE = "-"


def corroboration_code(fields: Sequence[str]) -> str:
    """The ``fcor`` attribute: how many fields agreed, then each between
    plus signs, so that ``+birth_year+`` cannot match inside another name."""
    return f"n{len(fields)}+" + "".join(f"{field}+" for field in fields)


def how_code(row: pairbook.Row) -> str:
    """The ``fhow`` attribute: ``v``, ``p`` and ``x`` for a contested reading,
    one part of a double name and the relaxed pass, or :data:`HOW_NONE`."""
    code = (("v" if row.via_alternative else "")
            + ("p" if row.name_part else "") + ("x" if row.relaxed else ""))
    return code or HOW_NONE


def one_sided_code(parts: Sequence[Tuple[str, str]]) -> str:
    """The field filter's attribute, from :attr:`export.pairbook.Row.one_sided`
    (or a case's); see :data:`ONE_SIDED_ANY`.

    A field both records state, one of them only as an initial, is in the
    column but is not one-sided, and is left out here.
    """
    fields = [field for field, code in parts
              if code != pairbook.SIDE_INITIAL]
    return ONE_SIDED_ANY + ONE_SIDED_ANY.join(fields) if fields \
        else ONE_SIDED_NONE


def _row_codes(row: pairbook.Row,
               variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]]
               ) -> Dict[str, str]:
    """What the filters read off one row, by attribute name."""
    codes = {"frel": RELATION_CODE[row.death_place_relation],
             "fblank": row.blank_rule or NOT_FORMED,
             "fone": one_sided_code(row.one_sided),
             "fcor": corroboration_code(row.corroborating),
             "fhow": how_code(row)}
    if variant is not None:
        mask, code = variant.get((row.left.record_id, row.right.record_id),
                                 ("", ""))
        # A pair the linkage did not form is not a question for the
        # tolerance selector: it carries every tolerance and always shows.
        codes["ftol"] = mask if row.kind in ("link", "wider") else EVERY_TOLERANCE
        codes["ffs"] = code or UNSCORED
    return codes


def wider_rows(name: str, doc: Dict[str, object], corpus) -> List[pairbook.Row]:
    """The pairs the linkage forms only at a wider birth-year tolerance.

    Read from :mod:`export.variants`' sidecar, which writes every pair formed
    at each tolerance up to five; the ones without ``0`` in their mask are
    the ones the published setting does not form.  Rows are built exactly as
    the published ones are (:func:`export.pairbook._row`), with no stored
    pair behind them, and are not in any count the paper reports.
    """
    left_source, right_source = name.split("__")
    by_id = {}
    for source in (left_source, right_source):
        by_id[source] = {str(rec["record_id"]): rec for rec in corpus.get(source)}
    config = pairbook._config_for(name)
    rows = []
    for left_id, right_id, mask, _code in doc["pairs"]:
        if str(variants.BASE_TOLERANCE) in mask:
            continue
        left = by_id[left_source].get(left_id)
        right = by_id[right_source].get(right_id)
        if left is None or right is None:
            raise KeyError(f"{name}: sidecar pair {left_id} / {right_id} "
                           "is not in the corpus")
        rows.append(pairbook._row(0, left, right, config, "wider"))
    rows.sort(key=lambda r: (r.left.record_id, r.right.record_id))
    for position, row in enumerate(rows, start=1):
        row.number = position
    return rows


def _row_attrs(row: pairbook.Row,
               variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]]
               ) -> str:
    """The same codes as the attributes the old ``<tr>`` carried.

    Deliberately not ``data-rel``, which the translator fills by rewriting the
    element's contents.
    """
    codes = _row_codes(row, variant)
    keys = ["frel", "fblank", "fone"] + (["ftol", "ffs"] if variant is not None
                                          else [])
    return "".join(f' data-{key}="{codes[key]}"' for key in keys)


#: Which toggle each record column belongs to.  The name, father, birth year,
#: birth place and death place are the record's own personal data and go with
#: its side; what it states, the references and the ids are grouped across the
#: two sides, so that a reader can put away every reference column at once.
SIDE_GROUP = {"death_place_kind": "statements", "statement": "statements",
              "citation": "refs", "link": "refs", "record_id": "ids"}

#: The fields the coloring compares, and how.  The death place is compared as
#: the relation column reads it; the rest as printed, folded.
COMPARED = ("name", "father", "birth_year", "birth_place")

#: Filter attributes, in the order they are written.
ATTRS = ("frel", "fblank", "fone", "fcor", "fhow", "ftol", "ffs")


def _value(row: pairbook.Row, scope: str, key: str) -> object:
    """One cell as a :mod:`export.grid` value; see :func:`_cell` for which
    cells are written as what they mean rather than as English."""
    if scope in ("left", "right"):
        side = row.left if scope == "left" else row.right
        if key == "link":
            return grid.link(side.link, side.here)
        if key == "statement":
            return grid.says(side.statement_parts)
        if key == "death_place_kind":
            return ["K", side.death_place_kind]
    elif scope == "pair":
        if key == "not_weighed":
            raw = ",".join(f"{field}:{code}" for field, code in row.one_sided)
            return ["O", raw] if raw else ""
        if key in FIELD_LIST_COLUMNS:
            return grid.fields(getattr(row, key))
        if key == "death_place_relation":
            return ["R", row.death_place_relation]
        if key in ("relaxed", "name_part"):
            return ["Y"] if getattr(row, key) else ""
    return grid.text(pair_workbook.cell(row, scope, key))


def columns_for(name: str, has_variants: bool) -> List[grid.Column]:
    """The page's columns: the workbook's, minus the reader's, plus the
    filter attributes."""
    left_source, right_source = name.split("__")
    sources = {"left": left_source, "right": right_source}
    out = []
    for scope, key, heading, _width in pair_workbook.columns_for(
            left_source, right_source):
        if scope == NOT_SHOWN:
            continue
        if scope == "pair":
            group = "row" if key == "number" else "match"
        else:
            group = SIDE_GROUP.get(key, scope)
        source = (f' data-source="{html.escape(sources[scope], quote=True)}"'
                  if scope in sources else "")
        out.append(grid.Column(
            f"{scope}.{key}", group,
            f' data-paircol="{html.escape(key, quote=True)}"{source}', heading))
    for attr in ATTRS:
        if attr in ("ftol", "ffs") and not has_variants:
            continue
        out.append(grid.Column(attr, attr=attr))
    return out


def data_for(name: str, links: Sequence[pairbook.Row],
             review: Sequence[pairbook.Row], misses: Sequence[pairbook.Row],
             variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None,
             wider: Sequence[pairbook.Row] = ()
             ) -> Tuple[List[grid.Column], Dict[str, object]]:
    """The columns and the encoded data block for one linkage."""
    left_source, right_source = name.split("__")
    columns = columns_for(name, variant is not None)
    index = {col.id: c for c, col in enumerate(columns)}

    def encode_row(row):
        codes = _row_codes(row, variant)
        out = []
        for col in columns:
            if col.attr:
                out.append(codes[col.attr])
            else:
                scope, key = col.id.split(".", 1)
                out.append(_value(row, scope, key))
        return out

    tables = [(table_id, [encode_row(row) for row in rows])
              for (table_id, _h, _e), rows in zip(TABLES, (links, misses, review, wider))]
    data = grid.encode(columns, tables)
    data["page"] = "pairs"
    data["name"] = name
    data["number"] = index["pair.number"]
    data["agree_rel"] = [RELATION_CODE[value]
                         for value in pairbook.RELATION_VALUES[:2]]
    data["differ_rel"] = [RELATION_CODE[value] for value in pairbook.DIFFERING]
    data["compare"] = (
        [[index[f"left.{key}"], index[f"right.{key}"], "text", "", 0]
         for key in COMPARED]
        + [[index["left.death_place"], index["right.death_place"], "rel",
            "frel", 1]])
    if name == pairbook.PRINCIPAL:
        sides = [["ui", "grid_side_list"], ["ui", "grid_side_register"]]
    else:
        sides = [["tag", left_source], ["tag", right_source]]
    data["cview"] = {
        "fields": [["pair_columns", key, index[f"left.{key}"],
                    index[f"right.{key}"]]
                   for key, _heading, _width in pair_workbook.LEFT_COLUMNS],
        "meta": [c for c, col in enumerate(columns)
                 if col.group == "match"],
        "extra": [],
        "sides": sides,
    }
    data["chips"] = {"col": index["pair.death_place_relation"],
                     "select": "f-frel",
                     "codes": {value: RELATION_CODE[value]
                               for value in pairbook.RELATION_VALUES}}
    data["groups"] = [["match", "grid_group_match", ""],
                      ["left", "grid_group_record", left_source],
                      ["right", "grid_group_record", right_source],
                      ["statements", "grid_group_statements", ""],
                      ["refs", "grid_group_refs", ""],
                      ["ids", "grid_group_ids", ""]]
    data["view"] = "compare"
    return columns, data


def render(name: str, links: Sequence[pairbook.Row],
           review: Sequence[pairbook.Row],
           misses: Sequence[pairbook.Row],
           variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None,
           wider: Sequence[pairbook.Row] = ()
           ) -> str:
    """The whole page for one linkage as a string."""
    left_source, right_source = name.split("__")
    columns, data = data_for(name, links, review, misses, variant, wider)
    # The wider-tolerance table only where the sidecar exists: without it the
    # page cannot know, and "no pair forms only at a wider tolerance" would
    # be a claim.
    shown = TABLES if variant is not None else TABLES[:3]
    sections = "\n".join(
        grid.section(table_id, heading_key, empty_key, len(rows), columns,
                     desc_key=f"{table_id}_desc")
        for (table_id, heading_key, empty_key), rows
        in zip(shown, (links, misses, review, wider)))
    terms = htmlkit.terms_blocks(
        lambda code: i18n.t("terms_heading_page", code),
        lambda code: i18n.pair_terms(name, len(links), len(misses),
                                     addresses_are_plain=False,
                                     medium="page", lang=code))
    source_table = htmlkit.sources_html({left_source: "source_shown_first",
                                         right_source: "source_shown_second"})
    about = f"""<details class="terms">
{htmlkit.terms_summary()}
{terms}
{htmlkit.about_blocks()}
{source_table}
</details>"""
    filters, notes = filter_controls(
        variant is not None,
        any_differ=any(row.death_place_relation in pairbook.DIFFERING
                       for row in links), name=name)
    # The declined pairs are not reported unless asked for.
    if misses or review:
        filters = list(filters) + [grid.optional_tables_control()]
    controls = grid.toolbar(tolerance=variant is not None, filters=filters,
                            notes=notes)
    title = (f'<span data-i18n="title_pairs">'
             f'{html.escape(i18n.t("title_pairs"))}</span> '
             f'<span class="tag">{html.escape(name)}</span>')
    sub = (f'{html.escape(i18n.source_title(left_source))}'
           f' &nbsp;\u2194&nbsp; '
           f'{html.escape(i18n.source_title(right_source))}'
           f' &middot; <a href="../index.html" data-i18n="grid_home">'
           f'{html.escape(i18n.t("grid_home"))}</a>')
    return grid.page(title_key="title_pairs", title_html=title, sub_html=sub,
                     about=about, controls_html=controls,
                     sections_html=sections, data=data)


def write(path: str, name: str, links: Sequence[pairbook.Row],
          review: Sequence[pairbook.Row], misses: Sequence[pairbook.Row],
          verbose: bool = False,
          variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None,
          wider: Sequence[pairbook.Row] = ()
          ) -> str:
    """Write one linkage's page, and the scan viewers it links into.

    The viewers go in a ``scans`` folder beside the page, because that is
    where the links written into it point; writing the page without them would
    leave every one of those links opening nothing.  The folder is shared with
    any other page written into the same directory -- the case page and the
    other sixteen linkages -- which is why it is keyed on the directory and not
    on the linkage.  On a build that holds no scan text the folder is not
    created and no local link is written.
    """
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    viewers = pdfview.Viewers(os.path.join(directory, pdfview.DIRNAME))
    for rows in (links, misses, review, wider):
        pdfview.attach_pairs(rows, viewers)
    viewers.write(verbose=verbose)
    text = render(name, links, review, misses, variant, wider)
    with open(path, "w", encoding="utf8") as fh:
        fh.write(text)
    if verbose:
        print(f"wrote {path}: {len(links):,} pairs, {len(misses):,} near "
              f"misses, {len(review):,} in the review zone, "
              f"{len(wider):,} formed only at a wider tolerance, "
              f"{len(text) / 1e6:.1f} MB")
    left, right = name.split("__")
    manifest.record(
        path, kind="linkage page", title=name, rows=len(links),
        note=(f"Every pair the {left}-{right} linkage formed, with "
              f"{len(misses):,} near misses the matcher saw and declined."))
    return path


def write_all(directory: str, names: Sequence[str],
              paths: Optional[Paths] = None,
              verbose: bool = False) -> List[str]:
    """One page per named linkage, into ``directory``."""
    paths = paths or Paths()
    corpus = corpus_module.Corpus(paths, verbose=verbose)
    written = []
    for name in names:
        links, review, misses = pairbook.build(name, paths, corpus,
                                               verbose=verbose)
        # Only where the sidecar has already been computed.  This exporter
        # does not compute it: that costs two and a half minutes and would be
        # paid seventeen times over for one linkage's two filters.  A build
        # that has not run ``export.variants`` gets the page without them.
        doc = variants.load(paths, name)
        written.append(write(os.path.join(directory, f"{name}.html"), name,
                             links, review, misses, verbose=verbose,
                             variant=variants.by_pair(doc) if doc else None,
                             wider=wider_rows(name, doc, corpus) if doc else ()))
    return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("-d", "--out-dir", required=True, metavar="DIR",
                    help="Where to write the pages. Required, and "
                         "deliberately has no default: these files hold the "
                         "names of people who were killed and should be "
                         "written somewhere their author has chosen.")
    ap.add_argument("--linkage", nargs="+", metavar="NAME",
                    help="Only these linkages, by their pair-file stem.")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    names = [link.name for link in link_all.linkages()]
    if args.linkage:
        unknown = set(args.linkage) - set(names)
        if unknown:
            print(f"no such linkage: {', '.join(sorted(unknown))}",
                  file=sys.stderr)
            return 1
        names = [n for n in names if n in set(args.linkage)]

    written = write_all(args.out_dir, names, Paths(args.build),
                        verbose=args.verbose)
    print(f"wrote {len(written)} pages to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
