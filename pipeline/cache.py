# -*- coding: utf-8 -*-
"""When a derived stage may be skipped, and -- more to the point -- when it may not.

    python3 -m pipeline.cache --status            # what is fresh and what is stale
    python3 -m pipeline.cache --record znaci.extract   # after running that stage

**Reuse is off by default.**  Nothing in this module runs unless a caller asks
for it with ``--reuse``; with no flags at all the pipeline recomputes
everything, exactly as it did before this package existed.  That default was
settled deliberately and is not an oversight to be tidied away:

* the verification gate this project runs before every published number assumes
  a full recompute, and that gate is the one thing standing between a wrong
  figure and print; and
* this project has already been bitten by precisely the failure a cache has.
  Four stale data-quality figures survived several gates because the manuscript's
  number checker matches a printed figure against *any* value anywhere in the
  build, so a stale number that happens to coincide with some other statistic
  goes through in silence.  Making a second stale-result mechanism the *default*
  would turn a rare accident into ordinary behavior.

So this is an opt-in for the person who is iterating on one stage and knows what
they are changing, and it is written to fail toward recomputing.

What the key is made of
-----------------------
A stage is fresh only when **all** of the following still hold:

``code``
    :func:`analysis.runner.code_digest` is unchanged.  Inputs alone are not
    enough: the same bytes through different code give a different answer, and
    that is the ordinary case here rather than the exotic one.
``inputs``
    Every file the stage reads hashes to what it hashed before -- and the *set*
    of them is the same, so an added or removed input is a miss, not a
    coincidence.
``outputs``
    Every file the stage wrote is still there and still hashes to what it did.
    A half-deleted directory or a hand-edited artifact is stale, not fresh.

Any of these missing, unreadable or malformed is a miss.  There is no branch in
this module that treats "I could not tell" as "fresh".

The digest is coarse, on purpose
--------------------------------
:func:`analysis.runner.code_digest` hashes all of ``analysis``, ``linkkit`` and
``sources`` plus ``acquire/books.py`` into one value, so a comment added to any
file in ``sources/`` invalidates every stage downstream of it, including stages
that could not possibly have changed.  That is the safe direction and it is
accepted knowingly.  **Do not "optimize" it into per-file or per-module
hashing** without first working out what it would take to be sure the
dependency graph is complete: the moment the recorded dependencies are narrower
than the real ones, this becomes a machine for serving stale results, and a
cache that can serve a stale result is worse than no cache.

Where the sidecars live, and why not beside the artifacts
---------------------------------------------------------
One file per stage under ``build/.pipeline/``, rather than one dropped into each
output directory.  Two reasons, both found by trying it the other way:

* a stage does not have *an* output directory.  ``miletic.parse`` writes into
  ``exports/`` and ``reports/``; there is no single place that is "beside" its
  output, and two half-sidecars can disagree.
* an output directory is somebody's input.  ``znaci.segment`` reads every file
  under ``znaci/text/``, and :mod:`export.index_page` lists every file it finds.
  A bookkeeping file left among the artifacts would be read as an artifact.

``build/.pipeline/`` is itself derived and is purged along with everything else
by :mod:`pipeline.clean`, which is the correct behavior: after a purge there is
nothing to reuse, and a surviving sidecar would say otherwise.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple

from pipeline import stages

#: Where the sidecars go, relative to the build root.  Dotted so that a
#: directory listing of a build still reads as a list of artifacts.
SIDECAR_DIR = ".pipeline"

#: How much of a SHA-256 is kept per file.  Sixteen hex characters is 64 bits;
#: at the few tens of thousands of files a build holds, an accidental collision
#: is not a thing that happens, and the sidecar for ``znaci.persons`` stays
#: readable by a person.
FINGERPRINT_CHARS = 16

#: Read size for hashing.  The build contains individual PDFs of a hundred
#: megabytes and directories of twenty thousand small files; this is a
#: compromise that is unremarkable for both.
_CHUNK = 1 << 20


def _hash_file(path: str) -> str:
    """The first :data:`FINGERPRINT_CHARS` of the SHA-256 of a file's bytes.

    Content, not size and modification time.  Timestamps are cheaper and are
    what most build tools use, but they are wrong in both directions here: a
    file copied between machines gets a new time without changing, and a file
    restored from a backup gets an old time without being old.  Hashing a whole
    build costs a few seconds, once, at the point where the alternative is
    recomputing something that takes twenty minutes.
    """
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(_CHUNK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()[:FINGERPRINT_CHARS]


def fingerprints(root: str, paths: Sequence[str]) -> Dict[str, str]:
    """Map every file at or under ``paths`` to its fingerprint, keyed relatively.

    Directories are walked; the keys are paths relative to the build root, so a
    sidecar stays valid if the build is moved.  Symbolic links are *followed*
    for reading -- several of this build's inputs are links to work done
    elsewhere, and their contents are exactly what a cache must notice changing.
    Not following them is a rule about *deleting*, and it belongs to
    :mod:`pipeline.clean`.

    A file that cannot be read is recorded as unreadable rather than skipped, so
    that it counts as a difference instead of quietly matching.
    """
    found: Dict[str, str] = {}
    for path in paths:
        if os.path.isdir(path):
            for here, dirs, files in os.walk(path):
                dirs.sort()
                for name in sorted(files):
                    full = os.path.join(here, name)
                    found[os.path.relpath(full, root)] = _safe_hash(full)
        elif os.path.exists(path):
            found[os.path.relpath(path, root)] = _safe_hash(path)
    return found


def _safe_hash(path: str) -> str:
    try:
        return _hash_file(path)
    except OSError as problem:
        # Deliberately a value, not an exception and not an omission: it differs
        # from any real fingerprint, so the stage reads as changed.
        return f"unreadable:{problem.errno}"


def _short(digest: Optional[str]) -> str:
    """A digest as this project writes it elsewhere: sixteen characters and an
    ellipsis.  The sidecar keeps the whole thing; only the reading is shortened."""
    if not digest:
        return "nothing"
    return digest[:16] + "\u2026" if len(digest) > 16 else digest


def sidecar_path(root: str, name: str) -> str:
    """Where ``name``'s sidecar is kept."""
    return os.path.join(root, SIDECAR_DIR, f"{name}.json")


