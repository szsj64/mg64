# -*- coding: utf-8 -*-
"""The purge: remove what can be computed again, and nothing else.

    python3 -m pipeline.clean                 # say what would go, delete nothing
    python3 -m pipeline.clean --delete        # ... and ask before doing it
    python3 -m pipeline.clean --delete --yes  # ... without asking
    python3 -m pipeline.clean --delete --stage znaci.segment --stage znaci.persons

Why this exists
---------------
A full-scale test of the pipeline has to start from nothing, or it is not a test
of the pipeline -- it is a test of whatever happened to be lying around.  But
"nothing" cannot include the downloads.  Those are hours of somebody else's
bandwidth, they depend on other people's sites still being up and still serving
the same bytes, and part of the corpus is now only obtainable from an archive
snapshot.  Losing them is not a delay; on a bad day it is unrecoverable.

So the purge removes every **derived** artifact and no **downloaded** one, and
the whole of :mod:`pipeline.stages` exists to make that distinction a written
fact rather than a judgment made at deletion time.

The five rules this is built on
-------------------------------
1. **An allowlist, never a denylist.**  Nothing is deleted unless a stage in the
   map claims to have written it.  A denylist -- "delete the build except
   ``pdf/``" -- is wrong the first time somebody puts something in the build
   that neither list anticipated, and this build already contains such things:
   ``reports/numbermap.json`` and ``numbermap.md`` are written by the
   manuscript's number checker, which is not part of the released repository.
   They are in a directory two stages write into, and a purge of the *directory*
   would take them.  The map therefore names ``reports/corpus.json`` and
   ``reports/*.tables.json`` and so on, file by file, and the checker's files
   are not named by anything and so survive.

2. **Never ``rm -rf``, and never a recursive delete of the build root.**
   Deletion happens one file at a time, from a list that has already been
   printed.  Directories go only after they are empty.

3. **A symbolic link is never deleted and never followed.**  On the machine this
   was written for, ``jms/jms.json``, ``mg64/mg64.tsv`` and all six
   cross-reference inputs are links into other repositories -- between them,
   both principal lists and the entire cross-reference corpus.  They sit at
   paths the map calls derived, because that is what they are: the link stands
   in for a stage that was run somewhere else.  Deleting the link would leave
   the target alive and the build dead, and no re-download would bring it back.
   Following it would be worse.  "Following" includes going *through* one: a
   path with a link in any component below the build root (``crossref/`` a
   link, ``crossref/romano/jr_parsed.json`` a plain file behind it) lives in
   somebody else's tree and is refused, not only a path that is itself a link.

4. **A derived artifact whose downloads are gone is not derived any more.**
   A stage is purged only if every download it reads is on disk; otherwise
   what it wrote is the only copy there is, and it is spared.  Rule 3 was
   written for the machine as it was, where the externally assembled files
   were links; once the links became plain files, nothing
   here told ``jms/jms.json`` from something ``jms.extract`` could rebuild,
   and a purge would have taken the Jasenovac list itself, with no pages
   left to extract it from.  Pizzuti's
   extracted records were in the same position.  Only a stage that reads the
   download *directly* is spared: what is downstream of it can still be
   recomputed, because the spared file survives.

5. **Say what will happen before it happens.**  The plan is printed, with a
   total size, and confirmed, unless ``--yes``.  Without ``--delete`` this
   command is a report and touches nothing.

What is deliberately *not* here
-------------------------------
There is no ``--all``, no way to name a downloaded stage, and no flag that
purges the build root wholesale.  Asking for a downloaded stage by name is an
error with an explanation, not a prompt with a warning: a confirmation dialogue
that can be answered wrongly at three in the morning is not a safeguard.
"""

from __future__ import annotations

import argparse
import dataclasses
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

from pipeline import cache, stages


