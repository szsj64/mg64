# -*- coding: utf-8 -*-
"""Figure: the shape of the pipeline, from fifteen sources to one reviewable workbook.

    python3 -m figures.pipeline

The only figure in the package with no numbers in it.  It is a drawing of the
code, and it exists because the single most common misreading of a study like
this one is that the linkage is the whole of it.  It is one box in the middle.
What surrounds it -- ten bespoke acquisitions collapsing into one record
schema on the way in, and a stack of audits and an export for human review on
the way out -- is most of the work and all of the checkability.

The layers are the four top-level packages, in the order the data moves through
them, and every box is a real directory or module a reader can open.  A diagram
that named stages which do not exist in the tree would be worse than no
diagram: it is the map people navigate the repository by.

Every label is measured against its box after drawing and an overflow is
reported on standard error, because a diagram whose text runs over its own
frames is the one defect in a figure that a caption cannot apologize for.

Deterministic by construction: nothing is measured from the data, nothing is
looked up, the coordinates are literals.
"""

from __future__ import annotations

import sys
from typing import List, Optional, Sequence, Tuple

from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from analysis import link_all, run_all
from figures import base

#: One color per layer.  Hue alone does not carry meaning here -- the layers
#: are also separated vertically and each is labeled -- so no hatching is
#: needed and the figure survives greyscale printing unharmed.
C_ACQUIRE = "#DDE7F2"
C_SOURCES = "#DEEFDE"
C_LINKKIT = "#F6EBD2"
C_ANALYSIS = "#EADCF0"
C_OUTPUT = "#F0DDE0"
C_EDGE = "#555555"

Box = Tuple[float, float, float, float]

#: How many analysis names go on one line of the ``analysis/`` box, and at what
#: size.  Three fits: ``declared_provenance`` is long enough that four to a
#: line runs over the frame.  These are the two knobs to turn when an analysis
#: is added, and the overflow check at the end of :func:`main` is what enforces
#: the result -- the figure complains on standard error rather than truncating,
#: so a wrong value here is loud and not silent.
AUDITS_PER_LINE = 3
AUDITS_FONTSIZE = 5.8


def _audit_label() -> str:
    """The analyses, from ``run_all.ORDER``, wrapped to fit the box.

    ``link_all`` is dropped because it has a box of its own to the left of
    this one; everything else in ORDER appears exactly once, so adding an
    analysis to the package adds it to the figure.
    """
    names = [name for name in run_all.ORDER if name != "link_all"]
    lines = [" \u00b7 ".join(names[i:i + AUDITS_PER_LINE])
             for i in range(0, len(names), AUDITS_PER_LINE)]
    return "\n".join(lines)


class Diagram:
    """Boxes and arrows on one axes, remembering every label for the size check."""

    def __init__(self, ax):
        self.ax = ax
        #: ``(text_artist, rectangle, label)`` for each box, checked by
        #: :meth:`overflows` once the figure has been laid out.
        self.labels: List[Tuple[object, Box, str]] = []

    def box(self, x: float, y: float, w: float, h: float, text: str,
            color: str, fontsize: float = 6.2) -> Box:
        """A rounded box with centered text; returns its rectangle, for arrows."""
        self.ax.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.006", mutation_aspect=0.4,
            facecolor=color, edgecolor=C_EDGE, linewidth=0.7, zorder=2))
        artist = self.ax.text(x + w / 2, y + h / 2, text, ha="center",
                              va="center", fontsize=fontsize, zorder=3,
                              linespacing=1.35)
        rect = (x, y, w, h)
        self.labels.append((artist, rect, text.replace("\n", " / ")))
        return rect

    @staticmethod
    def _anchor(b: Box, side: str) -> Tuple[float, float]:
        x, y, w, h = b
        return {"right": (x + w, y + h / 2), "left": (x, y + h / 2),
                "top": (x + w / 2, y + h), "bottom": (x + w / 2, y)}[side]

    def arrow(self, src: Box, dst: Box, src_side: str = "bottom",
              dst_side: str = "top"):
        """An arrow between two boxes, from one named side to another."""
        self.ax.add_patch(FancyArrowPatch(
            self._anchor(src, src_side), self._anchor(dst, dst_side),
            arrowstyle="-|>", mutation_scale=7, linewidth=0.8,
            color=C_EDGE, zorder=1, shrinkA=1.0, shrinkB=1.0))

    def band(self, y: float, label: str, note: str):
        """The layer's name and one line on what it is responsible for."""
        self.ax.text(-4, y + 5.6, label, ha="right", va="center",
                     fontsize=7.4, fontweight="bold")
        self.ax.text(-4, y + 2.6, note, ha="right", va="center",
                     fontsize=6.0, style="italic", color="#666666")

    def overflows(self, fig) -> List[str]:
        """The labels that do not fit inside their boxes."""
        return [text for artist, rect, text in self.labels
                if not base.fits(fig, self.ax, artist, rect)]


