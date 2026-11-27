# -*- coding: utf-8 -*-
"""Figure: what each of the ten sources is, and what it can contribute.

    python3 -m figures.sources

Two panels, and the argument runs from the left one to the right one.

The left panel is how big each source is and how much of it the linkage
reaches.  The x axis is logarithmic, which is a choice that has to be defended
because a log axis flatters small numbers: the sources span from 3,586 records
to 657,101, and on a linear axis nine of the ten bars would be invisible
beside the 1964 register.  A figure in which most of its own content cannot be
seen is worse than one whose axis a reader has to read.  The counts are printed
on the bars in full so that nobody has to estimate a length off a log scale.
A log axis can show magnitude but it cannot show a proportion, so the linked
share is not drawn inside the size bar; it has its own linear track in the
column at the right.

The right panel is why the left one looks as it does.  A record can only be
compared on the fields it has, and this study compares on names plus a small
number of corroborating fields; a source in which the birth year is absent
cannot be linked on the birth year no matter how carefully it was transcribed.
Read across a row and the reach in the left panel becomes unsurprising.
Romano's roster carries a birth place for only a third of its entries and a
place of death for a fifth, and reaches 6.6% of itself; the 1964 register
carries every field for every record.

This is the figure that keeps the linkage rates from being read as a verdict on
the sources.  A low percentage in the left panel is a statement about what a
compiler chose -- or was able -- to write down, not about the quality of their
work, and certainly not about whether the people in it were there.  Miletić's
rosters are wartime documents and are among the best evidence in the study;
they reach 42.7% because they are lists of names, and lists of names are hard
to link.

Every number is read from ``inventory_table_stats.json``; nothing is recomputed.
"""

from __future__ import annotations

from typing import Optional, Sequence

import math
import matplotlib.patches as mpatches

from figures import base

#: The comparison fields, in the order they are shown, with the label each is
#: given on the axis.  These are the six that :mod:`analysis.inventory_table`
#: measures coverage for, and they are the fields the linkage and the audits
#: actually use -- the grid is not a description of the record schema in
#: general but of what is available to compare on.
FIELDS = (
    ("father_name", "father's\nname"),
    ("birth_year", "birth\nyear"),
    ("birth_place", "birth\nplace"),
    ("death_year", "death\nyear"),
    ("death_place", "death\nplace"),
    ("fate", "fate"),
)

#: The full bar: how many records the source has.
SIZE_COLOR = base.CYAN
#: The bar drawn inside it: how many of them appear in at least one link.
LINK_COLOR = base.BLUE



#: Where the record counts' column is right-aligned, as a fraction of the axes.
COUNT_COLUMN = 0.775
#: Where the longest bar is made to end, as a fraction of the axes: clear of the
#: widest count ("657,101", ~0.07 wide, so starting near 0.70).
BAR_END = 0.62

def _shade(pct: float) -> str:
    """A cell color for a coverage percentage, pale at 0 and deep at 100.

    A single-hue ramp rather than a rainbow: the quantity is ordered, so the
    color should be too, and a sequential ramp remains ordered when it is
    printed in greyscale or seen by a color-deficient reader.  The number is
    printed in the cell regardless, so the color is an aid to scanning the
    grid and never the only way to read a value.
    """
    t = max(0.0, min(1.0, pct / 100.0))
    # Interpolate in plain RGB from near-white to the palette's blue.  The
    # endpoints are literals so the ramp does not change with a matplotlib
    # colormap revision.
    r0, g0, b0 = 0.96, 0.97, 0.99
    r1, g1, b1 = 0.13, 0.31, 0.53
    return "#%02X%02X%02X" % (
        int(round(255 * (r0 + (r1 - r0) * t))),
        int(round(255 * (g0 + (g1 - g0) * t))),
        int(round(255 * (b0 + (b1 - b0) * t))),
    )


