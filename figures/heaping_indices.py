# -*- coding: utf-8 -*-
"""Figure: the ten sources placed against each other by how much they round.

    python3 -m figures.heaping_indices

:mod:`figures.age_heaping` draws four birth-year distributions in full and
prints each one's two indices inside its panel.  Four is as many histograms as
fit at one text width, and reading a number off a panel is not the same as
comparing it with eight others.  This figure does the comparison the other one
cannot: one point per source, on the two axes the indices define, so that the
whole corpus can be seen at once and the outliers named.

The two indices, and why both
-----------------------------
**Myers' blended index** measures preference across all ten terminal digits and
is zero when every digit is equally represented.  **Whipple's index** measures
preference for the digits zero and five only and is a hundred when there is
none.  They are drawn against each other because they disagree, and the
disagreement is informative: a source can round heavily onto a digit that is
neither zero nor five -- in most of these sources two is preferred over five --
and Whipple's index is blind to it while Myers' is not.  A point far to the
right and near the dashed horizontal is a source that rounds, but not onto the
digits Whipple watches.

The dashed lines are the no-preference values of the two indices, so the
bottom-left corner is where a source of registrar's records would sit and
distance from that corner is what the figure is about.

Marker area is proportional to the number of usable birth years, because both
indices are unstable on a small list and a reader comparing two points needs to
see which of them is carrying weight.  The count is printed beside each label
as well, since an area is hard to read to within a factor of two.

Nobody is criticized by this figure, and the point about it is the same one
:mod:`figures.age_heaping` makes at greater length: a survivor asked in 1946
when a murdered neighbor was born, who answers "about 1900", is giving the
most honest answer available.  The rounding is a property of how the knowledge
was obtained.  What the figure is for is to stop a birth year from being
treated as a registrar's record when it is not, because the linkage compares on
birth years and a year a tenth of the population shares is weak evidence of
identity.

Sources with no usable birth year at all are named in a line under the plot
rather than omitted silently, because a reader counting nine points where the
paper says ten should be told why rather than left to wonder.  No source is in
that position now.  Romano's was, and only because its loader dropped the birth
year the register prints for five entries in six; the line under the plot is
what would have shown that, and it showed it for several builds without anyone
reading it as a defect rather than as a property of the source.

Every index and every count is read from ``age_heaping_stats.json``; nothing is
recomputed.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from figures import base

#: The two principal lists, drawn in their own color because they are what the
#: linkage joins and their heaping is the heaping that costs this study
#: something.  Everything else is a cross-reference source.
PRINCIPAL = ("jms", "mg64")

#: Color *and* marker shape, not color alone: the two principal lists are a
#: category, and every categorical distinction in this package has to survive a
#: greyscale printing.  See :mod:`figures.base` on why.
PRINCIPAL_COLOR = base.RED
PRINCIPAL_MARKER = "o"
OTHER_COLOR = base.BLUE
OTHER_MARKER = "s"

#: Marker area in points squared for the smallest and the largest source.  The
#: area is interpolated between these on the square root of the count, so that
#: the *area* and not the radius is what tracks the count -- a radius scale
#: exaggerates the large sources by the same factor twice.
MIN_AREA = 26.0
MAX_AREA = 300.0

#: The no-preference value of each index.
MYERS_FLAT = 0.0
WHIPPLE_FLAT = 100.0


def rows(stats: Dict) -> Tuple[List[Tuple[str, float, float, int]], List[str]]:
    """``(drawn, omitted)`` from the per-source block of the stats file.

    ``drawn`` is ``(source, myers, whipple, birth_years)`` for every source
    that has both indices; ``omitted`` names the ones that do not, which is a
    source whose records carry no birth year in the analysis window.  They are
    returned rather than dropped because the figure says so on its face.

    The order is the order of the stats file, which is the order the study
    presents its sources in everywhere else; it is not re-sorted by index,
    because a reader looking for a particular source should find it where the
    inventory table puts it.
    """
    drawn, omitted = [], []
    for source, row in stats.get("sources", {}).items():
        myers, whipple = row.get("myers_index"), row.get("whipple_index")
        if myers is None or whipple is None:
            omitted.append(source)
            continue
        drawn.append((source, float(myers), float(whipple),
                      int(row.get("birth_years_in_window") or 0)))
    return drawn, omitted


def areas(counts: Sequence[int]) -> List[float]:
    """Marker areas for the given counts, between :data:`MIN_AREA` and
    :data:`MAX_AREA`.

    Interpolated on the square root, so that a source with four times as many
    birth years gets four times the area rather than four times the radius.
    A corpus whose sources all had the same count would otherwise divide by
    zero; in that case every marker is drawn at the smallest size, which is the
    honest answer -- there is nothing for the areas to say.
    """
    import math
    roots = [math.sqrt(max(c, 0)) for c in counts]
    lo, hi = min(roots), max(roots)
    if hi <= lo:
        return [MIN_AREA] * len(counts)
    return [MIN_AREA + (MAX_AREA - MIN_AREA) * (r - lo) / (hi - lo)
            for r in roots]


#: Where each source's label is placed relative to its marker, in points.  The
#: eight points are close enough together that a single offset overlaps two of
#: them, and matplotlib has no label placement of its own; these were set by
#: looking at the drawn figure.  They are data, not logic, and a source whose
#: position moves enough to collide again needs its entry changed here.
#: The horizontal offsets are measured from the marker's edge and so are larger
#: for the larger markers: the 1964 register's marker is wide enough that a
#: seven-point offset puts the label inside it.
LABEL_OFFSETS: Dict[str, Tuple[float, float, str]] = {
    "jms": (-13, 1, "right"),
    "mg64": (23, -4, "left"),
    "miletic": (8, 6, "left"),
    "cendo": (9, -8, "left"),
    "pizzuti": (-8, -3, "right"),
    "auschwitz": (15, -3, "left"),
    "hbl": (8, 3, "left"),
    "zbl": (-8, 0, "right"),
    # the five memorial books: Dizdarević and Miljković land on
    # the same point to one decimal, so one label goes above and one below
    "dizdarevic": (8, -7, "left"),
    "miljkovic": (8, 6, "left"),
    "baic": (-9, -2, "right"),
}


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "age_heaping")
    drawn, omitted = rows(stats)

    fig, ax = base.figure(height=3.9)
    sizes = areas([row[3] for row in drawn])

    ax.axhline(WHIPPLE_FLAT, color=base.GRAY, linestyle="--", linewidth=0.8,
               zorder=1)
    ax.axvline(MYERS_FLAT, color=base.GRAY, linestyle="--", linewidth=0.8,
               zorder=1)

    for (source, myers, whipple, count), size in zip(drawn, sizes):
        principal = source in PRINCIPAL
        ax.scatter([myers], [whipple], s=size,
                   color=PRINCIPAL_COLOR if principal else OTHER_COLOR,
                   marker=PRINCIPAL_MARKER if principal else OTHER_MARKER,
                   edgecolor="black", linewidth=0.6,
                   zorder=3 if principal else 2)  # no alpha: see base.FORMAT
        dx, dy, ha = LABEL_OFFSETS.get(source, (7, 0, "left"))
        ax.annotate(f"{base.SOURCE_SHORT.get(source, source)}  ({count:,})",
                    (myers, whipple), textcoords="offset points",
                    xytext=(dx, dy), ha=ha, va="center", fontsize=7.5,
                    color=base.DARK)

    ax.set_xlabel("Myers' blended index  (0 = no terminal-digit preference)")
    ax.set_ylabel("Whipple's index  (100 = no preference for 0 or 5)")
    window = stats.get("window", {})
    ax.set_title("Birth years %s\u2013%s; marker area is the number of usable "
                 "birth years" % (window.get("first_year"),
                                  window.get("last_year")),
                 fontsize=8.5, pad=6)

    # Room for the labels, which stand outside their markers and would
    # otherwise be clipped at the axes.
    ax.margins(x=0.16, y=0.14)

    import matplotlib.pyplot as plt
    ax.legend(handles=[
        plt.Line2D([], [], marker=PRINCIPAL_MARKER, linestyle="", markersize=6,
                   markerfacecolor=PRINCIPAL_COLOR, markeredgecolor="black",
                   label="the two lists the principal linkage joins"),
        plt.Line2D([], [], marker=OTHER_MARKER, linestyle="", markersize=5.5,
                   markerfacecolor=OTHER_COLOR, markeredgecolor="black",
                   label="cross-reference sources"),
    ], loc="center right", bbox_to_anchor=(1.0, 0.09), frameon=False, fontsize=7.5, handletextpad=0.5)

    if omitted:
        names = ", ".join(base.SOURCE_SHORT.get(s, s) for s in sorted(omitted))
        ax.text(0.5, -0.235,
                f"not drawn, no birth year in any record: {names}",
                transform=ax.transAxes, ha="center", va="top", fontsize=7,
                style="italic", color="#777777")

    fig.tight_layout()
    base.save(fig, base.out_path(args, "heaping_indices.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