def stated_digest(root: str, stage: stages.Stage) -> Optional[str]:
    """The code digest the stage's own artifacts state, if they state one.

    Every ``*_stats.json`` the analyses write carries ``_provenance.code_digest``
    already, and that record is the authoritative one: it was written by the run
    that produced the numbers, not by this module afterward.  So it is read
    rather than duplicated, and :func:`is_current` treats a disagreement between
    it and the sidecar as staleness -- which is the case where somebody has
    re-run part of a build by hand and the sidecar no longer describes what is
    on disk.

    ``None`` means the stage has no artifact that states a digest, which is the
    ordinary case: only ``analyze`` does.
    """
    seen = set()
    for path in stages.outputs(root, stage):
        for full in _stats_files(path):
            try:
                with open(full, encoding="utf8") as handle:
                    provenance = json.load(handle).get("_provenance") or {}
            except (OSError, ValueError, AttributeError):
                continue
            if provenance.get("code_digest"):
                seen.add(provenance["code_digest"])
    if not seen:
        return None
    # More than one means the outputs disagree among themselves, which is a
    # mixed build.  Returning a value no digest can equal makes it a miss.
    return seen.pop() if len(seen) == 1 else "mixed:" + ",".join(sorted(seen))


def _stats_files(path: str) -> List[str]:
    if os.path.isdir(path):
        return sorted(os.path.join(path, name) for name in os.listdir(path)
                      if name.endswith("_stats.json"))
    return [path] if path.endswith("_stats.json") else []