def sizes_panel(ax, rows):
    """Left panel: records per source, with the linked part drawn inside."""
    from matplotlib.transforms import blended_transform_factory

    ys = list(range(len(rows)))
    biggest = max(row["records"] for row in rows)

    for y, row in zip(ys, rows):
        ax.barh(y, row["records"], height=0.72, color=SIZE_COLOR,
                edgecolor="black", linewidth=0.5, zorder=2)
        # The linked share is NOT drawn nested inside the size bar.  Two
        # nested bars invite a part-of-whole reading, and on a log axis that
        # reading is wrong by orders of magnitude: the Auschwitz certificates
        # put 23 records of 65,280 into a link -- 0.035% -- and a nested bar
        # made that look like a fifth of the row.  The share is drawn instead
        # as a LINEAR bar in the column at the right, where a length means
        # what a reader will take it to mean.

    ax.set_xscale("log")
    # The left limit is below the smallest linked bar -- 23 records, for the
    # Auschwitz certificates -- so that even the shortest bar in the figure has
    # a visible length rather than vanishing into the axis.  The right limit
    # leaves room for the count printed past the end of each bar and for the
    # column of percentages at the frame.
    #
    # The right limit is SOLVED for, not guessed.  The record counts sit in a
    # fixed column right-aligned at COUNT_COLUMN (axes fraction); a count like
    # "657,101" is about 0.07 of the axes wide, so its left edge is near 0.70.
    # With the old fixed ``biggest * 120`` the longest bar also ended near 0.70,
    # so the register's bar ran into its own label and read "65|7,101" -- a
    # collision that shipped and survived a figure review, because a fixed
    # multiplier puts the largest source's bar wherever its size happens to land.
    # Instead the limit is chosen so that the longest bar ends at BAR_END, well
    # clear of the column, whatever the corpus holds.
    left_edge = 10.0
    frac_end = BAR_END
    right_limit = 10 ** (math.log10(left_edge)
                         + (math.log10(biggest) - math.log10(left_edge)) / frac_end)
    ax.set_xlim(left_edge, right_limit)
    # Ticks stop at the last decade a bar actually reaches.  The frame runs
    # further right to hold the two label columns, and a tick at 10^7 out
    # there would advertise a range the data does not occupy.
    ax.set_xticks([10 ** e for e in range(1, 7)])
    ax.set_ylim(len(rows) - 0.5, -0.5)      # first source at the top
    ax.set_yticks(ys)
    ax.set_yticklabels([base.SOURCE_SHORT[row["source"]] for row in rows],
                       fontsize=7.5)
    ax.tick_params(axis="x", labelsize=7)
    # Minor ticks are suppressed: a log axis draws them all the way to the
    # frame, which put a stretch of unlabeled tick marks under the two label
    # columns where there is no data at all.
    ax.tick_params(axis="x", which="minor", length=0)
    ax.set_xlabel("records (log scale)", fontsize=8, labelpad=2)
    ax.grid(axis="x", linewidth=0.4, color="#DDDDDD", zorder=0)
    ax.set_axisbelow(True)

    # The count goes just past the end of the full bar.  The percentage goes
    # in a fixed column at the right-hand frame, in data coordinates for its
    # row and axes coordinates for its column, rather than beside its own bar.
    # Written beside the bar it either sat inside a segment a few pixels wide
    # -- 28 linked records out of 9,736 -- or, for the sources the linkage
    # reaches most of, ran straight into the record count a little further
    # along the same line, printing "56.0%83,837".  A fixed column cannot
    # collide with anything and is easier to read down.
    column = blended_transform_factory(ax.transAxes, ax.transData)
    for y, row in zip(ys, rows):
        # Fixed column, not beside the bar.  In data coordinates the register's
        # "657,101" ran into the share track; the file's own note above says a
        # fixed column cannot collide with anything, and that applies here too.
        ax.text(COUNT_COLUMN, y, f"{row['records']:,}", transform=column,
                va="center", ha="right", fontsize=6.5)
        # A source whose share rounds to nothing is written "<0.1%" rather
        # than "0.0%".  The Auschwitz certificates put 23 records into a link,
        # which is 0.035% and would print as a flat zero -- a figure should
        # not say that nothing linked when something did.
        pct = row["in_a_link_pct"]
        shown = ("<0.1%" if row["in_a_link"] and round(pct, 1) == 0.0
                 else f"{pct:.1f}%")
        # A linear track from 0 to 100%, 14% of the panel wide, with the
        # figure printed at its right.  Length here is proportion; length in
        # the bars to the left is magnitude on a log scale.  The two
        # encodings are kept apart so neither can be read as the other.
        track_x, track_w = 0.790, 0.080
        ax.add_patch(mpatches.Rectangle(
            (track_x, y - 0.22), track_w, 0.44, transform=column,
            facecolor="#F0F0F0", edgecolor="#DDDDDD", linewidth=0.4,
            zorder=2, clip_on=False))
        ax.add_patch(mpatches.Rectangle(
            (track_x, y - 0.22), track_w * min(pct, 100.0) / 100.0, 0.44,
            transform=column, facecolor=LINK_COLOR, edgecolor="black",
            linewidth=0.4, zorder=3, clip_on=False))
        ax.text(1.0, y, shown, transform=column,
                va="center", ha="right", fontsize=6.3, color=LINK_COLOR,
                fontweight="bold")
    # "in a link", not "reached": the column heads a union over every linkage
    # the package runs, and "reached" invites reading it as the coverage of
    # the principal linkage, which is a smaller and differently-defined
    # number.  The legend below the panel says the same thing at length.
    ax.text(1.0, -0.75, "in a link (0–100%)", transform=column,
            va="center", ha="right", fontsize=6.6, style="italic",
            color="#666666")

    # "in at least one link" and not "linked": the shaded share is a union
    # over every linkage the package runs, so it is larger than the principal
    # linkage's own coverage and must not be read as it.  See
    # ``analysis.inventory_table.linked_records``.
    ax.set_title("Size, and the share appearing in a link",
                 fontsize=8, pad=22, loc="left")


