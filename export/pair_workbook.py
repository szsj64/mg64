# -*- coding: utf-8 -*-
"""One workbook per linkage: what matched, what nearly did, and neither judged.

    python3 -m export.pair_workbook -d out/ -v
    python3 -m export.pair_workbook -d out/ --linkage zbl__jms romano__mg64

Nothing here is committed to the repository.  The files this writes contain the
names of people who were killed, taken from lists whose rights are not ours, and
they are produced locally by whoever already holds those sources.  See
:mod:`export` for the whole of that argument; :mod:`export.workbook` states it
again for the case workbook, and it applies here unchanged.

Why one file per linkage and not one big one
--------------------------------------------
Because a linkage is the unit that can be checked.  ``romano__jms`` was run with
one configuration over two record sets, and a reader who wants to know whether
its 476 pairs are any good needs those 476 pairs, the near misses beside them,
and nothing else competing for the screen.  A single workbook of 150,010 rows
over seventeen configurations answers no question anybody has.

The file name is the pair-file stem -- ``jms__mg64.xlsx`` -- which is the same
stem :mod:`analysis.pairs` writes, the same one :mod:`analysis.inventory_table`
prints, and the same one the HTML page beside it uses.  Three artifacts that
cannot drift apart in naming are three artifacts a reader can line up by hand.

The sheets
----------
``read first``   the terms the rest of the file is used under, then the six
                 relations the death-place column can take, defined before the
                 column is met rather than after.  It is the sheet the file
                 opens on, for the reason :mod:`export.workbook` gives: a
                 spreadsheet gets forwarded, and the first thing a second reader
                 sees should be what the file does and does not claim.

``pairs``        one row per pair the linkage formed.  **It opens filtered**,
                 to the two death-place relations under which the two records
                 name different places -- 1,800 of ``jms__mg64``'s 43,379,
                 which is the study's subject and what a reader opening this
                 file has almost certainly come for.  Nothing is removed:
                 every pair is in the sheet and clearing the autofilter on
                 that column shows all of them, and the ``read first`` sheet
                 says both before the reader arrives.  Excel does not evaluate
                 a saved filter on opening, so the excluded rows are hidden
                 here as well as declared; a sheet that only declared it would
                 open showing everything under a dropdown claiming otherwise.

                 Where :mod:`export.variants` has written a sidecar -- the
                 principal linkage -- two further columns sit before the
                 reader's: at which birth-year tolerances the linkage still
                 forms the pair, and what a Fellegi-Sunter model made of it.
                 The page beside this file shows the same two as *filters*
                 rather than as columns, because it already runs to a hundred
                 megabytes; a spreadsheet has no such problem and a column is
                 what a spreadsheet reader can sort on.

``near misses``  one row per pair it did **not** form, among records that share
                 the study's person key.  A workbook showing only what matched
                 cannot be used to check the linkage, which is the point of
                 releasing it.  The definition is
                 :mod:`analysis.person_resolution`'s, not this module's --
                 see :func:`export.pairbook.near_misses`.

``review zone``  one row per pair scored between two thresholds.  **Empty in
                 every linkage of this build**, because the published
                 configuration is deterministic.  The sheet is written anyway,
                 carrying a line that says so: a reader who cannot see the
                 review zone cannot tell an empty one from an absent one, and
                 the size of the undecided zone is exactly the kind of thing
                 that should not be able to go missing.

``sources``      the two sources this file compares, then every source tag the
                 study uses, so a citation can be followed without the paper.

A hidden ``vocabulary`` sheet carries the verdict wording, for the reason
:mod:`export.workbook` documents: Excel caps an inline validation list at 255
characters and the wording is longer than that.

The Excel limits, which were measured and not assumed
-----------------------------------------------------
A worksheet holds 1,048,576 rows, 32,767 characters in a cell, 255 characters in
an inline validation list, and **65,530 hyperlinks**.  The last is the one that
bites: a row carries two addresses, and every record in all ten sources is
addressable, so a sheet of more than 32,765 pairs would exceed it.  Which
linkages do is a fact about the build, not about this module, and it changes
with the corpus and the linkage rule: reading the register's ``Nn`` as "father
unknown", for one, pushes ``miletic__mg64`` over.  The names are deliberately
not written here, nor in anything a reader sees; ``tests/test_pairbook.py`` records the current set.

Nothing is truncated to fit.  Where a sheet would exceed the cap, its addresses
are written as plain text instead of as clickable links: the reader keeps every
address, loses only the click, and is told on the ``read first`` sheet that this
was done, why, and that the HTML page beside the workbook has no such limit.
:data:`HYPERLINK_CAP` is checked per sheet, against the sheet's own row count,
so a small linkage is never penalized for a large one.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import corpus as corpus_module, link_all
from analysis.paths import Paths

from export import casebook, manifest, pairbook, variants
# The verdict wording and the terms of use belong to the export layer as a
# whole and not to one writer.  Only the two sentences that literally name the
# Jasenovac list and the 1964 register are rewritten here, and they are rebuilt
# from the same template for both sides -- see :func:`verdicts_for`.
from export.casebook import TERMS

#: Hyperlinks one worksheet may hold.  Excel's own limit, not a policy of ours.
HYPERLINK_CAP = 65530

#: Characters one cell may hold.  Nothing this module writes comes near it, and
#: it is named so that a future column of concatenated statements is measured
#: against something rather than assumed to fit.
CELL_CAP = 32767

#: The columns, in order: ``(key, heading, width)``.  ``width`` is a floor.
#:
#: THE TWO SIDES ARE SYMMETRIC AND MUST STAY SO.  Same fields, same order, same
#: floors, and the headings differ only in which source they name.  A workbook
#: that gave one side more columns than the other would be making a claim about
#: which source is the reference and which is being checked, and this study does
#: not have a reference source.  :mod:`tests.test_pairbook` asserts the symmetry.
LEFT_COLUMNS: Tuple[Tuple[str, str, int], ...] = (
    ("name", "name", 26),
    ("father", "father", 14),
    ("birth_year", "born", 6),
    ("birth_place", "birth place", 20),
    ("death_place", "death place as printed", 22),
    ("death_place_kind", "at the Jasenovac sites?", 12),
    ("statement", "what it states about the death", 44),
    ("citation", "reference", 44),
    ("link", "open it", 34),
    ("record_id", "record id", 18),
)

#: Columns that are not either side's: the pair's own.
PAIR_COLUMNS: Tuple[Tuple[str, str, int], ...] = (
    ("number", "row", 6),
    ("death_place_relation", "what the two death places are to each other", 44),
    ("corroborating", "fields both records state", 26),
    ("not_weighed", "fields only one states", 22),
    ("via_alternative", "matched via a contested reading", 24),
    ("name_part", "formed through one part of a double name", 12),
    ("method", "how matched", 12),
    ("score", "score", 8),
    ("relaxed", "from the relaxed pass", 10),
)

#: The two empty columns at the end, in that order.
READER_COLUMNS: Tuple[Tuple[str, str, int], ...] = (
    ("verdict", "verdict (for you to fill in)", 34),
    ("notes", "notes", 40),
)

#: Two more columns, written only on a linkage :mod:`export.variants` has a
#: sidecar for, from that sidecar.  Neither is part of
#: :func:`columns_for`: those columns are the ones the page beside this file
#: shows, and the page shows these two as *filters* rather than as columns
#: because it already runs to ninety-odd megabytes on this linkage.  A
#: spreadsheet has no such problem and a column is what a spreadsheet reader
#: can sort and filter on, so here they are columns.
VARIANT_COLUMNS: Tuple[Tuple[str, str, int], ...] = (
    ("tolerances", "birth-year tolerances at which the pair still forms", 20),
    ("fs", "what the probabilistic model made of it", 46),
)

WRAPPED = {"statement", "citation", "link", "death_place_relation", "not_weighed",
           "notes"}
MAX_WIDTH = 60
WIDTH_PADDING = 2

#: What a link cell says when the source publishes no address at all.  A blank
#: cell would read as "not filled in"; this reads as what it is.
NO_ADDRESS = "no address published"

#: The "at the Jasenovac sites?" column's three answers, keyed by
#: :func:`linkkit.campplace.classify_place`'s own tokens.  Spelled out rather
#: than left as those tokens, which read as jargon in a column a historian is
#: meant to filter on.  Named here rather than inlined in :func:`cell` because
#: :data:`export.i18n.PLACE_KIND` reads its English from it.
PLACE_KIND_TEXT: Dict[str, str] = {
    "camp": "yes", "elsewhere": "no", "none": "no place named"}

VOCABULARY_SHEET = "vocabulary"
VOCABULARY_COLUMN = "A"

#: The visible sheets, in the order a reader meets them.  ``vocabulary`` is
#: written between the first and second of these and is hidden, exactly as in
#: :mod:`export.workbook`.  Excel caps a sheet name at 31 characters; all of
#: these are well inside it, and they are named here so that the page written
#: beside the workbook can use the same words for the same things.
SHEETS = ("read first", "pairs", "near misses", "review zone", "sources")


def verdicts_for(left_source: str, right_source: str) -> Tuple[str, ...]:
    """The verdict wording for one pair, symmetric between the two sides.

    :data:`export.casebook.VERDICTS` names the Jasenovac list and the 1964
    register outright, which is right for the case workbook and wrong for the
    other sixteen linkages.  The four entries that name no source are taken from
    it verbatim; the two that do are rebuilt from one template, so that they
    stay word-for-word identical apart from the source name.

    That symmetry is not decoration.  ``casebook``'s own docstring records that
    its two placement verdicts once read "the camp placement" against "the other
    placement", which named one reading and described the other only as not
    being the first -- and that a reader picking from a drop-down reads the
    named option as the definite one.  Building both from one template makes the
    asymmetry unwritable rather than merely tested for.
    """
    titles = {key: title.replace("--", "\u2013")
              for key, title in corpus_module.TITLES.items()}
    return (
        casebook.VERDICTS[0],
        casebook.VERDICTS[1],
        f"same person; I find {titles[left_source]}'s statement better supported",
        f"same person; I find {titles[right_source]}'s statement better supported",
        casebook.VERDICTS[4],
        casebook.VERDICTS[5],
    )


#: The heading of the section that defines the six death-place relations.
#: Named so that the page can find that section by heading rather than by
#: position, as it finds the three shared ones.
RELATIONS_HEADING = "The six death-place relations"

#: The two media this notice is written for.  A workbook and a page describe
#: the same rows, so all but three of the paragraphs are word for word the
#: same; the three that differ do so because a sheet has sheets and a reader's
#: verdict column, and a page has neither.
MEDIA = ("sheet", "page")


def terms_for(name: str, links: int, misses: int,
              addresses_are_plain: bool,
              medium: str = "sheet", narrowed: Optional[int] = None,
              has_variants: bool = False
              ) -> Tuple[Tuple[str, Tuple[str, ...]], ...]:
    """The ``read first`` text for one linkage, for a sheet or for a page.

    Three of :data:`export.casebook.TERMS`' five sections are true of any
    export this package makes and are reused **verbatim, looked up by heading**
    rather than by position, so that editing that tuple cannot silently change
    which paragraphs land here.  The other two name the Jasenovac list and the
    1964 register in their first sentence and are rewritten for the pair at
    hand; nothing in the rewrite states a comparison in words of its own.

    ``medium`` is ``"sheet"`` or ``"page"``.  Both are generated from this one
    function rather than written twice, because the notice is the part of the
    export that says what the file does not claim, and two copies of that
    notice would be two copies to keep true.  Exactly three paragraphs differ,
    and each differs for a reason of the medium and not of the linkage: a
    workbook has a second *sheet* where a page has a second *table*; a
    workbook has a verdict column for the reader and a page deliberately has
    none; and the hyperlink cap that forces plain addresses on three of the
    workbooks does not exist on a page, which is the whole reason the pages
    were asked for.  :data:`export.i18n.PAIR_TERMS` carries the same two
    sections in the other three languages, medium for medium.
    """
    if medium not in MEDIA:
        raise ValueError(f"medium must be one of {MEDIA}, not {medium!r}")
    page = medium == "page"
    left_source, right_source = name.split("__")
    titles = {key: title.replace("--", "\u2013")
              for key, title in corpus_module.TITLES.items()}
    shared = {heading: paragraphs for heading, paragraphs in TERMS}

    what_it_is = [
        f"One row for every pair of records the linkage {name} formed between "
        f"{titles[left_source]} and {titles[right_source]}: "
        f"{links:,} of them. Each row gives both records side by side, what "
        f"each states about the death, the reference for each, and an address "
        f"that opens it.",
        f"A second {'table below' if page else 'sheet'} gives {misses:,} pairs "
        f"the linkage did NOT form, "
        f"among records that share the compared name and the birth year. They "
        f"are here because a file showing only what matched cannot be used to "
        f"check the linkage, which is the point of publishing it. A row on "
        f"that {'table' if page else 'sheet'} is not a missed match; it is a "
        f"pair the rule declined, "
        f"and in this material a shared name is far more often two people than "
        f"one.",
        "The two sources are shown in the order the linkage names them and "
        "with identical columns. Neither side is the reference and neither is "
        "the one being checked.",
    ]
    if page:
        what_it_is.append(
            "Every address on this page is a link, including the per-person "
            "pages of the sources that publish them. The workbook beside this "
            "page cannot always offer that: a worksheet may hold 65,530 "
            "hyperlinks, and the largest linkages have more pairs than that "
            "allows, so their addresses are written there as plain text.")
    elif addresses_are_plain:
        what_it_is.append(
            "The addresses on the pairs sheet are plain text rather than "
            "clickable links. A worksheet may hold 65,530 hyperlinks and this "
            "linkage has more pairs than that allows; no address has been "
            "dropped or shortened. The HTML page written beside this file has "
            "no such limit and every address on it is a link.")

    how_to_use = (
        ("Read the two records. Follow both references. This page records "
         "nothing you conclude: to write that down, use the verdict column of "
         "the workbook written beside it."
         if page else
         "Read the two records. Follow both references. Then record what you "
         "found as the verdict, and why in the notes beside it."),
        ("This page offers no verdict column. It could only be a box that "
         "forgets what was typed into it when the file is closed, and a page "
         "that invites a judgment it cannot keep is worse than one that "
         "plainly does not ask for it."
         if page else
         "The verdict is empty in the file as generated and nothing in this "
         "software ever fills it in. The wording offered describes what a "
         "reader concluded from the sources; none of the options is a mark "
         "awarded to one of the sources."),
        "'Fields both records state' says what had to agree, besides the "
        "name, for the two to be linked at all. A pair whose only agreement "
        "is the name is the kind to distrust, and it is included and labeled "
        "rather than quietly dropped. 'Fields only one states' says what the "
        "matcher could not weigh, which is a different thing from what it "
        "weighed and found to differ.",
        "The death-place column says what the two printed places are to each "
        "other, in one of six phrases defined below. It is a statement about "
        "two texts. It does not say that either place is where the person "
        "died, and no phrase in it names a side as the one to doubt.",
    )
    # Both of these describe what a *sheet* does -- it opens filtered, and it
    # carries two more columns -- and neither is true of the page, which shows
    # the same two readings as filters and says so in the control itself.  The
    # page's notice is translated into three other languages from
    # :data:`export.i18n.PAIR_TERMS`, section for section and paragraph for
    # paragraph; a paragraph added to it here in English only would be a
    # notice that is longer in one language than in the others.
    if page:
        narrowed, has_variants = None, False
    if narrowed == 0:
        how_to_use += (
            f"THE PAIRS SHEET OPENS UNFILTERED, AND SO DOES NOT MEAN THAT "
            f"NOTHING WAS FOUND. In every other linkage this sheet opens "
            f"showing only the pairs whose two records name different death "
            f"places. Here not one of the {links:,} pairs does, so filtering "
            f"to them would draw a sheet with every row hidden, which reads "
            f"as a broken file rather than as an answer. All {links:,} are "
            f"shown, and the death-place column says of each what the two "
            f"printed places are to each other.",)
    elif narrowed is not None:
        how_to_use += (
            f"THE PAIRS SHEET OPENS FILTERED. Its autofilter is set to the "
            f"two death-place relations under which the two records name "
            f"different places, which is {narrowed:,} of the {links:,} pairs "
            f"and is what this study is about. Nothing has been removed: "
            f"every pair is in the file, and clearing the filter on the "
            f"death-place column shows all {links:,} again. The near-miss "
            f"sheet is not filtered, because a pair the rule declined is not "
            f"a pair whose two places were compared.",)
    if has_variants:
        how_to_use += (
            "The two columns just before the verdict come from a sidecar "
            "computed beside this "
            "file. One says at which birth-year tolerances, from the paper's "
            "own setting of zero out to five years, the linkage still forms "
            "this pair; a pair formed at every one of them is one the year "
            "does not carry. The other says what a Fellegi-Sunter model, run "
            "over the same two record sets, made of the pair. Neither is used "
            "to make or unmake a pair anywhere in this study, and neither "
            "settles anything: they are two more readings of the same row, "
            "offered so that a reader can ask of an individual pair what the "
            "paper only reports in aggregate.",)

    relations = tuple(f"{value}: {explanation}"
                      for value, explanation in pairbook.RELATIONS)

    return (
        ("What this file is", tuple(what_it_is)),
        ("What this file does not say", shared["What this file does not say"]),
        ("How to use it", how_to_use),
        (RELATIONS_HEADING, relations),
        ("What it must not be used for", shared["What it must not be used for"]),
        ("Provenance", shared["Provenance"]),
    )


def columns_for(left_source: str, right_source: str) \
        -> Tuple[Tuple[str, str, str, int], ...]:
    """Every column of a row sheet as ``(scope, key, heading, width)``.

    ``scope`` is ``"pair"``, ``"left"``, ``"right"`` or ``"reader"``, and is
    what tells the writer where to look the value up.  The two record scopes
    are generated from one tuple, which is what makes the symmetry structural.

    Public because :mod:`export.pair_page` shows the same columns in the same
    order, minus the two ``"reader"`` ones, which a page cannot keep.
    """
    out: List[Tuple[str, str, str, int]] = [
        ("pair", key, heading, width) for key, heading, width in PAIR_COLUMNS]
    for scope, source in (("left", left_source), ("right", right_source)):
        for key, heading, width in LEFT_COLUMNS:
            out.append((scope, key, f"{heading} ({source})", width))
    out.extend(("reader", key, heading, width)
               for key, heading, width in READER_COLUMNS)
    return tuple(out)


def cell(row: pairbook.Row, scope: str, key: str) -> object:
    """One cell's text.  Shared with the HTML page written beside the workbook.

    Public for the same reason :func:`export.workbook.flatten` is: the sheet and
    the page must show the same rows in the same words, and the only cheap way
    to guarantee that is for one function to produce both.
    """
    if scope == "reader":
        return ""
    if scope == "pair":
        value = getattr(row, key)
        if key == "not_weighed":
            # Each field with the record that states it -- "father name: only
            # the list states it" -- because "one of the two is silent" does
            # not say which, and which one is what a reader checking the pair
            # goes to look at.  The page prints the same parts, translated.
            return pairbook.one_sided_text(row.one_sided)
        if key in ("corroborating", "via_alternative"):
            return ", ".join(f.replace("_", " ") for f in value)
        if key in ("relaxed", "name_part"):
            return "yes" if value else ""
        if key == "score":
            return "" if value is None else round(float(value), 2)
        return value
    side = row.left if scope == "left" else row.right
    if key == "link":
        # The description of what the address opens, not the address itself: a
        # URL is unreadable and says nothing about which scan or which page.
        # The URL goes behind it as a hyperlink where the cap allows one.
        return side.link.opens if side.link else NO_ADDRESS
    if key == "death_place_kind":
        return PLACE_KIND_TEXT[side.death_place_kind]
    return getattr(side, key)


def _write_terms(workbook, formats, sections):
    sheet = workbook.add_worksheet("read first")
    sheet.set_column(0, 0, 104)
    sheet.write(0, 0, "Before using this file", formats["title"])
    row = 2
    for heading, paragraphs in sections:
        sheet.write(row, 0, heading, formats["heading"])
        row += 1
        for text in paragraphs:
            sheet.write(row, 0, text, formats["prose"])
            # Rough line count at the column width, so a paragraph is not
            # clipped to one line; wrapped text does not auto-fit row height.
            sheet.set_row(row, 13 * max(1, (len(text) // 95) + 1))
            row += 1
        row += 1
    return sheet


def _write_vocabulary(workbook, formats, verdicts: Sequence[str]) -> str:
    """The verdict wording on a hidden sheet; returns its range in A1 form."""
    sheet = workbook.add_worksheet(VOCABULARY_SHEET)
    sheet.set_column(0, 0, 58)
    sheet.write(0, 0, "verdict wording (the dropdown reads from here)",
                formats["header"])
    for row, text in enumerate(verdicts, start=1):
        sheet.write(row, 0, text)
    sheet.hide()
    return (f"={VOCABULARY_SHEET}!${VOCABULARY_COLUMN}$2"
            f":${VOCABULARY_COLUMN}${len(verdicts) + 1}")


def _variant_cell(row: pairbook.Row, key: str,
                  variant: Dict[Tuple[str, str], Tuple[str, str]]) -> str:
    """One of the two sidecar columns, in words rather than in codes.

    The sidecar stores a mask and a one-letter verdict because it carries tens
    of thousands of rows; a spreadsheet column that read ``012345`` and ``E``
    would be a column nobody could use without the sidecar's own key beside
    them.  ``variants.FS_TEXT`` is that key, and it is this package's wording
    of :mod:`analysis.fs_crossref`'s three verdicts, not a fourth vocabulary.
    """
    mask, code = variant.get((row.left.record_id, row.right.record_id),
                             ("", ""))
    if key == "fs":
        return variants.FS_TEXT.get(code, variants.FS_TEXT[""])
    if not mask:
        # A pair the sweep did not reach at all.  Said, not left blank: a blank
        # in a column of masks reads as a pair that survives no tolerance.
        return "not computed"
    return ", ".join("\u00b1" + digit for digit in mask)


def _write_rows(workbook, formats, title: str, rows: Sequence[pairbook.Row],
                columns, verdict_source: str, empty_note: str = "",
                variant: Optional[Dict[Tuple[str, str],
                                       Tuple[str, str]]] = None,
                narrow: bool = False) -> bool:
    """One sheet of pairs.  Returns whether its addresses are clickable.

    The hyperlink cap is checked here, against **this sheet's** row count, so
    that the near-miss sheet of a large linkage keeps its links even when the
    pairs sheet cannot.

    ``narrow`` sets the sheet's autofilter to the two death-place relations of
    :data:`export.pairbook.DIFFERING` and hides the rows it excludes, so the
    sheet opens on the pairs this study is about.  Excel does not evaluate a
    saved filter on opening -- it draws the rows as the file leaves them -- so
    the hiding has to be done here as well as declared, and a sheet that
    declared the filter without hiding would open showing everything under a
    dropdown claiming otherwise.  Nothing is dropped: the rows are present and
    one click on the dropdown restores them, and the ``read first`` sheet says
    so before the reader gets here.
    """
    sheet = workbook.add_worksheet(title)
    link_columns = [i for i, (scope, key, _h, _w) in enumerate(columns)
                    if key == "link" and scope in ("left", "right")]
    clickable = len(rows) * len(link_columns) <= HYPERLINK_CAP

    values = [[_variant_cell(row, key, variant) if scope == "variant"
               else cell(row, scope, key)
               for scope, key, _h, _w in columns]
              for row in rows]
    for index, (scope, key, heading, floor) in enumerate(columns):
        sheet.write(0, index, heading, formats["header"])
        longest = max([len(heading)] + [
            max((len(part) for part in str(v[index]).split("\n")), default=0)
            for v in values] or [0])
        sheet.set_column(index, index,
                         min(max(floor, longest + WIDTH_PADDING), MAX_WIDTH),
                         formats["wrap"] if key in WRAPPED else None)

    for r, (row, line) in enumerate(zip(rows, values), start=1):
        for index, (scope, key, _h, _w) in enumerate(columns):
            side = row.left if scope == "left" else row.right
            if index in link_columns and clickable and side.link:
                sheet.write_url(r, index, side.link.url, formats["link"],
                                string=str(line[index]))
            else:
                sheet.write(r, index, line[index])

    sheet.freeze_panes(1, 0)
    if rows:
        sheet.autofilter(0, 0, len(rows), len(columns) - 1)
        if narrow:
            relation_column = next(
                i for i, (scope, key, _h, _w) in enumerate(columns)
                if scope == "pair" and key == "death_place_relation")
            sheet.filter_column_list(relation_column, list(pairbook.DIFFERING))
            for index, row in enumerate(rows, start=1):
                if row.death_place_relation not in pairbook.DIFFERING:
                    sheet.set_row(index, None, None, {"hidden": True})
        verdict_column = next(i for i, (_s, key, _h, _w) in enumerate(columns)
                              if key == "verdict")
        sheet.data_validation(1, verdict_column, len(rows), verdict_column, {
            "validate": "list",
            "source": verdict_source,
            "input_title": "What did the sources show?",
            "input_message": "This records what you found, not a mark for "
                             "either source.",
        })
    elif empty_note:
        # An empty sheet with no explanation reads as a bug.  Absence is shown,
        # not hidden: see the module docstring on the review zone.
        sheet.write(1, 0, empty_note, formats["prose"])
        sheet.set_column(0, 0, 104)
    return clickable


def _write_sources(workbook, formats, left_source: str, right_source: str):
    sheet = workbook.add_worksheet("sources")
    sheet.set_column(0, 0, 12)
    sheet.set_column(1, 1, 56)
    sheet.set_column(2, 2, 26)
    for index, heading in enumerate(("tag", "source", "")):
        sheet.write(0, index, heading, formats["header"])
    for row, name in enumerate(corpus_module.ALL_SOURCES, start=1):
        sheet.write(row, 0, name)
        sheet.write(row, 1, corpus_module.TITLES[name].replace("--", "\u2013"))
        if name == left_source:
            sheet.write(row, 2, "compared in this file (left)")
        elif name == right_source:
            sheet.write(row, 2, "compared in this file (right)")
    sheet.freeze_panes(1, 0)
    return sheet


def write(path: str, name: str, links: Sequence[pairbook.Row],
          review: Sequence[pairbook.Row], misses: Sequence[pairbook.Row],
          verbose: bool = False,
          variant: Optional[Dict[Tuple[str, str],
                                 Tuple[str, str]]] = None) -> str:
    """Write one linkage's workbook.  Returns the path."""
    import xlsxwriter

    left_source, right_source = name.split("__")
    columns = columns_for(left_source, right_source)
    if variant is not None:
        # Before the reader's two, not after them.  The verdict and the notes
        # are the columns a reader types into and they belong at the end of
        # the row; a column of ours to the right of them reads as something
        # that was appended and forgotten.
        cut = next(i for i, (scope, _k, _h, _w) in enumerate(columns)
                   if scope == "reader")
        columns = (columns[:cut]
                   + tuple(("variant", key, heading, width)
                           for key, heading, width in VARIANT_COLUMNS)
                   + columns[cut:])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    from export.htmlkit import reproducible_workbook
    workbook = reproducible_workbook(xlsxwriter, path, {"constant_memory": False})
    formats = {
        "title": workbook.add_format({"bold": True, "font_size": 14}),
        "heading": workbook.add_format({"bold": True, "font_size": 11}),
        "prose": workbook.add_format({"text_wrap": True, "valign": "top"}),
        "header": workbook.add_format({"bold": True, "valign": "top"}),
        "wrap": workbook.add_format({"text_wrap": True, "valign": "top"}),
        # A cell format given to write_url replaces the column's, so the wrap
        # has to be repeated here or the link columns would stop wrapping.
        "link": workbook.add_format({"font_color": "blue", "underline": 1,
                                     "text_wrap": True, "valign": "top"}),
    }

    # The terms have to say whether the addresses are clickable, and that is
    # only known once the row counts are, so the arithmetic is done here and
    # the sheet is written first regardless -- the file must open on the terms.
    plain = len(links) * 2 > HYPERLINK_CAP
    narrowed = sum(1 for row in links
                   if row.death_place_relation in pairbook.DIFFERING)
    terms = _write_terms(workbook, formats,
                         terms_for(name, len(links), len(misses), plain,
                                   narrowed=narrowed,
                                   has_variants=variant is not None))
    verdict_source = _write_vocabulary(workbook, formats,
                                       verdicts_for(left_source, right_source))
    # Narrowing a sheet in which nothing differs would hide every row, and a
    # sheet drawn with all its rows hidden reads as a broken file rather than
    # as an answer.  Two linkages on this build are in that position.  The
    # sheet is left open instead and the terms say why, which is the same
    # principle as the empty review zone below: absence is shown, not hidden.
    _write_rows(workbook, formats, "pairs", links, columns, verdict_source,
                variant=variant, narrow=narrowed > 0)
    # Not narrowed.  A near miss is a pair the rule declined, and "the two
    # records name different places" is a question about a pair that was
    # formed; opening this sheet already filtered by it would be filtering by
    # something the sheet is not about.
    _write_rows(workbook, formats, "near misses", misses, columns,
                verdict_source, variant=variant)
    _write_rows(
        workbook, formats, "review zone", review, columns, verdict_source,
        variant=variant, empty_note="This linkage has no review zone. The configuration it was "
                   "run under is deterministic: a pair either satisfies the "
                   "rule or it does not, and nothing is scored between two "
                   "thresholds. The sheet is written empty rather than left "
                   "out, so that an empty undecided zone can be told from a "
                   "missing one.")
    _write_sources(workbook, formats, left_source, right_source)
    terms.activate()          # the file opens on the terms, not on the names

    workbook.close()
    if verbose:
        print(f"wrote {path}: {len(links):,} pairs, {len(misses):,} near "
              f"misses, {len(review):,} in the review zone"
              + ("; addresses as plain text (hyperlink cap)" if plain else ""))
    manifest.record(
        path, kind="workbook", title=name, rows=len(links),
        note=(f"Every pair the {left_source}-{right_source} linkage formed, on "
              f"the pairs sheet, with {len(misses):,} near misses beside them"
              + ("; over the hyperlink cap, so its addresses are plain text."
                 if plain else ".")))
    return path


def write_all(directory: str, names: Sequence[str],
              paths: Optional[Paths] = None, verbose: bool = False) -> List[str]:
    """One workbook per named linkage, into ``directory``."""
    paths = paths or Paths()
    corpus = corpus_module.Corpus(paths, verbose=verbose)
    written = []
    for name in names:
        links, review, misses = pairbook.build(name, paths, corpus,
                                               verbose=verbose)
        # Only where the sidecar is already on disk; see the same lookup in
        # :func:`export.pair_page.write_all` for why this exporter does not
        # compute it.
        doc = variants.load(paths, name)
        written.append(write(os.path.join(directory, f"{name}.xlsx"), name,
                             links, review, misses, verbose=verbose,
                             variant=variants.by_pair(doc) if doc else None))
    return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("-d", "--out-dir", required=True, metavar="DIR",
                    help="Where to write the workbooks. Required, and "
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
    print(f"wrote {len(written)} workbooks to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
