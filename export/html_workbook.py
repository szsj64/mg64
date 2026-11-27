# -*- coding: utf-8 -*-
"""The same worklist as a page: one file, no software, every reference a link.

    python3 -m export.html_workbook -o cases.html -v

:mod:`export.workbook` writes a spreadsheet, and a spreadsheet asks two things
of a reader before it shows them anything: a program that opens ``.xlsx``, and
the habit of using one.  Neither is universal, and neither has anything to do
with the history.  This module writes the same cases as a single HTML file that
opens in any browser, on any machine, with nothing installed -- and it is
written automatically beside every workbook, so the two never describe
different builds.

What the page adds over the sheet
---------------------------------
**The references are addresses.**  In the sheet, "1964 register of war victims,
file Hrv.pdf, p. 412, col. left" is a string a reader has to act on: find the
Museum's site, find the volume, scroll.  Here it is a link that opens that scan
at that page.  Where a source publishes no address for an individual entry --
four of the ten do not -- the link opens the source and its own label says
that it must then be searched.  The wording is :mod:`export.sourcelink`'s and
is not restated here, so that the sheet, the page and the review tool cannot
come to describe the same link differently.

**And where the build has the scan, the page itself is here.**  Beside the
publisher's address, a second link opens the cited page in a viewer written in
a ``scans`` folder next to this file (:mod:`export.pdfview`), at the line the
record was read from, offline, without waiting for thirty megabytes of PDF.
The publisher's address stays where it was and stays first: it is the document
of record, and it is the one that still resolves when the folder is gone.

**It can be searched without a formula.**  One box, matching every column at
once, diacritics folded, with a live count of what is left.

What it deliberately does not add
---------------------------------
No verdict column.  A static page cannot keep what is typed into it, and a
column that looks writable and silently loses the work is worse than no column.
Recording verdicts is what the workbook's dropdown and
:mod:`export.review_tool` are for, and the page says so at the top.

Everything else about it is the same file: the same terms, in the same words,
before any name; the same columns in the same order, taken from the same
:data:`export.workbook.COLUMNS`; the same cases in the same order.

What is in :mod:`export.htmlkit` and not here
---------------------------------------------
The colors, the script, the two switches, the notice blocks and the cell
renderers for an address, for a fixed phrase and for a list of field names.
They are shared with the page per linkage, the person browser and the index,
and four copies of that chrome would be four things to keep in step.  What is
left here is what is about *cases*.
"""

from __future__ import annotations

import argparse
import html
import os
from typing import Dict, Optional, Sequence, Tuple

from export import casebook, grid, htmlkit, i18n, manifest, pdfview, workbook

#: Columns the sheet has and the page does not: the two the reader fills in.
#: See the module docstring -- a page cannot keep them.
NOT_SHOWN = {"verdict", "notes"}

#: The page's columns, taken from the sheet's so that the two cannot drift.
COLUMNS: Tuple[Tuple[str, str, int], ...] = tuple(
    column for column in workbook.COLUMNS if column[0] not in NOT_SHOWN)

#: Columns whose text is one of the fixed phrases about what a document says,
#: and the attribute on the :class:`~export.casebook.Case` that holds it as
#: :data:`~export.casebook.StatementParts`.  These cells are written to the
#: page as the fact rather than as the sentence -- a phrase key, a place name
#: and the asterisk flag -- and the browser makes the sentence in whichever
#: language is being read.  Writing all four sentences into every cell would
#: quadruple the largest columns of a file that already runs to megabytes.
STATEMENT_COLUMNS = {
    "list_statement": "list_statement_parts",
    "register_statement": "register_statement_parts",
}

#: Columns holding a list of the fields that agreed, which are named in
#: :data:`export.i18n.FIELD_NAMES` and are translated the same way.
FIELD_LIST_COLUMNS = ("corroborating", "via_alternative")


#: The shared renderers, under the names this module used before they moved.
#: :mod:`tests.test_pdfview` and :mod:`tests.test_i18n` reach for some of them,
#: and a page is easier to read when the call beside ``_evidence_links_cell``
#: looks like a call and not like a package path.
_link_cell = htmlkit.link_cell
_says_span = htmlkit.says_span
_text_cell = htmlkit.text_cell


def _evidence_links_cell(case: casebook.Case) -> str:
    """The independent records' addresses, one per line, in citation order.

    The sheet's version of this column is a list of bare URLs, because a
    spreadsheet cell can carry one hyperlink and a case can cite five
    documents.  Here each is a link labeled by what it opens, which is what
    the column is for.
    """
    if not case.evidence:
        return ('<span class="none" data-i18n="none">'
                + html.escape(i18n.t("none")) + '</span>')
    return "".join(
        f'<div class="ev">{htmlkit.tag_span(item.source)} '
        f'{_link_cell(item.link, item.here)}</div>' for item in case.evidence)


