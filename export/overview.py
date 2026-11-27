# -*- coding: utf-8 -*-
"""The cases at a glance, with how firmly each one is linked, on one light page.

    python3 -m export.overview -o overview.html -v

Three files already hold these cases.  :mod:`export.workbook` and
:mod:`export.html_workbook` hold all twenty-nine columns of them;
:mod:`export.review_tool` holds them one at a time, for someone working
through.  This holds the columns that identify a case, the three that open the
records it is made of, and two of its own that say how firmly it is linked, on
a page small enough to scroll.

Why it exists
-------------
**Because the answer to "how firm is this link?" was only available in
aggregate.**  :mod:`analysis.sensitivity` reports how many cases survive a
wider birth-year window and :mod:`analysis.fs_crossref` reports how many pairs
a probabilistic model endorses, but neither writes the answer per pair.
:mod:`export.variants` now does, and this is where it is shown as a column
rather than only offered as a filter.

**Because it could not go on the pair page.**  ``pairs_html/jms__mg64.html``
carries all 43,379 pairs and runs to a hundred and nine megabytes; two more
columns on every row of it buys nothing for a reader who came for the 1,800.
That page got the two as *filters*, which cost four characters a row.  The
columns are here, on the 1,800.

**And because a row here is one click from the case.**  The number in the
first column opens the same case in :mod:`export.review_tool`'s page, at
``review.html#case-<n>``, if one was written into the same folder.  That is the
only address either file needs to know about the other, and it is why the
review tool gained per-case addresses.

**And one click from the sources.**  Three columns carry the addresses: where
the list's record is published, where the register's is, and where each
independent record that corroborates them is.  The citation columns beside
them in the sheet are still left out -- they are the widest columns in it and
they say in prose what the link does by opening -- but the addresses
themselves are here now.  A page that shows what two sources say about a
person and gives no way to go and look is asking to be taken on trust, which
is the opposite of what this package is for.  Each is rendered by
:func:`export.htmlkit.link_cell`, so it carries the publisher's address *and*
the page in the local scan viewer, exactly as the case page and the review
tool carry them.

What the two added columns are, and are not
-------------------------------------------
They are not read from any source.  One says at which birth-year tolerances
this study's own linkage still forms the pair, and the other what a
probabilistic model made of it.  Both are this study asking itself a question
about its own method, and the notice at the top of the page says so before any
name appears.  Neither settles which record is right; nothing in this package
does.

Every case on this page is one where the Jasenovac list places the death at
the Jasenovac sites and the 1964 register places it somewhere else or records a
survival -- so there is no death-place filter here.  It would have one value.
The pair page, where the relation genuinely varies, is where that filter
belongs, and it is there.
"""

from __future__ import annotations

import argparse
import html
import os
from typing import Dict, Optional, Sequence, Tuple

from analysis import adjudicate
from analysis.paths import Paths

from export import (casebook, html_workbook, htmlkit, i18n, manifest,
                    pair_page, pairbook, pdfview, variants, workbook)

#: The review tool's file name, as :mod:`pipeline.stages` writes it, and the
#: only thing this page assumes about the folder it lands in.  A relative
#: address on purpose: the folder gets forwarded whole, and an absolute one
#: would break the moment it was.
REVIEW_FILE = "review.html"

#: Which of :data:`export.workbook.COLUMNS` this page shows, in this order.
#: Keys and not headings, so that the headings stay the sheet's and stay
#: translated by the table the other pages read (``data-col``).
#:
#: The citation columns are left out: they are the widest columns in the
#: workbook and they describe in prose the same document the address beside
#: them opens.  The three address columns are in, each directly after the side
#: it belongs to, so that the link to a record sits with what that record says
#: rather than in a block of links at the end that a reader has to count
#: across to.
FROM_CASES: Tuple[str, ...] = (
    "number", "identification", "corroborating",
    "list_name", "list_father", "list_birth_year", "list_birth_place",
    "list_statement", "list_link",
    "register_name", "register_father", "register_birth_year",
    "register_birth_place", "register_statement", "register_link",
    "evidence_sources", "evidence_links",
)

#: The two columns that are this page's own: the key it is rendered under and
#: the :data:`export.i18n.UI` key of its heading.  They are not in
#: :data:`export.workbook.COLUMNS` because the sheet does not have them, and
#: adding them there to borrow a heading would put two columns into a file
#: that cannot fill them.
OWN_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("tolerances", "col_tolerances"),
    ("model", "col_model"),
)

