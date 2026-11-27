# -*- coding: utf-8 -*-
"""Figure: where two sources contradict each other, pair by pair.

    python3 -m figures.contradictions

The direct visual counterpart of the two things this study is for.  Every other
figure in the package describes the corpus or the method; this one shows the
result -- which of the seventeen linkages disagree about what happened to the
people they both name, and by how much.

Two panels, and the left one carries the argument.

The left panel: the place of death, in both readings
----------------------------------------------------
A pair of sources can be said to disagree about a death place in two different
senses, and the difference between them is not a detail.  The **Jasenovac-sites**
reading asks only whether both sources put the death somewhere inside the
Jasenovac sites, so Jasenovac against Stara Gradi\u0161ka is an agreement: the
complex was one administration with prisoners moved between its sites, and two
compilers naming two of its sites are not contradicting each other about what
happened.  The **locality** reading asks whether they name the same place, so
the same pair is a disagreement.

Each row is drawn as a line from one reading to the other, with a marker at
each end.  The length of that line is the whole of what separates the two
readings for that pair of sources -- the comparisons that are a disagreement
only because the two sites are counted as two places.  A row with no line is a
pair whose sources never name two different Jasenovac sites; a long line
is a pair where most of the apparent conflict is nothing of the kind.

Rows are ordered by the strict reading, descending, so the pairs that look
worst under the older definition are at the top and the reader can see at once
how much of that appearance survives the wider one.

The right panel: the fate, and why it is nearly empty
-----------------------------------------------------
The same comparison for whether the person died.  It is almost blank, and that
is the finding, not a drawing error: the sources in this study are compilations
of the dead, so two of them naming the same person almost never disagree about
whether that person died.  Showing it as an empty panel rather than omitting it
is the honest form, because a reader who is told only that the places sometimes
conflict has no way to know whether the fates do too.  The one visible bar is
the CENDO register against the 1964 register, and the count is small.

The rate is drawn and the count is printed
------------------------------------------
Disagreement is drawn as a percentage because the pairs differ in size by three
orders of magnitude -- one has 46,828 comparable people and another has two --
and a count would show nothing but the largest.  A percentage of two people is
not a rate anybody should reason from, so the number of comparable people is
printed at the end of every row and the reader can discount the small ones.
Rows with no comparable person at all are left out entirely rather than drawn
as a rate of zero; there are six of them, all involving Pizzuti, whose records
carry no place of death.

Every percentage and every count is read from ``triangulate_stats.json``.  The
only arithmetic here is subtracting a published agreement percentage from a
hundred, and a published agreeing count from a published comparable count; that
is not a second implementation of the statistic, which is the thing
:mod:`figures.base` forbids, and no figure in this package computes a place
comparison of its own.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib.patches as mpatches

from figures import base

#: The wider reading -- the one this study now leads with.
CAMP_COLOR = base.BLUE
#: The strict reading, which counts two sites of the one complex as two places.
LOCALITY_COLOR = base.RED
#: The fate panel.
FATE_COLOR = base.PURPLE

#: The fewest comparisons a pair must have to be drawn: one, so every pair
#: that has anything to compare is drawn, including the pairs with fewer than
#: 20.  A rate over
#: a handful of comparisons is still drawn; the count printed beside every
#: row is what tells the reader to discount it.
MIN_COMPARED = 1

#: Below this many comparisons a pair is still drawn, but after the rest, below
#: a thin rule, and with hollow markers: a rate over a handful of people should
#: not be the first thing the figure shows (otherwise the twelve pairs with
#: 1-10 comparisons, all at 100%, would head it).
FEW_COMPARED = 20
#: How the disagreement between the two readings is drawn: a line joining them.
CONNECTOR_COLOR = base.GRAY


def pair_label(key: str) -> str:
    """``"cendo__mg64"`` as a printed row label.

    The short source names are used rather than the full titles because there
    are two of them on every row and the full ones would not fit at one text
    width.  An identifier this function does not recognize is printed as it
    stands rather than being silently dropped, so that a source added later
    shows up in the figure as an unlabeled row instead of not showing up.
    """
    left, _, right = key.partition("__")
    return "%s \u2013 %s" % (base.SOURCE_SHORT.get(left, left),
                             base.SOURCE_SHORT.get(right, right))


def rows(stats: Dict) -> List[Tuple[str, int, float, float, int, int]]:
    """One tuple per source pair that has anything to compare.

    Returns ``(key, comparable, camp_pct, locality_pct, fate_comparable,
    fate_differ)``, where the two percentages are DISAGREEMENT rates -- the
    complement of the agreement rates the stats file publishes.

    Pairs with no comparable place are excluded.  A pair where neither source
    states a place has no rate at all, and drawing it at zero would put it at
    the bottom of the chart among the pairs that genuinely never conflict,
    which is the opposite of what it means.

    The ordering is by the strict reading and then by the key, which makes it
    total: two pairs with the same rate must still come out in the same order
    on every run or the figure stops being byte-identical.
    """
    out = []
    for key, row in stats.get("per_dataset_pair", {}).items():
        comparable = row.get("place_comparable") or 0
        if not comparable:
            continue
        fate_comparable = row.get("fate_comparable") or 0
        out.append((
            key,
            comparable,
            100.0 - float(row["place_agreement_pct"]),
            100.0 - float(row["place_agreement_on_the_locality_pct"]),
            fate_comparable,
            int(row["fate_differ"]),
        ))
    out.sort(key=lambda r: (-r[3], r[0]))
    return out


def place_panel(ax, data):
    """The left panel: the two readings of a place disagreement, per pair."""
    ys = list(range(len(data)))
    for y, (_key, _n, camp, locality, _fc, _fd) in zip(ys, data):
        # The connector is drawn first so that the two markers sit on top of
        # it; drawn after, it would cut both of them in half.
        ax.plot([camp, locality], [y, y], color=CONNECTOR_COLOR,
                linewidth=1.6, solid_capstyle="butt", zorder=1)
    for y, row in zip(ys, data):
        few = row[1] < FEW_COMPARED
        ax.scatter([row[3]], [y], s=26, marker="s", zorder=3, linewidth=0.8 if few else 0.5,
                   facecolor="white" if few else LOCALITY_COLOR,
                   edgecolor=LOCALITY_COLOR if few else "black")
        ax.scatter([row[2]], [y], s=30, marker="o", zorder=4, linewidth=0.8 if few else 0.5,
                   facecolor="white" if few else CAMP_COLOR,
                   edgecolor=CAMP_COLOR if few else "black")
    first_few = next((i for i, r in enumerate(data) if r[1] < FEW_COMPARED), None)
    if first_few:
        ax.axhline(first_few - 0.5, color="#999999", linewidth=0.6, zorder=0)
        ax.text(-1, first_few - 0.35, f"fewer than {FEW_COMPARED} comparisons (hollow)",
                ha="left", va="top", fontsize=6.3, style="italic", color="#777777")

    ax.set_yticks(ys)
    ax.set_yticklabels([pair_label(r[0]) for r in data])
    ax.invert_yaxis()
    ax.set_xlabel("comparisons where the two sources name different places (%)")
    ax.set_xlim(-2, 104)
    ax.set_ylim(len(data) - 0.4, -0.6)
    ax.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)

    # The size of each comparison, at the right-hand edge.  A rate computed
    # over two people has to be visibly a rate computed over two people.
    for y, row in zip(ys, data):
        ax.text(1.005, y, f"{row[1]:,}", transform=ax.get_yaxis_transform(),
                ha="left", va="center", fontsize=6.5, color=base.DARK)
    ax.text(1.005, -0.9, "compared", transform=ax.get_yaxis_transform(),
            ha="left", va="center", fontsize=6.5, style="italic",
            color="#777777")


def fate_panel(ax, data):
    """The right panel: how often the two sources disagree that the person died."""
    ys = list(range(len(data)))
    ax.barh(ys, [r[5] for r in data], height=0.6, color=FATE_COLOR,
            edgecolor="black", linewidth=0.4, hatch="///", zorder=2)
    ax.set_yticks(ys)
    ax.set_yticklabels([])
    ax.invert_yaxis()
    ax.set_ylim(len(data) - 0.4, -0.6)
    ax.set_xlabel("fate disagreements")
    base.thousands(ax, "x")
    ax.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)
    # Only the non-zero bars are labeled.  Writing "0" against sixteen rows
    # would fill the panel with the one thing it is trying to show is absent.
    for y, row in zip(ys, data):
        if row[5]:
            ax.text(row[5], y, f" {row[5]:,}", ha="left", va="center",
                    fontsize=6.5, color=base.DARK)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "triangulate")
    every = rows(stats)
    data = [r for r in every if r[1] >= MIN_COMPARED]
    # the well-measured pairs first, in the published order, then the rest
    data = ([r for r in data if r[1] >= FEW_COMPARED]
            + [r for r in data if r[1] < FEW_COMPARED])
    omitted = len(every) - len(data)

    base.apply_style()
    import matplotlib.pyplot as plt
    # Height grows with the number of rows, so that adding a source later does
    # not silently squeeze the labels into each other.
    height = 1.5 + 0.165 * len(data)
    # Constrained layout rather than ``tight_layout``: the row labels and the
    # per-row counts are both wider than their axes, and tight_layout declines
    # to place a figure legend against axes it cannot measure -- it warns and
    # then guesses.  Constrained layout measures them, and the reserved strip
    # below is what the legend is placed into.
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(base.TEXT_WIDTH_IN, height), layout="constrained",
        gridspec_kw={"width_ratios": (3.1, 1.0)})
    fig.get_layout_engine().set(w_pad=0.06, wspace=0.10)
    place_panel(left, data)
    fate_panel(right, data)

    handles = [
        plt.Line2D([], [], marker="o", linestyle="", markersize=6,
                   markerfacecolor=CAMP_COLOR, markeredgecolor="black",
                   label="different places, counting the Jasenovac sites as one"),
        plt.Line2D([], [], marker="s", linestyle="", markersize=6,
                   markerfacecolor=LOCALITY_COLOR, markeredgecolor="black",
                   label="different places, requiring the same locality"),
        mpatches.Patch(facecolor=FATE_COLOR, hatch="///", edgecolor="black",
                       linewidth=0.4, label="disagreements about the fate"),
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=2,
               frameon=False, fontsize=7.5)
    if omitted:
        fig.suptitle(f"{len(data)} pairs of sources with at least {MIN_COMPARED} "
                     f"comparisons; {omitted} with fewer are not drawn",
                     fontsize=7.5, color=base.DARK)
    base.save(fig, base.out_path(args, "contradictions.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