def _evidence_statements_cell(case: casebook.Case) -> str:
    """What each independent record states, one per line.

    Built from the evidence rather than from :func:`export.workbook.flatten`,
    which renders the same column as one block of English text.  The page needs
    each line separately: the source tag is a value and stays, the statement is
    a fixed phrase and is rebuilt in the browser, and the bracket after it
    naming the fields that agreed is this package's own wording.
    """
    if not case.evidence:
        return ('<span class="none" data-i18n="none">'
                + html.escape(i18n.t("none")) + '</span>')
    lines = []
    for item in case.evidence:
        lines.append(f'<div class="ev">{htmlkit.tag_span(item.source)} '
                     f'{_says_span(item.statement_parts)} '
                     f'{htmlkit.fields_span(item.corroborating, agreed=True)}'
                     f'</div>')
    return "".join(lines)


def _cell(case: casebook.Case, key: str, values: Dict[str, object]) -> str:
    """One cell: the sheet's text, except where the page can do better.

    Four kinds of cell are written as what they mean rather than as the
    English sentence the sheet prints, so that the browser can put them into
    the language being read: an address, a fixed phrase about what a document
    says, the identification label, and a list of field names.  Everything
    else is a value read from a source and is printed exactly as the sheet
    prints it.
    """
    if key in workbook.LINK_COLUMNS:
        return _link_cell(getattr(case, key),
                          getattr(case, key.replace("_link", "_here"), ""))
    if key == "evidence_links":
        return _evidence_links_cell(case)
    if key == "evidence_statements":
        return _evidence_statements_cell(case)
    if key in STATEMENT_COLUMNS:
        return _says_span(getattr(case, STATEMENT_COLUMNS[key]))
    if key == "identification":
        return (f'<span data-label="'
                f'{html.escape(case.identification, quote=True)}">'
                f'{html.escape(i18n.LABEL_TEXT["en"][case.identification])}'
                f'</span>')
    if key in FIELD_LIST_COLUMNS:
        return htmlkit.fields_span(getattr(case, key))
    return _text_cell(values[key])


def _row(case: casebook.Case, values: Dict[str, object]) -> str:
    """One case as a ``<tr>``.

    The page is drawn from data (:mod:`export.grid`); this is kept because
    it is the plainest statement of what each cell is, and the tests read it.
    """
    return ("<tr>"
            + "".join(f"<td>{_cell(case, key, values)}</td>"
                      for key, _heading, _floor in COLUMNS)
            + "</tr>")


def _headings() -> str:
    return ("<tr>"
            + "".join(f'<th data-col="{html.escape(key, quote=True)}">'
                      f'{html.escape(heading)}</th>'
                      for key, heading, _floor in COLUMNS)
            + "</tr>")


def _terms_html() -> str:
    """The terms, four times over, one block per language."""
    return htmlkit.terms_blocks(
        lambda code: i18n.t("terms_heading_page", code),
        lambda code: i18n.TERMS[code])


_about_html = htmlkit.about_blocks
_sources_html = htmlkit.sources_html
_language_control = htmlkit.language_control


#: The page chrome.  The case page is drawn by
#: :mod:`export.grid` like the linkage pages; ``_SCRIPT`` is that engine.
_STYLE = htmlkit.STYLE + grid.STYLE
_SCRIPT = grid.SCRIPT

#: Which toggle each column belongs to.
GROUP: Dict[str, str] = {
    "number": "row",
    "identification": "match", "corroborating": "match",
    "via_alternative": "match",
    "list_name": "list", "list_father": "list", "list_birth_year": "list",
    "list_birth_place": "list",
    "register_name": "register", "register_father": "register",
    "register_birth_year": "register", "register_birth_place": "register",
    "list_statement": "statements", "register_statement": "statements",
    "list_citation": "refs", "list_link": "refs",
    "register_citation": "refs", "register_link": "refs",
    "list_contested": "listsources", "list_contributing": "listsources",
    "list_id": "ids", "register_id": "ids",
    "evidence_count": "evidence", "evidence_sources": "evidence",
    "evidence_statements": "evidence", "evidence_citations": "evidence",
    "evidence_links": "evidence",
}

