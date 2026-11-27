# -*- coding: utf-8 -*-
"""Figure: how much of the linkage can be checked, and what the checks say.

    python3 -m figures.verifiability

The central figure of the paper, and the one it would be easiest to draw
dishonestly.

The linkage between the two principal lists produces 43,379 pairs.  An
independent source states something about both sides of a small minority of
them, and about that minority the independent sources overwhelmingly agree with
the camp placement.  Reported alone, that agreement rate is the sort of number
that gets quoted as though it described the linkage.  It does not.  It
describes the part of the linkage where three or more compilers happened to
document the same person, which is the best-documented part by construction.

So the figure is drawn in two panels with a deliberate asymmetry.  The upper
panel is the whole linkage to scale, and the checkable slice is visibly a
sliver of it.  The lower panel magnifies that sliver, and the magnification is
drawn -- the two gray wedges joining the panels are there so that the reader
cannot look at the lower panel without seeing how little of the upper one it
covers.  A pie chart of the verdicts, or two panels of equal width, would carry
the same numbers and imply something false.

The verdict vocabulary is the report's, unchanged: an independent source
"agrees with the camp placement" or "names another place".  Neither phrase says
the source is right, and neither says the Jasenovac list is.  Both statements
exist and both are cited; which to believe is the reader's judgment and this
study does not make it.

All numbers are read from ``verifiability_stats.json``; nothing here is
recomputed.
"""

from __future__ import annotations

from typing import Optional, Sequence

from matplotlib.patches import Polygon

from figures import base

#: The four parts of the linkage, in the order they are stacked, with the
#: color and hatch each is drawn in.  ``checkable`` is first so that the
#: magnified slice sits at the left-hand end of the bar, next to the panel
#: below it.
WHOLE = (
    ("checkable", "checkable against a third source", base.BLUE, ""),
    # split: a source the entry cites is reached, but withheld
    ("of_those_reached_on_a_field_only_by_a_source_the_entry_cites",
     "reached only by a source the entry cites", base.PALE_BLUE, "\\\\"),
    ("of_those_reached_on_the_name_alone", "reached on the name alone", base.CYAN, "//"),
    ("not_touched_by_any_independent_source", "no independent source names either side",
     base.GRAY, ""),
)

#: The four verdicts, in the order they are stacked.  "silent" is gray
#: because it is an absence of a statement, not a statement.
#:
#: **Agreement is not green and difference is not red.**  That pair tells a
#: reader which side to believe, and this study does not know which side to
#: believe -- :mod:`export.review_tool` says so in as many words ("it will not
#: color one reading green and the other red") and these figures were doing
#: the opposite.  Blue and yellow are Tol's color-blind-safe pair, of similar
#: weight, and carry no verdict of their own.
VERDICTS = (
    ("agrees_camp", "states a death at the Jasenovac sites", base.BLUE, ""),
    ("names_other_place", "names another place of death", base.YELLOW, "xx"),
    ("states_survived", "states the person survived", base.PURPLE, "\\\\"),
    # a date the person was alive, after the stated death
    ("attests_life_after_the_stated_death", "dates the person alive after the stated death",
     base.CYAN, ".."),
    # at the camp, but no death stated there (a roster)
    ("places_the_person_at_the_camp", "at the camp, no death stated",
     base.PALE_BLUE, "||"),
    ("silent_on_the_death", "states nothing about the death", base.GRAY, ""),
)


def _stack(ax, parts, y: float, height: float, total: float):
    """Draw one horizontal stacked bar; returns the segment rectangles drawn."""
    left = 0.0
    drawn = []
    for value, label, color, hatch in parts:
        ax.barh(y, value, left=left, height=height, color=color,
                edgecolor="black", linewidth=0.6, hatch=hatch, label=label,
                zorder=2)
        drawn.append((left, value))
        left += value
    ax.set_xlim(0, total)
    ax.set_yticks([])
    return drawn


def _headroom(ax, levels: int, y: float, height: float):
    """Leave room above the bar for exactly the callouts that were drawn.

    A panel whose labels all fitted inside its segments gets none, so the two
    panels of this figure are not both padded to the height of whichever one
    needed the most space.
    """
    ax.set_ylim(y - height * 0.9,
                y + height * (0.9 if not levels else 1.4 + 0.8 * levels))