@dataclasses.dataclass(frozen=True)
class Doomed:
    """One file the purge would remove."""

    path: str
    #: Bytes, so the plan can be totaled before anything is done.
    size: int
    #: The stage that claims to have written it -- printed, so that a reader
    #: who is surprised by a line can go and check the map.
    stage: str


@dataclasses.dataclass(frozen=True)
class Spared:
    """One path the purge found and decided to leave, and why."""

    path: str
    reason: str


@dataclasses.dataclass(frozen=True)
class Plan:
    """What a purge would do.  Produced whole, printed, and only then carried out."""

    root: str
    doomed: Tuple[Doomed, ...]
    spared: Tuple[Spared, ...]
    #: Directories that would be left empty, deepest first, so they can be
    #: removed in that order after their contents have gone.
    directories: Tuple[str, ...]

    @property
    def bytes(self) -> int:
        return sum(item.size for item in self.doomed)


def _inside(root: str, path: str) -> bool:
    """Whether ``path`` is at or under ``root``, without resolving symlinks.

    ``os.path.realpath`` is deliberately not used: resolving a link would report
    its *target's* location, and a link pointing out of the build would then be
    judged to be out of the build for the wrong reason -- it is out because of
    what it is, not where it points.  Links are excluded by rule 3 instead, and
    this check is only about a pattern in the map containing ``..``.
    """
    root = os.path.abspath(root)
    path = os.path.abspath(path)
    return path == root or path.startswith(root + os.sep)


def _linked_component(root: str, path: str) -> Optional[str]:
    """The first symbolic link on the way from ``root`` down to ``path``, if any.

    Every component *below* the root is tested, the last one included.  Testing
    only the last one -- what this module once did -- is not enough: with
    ``build/crossref`` a link to another repository, ``build/crossref/x.json`` is
    not itself a link, and deleting it deletes a file in that other repository.
    The root itself may be a link (a build kept on another disk); that is the
    caller's choice of where the build is, not a link *inside* it.
    """
    root = os.path.abspath(root)
    path = os.path.abspath(path)
    if not _inside(root, path) or path == root:
        return None
    here = root
    for part in os.path.relpath(path, root).split(os.sep):
        here = os.path.join(here, part)
        if os.path.islink(here):
            return here
    return None


def incomplete_downloads(root: str) -> Dict[str, List[str]]:
    """Downloaded stages with a declared output absent from disk, and which.

    A pattern that resolves to nothing is missing: a download stage declares
    exactly what it fetched, so an empty pattern means the bytes are not here,
    whatever the reason -- never fetched on this machine, or fetched elsewhere
    and only the result brought in.
    """
    out: Dict[str, List[str]] = {}
    for name, stage in stages.STAGES.items():
        if stage.kind != stages.DOWNLOADED:
            continue
        missing = [pattern for pattern in stage.writes
                   if not stages.resolve(root, pattern)]
        if missing:
            out[name] = missing
    return out