#: The two records' columns that line up in the Compare view, by the
#: record-column heading the linkage pages use for them.
ALIGNED = (("name", "list_name", "register_name"),
           ("father", "list_father", "register_father"),
           ("birth_year", "list_birth_year", "register_birth_year"),
           ("birth_place", "list_birth_place", "register_birth_place"),
           ("statement", "list_statement", "register_statement"),
           ("citation", "list_citation", "register_citation"),
           ("link", "list_link", "register_link"),
           ("record_id", "list_id", "register_id"))

ATTRS = ("flab", "fcor", "fhow", "fblank", "fone", "ftol", "ffs")


def _value(case: casebook.Case, key: str, values: Dict[str, object]) -> object:
    """One cell as a :mod:`export.grid` value, mirroring :func:`_cell`."""
    if key in workbook.LINK_COLUMNS:
        return grid.link(getattr(case, key),
                         getattr(case, key.replace("_link", "_here"), ""))
    if key == "evidence_links":
        if not case.evidence:
            return ["N", "none"]
        return ["V", [[item.source, grid.link(item.link, item.here)]
                      for item in case.evidence]]
    if key == "evidence_statements":
        if not case.evidence:
            return ["N", "none"]
        return ["V", [[item.source, grid.says(item.statement_parts),
                       grid.fields(item.corroborating, agreed=True)]
                      for item in case.evidence]]
    if key in STATEMENT_COLUMNS:
        return grid.says(getattr(case, STATEMENT_COLUMNS[key]))
    if key == "identification":
        return ["B", case.identification]
    if key in FIELD_LIST_COLUMNS:
        return grid.fields(getattr(case, key))
    return grid.text(values[key])


def data_for(cases: Sequence[casebook.Case],
             variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None
             ) -> Tuple[list, Dict[str, object]]:
    """The columns and the encoded data block for the case page."""
    from export import pair_page
    columns = [grid.Column(key, GROUP.get(key, "match"),
                           f' data-col="{html.escape(key, quote=True)}"', heading)
               for key, heading, _floor in COLUMNS]
    attrs = [a for a in ATTRS if variant is not None or a not in ("ftol", "ffs")]
    columns += [grid.Column(attr, attr=attr) for attr in attrs]
    index = {col.id: c for c, col in enumerate(columns)}
    rows = []
    for case in cases:
        values = workbook.flatten(case)
        codes = {"flab": case.identification,
                 "fcor": pair_page.corroboration_code(case.corroborating),
                 "fhow": "v" if case.via_alternative else pair_page.HOW_NONE,
                 "fblank": case.blank_rule or pair_page.NOT_FORMED,
                 "fone": pair_page.one_sided_code(case.one_sided)}
        if variant is not None:
            mask, code = variant.get((case.list_id, case.register_id), ("", ""))
            codes["ftol"], codes["ffs"] = mask, code or pair_page.UNSCORED
        rows.append([codes[col.attr] if col.attr else _value(case, col.id, values)
                     for col in columns])
    data = grid.encode(columns, [("cases", rows)])
    data.update({
        "page": "cases", "name": "cases", "number": index["number"],
        # each case number opens that case in the review tool beside this file
        "numlink": "review.html#case-",
        "compare": [[index[l], index[r], "says" if key == "statement" else "text",
                     "", 1 if key == "statement" else 0]
                    for key, l, r in ALIGNED[:5]],
        "cview": {"fields": [["pair_columns", key, index[l], index[r]]
                             for key, l, r in ALIGNED],
                  "meta": [index[k] for k in ("identification", "corroborating",
                                              "via_alternative")],
                  "extra": [index[k] for k in ("list_contested", "list_contributing",
                                               "evidence_count", "evidence_sources",
                                               "evidence_statements",
                                               "evidence_citations",
                                               "evidence_links")],
                  "sides": [["ui", "grid_side_list"], ["ui", "grid_side_register"]]},
        "chips": {"col": index["identification"], "select": "f-flab",
                  "codes": {label: label for label in i18n.LABEL_TEXT["en"]}},
        "groups": [["match", "grid_group_match", ""],
                   ["list", "grid_group_list", ""],
                   ["register", "grid_group_register", ""],
                   ["statements", "grid_group_statements", ""],
                   ["refs", "grid_group_refs", ""],
                   ["listsources", "grid_group_listsources", ""],
                   ["ids", "grid_group_ids", ""],
                   ["evidence", "grid_group_evidence", ""]],
        "view": "compare",
    })
    return columns, data


