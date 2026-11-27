# -*- coding: utf-8 -*-
"""What every figure in the package shares: where it reads, how it looks, how it is saved.

Two rules, and this module exists to make both of them hold without each figure
having to remember them.

**A figure reads numbers, it does not recompute them.**  Every figure here is
drawn from the ``<name>_stats.json`` written by the corresponding module in
:mod:`analysis`.  None of them opens a source, loads the corpus or counts
anything.  The reason is not performance.  A figure that recomputes its own
numbers is a second implementation of the analysis, and a second implementation
drifts: the caption then says one thing, the table on the facing page says
another, and there is no way for a reader -- or for us -- to tell which of the
two is the study's answer.  Reading the stats file makes the figure and the
report incapable of disagreeing, because there is only one computation.

The one deliberate exception is :mod:`figures.pipeline`, which draws a diagram
of the code and has no numbers in it at all.

**A figure is byte-identical across runs.**  The same discipline as the
analyses (see :mod:`analysis.runner`): no wall-clock, no random state, and here
additionally no matplotlib version string baked into the file, because that
would make the image change when nothing about the study had.  :func:`save`
writes fixed PNG metadata to that end.  Two runs over the same build therefore
produce the same bytes, and ``git status`` after a re-run is the honest answer
to "did anything change".

Legibility
----------
These figures are printed at one column of a journal page and then read on
paper.  Everything here is sized for that: a default width matching the text
block, font sizes that survive the reduction, and -- for anything categorical
-- a hatch as well as a color, so that the distinction does not vanish for a
color-deficient reader or in a greyscale printing.  ``--check`` reports the
size at which each element will actually appear, which is the quickest way to
catch a label that has become unreadable after a layout change.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")  # no display, and the same backend everywhere
import matplotlib.pyplot as plt

from analysis.paths import CODE_ROOT, Paths

#: Where the manuscript looks for its images.  Beside the ``.tex``, not under
#: the build root: a figure is part of the paper, and a reader who has the
#: repository but has not run the pipeline should still see them.
#: The LIVE manuscript's figures.  ``paper/`` is the frozen reference and must
#: never be written to; a default pointing there would let a run without
#: ``--img`` drop ten EPS files beside its PNGs.
DEFAULT_IMG_DIR = os.path.normpath(os.path.join(CODE_ROOT, "..", "paper2", "img"))

#: Width of the Interact text block in inches.  Figures are drawn at this width
#: and included at ``\textwidth``, so what is drawn is what is printed and no
#: font is silently scaled down by LaTeX.  ``\the\textwidth`` in the built
#: manuscript is 408 pt = 34 pc = 5.67 in; at 6.9 in every figure would print
#: at 0.82 of its drawn size.
TEXT_WIDTH_IN = 408 / 72

#: Resolution, for the raster fallback only.  Vector output has no dpi.
DPI = 200

#: The output format.  **EPS, because it is what the journal asks for**: Taylor
#: & Francis name "EPS, PS, JPEG, TIFF" as their preferred formats and want
#: 1200 dpi for line art.  Vector satisfies that absolutely rather than
#: approximately -- there is no dpi to fall short of -- and EPS is the only
#: vector format on their list.  PNG at 200 dpi would meet neither the format
#: list nor the resolution bar.
#:
#: **Two consequences, both load-bearing.**  The PostScript backend writes a
#: ``%%CreationDate`` and would otherwise make every redraw differ, defeating
#: ``make_all --check``; :func:`save` strips that one line.  And PostScript
#: **cannot express transparency** -- it renders a partially transparent
#: artist opaque, silently, so an ``alpha`` of 0.07 becomes invisible rather
#: than faint.  No figure in this package may use ``alpha``; where a wash is
#: wanted, give the solid color it would composite to over white.
#:
#: This rule binds **this package only**.  ``paper2/figsrc/render_map.py`` is
#: outside it, writes PNG, and uses ``alpha`` deliberately: the map's value is
#: in overlapping markers, and flattening them would destroy the figure.  Do
#: not "make the map consistent" by converting it to EPS.
FORMAT = "eps"

# ---------------------------------------------------------------- palette
#
# Chosen from Paul Tol's color-blind-safe qualitative set.  Categorical
# distinctions are additionally carried by a hatch, never by hue alone.

BLUE = "#4477AA"
CYAN = "#66CCEE"
GREEN = "#228833"
YELLOW = "#CCBB44"
RED = "#EE6677"
PURPLE = "#AA3377"
GRAY = "#BBBBBB"
#: Tol's pale blue, for a weaker form of the BLUE statement (presence at
#: the camp without a death).
PALE_BLUE = "#BBCCEE"
DARK = "#333333"

#: The one place a source's printed name is written.  Figures label axes with
#: these rather than with the bare identifiers, which are for filenames.
SOURCE_LABELS: Dict[str, str] = {
    "jms": "Jasenovac Memorial Site list",
    "mg64": "1964 register",
    "miletic": "Mileti\u0107, Dokumenta I--III",
    "romano": "Romano, Jevreji Jugoslavije",
    "cendo": "CENDO / \u0160vob register",
    "pizzuti": "Pizzuti, foreign Jews in Italy",
    "auschwitz": "Auschwitz death certificates",
    "hbl": "Hrvatski biografski leksikon",
    "zbl": "\u017didovski biografski leksikon",
    "znaci": "znaci.org nominal rosters",
    "tulekovic": "Tulekovi\u0107, Knjiga iz ti\u0161ine",
    "lukic": "Luki\u0107, Rat i djeca Kozare",
    "dizdarevic": "Dizdarevi\u0107, NOR Dervente",
    "baic": "Kotar Vrginmost u NO borbi",
    "miljkovic": "Miljkovi\u0107, Cazinska krajina",
}

#: Shorter labels, for axes where the full title does not fit.
SOURCE_SHORT: Dict[str, str] = {
    "jms": "Jasenovac list",
    "mg64": "1964 register",
    "miletic": "Mileti\u0107",
    "romano": "Romano",
    "cendo": "CENDO",
    "pizzuti": "Pizzuti",
    "auschwitz": "Auschwitz",
    "hbl": "HBL",
    "zbl": "\u017dBL",
    "znaci": "znaci.org",
    "tulekovic": "Tulekovi\u0107",
    "lukic": "Luki\u0107",
    "dizdarevic": "Dizdarevi\u0107",
    "baic": "Vrginmost",
    "miljkovic": "Miljkovi\u0107",
}


def apply_style():
    """Set the rc parameters every figure in the package is drawn under.

    Called by :func:`figure` rather than at import time, so that importing a
    figure module does not silently reconfigure matplotlib for whatever else
    the process is doing.
    """
    plt.rcParams.update({
        "font.family": "DejaVu Sans",   # ships with matplotlib, so identical
        "font.size": 9,                 #   output on any machine
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": DARK,
        "axes.labelcolor": DARK,
        "text.color": DARK,
        "xtick.color": DARK,
        "ytick.color": DARK,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "hatch.linewidth": 0.6,
        # TrueType (Type 42) rather than Type 3 glyphs, so that the text in a
        # figure can be searched, copied and read aloud: extracted from the
        # Type 3 output, "register" came back as "regi4ter"
        "ps.fonttype": 42,
        "pdf.fonttype": 42,
    })


def figure(width: float = TEXT_WIDTH_IN, height: float = 4.0, **kwargs):
    """A styled figure and axes of the given size in inches."""
    apply_style()
    return plt.subplots(figsize=(width, height), **kwargs)


def thousands(ax, axis: str = "y"):
    """Group thousands with commas on the named axis.

    Every count in this study is in the tens or hundreds of thousands, and an
    unseparated ``657101`` on an axis is a number a reader has to stop and
    parse.
    """
    fmt = matplotlib.ticker.FuncFormatter(lambda v, _pos: f"{int(v):,}")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def fits(fig, ax, text_artist, rect, margin: float = 0.985) -> bool:
    """Whether a text artist stays inside a rectangle given in data coordinates.

    Both are converted to display pixels, because that -- not data units -- is
    what decides whether the label runs over the edge of its box.  A font size
    is absolute and a box width is not, so the answer changes with the figure
    size and cannot be reasoned about from the source.

    This exists because the first draft of the pipeline diagram had six labels
    overflowing their boxes and the collisions were only visible by opening the
    file.  Measuring is quicker than looking, and unlike looking it does not
    stop happening once the figure is finished.
    """
    fig.canvas.draw()
    bbox = text_artist.get_window_extent(fig.canvas.get_renderer())
    x, y, w, h = rect
    corners = ax.transData.transform([(x, y), (x + w, y + h)])
    box_w = abs(corners[1][0] - corners[0][0]) * margin
    box_h = abs(corners[1][1] - corners[0][1]) * margin
    return bbox.width <= box_w and bbox.height <= box_h


def save(fig, path: str, verbose: bool = False) -> str:
    """Write a figure deterministically, in :data:`FORMAT`, and return the path.

    The caller names a ``.png``; the extension is swapped here so that the
    output format is one decision in one place rather than ten.

    Reproducibility is the point of pinning what follows.  For a raster format
    ``metadata`` is pinned, because matplotlib otherwise stamps its own version
    string in and the file then changes when the library is upgraded and
    nothing about the study has.  For PostScript there is no ``metadata``
    argument and the backend writes a ``%%CreationDate`` unconditionally, so
    that single line is removed after the write.  Both roads end at the same
    place: two runs over one build produce byte-identical files, which is what
    ``make_all --check`` asserts.
    """
    path = os.path.splitext(path)[0] + "." + FORMAT
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if FORMAT in ("eps", "ps"):
        fig.savefig(path, bbox_inches="tight")
        with open(path, "rb") as handle:
            body = handle.read()
        stripped = re.sub(rb"%%CreationDate:[^\n]*\n", b"", body, count=1)
        if stripped != body:
            with open(path, "wb") as handle:
                handle.write(stripped)
    else:
        fig.savefig(path, dpi=DPI, bbox_inches="tight",
                    metadata={"Software": None, "Creation Time": None})
    _write_sidecar(fig, path, verbose)
    plt.close(fig)
    if verbose:
        print(f"wrote {path}")
    return path


def printed_texts(fig) -> List[str]:
    """Every text the figure prints that a reader would read as a claim.

    Annotations, bar labels, legend entries, titles and axis labels -- every
    visible :class:`matplotlib.text.Text` except the tick labels and the axis
    offset text, whose numerals are a scale, not a statement about the data.
    """
    import matplotlib.text as mtext
    scale = set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            scale.update(id(t) for t in axis.get_ticklabels(which="both"))
            scale.add(id(axis.get_offset_text()))
    out = []
    for text in fig.findobj(mtext.Text):
        if id(text) in scale or not text.get_visible():
            continue
        value = text.get_text()
        if value.strip():
            out.append(value)
    return out


def _write_sidecar(fig, image_path: str, verbose: bool) -> None:
    """``<build>/reports/figures/<figure>.json``: what the figure printed.

    Without it no gate sees a numeral inside a figure, which can then show
    fifteen analyses under prose that says sixteen.  ``checknums.py`` reads these files and checks every numeral
    in them against the build, as it does the prose.  Written beside the build,
    not beside the image, so that nothing extra lands in the paper's folder.
    """
    name = os.path.splitext(os.path.basename(image_path))[0]
    out_dir = os.path.join(Paths(None).root, "reports", "figures")
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, name + ".json")
    with open(target, "w", encoding="utf-8") as fh:
        json.dump({"figure": name, "image": os.path.basename(image_path),
                   "texts": printed_texts(fig)}, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    if verbose:
        print(f"wrote {target}")


# ------------------------------------------------------------------ stats

def load_stats(paths: Paths, name: str) -> Dict[str, Any]:
    """Read ``<build>/analysis/<name>_stats.json``.

    A missing file is not a traceback but an instruction: the analysis that
    produces it is named, because the usual cause is a figure being drawn
    against a build where that analysis has not been run yet.
    """
    path = os.path.join(paths.analysis, f"{name}_stats.json")
    if not os.path.exists(path):
        raise SystemExit(
            f"no stats at {path}\n"
            f"Produce them with:  python3 -m analysis.{name}")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# The check that the stats files share a code digest is in
# :mod:`figures.make_all`, over the stats files each figure declares it reads;
# that is the place to extend it.


# -------------------------------------------------------------- arguments

def parser(description: str) -> argparse.ArgumentParser:
    """The arguments every figure module accepts.

    Deliberately the same three as :func:`analysis.runner.parser` where they
    mean the same thing, so that ``--build`` does not have to be looked up
    twice in one package.
    """
    first_line = (description or "").strip().splitlines()[0] if description else ""
    ap = argparse.ArgumentParser(
        description=first_line, epilog=description,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root holding the analysis outputs "
                         "(default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--img", default=DEFAULT_IMG_DIR, metavar="DIR",
                    help=f"Where to write the image (default {DEFAULT_IMG_DIR}).")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="Name each file written.")
    return ap


def context(args: argparse.Namespace):
    """``(paths, img_dir)`` from parsed arguments."""
    return Paths(getattr(args, "build", None)), getattr(args, "img", DEFAULT_IMG_DIR)


def out_path(args: argparse.Namespace, filename: str) -> str:
    """Full path for one output image."""
    return os.path.join(getattr(args, "img", DEFAULT_IMG_DIR), filename)