def _annotate(fig, ax, segments, parts, y: float, height: float,
              total: float) -> int:
    """Write each segment's count on it, or above it when it will not fit.

    Returns the number of callout levels used, so the caller can leave exactly
    that much headroom and no more.

    The narrow segments are the interesting ones here -- 4 people an
    independent source says survived, out of 43,379 pairs -- so they cannot be
    left unlabeled, and a label written inside a two-pixel bar is not a label.

    Three things this got wrong in turn.  The overflow labels went *below* the
    bar, where they landed on the axis tick labels; they now go above it.  They
    were centered on their own segments without regard for each other, so
    ``102`` and ``4`` -- segments four pixels apart -- printed as ``1024``, a
    number that appears nowhere in the study; each callout now has its own
    height.  And whether a label went inside was decided by the segment's
    *share*, with a threshold guessed at 6%, which let ``2,769`` print across
    the borders of a segment barely wider than itself.  The test is now the
    only one that can be right: the label is drawn, measured, and moved out if
    it does not fit.

    Narrow segments are labeled with their category as well as their count,
    because a leader line pointing at a sliver too thin to show its color or
    its hatch does not otherwise say which category it found.
    """
    above = []
    for (left, value), (_key, label, color, _h) in zip(segments, parts):
        center = left + value / 2
        # bold at 8 pt, else regular at 7 pt, else outside on a leader: at the
        # true text width the 860 segment holds its label only at 7 pt, and
        # outside it formed a cycle no ordering of leaders could clear
        fitted = False
        for size, weight in ((8, "bold"), (7, "normal")):
            inside = ax.text(
                center, y, f"{value:,}  {label}", ha="center", va="center",
                fontsize=size, fontweight=weight, zorder=4,
                color="white" if color in (base.BLUE, base.PURPLE) else "black",
                bbox=dict(boxstyle="square,pad=0.15", facecolor=color,
                          edgecolor="none") if size == 7 else None)
            if base.fits(fig, ax, inside,
                         (left, y - height / 2, value, height), margin=0.92):
                fitted = True
                break
            inside.remove()
        if not fitted:
            above.append((center, value, label))

    # Each callout sits at its own height, so two segments a few pixels apart
    # cannot produce two labels on one line.  Its text runs away from the
    # nearer edge of the axis, so a callout on a segment at the right-hand end
    # of the bar extends leftward and stays inside the frame.
    #
    # The heights are then ordered so that no leader line crosses a label.  A
    # label that extends rightward must be *above* every callout to its right,
    # or the vertical leaders rising from those segments strike through its
    # text -- which is what happened when the levels simply followed the
    # stacking order.  Labels that extend leftward need the opposite order.
    # A callout's text runs rightward whenever it fits inside the frame, and
    # leftward only when it would not.  Deciding by which half of the bar the
    # segment sits in would send the long label of a segment just right of
    # the middle leftward across three leaders.  The text is measured, not
    # estimated, the same way the inside/outside test above is.
    gap = total * 0.008
    renderer = fig.canvas.get_renderer()
    runs_right, spans = [], []
    for center, value, label in above:
        probe = ax.text(center + gap, y, f"{value:,}  {label}", fontsize=7.6,
                        ha="left", va="center")
        box = probe.get_window_extent(renderer).transformed(ax.transData.inverted())
        probe.remove()
        right = box.x1 <= ax.get_xlim()[1]
        runs_right.append(right)
        width = box.x1 - box.x0
        spans.append((center + gap, center + gap + width) if right
                     else (center - gap - width, center - gap))
    # Levels, from the one rule that matters (an ordering by direction would
    # let three leaders strike a leftward label):
    # a label must sit ABOVE every callout whose leader rises inside its text's
    # span.  Those constraints are sorted topologically, ties broken leftmost
    # first; every callout gets a height of its own.
    n = len(above)
    below = {i: {j for j in range(n)
                 if j != i and spans[i][0] <= above[j][0] <= spans[i][1]}
             for i in range(n)}
    levels, placed = {}, set()
    while len(placed) < n:
        ready = [i for i in range(n) if i not in placed and below[i] <= placed]
        if not ready:            # a cycle: the label that leaves fewest unmet
            ready = [i for i in range(n) if i not in placed]
            fewest = min(len(below[k] - placed) for k in ready)
            ready = [k for k in ready if len(below[k] - placed) == fewest]
        i = min(ready, key=lambda k: above[k][0])
        levels[i] = len(placed)
        placed.add(i)

    # The leader is drawn as a plain vertical line rather than with
    # ``annotate``'s arrow.  An annotation arrow aims at the *center* of its
    # text box, so it leaves the segment at a slant and, with several callouts
    # stacked, crosses the labels below on its way up -- the leader for the
    # green segment struck straight through the digits of the yellow one's
    # label.  A vertical line rises inside the column its own text starts in
    # and can therefore never touch another label.
    for i, (center, value, label) in enumerate(above):
        top_y = y + height * (1.1 + 0.8 * levels[i])
        ax.plot([center, center], [y + height * 0.5, top_y],
                linewidth=0.6, color="#666666", zorder=1, solid_capstyle="butt")
        rightward_text = runs_right[i]
        ax.text(center + (gap if rightward_text else -gap), top_y,
                f"{value:,}  {label}", fontsize=7.6, zorder=4, va="center",
                ha="left" if rightward_text else "right")
    return max(levels.values()) + 1 if levels else 0