def state(root: str, name: str, digest: Optional[str] = None) -> Dict:
    """What ``name``'s sidecar would say if it were written now."""
    stage = stages.STAGES[name]
    if digest is None:
        from analysis.runner import code_digest
        digest = code_digest()
    return {
        "stage": name,
        "kind": stage.kind,
        "code_digest": digest,
        "reads": list(stage.reads),
        "inputs": fingerprints(root, stages.inputs(root, stage)),
        "outputs": fingerprints(root, stages.outputs(root, stage)),
        "recorded": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def read(root: str, name: str) -> Optional[Dict]:
    """The recorded sidecar, or ``None`` if there is not a usable one.

    Every way of failing to read it returns ``None``, because every one of them
    means the same thing to the caller: nothing here can be trusted to say the
    stage is fresh.
    """
    try:
        with open(sidecar_path(root, name), encoding="utf8") as handle:
            recorded = json.load(handle)
    except (OSError, ValueError):
        return None
    return recorded if isinstance(recorded, dict) else None


def record(root: str, name: str, digest: Optional[str] = None) -> str:
    """Write ``name``'s sidecar, after the stage has run.  Returns its path."""
    if name not in stages.STAGES:
        raise KeyError(f"no such stage: {name}")
    path = sidecar_path(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8") as handle:
        json.dump(state(root, name, digest), handle, indent=1, sort_keys=True)
        handle.write("\n")
    return path


def forget(root: str, name: str) -> bool:
    """Remove ``name``'s sidecar.  True if there was one."""
    try:
        os.remove(sidecar_path(root, name))
        return True
    except OSError:
        return False


def is_current(root: str, name: str,
               digest: Optional[str] = None) -> Tuple[bool, str]:
    """Whether ``name`` may be skipped, and in plain words why or why not.

    The reason is returned rather than logged because it is the only thing that
    makes a cache debuggable: "znaci.segment: 3 input files changed" is a fact a
    reader can check, and "cache miss" is not.
    """
    stage = stages.STAGES[name]
    if stage.kind != stages.DERIVED:
        return False, f"{name} is downloaded, not derived; it is never cached"

    recorded = read(root, name)
    if recorded is None:
        return False, "never recorded"

    if digest is None:
        from analysis.runner import code_digest
        digest = code_digest()
    was = recorded.get("code_digest")
    if was != digest:
        return False, (f"code changed: {_short(was)} -> {_short(digest)}")

    stated = stated_digest(root, stage)
    if stated is not None and stated != digest:
        return False, (f"the artifacts state {_short(stated)}, which is not "
                       f"the code now on disk")

    if list(recorded.get("reads") or []) != list(stage.reads):
        return False, "the stage reads something different from when recorded"

    if not stages.outputs(root, stage):
        # A stage that has produced nothing cannot be skipped, whatever the
        # sidecar says.  This is not hypothetical: on the machine this was
        # written for, ``mg64.extract`` and ``pizzuti.extract`` have no output
        # on disk at all, because what they would have made arrived instead as
        # a symbolic link to work done in another repository.  Comparing an
        # empty set of outputs against an empty recorded set matches, and the
        # first draft of this function duly called both of them reusable.
        return False, "nothing of it is on disk"

    for role, paths in (("input", stages.inputs(root, stage)),
                        ("output", stages.outputs(root, stage))):
        before = recorded.get(f"{role}s")
        if not isinstance(before, dict):
            return False, f"the sidecar records no {role}s"
        now = fingerprints(root, paths)
        if not now and before:
            return False, f"every {role} is gone"
        gone = sorted(set(before) - set(now))
        added = sorted(set(now) - set(before))
        changed = sorted(path for path in set(now) & set(before)
                         if now[path] != before[path])
        if gone or added or changed:
            return False, _difference(role, gone, added, changed)

    when = recorded.get("recorded", "it was recorded")
    if stage.reads and not stages.inputs(root, stage):
        # Fresh, but only because there is nothing left to compare it against:
        # what it reads is not on this machine.  Several stages are in this
        # position here, their upstream having been done in another repository
        # and linked in.  Saying "unchanged" without saying that would be true
        # and misleading at the same time.
        return True, (f"unchanged since {when}, but what it reads is not on "
                      f"disk, so it could not be recomputed either")
    return True, f"unchanged since {when}"


def _difference(role: str, gone: List[str], added: List[str],
                changed: List[str]) -> str:
    """One line naming what moved, with an example -- counts alone are useless."""
    parts = []
    for label, group in (("missing", gone), ("new", added),
                         ("changed", changed)):
        if group:
            example = group[0] if len(group) == 1 else f"{group[0]}, ..."
            parts.append(f"{len(group)} {label} ({example})")
    return f"{role}s differ: " + "; ".join(parts)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Report or record what may be reused.  REUSE IS OFF BY "
                    "DEFAULT everywhere else in this pipeline; this command "
                    "only inspects and records, and never runs a stage.",
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--is-current", metavar="STAGE", default=None,
                    help="Say nothing and exit 0 if this stage may be reused, "
                         "1 if it may not.  For scripts: pipeline.sh asks this "
                         "before each derived stage when --reuse is in force.")
    ap.add_argument("--status", action="store_true",
                    help="Report every derived stage as fresh or stale, with "
                         "the reason.")
    ap.add_argument("--record", metavar="STAGE", action="append", default=[],
                    help="Record this stage as it currently stands, having just "
                         "run it.  May be repeated; 'all' means every derived "
                         "stage.")
    ap.add_argument("--forget", metavar="STAGE", action="append", default=[],
                    help="Drop this stage's sidecar, so it is recomputed.  "
                         "'all' means every derived stage.")
    args = ap.parse_args(argv)

    from analysis.paths import build_root
    root = build_root(args.build)

    if args.is_current is not None:
        # A question, not a report: the answer is the exit status, and the
        # reason goes to standard error so that a script can discard it and a
        # person reading the log still sees why a stage was or was not skipped.
        if args.is_current not in stages.STAGES:
            print(f"no such stage: {args.is_current}", file=sys.stderr)
            return 2
        current, why = is_current(root, args.is_current)
        print(f"{args.is_current}: {why}", file=sys.stderr)
        return 0 if current else 1

    def expand(names: Sequence[str]) -> List[str]:
        chosen: List[str] = []
        for name in names:
            if name == "all":
                chosen.extend(stages.DERIVED_STAGES)
            elif name in stages.DOWNLOADED_STAGES:
                raise SystemExit(
                    f"{name} is a downloaded stage: its bytes came from "
                    f"somebody else's server and this pipeline neither caches "
                    f"nor deletes them.")
            elif name not in stages.STAGES:
                raise SystemExit(f"no such stage: {name}")
            else:
                chosen.append(name)
        return chosen

    for name in expand(args.forget):
        print(f"forgot   {name}" if forget(root, name)
              else f"nothing recorded for {name}")
    for name in expand(args.record):
        print(f"recorded {name}  -> {os.path.relpath(record(root, name), root)}")

    if args.status or not (args.record or args.forget):
        digest = None
        try:
            from analysis.runner import code_digest
            digest = code_digest()
        except Exception as problem:      # pragma: no cover - a broken checkout
            print(f"cannot read the code digest: {problem}")
        print(f"code digest {_short(digest)}\nbuild {root}\n")
        width = max(len(name) for name in stages.DERIVED_STAGES)
        fresh = 0
        for name in stages.DERIVED_STAGES:
            current, why = is_current(root, name, digest)
            fresh += current
            print(f"  {'reusable' if current else 'stale   '}  "
                  f"{name:<{width}}  {why}")
        print(f"\n{fresh} of {len(stages.DERIVED_STAGES)} derived stages could "
              f"be reused -- but reuse is off unless --reuse is passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