#: The model's four answers, as a cell.  Keyed by the sidecar's own codes; the
#: wordings are short because this is a column and not a sentence, and the
#: long forms :data:`export.variants.FS_TEXT` prints are what the workbook
#: uses, where there is room.
FS_CELL_KEY: Dict[str, str] = {
    "E": "fs_endorsed", "R": "fs_review", "B": "fs_below", "": "fs_unscored",
}

#: Written on a row the sidecar did not reach.  A code and not the empty
#: string, because an empty attribute is what an unfiltered option means.
UNSCORED = "-"

#: The whole birth-year sweep, as the sidecar writes a mask of it.
EVERY_TOLERANCE = "".join(str(width) for width in variants.TOLERANCES)

#: The sheet's English heading for each of its columns.  Read from the sheet
#: rather than restated, so a column renamed there arrives here as a rename
#: and not as a second name for one thing.
HEADING: Dict[str, str] = {key: heading
                           for key, heading, _floor in workbook.COLUMNS}


def _tolerance_cell(mask: str) -> str:
    """At which birth-year tolerances the linkage still forms this pair.

    Written as the tolerances themselves rather than as a count or a verdict:
    the masks do not nest -- 218 of these pairs form at the paper's setting and
    at no wider one -- so "forms at four of six" would hide which four, and
    which four is the whole of what the column is for.

    The value carries no words, so it is the same in every language and is not
    translated.  Only the sentence that stands in for a missing one is.
    """
    if not mask:
        return (f'<span class="none" data-i18n="tolerances_unknown">'
                f'{html.escape(i18n.t("tolerances_unknown"))}</span>')
    return html.escape(", ".join("\u00b1" + width for width in mask))


def _model_cell(code: str) -> str:
    key = FS_CELL_KEY.get(code, "fs_unscored")
    return (f'<span data-i18n="{key}">{html.escape(i18n.t(key))}</span>')


def _number_cell(case: casebook.Case) -> str:
    """The case number, as a link into the review tool beside this file.

    ``rel="noopener"`` and a plain relative address: the target is a file in
    the same folder, and the two are written by the same build.
    """
    return (f'<a class="open" href="{REVIEW_FILE}#case-{case.number}" '
            f'rel="noopener">{case.number}</a>')


def _row_attrs(case: casebook.Case, mask: str, code: str) -> str:
    """What the three filters read off one row.

    Deliberately not ``data-label``, which the translator fills by rewriting
    the element's contents: a ``<tr>`` carrying one would have every cell in
    it replaced by a phrase the moment the language was applied.
    """
    return (f' data-flab="{html.escape(case.identification, quote=True)}"'
            f' data-ftol="{html.escape(mask, quote=True)}"'
            f' data-ffs="{html.escape(code or UNSCORED, quote=True)}"'
            # The pair page's two blank filters, read the same way.
            f' data-fblank="{html.escape(case.blank_rule or pair_page.NOT_FORMED, quote=True)}"'
            f' data-fone="{pair_page.one_sided_code(case.one_sided)}"')


def _cell(case: casebook.Case, key: str, values: Dict[str, object],
          mask: str, code: str) -> str:
    """One cell.

    Everything but the three columns this page invented goes through
    :func:`export.html_workbook._cell`, which is what the case page uses, so
    the two cannot render the same case differently.
    """
    if key == "number":
        return _number_cell(case)
    if key == "tolerances":
        return _tolerance_cell(mask)
    if key == "model":
        return _model_cell(code)
    return html_workbook._cell(case, key, values)


def _headings() -> str:
    """The header row: the sheet's headings, then this page's own two.

    A borrowed heading is translated through ``data-col`` and this page's own
    through ``data-i18n``, because the two live in different tables -- the
    first is keyed by a workbook column and the second is chrome.
    """
    cells = [f'<th data-col="{html.escape(key, quote=True)}">'
             f'{html.escape(HEADING[key])}</th>' for key in FROM_CASES]
    cells += [f'<th data-i18n="{key}">{html.escape(i18n.t(key))}</th>'
              for _column, key in OWN_COLUMNS]
    return "<tr>" + "".join(cells) + "</tr>"


