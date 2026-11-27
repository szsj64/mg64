# -*- coding: utf-8 -*-
"""Figure: terminal-digit preference in the birth years, and what it costs a linkage.

    python3 -m figures.age_heaping

Four sources' birth-year distributions, with the years ending in zero and the
years ending in two each drawn in their own color and hatch.  The spikes are
the figure's whole content, and they matter to this study for a reason that is
easy to state and easy to forget: the linkage requires two records to agree on
a birth year, and a year that a tenth of the population is assigned to is much
weaker evidence of identity than a year that a hundredth is.  Myers' and
Whipple's indices, printed on each panel, quantify the preference;
``effective distinct years``, in the report beside this figure, turns it into
the number that actually matters, which is how many genuinely distinguishable
years the field is worth.

Two is drawn as a category and not left in the background because in most of
these sources it is preferred over five -- in three of them it is the most
preferred digit of the ten -- and because Whipple's index, which is one of the
two numbers printed on each panel, is defined on digits zero and five and is
therefore blind to it.  (How far the preference goes is counted in
:mod:`analysis.age_heaping`, which generates the sentence rather than asserting
it: the digit is not ahead of five in every source with enough years to say
so, as the ŽBL shows.)  Without
the second hatch a reader would see spikes on
the plot that no number on the plot accounts for.  The figure marks the digit
and says nothing about why it is that digit; the report beside it does the
same, and explains there why it declines to.

Which four, and why these
-------------------------
The two principal lists, because they are what the linkage joins.  The
Auschwitz certificates, because they are the control: a registration written
down by a clerk at the moment of arrival, from a person who was present, and
they should show -- and do show -- far less rounding than a list compiled after
the war from the memory of relatives.  And the CENDO register as a second
post-war compilation, so that the contrast is not carried by a single pair.

Nobody is being criticized by this figure.  A survivor asked in 1946 when a
murdered neighbor was born, who answers "about 1900", is giving the most
honest answer available, and a compiler who writes it down is doing the right
thing.  The rounding is a property of how the knowledge was obtained, and the
only mistake would be to treat the resulting year as though it were a
registrar's record.  That is what this figure is here to prevent.

Every count is read from ``age_heaping_stats.json``; nothing is recomputed.
"""

from __future__ import annotations

from typing import Optional, Sequence

import matplotlib.patches as mpatches

from figures import base

#: The four panels, in reading order.  See the module docstring on the choice.
PANELS = ("jms", "mg64", "auschwitz", "cendo")

#: Years ending in zero and years ending in two are each drawn in their own
#: color *and* their own hatch.  Both, because the whole figure is the
#: difference between categories of bar, and a reader printing in greyscale
#: would otherwise see one flat histogram.  Two gets a panel of its own in the
#: figure for the same reason it gets a column of its own in the report: in
#: most of these sources it is preferred over five, in three of them it is the
#: most preferred digit of the ten, and Whipple's index -- printed on each
#: panel -- is defined on zero and five only and so cannot register it.
#: Leaving it undrawn would put spikes on the plot that no number beside them
#: accounts for.  (The exact counts are in :mod:`analysis.age_heaping`, which
#: generates them; nothing here should be quoted as a measurement.)
ZERO_COLOR = base.YELLOW
TWO_COLOR = base.RED
OTHER_COLOR = base.BLUE


def panel(ax, source: str, stats: dict, window: dict):
    """One source's birth-year histogram with its two indices."""
    row = stats["sources"][source]
    counts = row["birth_year_counts"]
    first, last = int(window["first_year"]), int(window["last_year"])
    years = list(range(first, last + 1))
    values = [counts.get(str(year), 0) for year in years]

    for year, value in zip(years, values):
        digit = year % 10
        color, hatch = OTHER_COLOR, ""
        if digit == 0:
            color, hatch = ZERO_COLOR, "///"
        elif digit == 2:
            color, hatch = TWO_COLOR, "\\\\\\"
        ax.bar(year, value, width=1.0, align="center",
               color=color, edgecolor="black", linewidth=0.15, hatch=hatch)

    ax.set_title(f"{base.SOURCE_LABELS[source]}  "
                 f"(n = {row['birth_years_in_window']:,})", fontsize=8.5, pad=4)
    ax.set_xlim(first - 1, last + 1)
    ax.set_xticks(list(range(first, last + 1, 20)))
    base.thousands(ax, "y")
    ax.tick_params(labelsize=7)
    ax.set_xlabel("birth year", fontsize=7.5, labelpad=1)
    ax.set_ylabel("people", fontsize=7.5, labelpad=1)

    # The indices go inside the panel rather than in the caption: a reader
    # comparing four histograms should not have to hold four pairs of numbers
    # in their head while looking somewhere else for them.
    #
    # Two short lines in headroom above the bars.  A boxed
    # four-line block in a corner, placed on the emptier flank, still sat over
    # the tallest bars at the true text width -- the 1912 and 1920 spikes the
    # block itself measures, in the CENDO panel -- so the panel now reserves
    # its top fifth for the indices and no bar can reach them.
    myers = row["myers_index"]
    whipple = row["whipple_index"]
    ax.set_ylim(0, max(values) * 1.32)
    ax.text(0.02, 0.97,
            f"Myers {myers:.1f}  \u00b7  Whipple {whipple:.1f}\n"
            f"ending in 0: {row['pct_ending_in_zero']:.1f}%  \u00b7  "
            f"in 2: {row['pct_ending_in_two']:.1f}%",
            transform=ax.transAxes, ha="left", va="top", fontsize=6.4,
            linespacing=1.3, color=base.DARK)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "age_heaping")

    base.apply_style()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(base.TEXT_WIDTH_IN, 4.2))
    for ax, source in zip(axes.flat, PANELS):
        panel(ax, source, stats, stats["window"])

    handles = [
        mpatches.Patch(facecolor=ZERO_COLOR, hatch="///", edgecolor="black",
                       linewidth=0.5, label="birth years ending in 0"),
        mpatches.Patch(facecolor=TWO_COLOR, hatch="\\\\\\", edgecolor="black",
                       linewidth=0.5, label="birth years ending in 2"),
        mpatches.Patch(facecolor=OTHER_COLOR, edgecolor="black",
                       linewidth=0.5, label="all other birth years"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False,
               fontsize=8, bbox_to_anchor=(0.5, -0.015))
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    base.save(fig, base.out_path(args, "age_heaping.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
