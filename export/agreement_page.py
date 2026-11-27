# -*- coding: utf-8 -*-
"""Do the sources agree with each other? Every pair of the ten, on one page.

    python3 -m export.agreement_page -o agreement.html -v

:mod:`analysis.triangulate` already computes this.  It takes every person named
by at least two of the ten datasets and asks whether the datasets that name
them say the same thing about the place of death and about the fate, and it
reports the answer both in aggregate and as a matrix over every pair of
datasets.  The matrix is in ``triangulate_stats.json`` and in the analysis
report beside it, and it has never been shown to a reader.  This is the page.

Why it exists
-------------
**Because the interesting part of that measurement is the part the aggregate
hides.**  The pooled place agreement is 86.4%, and it is 86.4% almost entirely
because the two principal lists agree with each other over forty-six thousand
comparisons and swamp everything else.  Set the two aside and the eight
cross-reference sources agree with each other about a place 74.9% of the time.
Go down to the pairs and the range is from 96.4% to 13.6%.  A reader given only
the pooled figure would conclude the sources corroborate one another; a reader
given only the worst pair would conclude they contradict one another.  Neither
conclusion survives the table, which is the point of printing it.

**Because it answers a question the linkages cannot.**  This study configures
seventeen linkages out of the forty-five pairs the ten sources allow: the two
principal lists against each other, and each of the eight cross-reference
sources against each of the two principal lists.  Nothing links a
cross-reference source to another cross-reference source, so the question
"do *those* two agree?" has no linkage behind it.  It has this table behind it,
because triangulate's identity key is a person and not a pair, and a person
named by three datasets is compared in all three of the pairs they make.  The
``linked by this study`` column says of every row which kind of pair it is.

**And because building the twenty-eight missing linkages was measured and
rejected.**  All twenty-eight were run: they cost twenty-three seconds and
yield 6,478 candidate pairs, of which 85.6% rest on the name alone -- and of
the 1,330 whose two records name different places of death, 1,251 do.  The
orientation rule forgives a blank on the left record, and a cross-reference
source against another cross-reference source is sparse against sparse, so
there is nothing to forgive against.  Publishing thirteen hundred
disagreements resting on nothing but a shared name would contradict the
corroboration discipline the rest of the study is built on.  What is shown here
instead is the comparison over people the study can already identify, and
**every percentage is printed beside the number of comparisons it was taken
over**, because that is the figure that decides what a rate is worth.

What is on the page, and what is not
------------------------------------
Three tables, in this order.

1. **What each source brings.**  Its record count, and how many of those
   records can take part at all.  Triangulate's key requires a stated birth
   year, and the ten sources differ enormously in whether they give one: the
   Auschwitz certificates give one for almost every entry, the Miletic rosters
   for about a sixth.  A dataset's absence from a row of the pair table means
   it had nothing to compare, **not** that it agreed, and this table is where a
   reader sees why.
2. **Every pair of the ten**, with the three readings of "the same place" that
   triangulate reports side by side -- the Jasenovac sites, the locality, and the
   folded string -- and the fate beside them, and the rate chance alone would
   have produced beside that.  Forty-two rows and not forty-five: three pairs
   name no person in common at all and so have no row, and the note under the
   table says which three.
3. **The two aggregates**, with their units stated in the row label, because
   they are not the same unit.  The pooled figure is summed over every pair of
   sources and counts a person once per pair they appear in; the
   cross-reference figure is over every person, with the two principal lists
   set aside.  Putting the two in one table without saying so would invite the
   reader to subtract one from the other.

**No column is headed "correct", and none should be read as if it were.**  A
source that disagrees with the others about a place may be the one that is
right; several of these compilations were made from documents the others never
saw.  Nothing on this page adjudicates, here or anywhere.

**And this is the one export that names nobody.**  Every other file in this
package prints the names of people who were killed, and every other exporter
therefore refuses to write anywhere but a path its author has chosen.  This
page is counts and percentages over pairs of source abbreviations, so it has a
default output name like an ordinary program.

Where the numbers come from
---------------------------
``<build>/analysis/triangulate_stats.json``, and nowhere else.  Nothing is
recomputed here: the only arithmetic this module does is counting how many rows
fall in a category, for the sentence that says so.  A percentage the analysis
left undefined -- because chance alone would have produced complete agreement,
or because there was nothing to compare -- is printed as the words for that and
never as a zero.
"""

