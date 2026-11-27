# -*- coding: utf-8 -*-
"""The common shell of an analysis: arguments, provenance, and the two outputs.

Every script in this package does the same four things -- parse a small set of
arguments, load what it needs, compute, and write ``<name>_stats.json`` beside
``<name>_report.txt``.  In the earlier code each script did all four for
itself.  The consequences were the ordinary ones: three different spellings of
``--build``, two scripts that wrote their JSON without ``ensure_ascii=False``
and so filled it with escapes, one that wrote its report to standard output
only, and no two that agreed on how to say that a quantity could not be
computed.

This module is that shell, written once.

What a script gets
------------------
:func:`parser` gives the common arguments; a script adds its own to the object
it gets back.  :class:`Run` gives the build paths, a lazily-loaded
:class:`analysis.corpus.Corpus`, a ``stats`` dictionary to fill in, and a
:class:`Report` to write the human-readable side into.  :meth:`Run.write` emits
both files.

Determinism
-----------
The payload contains no wall-clock time and no random state, so two runs over
the same build produce byte-identical files and a diff between two runs shows
only what actually changed.  What identifies the run instead is
:func:`code_digest`: a SHA-256 over the source of the three code packages.  Two
outputs carrying the same digest and the same build root were produced by the
same code from the same data, which is the question a reader of a diff is
actually asking, and unlike a timestamp it cannot be true and useless at the
same time.

Saying "could not be computed"
------------------------------
:func:`pct` returns ``None`` rather than ``0.0`` when the denominator is zero,
and :func:`Report.kv` prints ``None`` as ``n/a``.  The distinction between
"none of them" and "no basis on which to say" is load-bearing throughout this
study, and it is the kind of thing that gets lost in a summary table unless the
summary table is incapable of losing it.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import sys
from typing import Any, Dict, List, Optional, Sequence

from linkkit import emit

from analysis import corpus as corpus_module
from analysis.paths import CODE_ROOT, Paths

#: The packages whose source is hashed into every output's provenance.  These
#: are exactly the packages that can change a number: the shared linkage
#: library, the loaders, and the analyses themselves.  ``acquire`` is not among
#: them -- it changes the *data*, and the data is identified by the build root.
CODE_PACKAGES = ("analysis", "linkkit", "sources")

#: Individual files outside those packages that an analysis nevertheless
#: imports, and which therefore can change a number.
#:
#: ``analysis.spot_audit`` reads the volume table in ``acquire/books.py`` to
#: turn a record's declared page reference into a page of a particular PDF; get
#: that table wrong and the audit reports confirmations it did not make.  The
#: rest of ``acquire`` really is out of scope -- it downloads and parses, and
#: what it produces is identified by the build root -- so hashing the whole
#: package would tie every published output to the revision history of a
#: download script, which is the opposite kind of wrong: a digest that changes
#: for reasons a reader cannot connect to a number teaches people to ignore it.
CODE_FILES = ("acquire/books.py",)


@functools.lru_cache(maxsize=None)
def code_digest(packages: Sequence[str] = CODE_PACKAGES,
                extra_files: Sequence[str] = CODE_FILES) -> str:
    """SHA-256 over the source of the given packages.

    Files are visited in sorted order and both the path and the bytes go into
    the hash, so renaming a module changes the digest even if its contents do
    not.  Cached, because ``sensitivity`` asks for it once per variant.

    Every file is hashed, not only the ``.py`` ones, and that is the point
    rather than an incidental generosity.  An earlier version hashed ``*.py``
    alone, at a time when ``linkkit`` shipped three reviewed JSON lookup
    tables; editing one of those changed results while leaving the digest
    identical, which is precisely the failure the digest exists to make
    impossible.  Those particular tables have since been removed -- they
    belonged to a module nothing imported, and the note in
    :mod:`sources.mg64` records why a second unused definition of anything is
    not kept -- so the package currently has no non-``.py`` file that decides
    a number.  The rule stays as it is anyway, because the next such file will
    arrive without announcing itself, and a digest that is right only while
    somebody remembers to widen it is not a guarantee.  If a package ever
    acquires a build artifact that is genuinely not source, exclude it here by
    name and say why; do not reinstate an extension filter.

    ``__pycache__`` is skipped because ``.pyc`` files are compiler output whose
    bytes vary with the interpreter rather than with this package.  It is
    skipped by testing the directory path and not by pruning ``os.walk``'s
    subdirectory list: ``sorted(os.walk(...))`` exhausts the walk before the
    loop body ever runs, so pruning the list in the body would have no effect.

    ``extra_files`` covers the named files outside those packages that an
    analysis imports anyway; see :data:`CODE_FILES` for why there is one.
    """
    sha = hashlib.sha256()
    paths: List[str] = []
    for package in sorted(packages):
        root = os.path.join(CODE_ROOT, package)
        for directory, _subdirs, files in sorted(os.walk(root)):
            if "__pycache__" in directory.split(os.sep):
                continue
            paths.extend(os.path.join(directory, name) for name in sorted(files))
    paths.extend(os.path.join(CODE_ROOT, f) for f in sorted(extra_files))
    for path in paths:
        sha.update(os.path.relpath(path, CODE_ROOT).encode("utf-8"))
        with open(path, "rb") as fh:
            sha.update(fh.read())
    return sha.hexdigest()


def pct(part: Optional[float], whole: Optional[float],
        digits: int = 1) -> Optional[float]:
    """``part`` as a percentage of ``whole``, or ``None`` if there is no basis.

    A zero denominator is not zero percent, it is a question that was not
    asked.  Returning ``None`` here is what puts ``null`` in the JSON and
    ``n/a`` in the report instead of a figure a reader would quote.

    Two things this function deliberately does not do
    -------------------------------------------------
    **It does not check that ``part`` is at most ``whole``.**  Nothing stops a
    caller passing a part larger than its whole, and the result would be a
    percentage above 100 printed without complaint.  That is left unguarded
    because the guard would be untestable dead code: sweeping every ``*_pct``
    and ``*_percent`` value in every stats file the package publishes turns up
    no figure above 100, so the invariant holds by inspection of the output
    rather than by an assertion that has never fired.  It would also be the
    wrong assertion.  A cross-reference linkage keeps every counterpart rather
    than the best one, so a count of pairs can legitimately exceed the number
    of left records it is expressed against, and a blanket check would forbid
    a true statement.  What protects the reported numbers is the sweep, and it
    is worth re-running after any change that introduces a ratio.

    **It does not correct Python's round-half-to-even.**  ``round`` breaks an
    exact tie toward the even digit rather than upward, so a true 61.25 would
    be reported as 61.2 and not 61.3.  This is left alone for two reasons.  An
    exact tie is very nearly unreachable, because ``100.0 * part / whole`` is a
    binary float and a decimal midpoint is generally not representable as one,
    so the branch is hardly ever taken.  And the alternative would be to impose
    a rounding convention of this module's own, moving published figures by a
    unit in the last place for no gain in accuracy.  The convention is named
    here so that a reader who reproduces a figure by hand and lands one digit
    away knows where to look.
    """
    if not whole or part is None:
        return None
    return round(100.0 * part / whole, digits)


def parser(description: str, epilog: Optional[str] = None) -> argparse.ArgumentParser:
    """An argument parser carrying the arguments every analysis accepts.

    ``description`` is normally ``__doc__``; only its first line is used for
    the one-line summary, with the whole docstring as the epilogue, so that
    ``--help`` shows the reasoning the module docstring contains rather than a
    sentence written twice.
    """
    first_line = (description or "").strip().splitlines()[0] if description else ""
    ap = argparse.ArgumentParser(
        description=first_line,
        epilog=epilog if epilog is not None else description,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root holding the acquired sources "
                         "(default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("-o", "--out", default=None, metavar="DIR",
                    help="Where to write the two outputs "
                         "(default: <build>/analysis).")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="Report progress on standard error.")
    return ap


class Report:
    """The human-readable half of an analysis output.

    Plain text on purpose.  These files are read next to the manuscript, in
    terminals and in diffs, by people who should not need a viewer; and a
    fixed-width layout makes a changed number visible in a diff at the column
    it changed in.
    """

    #: Column at which values are written in a ``label: value`` line.  Wide
    #: enough for the longest label in the package, so that every report in the
    #: directory lines up with every other.
    LABEL_WIDTH = 46

    def __init__(self, title: str):
        self.lines: List[str] = []
        self.heading(title, char="=")

    def heading(self, text: str, char: str = "-"):
        """A section title with a rule under it."""
        if self.lines:
            self.lines.append("")
        self.lines.append(text)
        self.lines.append(char * max(len(text), 8))

    def line(self, text: str = ""):
        self.lines.append(text)

    def blank(self):
        self.lines.append("")

    def kv(self, label: str, value: Any, note: str = ""):
        """A ``label: value`` line, with ``None`` rendered as ``n/a``.

        ``note`` is appended in parentheses; it is where a unit, a denominator
        or a caveat goes, and it is separate from the label so that the label
        stays comparable across reports.
        """
        rendered = "n/a" if value is None else (
            f"{value:,}" if isinstance(value, int) and not isinstance(value, bool)
            else str(value))
        text = f"{label + ':':<{self.LABEL_WIDTH}} {rendered}"
        if note:
            text += f"   ({note})"
        self.lines.append(text)

    def table(self, headers: Sequence[str], rows: Sequence[Sequence[Any]]):
        """A column-aligned table.  Empty input writes an explicit '(none)'."""
        if not rows:
            self.lines.append("(none)")
            return
        cells = [[("n/a" if c is None else
                   f"{c:,}" if isinstance(c, int) and not isinstance(c, bool)
                   else str(c)) for c in row] for row in rows]
        widths = [len(str(h)) for h in headers]
        for row in cells:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], len(cell))
        # numeric columns right-align, text columns left-align: a column of
        # counts is meant to be scanned vertically
        numeric = [all(not isinstance(row[i], str) for row in rows)
                   for i in range(len(headers))]
        def render(values):
            # rstrip: a left-aligned final column would otherwise pad every
            # row out to the column width, and trailing whitespace shows up as
            # noise in the diffs these reports are meant to be read through.
            return "  ".join(
                v.rjust(widths[i]) if numeric[i] else v.ljust(widths[i])
                for i, v in enumerate(values)).rstrip()
        self.lines.append(render([str(h) for h in headers]))
        self.lines.append("  ".join("-" * w for w in widths))
        for row in cells:
            self.lines.append(render(row))

    def paragraph(self, text: str, width: int = 78):
        """A wrapped block of prose, for the caveats that belong in a report."""
        import textwrap
        for chunk in text.strip().split("\n\n"):
            self.lines.append("")
            self.lines.extend(textwrap.wrap(" ".join(chunk.split()), width=width))

    def text(self) -> str:
        return "\n".join(self.lines).rstrip("\n") + "\n"


def _orientation() -> str:
    from analysis import link_all
    return link_all.orientation()


def check_orientation_of_build(paths) -> None:
    """Stop if the build was linked in the other orientation than this process.

    Read from ``link_all``'s own provenance.  A build from before 2026-09-29
    records none and is taken as published, which is what every such build is.
    """
    path = os.path.join(paths.analysis, "link_all_stats.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            recorded = (json.load(fh).get("_provenance") or {}).get("orientation") or "published"
    except (OSError, ValueError):
        return
    current = _orientation()
    if recorded != current:
        raise SystemExit(
            f"the build at {paths.root} was linked in the {recorded} orientation, "
            f"and this run reads in the {current} one: set JRL_ORIENTATION={recorded} "
            f"to read it, or re-run analysis.link_all")


class Run:
    """One analysis run: where it reads, what it found, where it writes.

    Typical use::

        def main(argv=None):
            args = runner.parser(__doc__).parse_args(argv)
            run = Run("aggregate", args)
            ...
            run.stats["pairs"] = len(pairs)
            run.report.kv("linked pairs", len(pairs))
            return run.write()

    ``write`` returns a process exit code so that ``main`` can simply return
    it; an analysis that finds a condition the caller must know about (a parse
    that did not reproduce, a check that failed) sets :attr:`failed`.
    """

    def __init__(self, name: str, args: argparse.Namespace,
                 title: Optional[str] = None):
        self.name = name
        self.args = args
        self.verbose = bool(getattr(args, "verbose", False))
        self.paths = Paths(getattr(args, "build", None))
        self.corpus = corpus_module.Corpus(self.paths, verbose=self.verbose)
        if name != "link_all":      # link_all is what sets a build's orientation
            check_orientation_of_build(self.paths)
        self.out_dir = getattr(args, "out", None)
        #: The payload.  Everything the paper cites must end up in here.
        self.stats: Dict[str, Any] = {}
        self.report = Report(title or f"{name}: {_summary(name)}")
        #: Set by an analysis that has found something the caller must act on.
        self.failed = False

    # -- progress ----------------------------------------------------------

    def log(self, message: str):
        """Progress to standard error, so that stdout stays free for results."""
        if self.verbose:
            print(message, file=sys.stderr)

    # -- output ------------------------------------------------------------

    def path(self, suffix: str) -> str:
        """Output path for this run, honoring ``--out``."""
        filename = f"{self.name}_{suffix}"
        if self.out_dir:
            emit.ensure_dir(self.out_dir)
            return os.path.join(self.out_dir, filename)
        return self.paths.out(filename)

    def provenance(self) -> Dict[str, Any]:
        """What produced this file, without saying when.

        See the module docstring on why there is no timestamp.  ``sources``
        records the size of every dataset the run actually opened, which is the
        cheapest possible guard against a result computed from a partial build
        being read as a result computed from the whole of one.
        ``source_fingerprints`` is the stronger guard: a hash of the records
        themselves, because the code digest cannot see a change in the data
        the code was given (:meth:`analysis.corpus.Corpus.fingerprints`).

        ``code_packages`` and ``code_files`` together are the *complete* input
        list of :func:`code_digest`, and they are both recorded for one
        reason: a reader holding this file and a copy of the repository must
        be able to recompute the digest beside them and get the same value.
        Only the packages used to be recorded, which made the digest an
        assertion rather than something checkable -- ``acquire/books.py`` is
        hashed as well, and nothing in the file said so.
        """
        return {
            "script": f"analysis.{self.name}",
            "build_root": self.paths.root,
            "code_digest": code_digest(),
            "code_packages": list(CODE_PACKAGES),
            "code_files": list(CODE_FILES),
            "python": f"{sys.version_info.major}.{sys.version_info.minor}",
            # which way round the cross-reference linkages were read (see
            # analysis.link_all.orientation); the digest cannot see it
            "orientation": _orientation(),
            "sources": self.corpus.counts(),
            "source_fingerprints": self.corpus.fingerprints(),
        }

    def write(self) -> int:
        """Write both outputs.  Returns the process exit code."""
        payload = dict(self.stats)
        payload["_provenance"] = self.provenance()
        stats_path = self.path("stats.json")
        emit.write_json(stats_path, payload)

        self.report.blank()
        self.report.heading("provenance", char="-")
        self.report.kv("build root", self.paths.root)
        self.report.kv("code digest", code_digest()[:16] + "\u2026")
        self.report.paragraph(
            "This report carries no timestamp by design: two runs over the "
            "same build with the same code produce byte-identical output, so "
            "a diff between two runs shows only what changed. The code digest "
            "above identifies the code that produced these numbers.")
        report_path = self.path("report.txt")
        emit.ensure_dir(os.path.dirname(os.path.abspath(report_path)))
        with open(report_path, "w", encoding="utf-8") as fh:
            fh.write(self.report.text())

        print(f"wrote {stats_path}")
        print(f"wrote {report_path}")
        return 1 if self.failed else 0


def _summary(name: str) -> str:
    """One line describing an analysis, for the top of its report.

    Kept here rather than passed in by each script so that the report titles
    read as one set of documents rather than as fifteen separate ones.
    """
    return {
        "link_all": "linkage between every configured pair of sources",
        "aggregate": "corpus-wide counts and the agreement/disagreement split",
        "adjudicate": "case-by-case labeling of the disagreements",
        "verifiability": "how much of the linkage can be checked at all",
        "triangulate": "whether the cross-reference sources agree with each other",
        "sensitivity": "the linkage under single-setting variations",
        "declared_provenance": "the links the list itself asserts, and how many are found",
        "fs_crossref": "probabilistic re-run and its overlap with the deterministic one",
        "combat_deaths": "manner-of-death evidence, which is orthogonal to place",
        "match_provenance": "which links depend on a rewrite or an alternative reading",
        "age_heaping": "terminal-digit preference in the reported birth years",
        "dq_audit": "defects surviving the parse, and whether they touch a link",
        "validate_parse": "whether every parsed field is traceable to its source line",
        "spot_audit": "a deterministic sample rendered back to the page images",
        "inventory_table": "sources, sizes and coverage",
    }.get(name, "analysis")