def plan(root: str, names: Optional[Sequence[str]] = None) -> Plan:
    """Work out, without changing anything, what a purge of ``names`` would do.

    ``names`` defaults to every derived stage.  Naming a downloaded stage is a
    :class:`ValueError`, not a warning: there is no circumstance in which this
    module should delete one, so there is nothing for a caller to decide.
    """
    root = os.path.abspath(root)
    chosen = list(names) if names is not None else list(stages.DERIVED_STAGES)
    for name in chosen:
        if name not in stages.STAGES:
            raise ValueError(f"no such stage: {name}")
        if stages.STAGES[name].kind != stages.DERIVED:
            raise ValueError(
                f"{name} is a downloaded stage.  Its bytes came from somebody "
                f"else's server, some of it now only from an archive snapshot; "
                f"this pipeline does not delete them.")

    doomed: List[Doomed] = []
    spared: List[Spared] = []
    directories: List[str] = []
    seen: Dict[str, str] = {}

    incomplete = incomplete_downloads(root)
    for name in chosen:
        gone = [read for read in stages.STAGES[name].reads if read in incomplete]
        if gone:
            # Rule 4: nothing on disk could compute these again.
            for path in stages.outputs(root, stages.STAGES[name]):
                if _linked_component(root, path) is not None:
                    # A link is spared by rule 3, and said to be.
                    _consider(root, name, path, doomed, spared, directories, seen)
                    continue
                spared.append(Spared(path, (
                    f"cannot be recomputed here: {', '.join(gone)} is not "
                    f"complete on disk ({'; '.join(p for g in gone for p in incomplete[g])})")))
            continue
        for path in stages.outputs(root, stages.STAGES[name]):
            _consider(root, name, path, doomed, spared, directories, seen)

    # The sidecars go too.  After a purge there is nothing left to reuse, and a
    # surviving sidecar would say the opposite -- it records the fingerprints of
    # files that are no longer there, and :func:`pipeline.cache.is_current`
    # would then have to be relied on to notice.  It does notice; this is the
    # belt to that pair of braces.
    for name in chosen:
        sidecar = cache.sidecar_path(root, name)
        if os.path.isfile(sidecar) and _linked_component(root, sidecar) is None:
            doomed.append(Doomed(sidecar, os.path.getsize(sidecar),
                                 "the reuse record"))
    holder = os.path.join(root, cache.SIDECAR_DIR)
    if os.path.isdir(holder) and _linked_component(root, holder) is None:
        directories.append(holder)

    # Every directory that will be left empty, which is not only the ones the
    # map named: ``miletic.extract`` writes ``text/*.layout.txt``, a glob rather
    # than a directory, so nothing would ever have swept up ``text/`` itself.
    # Ancestors are included as far as the build root, and ``os.rmdir`` refuses
    # on any of them that still holds something, which is exactly the test that
    # wants making.  The root is never a candidate.
    for item in doomed:
        here = os.path.dirname(item.path)
        while _inside(root, here) and here != root:
            directories.append(here)
            here = os.path.dirname(here)

    return Plan(root=root, doomed=tuple(doomed), spared=tuple(spared),
                directories=tuple(sorted(set(directories),
                                         key=lambda path: path.count(os.sep),
                                         reverse=True)))


def _consider(root: str, name: str, path: str, doomed: List[Doomed],
              spared: List[Spared], directories: List[str],
              seen: Dict[str, str]) -> None:
    """Judge one path the map named, adding it to exactly one of the lists."""
    if not _inside(root, path):
        spared.append(Spared(path, f"outside the build root ({name})"))
        return
    link = _linked_component(root, path)
    if link == os.path.abspath(path):
        spared.append(Spared(path, "a symbolic link -- the work behind it was "
                                   "done elsewhere and cannot be recomputed here"))
        return
    if link is not None:
        # A link higher up: the path is reached *through* it, so the file lives
        # wherever the link points, not in this build.  The link itself is
        # reported once; everything globbed beneath it is left without a line.
        if link not in seen:
            seen[link] = name
            spared.append(Spared(link, "a symbolic link to a directory -- "
                                       "nothing under it is deleted"))
        return
    if os.path.isfile(path):
        if path in seen:
            return
        seen[path] = name
        doomed.append(Doomed(path, os.path.getsize(path), name))
        return
    if not os.path.isdir(path):
        return

    directories.append(path)
    for here, dirs, files in os.walk(path):
        dirs.sort()
        for directory in dirs:
            full = os.path.join(here, directory)
            if os.path.islink(full):
                spared.append(Spared(full, "a symbolic link to a directory"))
            else:
                directories.append(full)
        for leaf in sorted(files):
            full = os.path.join(here, leaf)
            if os.path.islink(full):
                spared.append(Spared(
                    full, "a symbolic link -- the work behind it was done "
                          "elsewhere and cannot be recomputed here"))
            elif full not in seen:
                seen[full] = name
                doomed.append(Doomed(full, os.path.getsize(full), name))
        # A directory that only holds links is walked, listed and then left
        # standing, because ``rmdir`` on it will fail and should.
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(here, d))]