from __future__ import annotations

import argparse
import html
import json
import os
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

from analysis import corpus as corpus_module
from analysis import link_all
from analysis.paths import Paths

from export import htmlkit, i18n, manifest

#: The analysis this page is a view of.  Named once, and used both to find the
#: file and to say which module to run when it is not there.
ANALYSIS = "triangulate"

#: Below this many comparisons of a place, a pair's percentage is a percentage
#: of very little.  Nothing is hidden or flagged on the strength of it -- the
#: comparison count is in its own column on every row -- but the note under the
#: table counts the pairs that fall below it, and the number is passed into
#: that sentence rather than spelled into the four translations of it, so that
#: moving it here moves it everywhere.
SMALL = 100

#: The pair table's columns: the key this module renders under, and the
#: :data:`export.i18n.UI` key of its heading.  Keys and not headings, so the
#: heading follows the language like the rest of the chrome.
#:
#: The three place readings are printed together on purpose.  They are nested
#: -- each is more generous than the last, so the three rates fall
#: monotonically -- and the gap between them is the cost of the boundary that
#: defines a disagreement.  Showing only the headline would hide the choice.
PAIR_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("pair", "agr_col_pair"),
    ("linked", "agr_col_linked"),
    ("both", "agr_col_both"),
    ("place_comparable", "agr_col_place_comparable"),
    ("place_agree", "agr_col_place_agree"),
    ("place_pct", "agr_col_place_pct"),
    ("locality_pct", "agr_col_locality_pct"),
    ("folded_pct", "agr_col_folded_pct"),
    ("chance_pct", "agr_col_chance"),
    ("kappa", "agr_col_kappa"),
    ("fate_comparable", "agr_col_fate_comparable"),
    ("fate_agree", "agr_col_fate_agree"),
    ("fate_pct", "agr_col_fate_pct"),
)

#: The participation table's columns, the same way.
SOURCE_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("source", "agr_col_source"),
    ("records", "agr_col_records"),
    ("usable", "agr_col_usable"),
    ("usable_pct", "agr_col_usable_pct"),
)

#: The aggregate table's columns.
SUMMARY_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("scope", "agr_col_scope"),
    ("comparisons", "agr_col_comparisons"),
    ("agreement", "agr_col_agreement"),
    ("chance", "agr_col_chance"),
    ("kappa", "agr_col_kappa"),
)

#: The four aggregate rows: which key of the stats file, which field in it,
#: and the label that states what the row is counted over.  The unit is in the
#: label and not in a footnote, because the first two rows count a person once
#: per pair of sources naming them and the last two count each person once,
#: and a reader who took the four for one series would draw a difference
#: between two numbers that are not on the same denominator.
SUMMARY_ROWS: Tuple[Tuple[str, str, str], ...] = (
    ("pooled_chance_corrected", "place", "agr_scope_pooled_place"),
    ("pooled_chance_corrected", "fate", "agr_scope_pooled_fate"),
    ("excluding_the_two_principal_lists", "place", "agr_scope_rest_place"),
    ("excluding_the_two_principal_lists", "fate", "agr_scope_rest_fate"),
)

#: What a row of the pair table carries for the two filters.  Deliberately not
#: ``data-label`` or ``data-rel``: the translator fills those by rewriting the
#: element's contents, and a ``<tr>`` carrying one would have every cell in it
#: replaced by a phrase the moment the language was applied.
LINKED_ATTR = "data-flnk"
COMPARED_ATTR = "data-fcmp"


class PairRow(NamedTuple):
    """One pair of sources, as the page shows it."""

    key: str
    left: str
    right: str
    linked: bool
    both: int
    place_comparable: int
    place_agree: int
    place_pct: Optional[float]
    locality_pct: Optional[float]
    folded_pct: Optional[float]
    chance_pct: Optional[float]
    kappa: Optional[float]
    fate_comparable: int
    fate_agree: int
    fate_pct: Optional[float]