def filter_controls(has_variants: bool):
    """The case page's filters: how securely identified, what agreed, a
    contested reading, the two blank filters, and -- where the sidecar
    exists -- the birth-year and model filters.  None opens narrowed: the
    page is already the narrow selection."""
    from analysis import adjudicate
    from export import pair_page, pairbook, variants
    controls = [
        htmlkit.filter_select(
            "data-flab", "narrow_identification",
            [("", "data-i18n", "narrow_identification_any")]
            + [(label, "data-label", label) for label in adjudicate.LABEL_ORDER]),
        htmlkit.filter_select(
            "data-fcor", "narrow_corroboration",
            [("", "data-i18n", "grid_cor_any"),
             ("n0", "data-i18n", "grid_cor_n0"),
             ("n1", "data-i18n", "grid_cor_n1"),
             ("n2", "data-i18n", "grid_cor_n2"),
             ("n3", "data-i18n", "grid_cor_n3")], mode="has"),
        htmlkit.filter_select(
            "data-fhow", "narrow_formed",
            [("", "data-i18n", "grid_how_any"),
             ("v", "data-i18n", "grid_how_v"),
             (pair_page.HOW_NONE, "data-i18n", "grid_how_none")], mode="has"),
    ]
    blank = pair_page.blank_filters(pairbook.PRINCIPAL,
                                    note_key="narrow_blanks_note_cases")
    controls += blank[:2]
    notes = [blank[2]]
    if has_variants:
        controls.append(htmlkit.filter_select(
            "data-ffs", "narrow_model",
            [("", "data-i18n", "narrow_model_any"),
             ("E", "data-i18n", "narrow_model_e"),
             ("R", "data-i18n", "narrow_model_r"),
             ("B", "data-i18n", "narrow_model_b"),
             (pair_page.UNSCORED, "data-i18n", "narrow_model_none")]))
    return controls, notes


def render(cases: Sequence[casebook.Case],
           variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None
           ) -> str:
    """The whole page as a string."""
    columns, data = data_for(cases, variant)
    about = f"""<details class="terms">
{htmlkit.terms_summary()}
{_terms_html()}
{_about_html()}
{_sources_html()}
</details>"""
    filters, notes = filter_controls(variant is not None)
    # No tolerance selector: this page holds the published cases only, every
    # one of which forms at every tolerance up to five, so the selector could
    # change nothing here.  The linkage page has it, with
    # the pairs a wider tolerance adds.
    controls = grid.toolbar(tolerance=False, filters=filters, notes=notes)
    sections = grid.section("cases", "cases_heading", "cases_none", len(cases),
                            columns)
    title = (f'<span data-i18n="title">{html.escape(i18n.t("title"))}</span>')
    sub = (f'{html.escape(corpus_TITLE("jms"))} &nbsp;\u2194&nbsp; '
           f'{html.escape(corpus_TITLE("mg64"))} &middot; '
           f'<a href="index.html" data-i18n="grid_home">'
           f'{html.escape(i18n.t("grid_home"))}</a>')
    return grid.page(title_key="title", title_html=title, sub_html=sub,
                     about=about, controls_html=controls,
                     sections_html=sections, data=data, count_key="count_shown")


def corpus_TITLE(name: str) -> str:
    from analysis import corpus as corpus_module
    return i18n.source_title(name)


def write(path: str, cases: Sequence[casebook.Case], verbose: bool = False,
          variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None) -> str:
    """Write the page, and the scan viewers it links into.  Returns the path.

    The viewers go in a ``scans`` folder beside the page, because that is
    where the links written into it point; writing the page without them would
    leave every one of those links opening nothing.  On a build that holds no
    scan text the folder is not created and no link is written, and the page
    is exactly what it was before this existed.
    """
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    viewers = pdfview.Viewers(os.path.join(directory, pdfview.DIRNAME))
    pdfview.attach(cases, viewers)
    viewers.write(verbose=verbose)
    text = render(cases, variant)
    with open(path, "w", encoding="utf8") as fh:
        fh.write(text)
    if verbose:
        print(f"wrote {path}: {len(cases):,} cases, {len(text) / 1e6:.1f} MB")
    manifest.record(
        path, kind="case page", title=os.path.basename(path), rows=len(cases),
        note="The same cases as the workbook, as one page that opens in any "
             "browser, with no verdict column because a page cannot keep one.")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    casebook.add_arguments(ap)
    ap.add_argument("-o", "--out", required=True, metavar="FILE",
                    help="Where to write the .html. Required, and deliberately "
                         "has no default: this file holds the names of people "
                         "who were killed and should be written somewhere its "
                         "author has chosen.")
    args = ap.parse_args(argv)

    cases = casebook.from_arguments(args)
    if not cases:
        print("no cases matched; nothing written")
        return 1
    from analysis.paths import Paths
    from export import variants
    doc = variants.load(Paths(getattr(args, "build", None)), "jms__mg64")
    write(args.out, cases, verbose=True,
          variant=variants.by_pair(doc) if doc else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