def describe(what: Plan, verbose: bool = False) -> str:
    """The plan as a person should read it before agreeing to it."""
    lines = [f"Build: {what.root}"]
    if not what.doomed:
        lines.append("Nothing to remove: no derived artifact is on disk.")
    else:
        by_stage: Dict[str, List[Doomed]] = {}
        for item in what.doomed:
            by_stage.setdefault(item.stage, []).append(item)
        width = max(len(stage) for stage in by_stage)
        lines.append("")
        for stage, items in by_stage.items():
            total = stages.human(sum(item.size for item in items))
            count = f"{len(items):,} file" + ("s" if len(items) != 1 else "")
            lines.append(f"  {stage:<{width}}  {count:>14}  {total:>9}")
            if verbose:
                for item in items:
                    lines.append(f"      {os.path.relpath(item.path, what.root)}")
        lines.append("")
        lines.append(f"  {len(what.doomed):,} files, "
                     f"{stages.human(what.bytes)} in all.")
    if what.spared:
        lines.append("")
        lines.append(f"Left alone ({len(what.spared)}):")
        for item in what.spared:
            lines.append(f"  {os.path.relpath(item.path, what.root)}"
                         f"\n      {item.reason}")
    lines.append("")
    lines.append("Downloads are never touched: "
                 + ", ".join(sorted(stages.DOWNLOADED_STAGES)) + ".")
    return "\n".join(lines)


def carry_out(what: Plan) -> Tuple[int, List[str]]:
    """Do it.  Returns how many files went and any complaint the system made.

    One ``os.remove`` per file from the printed list, then ``os.rmdir`` on the
    directories, deepest first.  A directory that is not empty -- because it
    held a symbolic link, or something the map does not know about -- is left
    standing without comment, which is the intended outcome and not a failure.
    """
    removed = 0
    trouble: List[str] = []
    for item in what.doomed:
        try:
            os.remove(item.path)
            removed += 1
        except OSError as problem:
            trouble.append(f"{item.path}: {problem}")
    for directory in what.directories:
        try:
            os.rmdir(directory)
        except OSError:
            pass          # Not empty, or not there.  Both are fine.
    return removed, trouble


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Remove every derived artifact and no downloaded one.  "
                    "Prints the plan and deletes nothing unless --delete is "
                    "given.",
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--stage", action="append", default=None, metavar="NAME",
                    help="Purge only this derived stage.  May be repeated.  "
                         "Default: all of them.")
    ap.add_argument("--delete", action="store_true",
                    help="Actually remove the files.  Without this the command "
                         "is a report.")
    ap.add_argument("--yes", action="store_true",
                    help="Do not ask for confirmation.  For scripts; a person "
                         "should read the plan.")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="Name every file, not just the totals per stage.")
    args = ap.parse_args(argv)

    from analysis.paths import build_root
    root = build_root(args.build)
    if not os.path.isdir(root):
        print(f"{root} is not a directory; nothing to purge.")
        return 1

    try:
        what = plan(root, args.stage)
    except ValueError as problem:
        print(problem)
        return 2

    print(describe(what, verbose=args.verbose))
    if not args.delete:
        print("\nNothing was deleted.  Pass --delete to carry this out.")
        return 0
    if not what.doomed:
        return 0
    if not args.yes:
        if not sys.stdin.isatty():
            print("\nRefusing to delete without a terminal to confirm at.  "
                  "Pass --yes if this is a script.")
            return 3
        answer = input(f"\nRemove these {len(what.doomed):,} files? [y/N] ")
        if answer.strip().lower() not in ("y", "yes"):
            print("Nothing was deleted.")
            return 0

    removed, trouble = carry_out(what)
    print(f"\nRemoved {removed:,} files, {stages.human(what.bytes)}.")
    for complaint in trouble:
        print(f"  could not remove {complaint}")
    return 1 if trouble else 0


if __name__ == "__main__":
    raise SystemExit(main())