def load(paths: Paths) -> Dict[str, object]:
    """Read the analysis this page shows, or say which module produces it.

    The same failure mode and the same wording as :func:`figures.base.load_stats`
    -- a missing stats file is nearly always a build the analysis has not been
    run against yet, and naming the module is more use than a traceback.  Not
    imported from there because that package pulls in matplotlib, which a page
    of HTML has no business requiring.
    """
    path = os.path.join(paths.analysis, f"{ANALYSIS}_stats.json")
    if not os.path.exists(path):
        raise SystemExit(f"no stats at {path}\n"
                         f"Produce them with:  python3 -m analysis.{ANALYSIS}")
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def configured() -> Dict[str, bool]:
    """Which pairs of sources this study configures a linkage for.

    Asked of :func:`analysis.link_all.linkages`, which is where the seventeen
    are defined, rather than reconstructed from the two source lists here: a
    linkage added or dropped there must arrive here as one, and not as a second
    opinion about what the study links.

    The names are re-sorted because a linkage is *oriented* -- the sparser
    source goes on the left, so it is ``miletic__jms`` -- while triangulate
    compares two datasets symmetrically and keys its matrix alphabetically.
    """
    return {"__".join(sorted((one.left, one.right))): True
            for one in link_all.linkages()}


def rows(stats: Dict[str, object]) -> List[PairRow]:
    """Every pair the analysis has a row for, in the order it published them.

    Not re-sorted, by anything.  The obvious sort -- worst agreement first --
    would make the page a ranking of the sources, which is precisely what
    :mod:`analysis.triangulate` says in its own docstring that it is not.  The
    alphabetical order the matrix arrives in favors nobody, and a reader who
    wants a particular pair has the search box.
    """
    linked = configured()
    out = []
    for key, value in stats["per_dataset_pair"].items():
        left, right = key.split("__")
        chance = value["place_chance_corrected"]
        out.append(PairRow(
            key=key, left=left, right=right, linked=key in linked,
            both=int(value["people_named_by_both"]),
            place_comparable=int(value["place_comparable"]),
            place_agree=int(value["place_agree"]),
            place_pct=value["place_agreement_pct"],
            locality_pct=value["place_agreement_on_the_locality_pct"],
            folded_pct=value["place_agreement_on_the_folded_string_pct"],
            chance_pct=chance["expected_by_chance_pct"],
            kappa=chance["kappa"],
            fate_comparable=int(value["fate_comparable"]),
            fate_agree=int(value["fate_agree"]),
            fate_pct=value["fate_agreement_pct"]))
    return out


def absent(stats: Dict[str, object]) -> List[str]:
    """The pairs of sources with no row at all, in alphabetical order.

    Computed here rather than read, because the analysis publishes the pairs it
    could compare and says nothing about the ones it could not -- and a table
    of forty-two rows over ten sources silently drops three pairs unless the
    page works out which and says so.
    """
    have = set(stats["per_dataset_pair"])
    every = {"__".join(sorted((left, right)))
             for index, left in enumerate(corpus_module.ALL_SOURCES)
             for right in corpus_module.ALL_SOURCES[index + 1:]}
    return sorted(every - have)


# ------------------------------------------------------------------- cells

def _count(value: int) -> str:
    """A count, grouped the way every other table in this package groups one."""
    return f"{value:,}"


def _undefined() -> str:
    """The words for a figure the analysis did not compute."""
    return (f'<span class="none" data-i18n="agreement_not_computed">'
            f'{html.escape(i18n.t("agreement_not_computed"))}</span>')


def _pct(value: Optional[float]) -> str:
    """A percentage, or the words for one the analysis left undefined.

    Never a zero in place of a missing value.  A pair with nothing to compare
    and a pair whose two sources agreed about nothing are different findings,
    and 0% would print them the same.
    """
    return _undefined() if value is None else f"{value:.2f}%"


