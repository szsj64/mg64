# -*- coding: utf-8 -*-
"""What each exported file is, and which build wrote it.

Every exporter here writes a file that outlives the run that made it.  A
workbook is emailed, a folder of pages is zipped and sent, and six months later
somebody has ``pairs/`` from one build sitting next to ``people/`` from another
and no way at all to tell.  The files look uniform.  They are not, and nothing
about them says so.

So each exporter records what it wrote, beside what it wrote, in an
``exports.json``:

* the file's own name, so the record and the file travel together;
* what kind of thing it is and one sentence saying what it holds;
* how many rows -- the number a reader would otherwise have to open it to get;
* the **code digest** current when it was written, which is what
  :mod:`analysis.runner` stamps on every published figure;
* and the date, in UTC, so two folders can be ordered without knowing whose
  clock either was written by.

:mod:`export.index_page` reads these and builds one page over a whole folder.
Its most useful column is the digest, because that is the one that reveals a
folder assembled out of two builds -- and a *mixed* folder that looks uniform is
the hazard this module exists for.

Why a sidecar file rather than metadata inside each artifact
-----------------------------------------------------------
Because the artifacts have nothing in common.  An ``.xlsx`` has document
properties, an ``.html`` could carry a comment, a ``.csv`` has nowhere to put
anything, and reading all three back would be three parsers written to answer
one question.  A JSON file beside them is one parser, is readable by a person
without any of this code, and survives being copied along with the folder.

It is deliberately *not* a lock file or a cache.  Nothing here is ever read to
decide whether work can be skipped; deleting every manifest costs a reader the
provenance column and costs the pipeline nothing at all.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import os
from typing import Dict, List, Optional

from analysis.runner import code_digest

#: The file each directory's records are kept in, beside the files themselves.
#: *Not* ``manifest.json``: :mod:`linkkit.fetch` and the acquire drivers already
#: keep the download provenance under that name in ``build/``, as a JSON object
#: keyed by artifact, and an exporter aimed at ``build/`` would then have one
#: file to write and two irreconcilable shapes to write into it.  The download
#: record is the one that cannot be rebuilt without the network, so this is the
#: one that moves.
FILENAME = "exports.json"

#: How much of the digest is written down.  The same sixteen characters the
#: README, the paper and the stats files use, so that a reader comparing this
#: column with the paper's is comparing like with like.
DIGEST_CHARS = 16


@dataclasses.dataclass(frozen=True)
class Entry:
    """One exported file, as its exporter described it."""

    #: Relative to the directory holding the manifest, so that the pair
    #: survives being moved.
    file: str
    #: A short noun phrase: "linkage page", "workbook", "person browser".
    kind: str
    #: What a reader calls it -- a linkage stem, a shard name, a file name.
    title: str
    #: One sentence.  Shown as written; not translated, because it names
    #: sources and linkages and those are not ours to render.
    note: str
    #: How many rows it holds, or ``None`` where the count means nothing.
    rows: Optional[int] = None
    #: The first :data:`DIGEST_CHARS` of the code digest when it was written.
    digest: str = ""
    #: UTC, to the second, ISO 8601.
    written: str = ""

    def as_dict(self) -> Dict[str, object]:
        return dataclasses.asdict(self)


def _now() -> str:
    """The current time, UTC, to the second.

    UTC rather than local time because these folders are sent between people,
    and two files an hour apart in two time zones must still sort correctly.
    """
    return datetime.datetime.now(datetime.timezone.utc).replace(
        microsecond=0).isoformat()


def read(directory: str) -> List[Entry]:
    """Every entry the directory records, in the order it recorded them.

    A directory with no manifest has no entries, which is not an error: a
    reader may well have assembled a folder by hand.  Neither is a manifest
    that cannot be read -- it is somebody else's file in the way, and refusing
    to build an index over the other nine folders would be the wrong answer to
    that.
    """
    path = os.path.join(directory, FILENAME)
    try:
        with open(path, encoding="utf8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError):
        return []
    if not isinstance(raw, list):
        return []
    fields = {field.name for field in dataclasses.fields(Entry)}
    out = []
    for item in raw:
        if isinstance(item, dict) and "file" in item:
            out.append(Entry(**{k: v for k, v in item.items() if k in fields}))
    return out


def record(path: str, kind: str, title: str, note: str,
           rows: Optional[int] = None) -> Entry:
    """Note that ``path`` has just been written, and by which build.

    The manifest goes in the file's own directory, and the entry names the file
    by its base name only, so that renaming or moving the *folder* changes
    nothing.  Writing the same file again replaces its entry rather than
    appending a second one, in place, keeping the order the entries were first
    added in: a folder written twice must read as a folder, not as a log.
    """
    directory = os.path.dirname(os.path.abspath(path))
    here = os.path.join(directory, FILENAME)
    if os.path.exists(here):
        with open(here, encoding="utf8") as handle:
            if not isinstance(json.load(handle), list):
                # Somebody else's file under our name.  :func:`read` treats that
                # as "no entries" and carries on, which is right for building an
                # index over a folder; overwriting it here would not be.
                raise ValueError(f"{here} is not an export manifest")
    entry = Entry(file=os.path.basename(path), kind=kind, title=title,
                  note=note, rows=rows,
                  digest=code_digest()[:DIGEST_CHARS], written=_now())
    entries = [old for old in read(directory)]
    for index, old in enumerate(entries):
        if old.file == entry.file:
            entries[index] = entry
            break
    else:
        entries.append(entry)
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, FILENAME), "w", encoding="utf8") as out:
        json.dump([one.as_dict() for one in entries], out,
                  ensure_ascii=False, indent=1)
        out.write("\n")
    return entry