def filters_html() -> str:
    """The row of filters under the search box.

    None of them opens narrowed.  The page is already the narrow selection --
    it holds the 1,800 cases and not the 43,379 pairs -- and a page that
    arrived pre-filtered on top of that would be hiding rows twice over.
    """
    controls = [
        htmlkit.filter_select(
            "data-flab", "narrow_identification",
            [("", "data-i18n", "narrow_identification_any")]
            + [(label, "data-label", label)
               for label in adjudicate.LABEL_ORDER]),
        htmlkit.filter_select(
            "data-ffs", "narrow_model",
            [("", "data-i18n", "narrow_model_any"),
             ("E", "data-i18n", "narrow_model_e"),
             ("R", "data-i18n", "narrow_model_r"),
             ("B", "data-i18n", "narrow_model_b"),
             (UNSCORED, "data-i18n", "narrow_model_none")]),
        f'<span class="quiet" data-i18n="overview_review_link">'
        f'{html.escape(i18n.t("overview_review_link"))}</span>',
    ]
    # Every case is a pair of the principal linkage, so the pair page's two
    # blank filters apply unchanged; neither opens narrowed.
    controls[3:3] = pair_page.blank_filters(pairbook.PRINCIPAL,
                                            note_key="narrow_blanks_note_cases")
    return '<div class="filters">' + "\n".join(controls) + "</div>"


def _note_blocks() -> str:
    """What the page is, four times over, as the terms are.

    One paragraph and not a ``data-i18n`` span, because it is the page's
    account of its own two invented columns and belongs in the source in every
    language for the same reason the terms do.
    """
    return "\n".join(
        f'<div class="lang-block" data-lang="{code}">'
        f'<p>{html.escape(i18n.t("overview_note", code))}</p></div>'
        for code in i18n.CODES)


def render(cases: Sequence[casebook.Case],
           variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None
           ) -> str:
    """The whole page as a string."""
    keys = tuple(FROM_CASES) + tuple(column for column, _key in OWN_COLUMNS)
    rows = []
    for case in cases:
        mask, code = ("", "") if variant is None else variant.get(
            (case.list_id, case.register_id), ("", ""))
        values = workbook.flatten(case)
        rows.append(f"<tr{_row_attrs(case, mask, code)}>"
                    + "".join(f"<td>{_cell(case, key, values, mask, code)}</td>"
                              for key in keys)
                    + "</tr>")
    body = "\n".join(rows)
    terms = htmlkit.terms_blocks(
        lambda code: i18n.t("terms_heading_page", code),
        lambda code: i18n.TERMS[code])
    return f"""<!doctype html>
<html lang="{i18n.DEFAULT}" data-theme="auto" data-title-key="title_overview">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(i18n.t("title_overview"))}</title>
<style>{htmlkit.STYLE}</style>
{htmlkit.progress_bar()}
{htmlkit.header_bar(f'<span data-i18n="title_overview">{html.escape(i18n.t("title_overview"))}</span>', '<a href="index.html" data-i18n="grid_home">' + html.escape(i18n.t("grid_home")) + '</a>')}
<details class="terms">
{htmlkit.terms_summary()}
{_note_blocks()}
{terms}
{htmlkit.about_blocks()}
{htmlkit.sources_html()}
</details>
<div class="controls">
<label for="q" data-i18n="search_all_columns">{html.escape(i18n.t("search_all_columns"))}</label>
<input id="q" type="search" autocomplete="off" placeholder="{html.escape(i18n.t("search_all_placeholder"), quote=True)}">
<span id="count"></span>
{filters_html()}
</div>
<div class="scroll">
<table class="rows">
<thead>{_headings()}</thead>
<tbody>
{body}
</tbody>
</table>
</div>
<script>var I18N = {i18n.payload()};</script>
<script>{htmlkit.SCRIPT}</script>
</html>
"""


def write(path: str, cases: Sequence[casebook.Case],
          variant: Optional[Dict[Tuple[str, str], Tuple[str, str]]] = None,
          verbose: bool = False) -> str:
    """Write the page, and the scan viewers its statement columns link into."""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    viewers = pdfview.Viewers(os.path.join(directory, pdfview.DIRNAME))
    pdfview.attach(cases, viewers)
    viewers.write(verbose=verbose)
    text = render(cases, variant)
    with open(path, "w", encoding="utf8") as fh:
        fh.write(text)
    if verbose:
        print(f"wrote {path}: {len(cases):,} cases, "
              f"{len(text) / 1e6:.1f} MB")
    manifest.record(
        path, kind="overview page", title=os.path.basename(path),
        rows=len(cases),
        note="One row per case, with the birth-year tolerances at which the "
             "linkage still forms the pair and what a probabilistic model "
             "made of it. Each case number opens that case in review.html.")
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
    # Only where the sidecar has already been computed.  This exporter does not
    # compute it -- that costs two and a half minutes -- and a build without it
    # gets the page with the two columns saying so.
    doc = variants.load(Paths(getattr(args, "build", None)), "jms__mg64")
    if doc is None:
        print("no variants sidecar; the last two columns will say so. "
              "Run python3 -m export.variants to fill them.")
    write(args.out, cases,
          variant=variants.by_pair(doc) if doc else None, verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