def _kappa(value: Optional[float]) -> str:
    """Cohen's kappa, undefined where chance alone gives full agreement."""
    return _undefined() if value is None else f"{value:.4f}"


def _cell(inner: str) -> str:
    """One ``<td>``, telling the sorter when it holds no value.

    A cell saying "not computed" is not a small number and must not sort as
    one.  Left to speak for itself it would also make the whole column
    non-numeric -- one word among forty percentages -- and the column would
    then be ordered as text.  Marked empty, the column stays numeric and the
    undefined cells collect at the end whichever way it is sorted, which is
    where a reader looking for the largest or the smallest wants them.
    """
    return (f'<td data-sort="">{inner}</td>' if inner == _undefined()
            else f"<td>{inner}</td>")


def _yes_no(flag: bool) -> str:
    key = "yes" if flag else "agreement_not_linked"
    return f'<span data-i18n="{key}">{html.escape(i18n.t(key))}</span>'


def _pair_cell(row: PairRow) -> str:
    """The two source tags, in the monospace the rest of the package uses."""
    return (f'<span class="tag">{html.escape(row.left)}</span> &middot; '
            f'<span class="tag">{html.escape(row.right)}</span>')


def _pair_value(row: PairRow, key: str) -> str:
    if key == "pair":
        return _pair_cell(row)
    if key == "linked":
        return _yes_no(row.linked)
    if key == "kappa":
        return _kappa(row.kappa)
    if key.endswith("_pct"):
        return _pct(getattr(row, key))
    return _count(getattr(row, key))


def _pair_attrs(row: PairRow) -> str:
    """What the two filters read off one row.

    Both values are facts about the row and not thresholds: whether the study
    configures a linkage for the pair, and whether the analysis had any place
    at all to compare.  A control that narrowed on a cut-off would put this
    module's opinion into the reader's selection, and the comparison count is
    already a column they can read for themselves.
    """
    return (f' {LINKED_ATTR}="{"y" if row.linked else "n"}"'
            f' {COMPARED_ATTR}="{"some" if row.place_comparable else "none"}"')


# ------------------------------------------------------------------ tables

def _headings(columns: Sequence[Tuple[str, str]]) -> str:
    return "<tr>" + "".join(
        f'<th data-i18n="{key}">{html.escape(i18n.t(key))}</th>'
        for _column, key in columns) + "</tr>"


def _plain_table(columns: Sequence[Tuple[str, str]],
                 body: Sequence[str]) -> str:
    """A table the search box and the filters do not touch.

    Only ``table.rows`` is searched and filtered, and the two small tables here
    must not be: the filters are page-wide, they narrow on attributes only the
    pair rows carry, and a page-wide filter meeting a row without the attribute
    hides it.  Choosing "not linked by this study" would empty the
    participation table, which is not what the reader asked for and reads as a
    broken page.  So the two small tables are ``table.sources`` -- the same
    borders, no rows for the script to find.
    """
    return ("<div class=\"scroll\">\n<table class=\"sources\">\n"
            f"<thead>{_headings(columns)}</thead>\n"
            "<tbody>\n" + "\n".join(body) + "\n</tbody>\n</table>\n</div>")


def sources_table(stats: Dict[str, object]) -> str:
    """What each source brings to the comparison, in the inventory's order."""
    per = stats["participation"]
    body = []
    for name in corpus_module.ALL_SOURCES:
        if name not in per:
            continue
        one = per[name]
        cells = {"source": f'<span class="tag">{html.escape(name)}</span>',
                 "records": _count(int(one["records"])),
                 "usable": _count(int(one["usable_here"])),
                 "usable_pct": _pct(one["usable_here_pct"])}
        body.append("<tr>" + "".join(_cell(cells[column])
                                     for column, _key in SOURCE_COLUMNS)
                    + "</tr>")
    return _plain_table(SOURCE_COLUMNS, body)