def draw(fig, axes, stats):
    """Draw both panels from a loaded ``verifiability_stats.json``."""
    check = stats["checkability"]
    verdicts = stats["external_verdicts"]
    total = int(stats["principal_linkage"]["pairs"])
    checkable = int(check["checkable"])

    top, bottom = axes

    # ---- upper panel: the whole linkage, to scale ----------------------
    whole = [(int(check[key]), label, color, hatch)
             for key, label, color, hatch in WHOLE]
    seg_top = _stack(top, whole, y=0.0, height=0.5, total=total)
    _headroom(top, _annotate(fig, top, seg_top, whole, 0.0, 0.5, total), 0.0, 0.5)
    top.set_title(
        f"All {total:,} linked pairs between the Jasenovac list and the 1964 register",
        fontsize=9.5, pad=8, loc="left")
    base.thousands(top, "x")
    top.set_xlabel("linked pairs", labelpad=2)

    # ---- lower panel: the checkable slice, magnified --------------------
    verdict_parts = [(int(verdicts[key]), label, color, hatch)
                     for key, label, color, hatch in VERDICTS]
    seg_bot = _stack(bottom, verdict_parts, y=0.0, height=0.5, total=checkable)
    _headroom(bottom,
              _annotate(fig, bottom, seg_bot, verdict_parts, 0.0, 0.5, checkable),
              0.0, 0.5)
    bottom.set_title(
        f"What the independent source says, for the {checkable:,} checkable pairs "
        f"({check['checkable_pct']}% of the linkage)",
        fontsize=9.5, pad=8, loc="left")
    base.thousands(bottom, "x")
    bottom.set_xlabel("checkable pairs", labelpad=2)

    # ---- the magnification, drawn ---------------------------------------
    # Two wedges in figure coordinates joining the ends of the checkable
    # segment above to the ends of the whole bar below.  This is the part of
    # the figure that carries the argument: without it the lower panel looks
    # like a second result rather than a detail of the first.
    fig.canvas.draw()
    t_pos = top.get_position()
    b_pos = bottom.get_position()
    x0 = t_pos.x0
    x1 = t_pos.x0 + t_pos.width * (checkable / total)

    # The wedge fills the gap between the two panels, and that gap is not
    # empty: the upper panel's axis label hangs into the top of it and the
    # lower panel's title sits at the bottom.  Both were being overprinted by
    # the gray, which on the page reads as a printing fault however faint it
    # is.  So the wedge is bounded by what is actually there -- it starts
    # below the upper label and stops above the lower title -- rather than by
    # the two axes rectangles, which do not include their own text.
    #
    # The narrow end still begins at the width of the checkable segment above
    # and the wide end still spans the whole panel below, so the figure's one
    # argument is unchanged: the lower panel is that sliver, magnified.
    def _below(artist) -> float:
        box = artist.get_window_extent(fig.canvas.get_renderer())
        return fig.transFigure.inverted().transform((0, box.y0))[1]

    def _above(artist) -> float:
        box = artist.get_window_extent(fig.canvas.get_renderer())
        return fig.transFigure.inverted().transform((0, box.y1))[1]

    top_y = min(t_pos.y0, _below(top.xaxis.label)) - 0.02
    bottom_y = max(b_pos.y0 + b_pos.height, _above(bottom.title)) + 0.03

    # Drawn in an axes of its own spanning the gap, not in figure fractions.
    # ``savefig(bbox_inches="tight")`` trims the margins and moves the axes
    # with them, but a figure-fraction polygon is re-read against the trimmed
    # figure and lands somewhere else: the wedge's lower edge ran into the
    # lower title, the gray "partially covering" it.
    gap = fig.add_axes([b_pos.x0, bottom_y, b_pos.width, top_y - bottom_y])
    gap.set_axis_off()
    gap.set_xlim(0, 1)
    gap.set_ylim(0, 1)
    narrow0 = (x0 - b_pos.x0) / b_pos.width
    narrow1 = (x1 - b_pos.x0) / b_pos.width
    wedge = Polygon(
        [(narrow0, 1), (narrow1, 1), (1, 0), (0, 0)],
        closed=True,
        # The wash is given as the solid color 7% black composites to over
        # white, not as alpha: PostScript cannot express transparency and
        # renders a translucent artist OPAQUE, which would turn this faint
        # wedge into a black triangle over half the figure.
        facecolor="#EDEDED", edgecolor="#999999",
        linewidth=0.6, zorder=0)
    gap.add_patch(wedge)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "verifiability")

    base.apply_style()
    import matplotlib.pyplot as plt
    # taller, with more room between the panels, since the lower panel's
    # callouts run to five levels and its title would meet the wedge's corner
    fig, axes = plt.subplots(2, 1, figsize=(base.TEXT_WIDTH_IN, 3.9))
    fig.subplots_adjust(hspace=1.35, top=0.91, bottom=0.12, left=0.02, right=0.99)
    draw(fig, axes, stats)
    base.save(fig, base.out_path(args, "verifiability.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