def coverage_panel(ax, rows):
    """Right panel: the percentage of each source carrying each field."""
    for y, row in enumerate(rows):
        for x, (key, _label) in enumerate(FIELDS):
            cell = row["coverage"][key]
            pct = cell["pct"]
            ax.add_patch(mpatches.Rectangle(
                (x - 0.5, y - 0.5), 1, 1, facecolor=_shade(pct),
                edgecolor="white", linewidth=1.0, zorder=2))
            # Whole numbers, because the cells are too small for a decimal
            # point -- but the two endpoints are guarded, for the same reason
            # the "<0.1%" in the left panel is.  A cell reading a flat 100
            # says the source states the field for every record, and 99.99%
            # is not that: the ones that do not state it are exactly the
            # records a reader checking the grid would be looking for.  A cell
            # reading 0 says the field is absent, which is a fact about the
            # document, and it must not be printed over a field the source
            # states a few times.
            #
            # Both guards test the *counts*, never the rounded percentage: a
            # guard reading ``99.5 <= pct < 100`` could not fire, because
            # ``analysis.runner.pct`` rounds to one decimal and hands this
            # function the float 100.0 for 83,830 of 83,837.  The two cells
            # the guard exists for -- the Jasenovac list's place of death and
            # the Auschwitz certificates' birth place -- are exactly those.
            # ``analysis.inventory_table._tex_share`` applies the same rule.
            records, whole = cell["records"], row["records"]
            # from the counts, not the one-decimal pct: rounding 49.49 to 49.5
            # and then to a whole number would print 50
            pct = 100.0 * records / whole if whole else 0.0
            if 0 < pct < 0.5:
                shown = "<1"
            elif records < whole and pct >= 99.5:
                shown = ">99"
            else:
                shown = f"{pct:.0f}"
            ax.text(x, y, shown, ha="center", va="center", fontsize=6.4,
                    zorder=3, color="white" if pct >= 55 else base.DARK)

    ax.set_xlim(-0.5, len(FIELDS) - 0.5)
    ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.set_xticks(range(len(FIELDS)))
    ax.set_xticklabels([label for _key, label in FIELDS], fontsize=6.6)
    ax.set_yticks([])
    ax.xaxis.set_ticks_position("top")
    ax.tick_params(axis="x", length=0, pad=2)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title("Percentage stating each field",
                 fontsize=8, pad=22, loc="left")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "inventory_table")
    rows = stats["sources"]

    base.apply_style()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(
        1, 2, figsize=(base.TEXT_WIDTH_IN, 3.0),
        gridspec_kw={"width_ratios": [1.35, 1.0], "wspace": 0.10})
    sizes_panel(axes[0], rows)
    coverage_panel(axes[1], rows)

    handles = [
        mpatches.Patch(facecolor=SIZE_COLOR, edgecolor="black", linewidth=0.5,
                       label="records in the source"),
        mpatches.Patch(facecolor=LINK_COLOR, edgecolor="black", linewidth=0.5,
                       label="share appearing in at least one link "
                             "(linear, right-hand column)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False,
               fontsize=7.5, bbox_to_anchor=(0.5, -0.02))
    fig.subplots_adjust(left=0.115, right=0.995, top=0.86, bottom=0.19)
    base.save(fig, base.out_path(args, "sources.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