def summary_table(stats: Dict[str, object]) -> str:
    """The two aggregates, four rows, each row saying what it is counted over.

    The cross-reference rows have no chance-corrected figure in the analysis,
    and get the words for that rather than a blank: a gap in a table is read as
    a rendering fault, and a zero would be read as a claim.
    """
    body = []
    for block, field, label in SUMMARY_ROWS:
        one = stats[block][field]
        # The two blocks name the same quantities differently -- the pooled one
        # distinguishes the observed rate from the expected one, the other
        # publishes a single rate and no expectation -- so each is read by the
        # names it uses rather than through a translation table that would have
        # to be kept in step with the analysis.
        cells = {
            "scope": (f'<span data-i18n="{label}">'
                      f'{html.escape(i18n.t(label))}</span>'),
            "comparisons": _count(int(one["comparisons"])),
            "agreement": _pct(one.get("observed_agreement_pct",
                                      one.get("agreement_pct"))),
            "chance": _pct(one.get("expected_by_chance_pct")),
            "kappa": _kappa(one.get("kappa")),
        }
        body.append("<tr>" + "".join(_cell(cells[column])
                                     for column, _key in SUMMARY_COLUMNS)
                    + "</tr>")
    return _plain_table(SUMMARY_COLUMNS, body)


def pair_table(pairs: Sequence[PairRow]) -> str:
    """The forty-two rows, the one table on the page the controls act on."""
    body = "\n".join(
        f"<tr{_pair_attrs(row)}>"
        + "".join(_cell(_pair_value(row, column))
                  for column, _key in PAIR_COLUMNS) + "</tr>"
        for row in pairs)
    return ("<div class=\"scroll\">\n"
            "<table class=\"rows\" data-tally=\"tally-pairs\">\n"
            f"<thead>{_headings(PAIR_COLUMNS)}</thead>\n"
            f"<tbody>\n{body}\n</tbody>\n</table>\n</div>")


def filters_html() -> str:
    """The two filters under the search box.

    Neither opens narrowed.  Forty-two rows fit on a screen and a half, so
    there is nothing here for a default selection to rescue the reader from --
    and a page that arrived already hiding rows would be hiding the very
    comparison it exists to show.
    """
    controls = [
        htmlkit.filter_select(
            LINKED_ATTR, "narrow_linkage",
            [("", "data-i18n", "narrow_linkage_any"),
             ("y", "data-i18n", "narrow_linkage_yes"),
             ("n", "data-i18n", "narrow_linkage_no")]),
        htmlkit.filter_select(
            COMPARED_ATTR, "narrow_comparisons",
            [("", "data-i18n", "narrow_comparisons_any"),
             ("some", "data-i18n", "narrow_comparisons_some"),
             ("none", "data-i18n", "narrow_comparisons_none")]),
    ]
    return '<div class="filters">' + "\n".join(controls) + "</div>"


def _blocks(sentences) -> str:
    """One paragraph per language, of which the script shows one.

    ``sentences`` is called with a language code and returns the paragraphs for
    it.  Rendered four times into the file rather than assembled in the
    browser, for the reason :func:`export.htmlkit.terms_blocks` gives: somebody
    auditing what the page claims reads the source, and the claim should be
    there in every language it is made in.
    """
    out = []
    for code in i18n.CODES:
        paragraphs = "".join(f"<p>{html.escape(text)}</p>"
                             for text in sentences(code))
        out.append(f'<div class="lang-block" data-lang="{code}">'
                   f"{paragraphs}</div>")
    return "\n".join(out)


