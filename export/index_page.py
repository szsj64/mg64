# -*- coding: utf-8 -*-
"""One page over a folder of exports, saying what is in it and where it came from.

    python3 -m export.index_page -d release/ -v

Everything else in this package writes an artifact.  This writes the page that
opens them, and it exists for a failure the artifacts cannot report themselves.

The failure
-----------
These files travel.  A workbook is emailed, a folder of pages is zipped and
handed over, a reviewer keeps ``pairs/`` from one run and re-exports ``people/``
three weeks later after a bug was fixed.  The result is a folder in which some
files answer to one version of the code and some to another, and **nothing about
it says so**.  The pages have the same furniture, the workbooks have the same
columns, the counts are all plausible; the only thing wrong with the folder is
that its parts disagree, which is precisely the thing no one will notice.

So the first row of this page is not a file.  It is the answer to *was this
folder written by one build or by several*, and where the answer is "several"
the page says so at the top, in the largest thing on it, before anything else is
read.  The rest is the same question broken down: one row per file, carrying the
code digest and the date its writer stamped on it.

Where the provenance comes from
-------------------------------
Three places, and the page distinguishes them, because a provenance column that
quietly mixes what was recorded with what was inferred is worth less than none:

``exports.json``   what the exporter wrote down as it wrote the file.  See
                   :mod:`export.manifest`.  This is the good case: the digest
                   is the one that was current *at the moment of writing*.
``_provenance``    the block :mod:`analysis.runner` puts in every
                   ``*_stats.json``.  Equally good, and it is why the analysis
                   reports can sit on this page beside the exports.
the file system    for everything else -- a figure, a PDF, a report -- there is
                   only the modification time, and no digest at all.  Those
                   cells are printed in the quiet color and the legend says
                   what they are.  A dash means *not recorded*; it never means
                   *matches the others*.

What it deliberately does not do
--------------------------------
**It does not copy anything.**  It indexes the folder it is given, exactly as
it finds it.  An index that gathered files in would be able to make an
incomplete folder look complete, which is the one thing this page must not do.
Assembling a folder to send is two lines of ``cp`` and belongs to whoever is
sending it; the README shows them.

**It does not check the files.**  No hashing, no opening the workbooks, no
counting the rows again.  It reports what the writers recorded.  A row count
here that disagrees with the file is a bug in the writer, and the honest way to
surface it is to print what was recorded rather than to silently correct it.

**It reaches nothing outside the folder.**  Relative links only, no stylesheet,
no font, no script from anywhere: it is opened with ``file://`` from a directory
that may have been copied to a machine with no network, which is how a folder of
this kind is actually read, and it is tested that way.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import html
import json
import os
from typing import Dict, List, Optional, Sequence, Tuple

from export import htmlkit, manifest

#: What this writes.  ``index.html`` because that is the name a browser opens
#: when it is pointed at a directory, and a reader who double-clicks the folder
#: rather than the file should still land here.
FILENAME = "index.html"

#: Directories never walked into.  ``scans`` holds the page viewers, which are
#: the interior of the pages that link to them -- some builds have thousands --
#: and listing them would bury the artifacts under their own furniture.
SKIP_DIRS = frozenset({"scans", "__pycache__", ".git"})

#: Files never listed: the bookkeeping.  This page is left out too, but only the
#: one at the root being indexed -- ``index.html`` deeper down is somebody's
#: artifact and not this.  :mod:`export.person_browser` writes its contents page
#: under exactly that name, for the same reason this module does, and a folder
#: holding both must show one and overwrite neither.
SKIP_FILES = frozenset({manifest.FILENAME, "manifest.json", ".DS_Store"})

#: What a file is, for the files no exporter recorded, matched on the end of the
#: name and tried in order.  These are the things a reader copies in beside the
#: exports: the figures the paper prints, the analyses behind them, the
#: manuscript itself.
BY_SUFFIX: Tuple[Tuple[str, str, str], ...] = (
    ("_stats.json", "analysis figures",
     "Every number this analysis states, keyed, as the paper's checker reads "
     "them."),
    ("_report.txt", "analysis report",
     "One analysis written out as text, with its workings."),
    (".png", "figure", "A figure, as the manuscript prints it."),
    (".pdf", "document", "A PDF."),
    (".tex", "LaTeX", "Manuscript source."),
    (".bib", "bibliography", "The references, as BibTeX."),
    (".sql", "SQL", "Data definition or load instructions; no names in it."),
    (".csv", "table", "A table, comma-separated."),
    (".jsonl", "records", "One JSON record per line."),
    (".json", "data", "Data, as JSON."),
    (".xlsx", "workbook", "A spreadsheet."),
    (".html", "page", "A page; open it in any browser."),
    (".txt", "text", "Plain text."),
)


@dataclasses.dataclass(frozen=True)
class Item:
    """One line of the index: a file, and everything known about it."""

    #: Relative to the indexed folder, with forward slashes, so that it is both
    #: the label and the link and the two cannot disagree.
    path: str
    kind: str
    title: str
    note: str
    rows: Optional[int]
    #: Sixteen characters, or "" where nothing recorded one.
    digest: str
    #: ISO date and time, or "" -- see :attr:`recorded`.
    written: str
    #: Whether the two above were stamped by the writer.  False means they were
    #: read off the file system afterward, which is a weaker statement and is
    #: shown as one.
    recorded: bool
    #: In bytes.  ``None`` for a file named in a manifest that is not there.
    size: Optional[int]
    #: How many further files this one is the front door to, and which are
    #: therefore not listed separately.  Zero for everything but an artifact
    #: made of many files -- see :func:`collect`.
    inside: int = 0
    #: What those files come to, in bytes, so that the folder's own totals stay
    #: true even though its parts are not all named.
    inside_bytes: int = 0

    @property
    def missing(self) -> bool:
        """Recorded as written, and not in the folder now."""
        return self.size is None


#: Files worth naming exactly, tried before :data:`BY_SUFFIX`.  Kept very
#: short: guessing at a file's meaning from its name is a thing to do once, for
#: the one file this repository certainly produces and cannot describe any other
#: way, and not a convention to build on.
BY_NAME: Dict[str, Tuple[str, str]] = {
    "main.pdf": ("manuscript",
                 "The paper itself, built from paper/main.tex."),
}


def _describe(name: str) -> Tuple[str, str]:
    """What an unrecorded file is, from its name alone."""
    if name in BY_NAME:
        return BY_NAME[name]
    for suffix, kind, note in BY_SUFFIX:
        if name.endswith(suffix):
            return kind, note
    return "file", ""


def _stats_digest(path: str) -> str:
    """The digest an ``analysis`` stats file carries, or ``""``.

    Read out of the ``_provenance`` block :mod:`analysis.runner` writes into
    every one of them.  This is the same statement the exports make about
    themselves, made by a different writer, so it belongs in the same column --
    it is what lets a mixed folder be caught when the mixture is between an
    analysis and an export rather than between two exports.
    """
    try:
        with open(path, encoding="utf8") as handle:
            block = json.load(handle).get("_provenance") or {}
    except (OSError, ValueError, AttributeError):
        return ""
    digest = block.get("code_digest") if isinstance(block, dict) else ""
    return str(digest)[:manifest.DIGEST_CHARS] if digest else ""


def _now() -> str:
    """Now, UTC, to the second -- when the index itself was taken."""
    return datetime.datetime.now(datetime.timezone.utc).replace(
        microsecond=0).isoformat()


def _mtime(path: str) -> str:
    """When the file system says the file was last written, in UTC."""
    stamp = datetime.datetime.fromtimestamp(
        os.path.getmtime(path), datetime.timezone.utc)
    return stamp.replace(microsecond=0).isoformat()


def collect(root: str) -> List[Item]:
    """Every file under ``root`` worth naming, in the order a reader walks it.

    Depth-first through the folder, directories in name order, and within a
    directory the files its ``exports.json`` recorded first, in the order they
    were recorded -- a linkage's pages in the order the linkages run, not in the
    order the letters of their names fall.  Anything else in the directory
    follows, sorted.  A file the manifest names but that is no longer there gets
    a row too, at the end, because a folder that lost a file on the way is
    exactly what this page is for.

    One directory in a build is not a list of artifacts but a single artifact
    made of many files: the person browser is eight hundred and eighty pages
    behind one front door.  A directory whose manifest names an ``index.html``
    is taken to be that, and only what it recorded is listed; the rest is
    counted on the front door's row.  Eight hundred rows named by stretches of a
    comparison key would bury the six things an index is for, and none of them
    is a file anyone would open on purpose.
    """
    items: List[Item] = []
    root = os.path.abspath(root)
    for here, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        present = {name for name in files if name not in SKIP_FILES}
        if here == root:
            present.discard(FILENAME)
        recorded = manifest.read(here)
        prefix = os.path.relpath(here, root).replace(os.sep, "/")
        prefix = "" if prefix == "." else prefix + "/"
        behind_a_door = (here != root
                         and FILENAME in {entry.file for entry in recorded})

        # Every recorded file is settled before anything is hidden behind the
        # front door, or a second recorded artifact in the same directory would
        # be counted as interior and then reported as missing.
        for entry in recorded:
            full = os.path.join(here, entry.file)
            there = entry.file in present
            present.discard(entry.file)
            items.append(Item(
                path=prefix + entry.file, kind=entry.kind, title=entry.title,
                note=entry.note, rows=entry.rows, digest=entry.digest,
                written=entry.written, recorded=True,
                size=os.path.getsize(full) if there else None))
        if behind_a_door and present:
            bytes_inside = sum(os.path.getsize(os.path.join(here, name))
                               for name in present)
            for index, item in enumerate(items):
                if item.path == prefix + FILENAME:
                    items[index] = dataclasses.replace(
                        item, inside=len(present), inside_bytes=bytes_inside)
            present.clear()

        for name in sorted(present):
            full = os.path.join(here, name)
            kind, note = _describe(name)
            items.append(Item(
                path=prefix + name, kind=kind, title=name, note=note,
                rows=None, digest=_stats_digest(full)
                if name.endswith("_stats.json") else "",
                written=_mtime(full), recorded=name.endswith("_stats.json"),
                size=os.path.getsize(full)))
    return items


def digests(items: Sequence[Item]) -> List[str]:
    """The distinct digests the folder carries, most files first.

    More than one is the finding this page exists to report.
    """
    counts: Dict[str, int] = {}
    for item in items:
        if item.digest:
            counts[item.digest] = counts.get(item.digest, 0) + 1
    return sorted(counts, key=lambda d: (-counts[d], d))


def _size(count: Optional[int]) -> str:
    if count is None:
        return ""
    if count < 1024:
        return f"{count} B"
    if count < 1024 * 1024:
        return f"{count / 1024:.0f} kB"
    if count < 1024 * 1024 * 1024:
        return f"{count / (1024 * 1024):.1f} MB"
    return f"{count / (1024 * 1024 * 1024):.2f} GB"


# --------------------------------------------------------------- the page

#: Added to the shared style.  The banner is the only thing on this page that
#: is allowed to shout, and it is deliberately not a color alone: a folder gets
#: read on a phone, printed, and forwarded as a screenshot, so the finding is
#: written in words inside the box as well.
EXTRA_STYLE = """
:root { --alarm: #b3261e; }
:root[data-theme="dark"] { --alarm: #ff8a80; }
@media (prefers-color-scheme: dark) { :root[data-theme="auto"] { --alarm: #ff8a80; } }
.warn { border: 2px solid var(--alarm); border-radius: 6px; padding: 12px 16px;
        margin: 16px 0; background: var(--panel); }
.warn h2 { margin: 0 0 6px; font-size: 17px; color: var(--alarm); }
.ok { border: 1px solid var(--rule); border-radius: 6px; padding: 12px 16px;
      margin: 16px 0; background: var(--panel); }
.ok h2 { margin: 0 0 6px; font-size: 17px; }
.quiet { color: var(--quiet); }
td.num { text-align: right; white-space: nowrap; }
td.when { white-space: nowrap; font-size: 12px; }
.guessed { color: var(--quiet); font-style: italic; }
.gone { color: var(--alarm); }
h2.dir { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
"""


def _row(item: Item) -> str:
    quiet = "" if item.recorded else ' class="guessed"'
    if item.missing:
        link = (f'<span class="tag gone">{html.escape(item.path)}</span>'
                f' <span class="gone">&mdash; recorded, but not in this '
                f'folder</span>')
    else:
        link = (f'<a class="open" href="{html.escape(item.path, quote=True)}">'
                f'{html.escape(item.path)}</a>')
    inside = (f' <span class="quiet">and {item.inside:,} further files it '
              f"opens, not listed here</span>" if item.inside else "")
    # Two columns cannot be sorted on what they show.  The file cell shows a
    # path and a description, and a reader sorting it means the path; the size
    # cell shows "1.6 MB" beside "27 kB", which as text puts the megabyte
    # first and as a number is not one at all.  Both say what to compare on.
    return (
        "<tr>"
        f'<td class="tag">{html.escape(item.kind)}</td>'
        f'<td data-sort="{html.escape(item.path, quote=True)}">{link}'
        f"<div>{html.escape(item.note)}{inside}</div></td>"
        f'<td class="num">{"" if item.rows is None else f"{item.rows:,}"}</td>'
        f'<td class="num" data-sort="{"" if item.size is None else item.size}">'
        f"{_size(item.size)}</td>"
        f'<td class="tag">{html.escape(item.digest) or "&mdash;"}</td>'
        f'<td class="when"{quiet}>'
        f'{html.escape(item.written).replace("T", " ").replace("+00:00", "")}'
        "</td></tr>")


def _table(items: Sequence[Item]) -> str:
    return (
        '<div class="scroll"><table class="rows"><thead><tr>'
        "<th>What it is</th><th>File</th><th>Rows</th><th>Size</th>"
        "<th>Build</th><th>Written (UTC)</th>"
        "</tr></thead><tbody>"
        + "".join(_row(item) for item in items)
        + "</tbody></table></div>")


def _verdict(items: Sequence[Item]) -> str:
    """The banner: one build, several, or nothing recorded at all."""
    found = digests(items)
    if not found:
        return (
            '<div class="warn"><h2>This folder records no build.</h2>'
            "<p>Not one file here says which version of the code wrote it, so "
            "nothing on this page can tell you whether its parts agree. That "
            "is what a folder assembled by hand looks like, and it is not by "
            "itself a fault &mdash; but no claim about consistency can be made "
            "from it.</p></div>")
    if len(found) == 1:
        return (
            f'<div class="ok"><h2>One build: <span class="tag">'
            f"{html.escape(found[0])}</span></h2>"
            f"<p>Every file here that records a build records the same one. "
            f"Files with a dash in the Build column record none; see the note "
            f"below the table.</p></div>")
    lines = []
    for digest in found:
        which = [item.path for item in items if item.digest == digest]
        shown = ", ".join(html.escape(name) for name in which[:6])
        if len(which) > 6:
            shown += f", and {len(which) - 6:,} more"
        lines.append(f'<li><span class="tag">{html.escape(digest)}</span> '
                     f"&mdash; {len(which):,} file"
                     f"{'' if len(which) == 1 else 's'}: {shown}</li>")
    return (
        f'<div class="warn"><h2>Mixed folder: {len(found)} different '
        f"builds.</h2>"
        f"<p>The files below were not all written by the same version of the "
        f"code. Counts taken from one of them need not agree with counts taken "
        f"from another, and nothing about the files themselves shows it. "
        f"Re-export the folder from a single build before quoting anything "
        f"from more than one file in it.</p><ul>{''.join(lines)}</ul></div>")


def render(items: Sequence[Item], title: str) -> str:
    """The whole page as a string."""
    groups: List[Tuple[str, List[Item]]] = []
    for item in items:
        where = item.path.rsplit("/", 1)[0] + "/" if "/" in item.path else ""
        if not groups or groups[-1][0] != where:
            groups.append((where, []))
        groups[-1][1].append(item)
    body = "".join(
        (f'<h2 class="dir">{html.escape(where)}</h2>' if where else "")
        + _table(group) for where, group in groups)
    # The totals cover the whole folder, including the files hidden behind a
    # front door: a reader checking a folder against what they were sent counts
    # what is on the disk, not what this page chose to give a row to.
    total = sum((item.size or 0) + item.inside_bytes for item in items)
    files = sum(1 + item.inside for item in items)
    return f"""<!doctype html>
<html lang="en" data-theme="auto">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(title)}</title>
<style>{htmlkit.STYLE}{htmlkit.NO_TOOLBAR}{EXTRA_STYLE}</style>
{htmlkit.head_script()}
{htmlkit.header_bar(html.escape(title), translated=False)}
<p class="quiet">{files:,} files, {_size(total)}. Indexed
{_now()[:10]}. Everything here opens from this folder; nothing on this
page asks the network for anything.</p>
{_verdict(items)}
{body}
<h2>How to read the last two columns</h2>
<p><strong>Build</strong> is the first {manifest.DIGEST_CHARS} characters of the
code digest &mdash; a hash of the analysis, linkage and source-reading code that
produced the file. It is the same string the paper and the README print, so a
figure quoted from the paper can be traced to the build that made it. A dash
means the file records no build: that is not a disagreement, it is an absence,
and nothing should be inferred from it either way.</p>
<p><strong>Written</strong> is what the writer stamped on the file. Where it is
shown <span class="guessed">in italics</span> nothing was stamped, and the date
is the file's own modification time, which is set by copying as well as by
writing and is therefore the weaker statement of the two.</p>
<p class="quiet">Row counts, sizes and notes are what each file's writer
recorded. Nothing here was re-counted, and nothing here was opened to check it.
Click a column heading to sort by it, again to reverse it, and a third time to
put the list back in the order the folder was walked in.</p>
<script>{htmlkit.BUSY}{htmlkit.SORTABLE}</script>
</html>
"""


def write(root: str, verbose: bool = False) -> str:
    """Index ``root`` and write the page into it.  Returns the path.

    The index is not recorded in the manifest.  It describes the folder, so a
    row for itself would be the page reporting on its own writing, and the next
    export into the folder would leave that row stale in a way that looks
    exactly like the mixed-build finding it exists to report.

    It refuses to write over an ``index.html`` that some exporter recorded as
    its own.  :mod:`export.person_browser` writes its contents page under that
    name, and ``-d people/`` is a plausible thing to type: the browser's front
    door would be replaced by a list of eight hundred files named by stretches
    of a comparison key, and the only sign of it would be that the browser had
    stopped working.
    """
    items = collect(root)
    taken = {entry.file for entry in manifest.read(root)}
    if FILENAME in taken:
        raise ValueError(
            f"{os.path.join(root, FILENAME)} is an exported artifact in its "
            f"own right; index the folder above it instead")
    title = f"{os.path.basename(os.path.abspath(root))} \u2014 what is in this folder"
    path = os.path.join(root, FILENAME)
    text = render(items, title)
    with open(path, "w", encoding="utf8") as handle:
        handle.write(text)
    if verbose:
        found = digests(items)
        hidden = sum(item.inside for item in items)
        print(f"wrote {path}: {len(items):,} rows over "
              f"{len(items) + hidden:,} files, "
              f"{len(found)} build{'' if len(found) == 1 else 's'}"
              + (": " + ", ".join(found) if found else ""))
        if len(found) > 1:
            print("WARNING: this folder was written by more than one build")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-d", "--dir", required=True, metavar="DIR",
                    help="The folder to index. The page is written into it, "
                         "as index.html, and covers that folder and everything "
                         "below it. Required and with no default: this indexes "
                         "whatever it is pointed at.")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.isdir(args.dir):
        print(f"no such directory: {args.dir}")
        return 1
    try:
        write(args.dir, verbose=args.verbose)
    except ValueError as refusal:
        # The one refusal there is: an index.html that belongs to an exporter.
        # Said plainly, because a traceback would read as a crash rather than
        # as the deliberate choice not to destroy somebody's front page.
        print(refusal)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