def draw(ax) -> Diagram:
    """Draw the whole diagram onto a bare axes."""
    d = Diagram(ax)
    ax.set_xlim(-29, 101)
    ax.set_ylim(-1, 79)
    ax.axis("off")

    # -- layer 1: acquisition -------------------------------------------
    # Grouped by how each source was delivered rather than listed one by one:
    # ten boxes in a row would be unreadable at this width, and the delivery
    # form is precisely what decides how deeply the parse can later be checked
    # (a source read off a page can be checked against the page; one delivered
    # as a table can only be checked against the table).
    d.band(66, "acquire/", "fetch and cache, once")
    a1 = d.box(0, 66, 20, 11, "web pages\nJasenovac list\nHBL, \u017dBL", C_ACQUIRE)
    a2 = d.box(22, 66, 17, 11, "born-digital\nPDFs: 1964\nregister, CENDO", C_ACQUIRE)
    a3 = d.box(41, 66, 20, 11, "scanned books\nMileti\u0107, Romano,\nznaci.org rosters,\nmemorial books", C_ACQUIRE)
    a4 = d.box(63, 66, 16, 11, "spreadsheet\nAuschwitz", C_ACQUIRE)
    a5 = d.box(81, 66, 16, 11, "web database\nPizzuti", C_ACQUIRE)

    # -- layer 2: loaders ------------------------------------------------
    d.band(48, "sources/", "fifteen sources, one schema")
    s1 = d.box(0, 48, 44, 11,
               "one loader per source, each stating\n"
               "what it reads and what it composes", C_SOURCES)
    s2 = d.box(48, 48, 49, 11,
               "one record schema\nname \u00b7 father \u00b7 birth year, place\n"
               "death year, place \u00b7 fate \u00b7 provenance", C_SOURCES)
    # Every source goes through its loader, every loader writes the one
    # schema, and the schema leads to the name normalization every record
    # passes through.
    for a in (a1, a2, a3, a4, a5):
        d.arrow(a, s1)
    d.arrow(s1, s2, src_side="right", dst_side="left")

    # -- layer 3: the shared library -------------------------------------
    d.band(30, "linkkit/", "the comparison, written once")
    k1 = d.box(0, 30, 23, 11,
               "name normalization\ndiacritics, digraphs\nsynonyms", C_LINKKIT)
    k2 = d.box(25, 30, 19, 11, "blocking and\nexact comparison", C_LINKKIT)
    k3 = d.box(48, 30, 23, 11,
               "Fellegi\u2013Sunter\nweights (EM):\na second opinion", C_LINKKIT)
    k4 = d.box(73, 30, 24, 11,
               "place and fate\nvocabularies, shared\nby loaders, analyses", C_LINKKIT)
    d.arrow(s2, k1)
    d.arrow(s2, k3)
    d.arrow(s2, k4)
    d.arrow(k1, k2, src_side="right", dst_side="left")

    # -- layer 4: the analyses -------------------------------------------
    #
    # The names in the third box are taken from ``analysis.run_all.ORDER`` and
    # not typed out here.  Typed out, the list silently fell one behind the
    # code: ``declared_provenance`` was added to ORDER and never to this
    # figure, so the diagram showed fourteen analyses where the package runs
    # fifteen, and the module docstring's promise that every box names
    # something a reader can open was quietly false for the one box that names
    # the most things.  Generated, it cannot drift.
    d.band(12, "analysis/", "one linkage, then the audits of it")
    n1 = d.box(0, 12, 23, 11,
               f"link_all\n{len(link_all.linkages())} configured\nlinkages",
               C_ANALYSIS)
    n2 = d.box(25, 12, 19, 11, "pair files\nidentifiers only", C_ANALYSIS)
    n3 = d.box(48, 12, 49, 11, _audit_label(), C_ANALYSIS,
               fontsize=AUDITS_FONTSIZE)
    d.arrow(k2, n1)
    # The model feeds the audits (fs_crossref), never the linkage: link_all
    # runs with fs_mode off.
    d.arrow(k3, n3)
    d.arrow(k4, n3)
    d.arrow(n1, n2, src_side="right", dst_side="left")
    d.arrow(n2, n3, src_side="right", dst_side="left")

    # -- layer 5: what comes out -----------------------------------------
    #
    # Three boxes on one row, but not three outputs of one directory.  The
    # reports and the stats files are written by ``analysis/`` -- they are
    # where every number in the paper actually lives, and ``figures/`` reads
    # nothing else -- while the workbook and the review tool are written by
    # ``export/``.  The first box therefore keeps the analysis color and
    # names its writer in its own label, because the band heading at the left
    # of this row says "export/" and a reader entitled to trust this diagram
    # would otherwise go looking for the provenance of every number in the
    # one directory that does not produce it.
    # No heading "outputs": the paper says every row of this figure is a
    # directory, and the first box already names its writer.
    d.band(0, "export/", "files for the historian")
    n4 = d.box(0, 0, 30, 9,
               "reports and stats files\nwritten by analysis/", C_ANALYSIS)
    o2 = d.box(33, 0, 30, 9, "workbook, one row per case\nboth statements, both cited", C_OUTPUT)
    o3 = d.box(66, 0, 31, 9, "review tool\na verdict column to fill in", C_OUTPUT)
    d.arrow(n3, n4)
    d.arrow(n3, o2)
    d.arrow(n3, o3)
    return d


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    fig, ax = base.figure(height=4.4)
    diagram = draw(ax)
    fig.subplots_adjust(left=0.0, right=1.0, top=1.0, bottom=0.0)

    over = diagram.overflows(fig)
    for text in over:
        print(f"label overflows its box: {text!r}", file=sys.stderr)

    base.save(fig, base.out_path(args, "pipeline.png"), verbose=True)
    # A non-zero exit rather than a warning nobody reads: the figure is wrong,
    # and a build that produces a wrong figure should say so out loud.
    return 1 if over else 0


if __name__ == "__main__":
    raise SystemExit(main())
