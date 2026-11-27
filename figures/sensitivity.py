# -*- coding: utf-8 -*-
"""Figure: what relaxing the match does to the linkage, and to the differences.

    python3 -m figures.sensitivity

The visual form of the sensitivity table.  The table states the numbers; this
figure shows the shape of them, which is the part a reader takes away: both
curves rise as the birth-year tolerance is relaxed, and the differing pairs
rise faster than the linkage that contains them.

Two panels over one x axis, the maximum allowed birth-year difference.

The left panel: how many pairs the linkage finds
------------------------------------------------
One line, from the published configuration at a tolerance of zero out to a
tolerance of five years.  Widening the tolerance by five years adds about five
percent to the linkage, which is the measured answer to "how much is the
result an artifact of exact matching".

The right panel: the difference RATE
------------------------------------
The same x axis, plotting the share of pairs naming a place in which the
register names one outside the Jasenovac sites -- Table 2's "Differ %".  It
plots rates, not counts: by count "no variant readings" sits below the base
(2,064 < 2,543) while its rate is above it (5.17% > 5.10%), and the text
argues rates.  The rate
rises with the tolerance, so a looser match adds differences faster than it
adds pairs.

The three ablations
-------------------
The sensitivity analysis also re-runs the linkage with one forgiveness switched
off at a time -- no name normalization, no forgiveness of blank fields, no
alternative readings.  Each is drawn as an open marker at a tolerance of zero,
because each is the published configuration minus one thing, not a point on
the tolerance curve.  They answer the symmetric question: the published
numbers are not an artifact of leniency either, since removing a forgiveness
moves the counts down, not the conclusions.

Every number is read from ``sensitivity_stats.json``; nothing is recomputed.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from figures import base

#: The tolerance curve.
PAIRS_COLOR = base.BLUE
DIFFER_COLOR = base.YELLOW
#: The ablations, drawn as open markers: they are alternatives to the published
#: configuration, not points along the tolerance axis.
ABLATION_COLOR = base.DARK

#: The variant that holds each point of the tolerance curve, in x order.
#: ``base`` is the published configuration, whose tolerance is zero.
TOLERANCES: Tuple[Tuple[int, str], ...] = (
    (0, "base"),
    (1, "birth_year_tolerance_1"),
    (2, "birth_year_tolerance_2"),
    (3, "birth_year_tolerance_3"),
    (4, "birth_year_tolerance_4"),
    (5, "birth_year_tolerance_5"),
)

#: The ablations, with the marker and label each is drawn with.  The labels
#: name what was removed, because that is what the point means.
ABLATIONS: Tuple[Tuple[str, str, str], ...] = (
    ("no_name_normalization", "s", "no folding or sorting"),
    ("blanks_forgiven_on_the_list_side", "v", "register blanks not forgiven"),
    ("no_empty_fields", "^", "no blank forgiven"),
    ("no_alternative_readings", "D", "no variant readings"),
    # a loosening, not a switch-off, but also a single-setting variant of
    # Table 2 at tolerance zero
    ("names_within_one_edit", "*", "names within one edit"),
)


def curve(stats: Dict) -> List[Tuple[int, int, int]]:
    """``(tolerance, pairs, differing)`` per point of the tolerance curve.

    Both counts are read as published: ``pairs`` is the number of pairs the
    variant finds between the two principal lists, and ``differing`` is the
    variant's ``the_register_names_another_place``.  A variant missing from
    the stats file is an error rather than a skipped point, because a
    tolerance curve with a silent hole in it reads as a smaller effect.
    """
    out = []
    for tolerance, key in TOLERANCES:
        row = stats["variants"][key]
        out.append((tolerance,
                    int(row["pairs"]),
                    float(row["the_register_names_another_place_pct_of_those"])))
    return out


def ablations(stats: Dict) -> List[Tuple[str, str, int, int]]:
    """``(marker, label, pairs, differing)`` per ablation, in declared order."""
    out = []
    for key, marker, label in ABLATIONS:
        row = stats["variants"][key]
        out.append((marker, label,
                    int(row["pairs"]),
                    float(row["the_register_names_another_place_pct_of_those"])))
    return out


#: Where the ablation labels start, per panel: each opens with its own marker
#: symbol, so it can sit away from its marker.  On the left the curve is high
#: only at the right, so they sit near the axis; on the right the rate passes
#: 6% at a tolerance of one, so they start past it.
LABEL_X = {False: 0.42, True: 1.45}


def _panel(ax, points, cut, color, ylabel, pct=False):
    """One panel: the curve, its printed counts, and the ablation markers.

    ``points`` is ``[(x, y), ...]`` for the curve and ``cut`` is
    ``[(marker, label, y), ...]`` for the ablations at x = 0.
    """
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    ax.plot(xs, ys, color=color, linewidth=1.8, zorder=3, marker="o",
            markersize=5, markeredgecolor="black", markeredgewidth=0.5)
    # Every count is printed: an axis tick is an estimate and these numbers
    # are the ones the table states.
    span = max(ys + [y for _, _, y in cut]) - min(ys + [y for _, _, y in cut])
    for x, y in points:
        # above and to the left of each point, where the rising curve leaves
        # room; the first point's to its left (at the true text
        # width lower-right labels run into the ablation labels, and the
        # last one off the panel)
        ax.annotate(f"{y:.2f}%" if pct else f"{y:,}", (x, y), textcoords="offset points",
                    xytext=(6, -9) if x == 0 else (-4, 5),
                    ha="left" if x == 0 else "right",
                    va="center" if x == 0 else "bottom", fontsize=6.3,
                    color=base.DARK, zorder=5)
    # The markers stay at their true values; only the LABELS are spread, when
    # two ablations land closer than a line of text ("register blanks not
    # forgiven" sits 114 pairs below "no name folding", and the two labels
    # would print over each other).  Each label
    # opens with its own marker symbol, legend-fashion, so a label that had to
    # move still says which marker it belongs to -- a leader line would have to
    # cross the label above it.
    gap = span * 0.055
    placed = []
    for marker, label, y in sorted(cut, key=lambda c: -c[2]):
        at = y if not placed else min(y, placed[-1] - gap)
        placed.append(at)
        # just left of zero, so the base point is never hidden under one
        ax.scatter([-0.2], [y], s=30, marker=marker, facecolor="white",
                   edgecolor=ABLATION_COLOR, linewidth=1.0, zorder=4)
        ax.scatter([LABEL_X[pct] - 0.12], [at], s=14, marker=marker, facecolor="white",
                   edgecolor=ABLATION_COLOR, linewidth=0.8, zorder=4)
        # an opaque white box (never alpha: PostScript renders transparency
        # opaque) keeps a label legible where the curve passes behind it --
        # "names within one edit" sits in the curve's path in the right panel
        ax.annotate((f"{y:.2f}%" if pct else f"{y:,}") + f"  {label}", (LABEL_X[pct], at),
                    ha="left", va="center",
                    fontsize=6.3, color=ABLATION_COLOR, zorder=6,
                    bbox=dict(boxstyle="square,pad=0.1", facecolor="white",
                              edgecolor="none"))
    ax.set_xlabel("maximum allowed birth-year difference")
    ax.set_ylabel(ylabel)
    ax.set_xticks(xs)
    ax.set_xlim(-0.4, 5.35)
    pad = span * 0.12
    ax.set_ylim(min(ys + [y for _, _, y in cut]) - pad,
                max(ys + [y for _, _, y in cut]) + pad)
    if pct:
        from matplotlib.ticker import FuncFormatter
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:g}%"))
    else:
        base.thousands(ax, "y")
    ax.grid(axis="y", color="#EEEEEE", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "sensitivity")
    line = curve(stats)
    cuts = ablations(stats)

    base.apply_style()
    import matplotlib.pyplot as plt
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(base.TEXT_WIDTH_IN, 3.2), layout="constrained")
    _panel(left, [(x, pairs) for x, pairs, _ in line],
           [(m, lab, pairs) for m, lab, pairs, _ in cuts],
           PAIRS_COLOR, "pairs between the two principal lists")
    _panel(right, [(x, differ) for x, _, differ in line],
           [(m, lab, differ) for m, lab, _, differ in cuts],
           DIFFER_COLOR, "where the register names a place:\nthe share naming another",
           pct=True)
    base.save(fig, base.out_path(args, "sensitivity.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