def note_blocks(pairs: Sequence[PairRow], missing: Sequence[str]) -> str:
    """What the page is, what the three pairs missing from it are, and the
    denominators, four times over.

    Every number in these sentences is counted off the rows just rendered and
    grouped for the language being read, rather than written into the four
    translations: a figure spelled into prose in four languages is a figure
    that can go stale in four places, and three of them would go stale
    silently.
    """
    total = len(pairs)
    nothing = sum(1 for row in pairs if not row.place_comparable)
    small = sum(1 for row in pairs
                if 0 < row.place_comparable < SMALL)
    unlinked = sum(1 for row in pairs if not row.linked)
    names = ", ".join(one.replace("__", " \u00b7 ") for one in missing)

    def sentences(code: str) -> List[str]:
        out = [
            i18n.t("agreement_note", code),
            i18n.t("agreement_unlinked", code).format(
                unlinked=i18n.group(unlinked, code),
                total=i18n.group(total, code)),
            i18n.t("agreement_small", code).format(
                nothing=i18n.group(nothing, code),
                small=i18n.group(small, code),
                floor=i18n.group(SMALL, code),
                total=i18n.group(total, code)),
        ]
        # Only where there is something to name.  On a build where every pair
        # has a row, the sentence would read "pairs with no row below (0) ... :"
        # and end on a colon with nothing after it.
        if missing:
            out.append(i18n.t("agreement_absent", code).format(
                count=i18n.group(len(missing), code), pairs=names))
        return out

    return _blocks(sentences)


def _heading(key: str, tally: str = "") -> str:
    mark = f'<span class="tally" id="{tally}"></span>' if tally else ""
    return (f'<h2><span data-i18n="{key}">{html.escape(i18n.t(key))}</span>'
            f"{mark}</h2>")


def render(stats: Dict[str, object]) -> str:
    """The whole page as a string."""
    pairs = rows(stats)
    missing = absent(stats)
    terms = htmlkit.terms_blocks(
        lambda code: i18n.t("terms_heading_page", code),
        lambda code: i18n.TERMS[code])
    return f"""<!doctype html>
<html lang="{i18n.DEFAULT}" data-theme="auto" data-title-key="title_agreement">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(i18n.t("title_agreement"))}</title>
<style>{htmlkit.STYLE}</style>
{htmlkit.progress_bar()}
{htmlkit.header_bar(f'<span data-i18n="title_agreement">{html.escape(i18n.t("title_agreement"))}</span>', '<a href="index.html" data-i18n="grid_home">' + html.escape(i18n.t("grid_home")) + '</a>')}
<details class="terms">
{htmlkit.terms_summary()}
{note_blocks(pairs, missing)}
{terms}
{htmlkit.about_blocks()}
{htmlkit.sources_html()}
</details>
<div class="controls">
<label for="q" data-i18n="search_all_columns">{html.escape(i18n.t("search_all_columns"))}</label>
<input id="q" type="search" autocomplete="off" placeholder="{html.escape(i18n.t("search_all_placeholder"), quote=True)}">
<span id="count" data-count-key="count_rows_shown"></span>
{filters_html()}
</div>
{_heading("agreement_sources_heading")}
{sources_table(stats)}
{_heading("agreement_pairs_heading", tally="tally-pairs")}
{pair_table(pairs)}
{_heading("agreement_summary_heading")}
{summary_table(stats)}
<script>var I18N = {i18n.payload()};</script>
<script>{htmlkit.SCRIPT}</script>
</html>
"""


def write(path: str, stats: Dict[str, object], verbose: bool = False) -> str:
    """Write the page, and note it in the folder's manifest."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    pairs = rows(stats)
    text = render(stats)
    with open(path, "w", encoding="utf8") as handle:
        handle.write(text)
    if verbose:
        print(f"wrote {path}: {len(pairs)} pairs of sources, "
              f"{len(text) / 1e3:.0f} kB")
    manifest.record(
        path, kind="agreement page", title=os.path.basename(path),
        rows=len(pairs),
        note="One row per pair of the fifteen sources: how many people both name, "
             "how often they say the same place of death under each of three "
             "readings of 'the same place', how often they say the same fate, "
             "and what chance alone would have given. Whether this study "
             "configures a linkage for the pair is a column. Nothing is "
             "adjudicated and no source is ranked.")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-o", "--out", default="agreement.html", metavar="FILE",
                        help="Where to write the .html. Unlike the other "
                             "exporters this one has a default, because it is "
                             "the only page in the package that names nobody: "
                             "it is counts over pairs of source "
                             "abbreviations, with no personal data on it at "
                             "all.")
    parser.add_argument("-b", "--build", default=None,
                        help="Build directory. Defaults to the usual one.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    stats = load(Paths(args.build))
    write(args.out, stats, verbose=args.verbose)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
