# -*- coding: utf-8 -*-
"""The one interchange format for linked pairs.

``link_all`` writes these files; ``aggregate``, ``adjudicate``, ``triangulate``,
``combat_deaths``, ``match_provenance``, ``verifiability`` and the export layer
read them.  There is exactly one writer and exactly one reader, which is the
whole point of the module.

Why it exists
-------------
The code this package replaces passed its matches around as a text file with
two lines per pair and a blank line between pairs.  Five scripts parsed it,
each with its own reader, and the readers had drifted: one treated a trailing
blank line as a pair boundary and dropped the last pair of any file that ended
without one; two disagreed about whether a tab inside a field ended the field.
None of this was visible in any output.  The counts simply differed by one or
two between scripts that the manuscript described as counting the same thing.

What is stored, and what is not
-------------------------------
**Only record identifiers.**  A row names the two records and how they were
matched; it does not copy their fields.  A pair file is therefore small, and --
much more importantly -- there is no second copy of a person's data that can
disagree with the first.  Downstream scripts load the sources through
:class:`analysis.corpus.Corpus` and resolve the identifiers against them, so
every script is necessarily looking at the same records.

This does mean a pair file is only meaningful against the build it was made
from.  Record identifiers are positional (``jms/012345`` is the 12,346th record
in the file that was downloaded), so re-acquiring a source can invalidate them.
The header line records how many records each side had, :func:`read` checks
that count on load, and a mismatch is refused with an instruction to re-run the
linkage rather than a set of quietly wrong lookups.

File shape
----------
JSON Lines.  The first line is a header object; every subsequent line is one
pair.  Keys are sorted and there is no timestamp, so the file is byte-identical
across runs.  Pairs are written in sorted identifier order.

    {"_format": "jrl-pairs/1", "left_source": "jms", ...}
    {"l": "jms/000017", "r": "mg64/391204", "method": "exact", "zone": "link", ...}
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

from linkkit import emit
from linkkit.linkage import LinkResult

from analysis.paths import Paths

#: Bumped if the row schema changes in a way an old reader would misread.
#: :func:`read` refuses anything else rather than guessing.
FORMAT = "jrl-pairs/1"

Record = Dict[str, object]


@dataclass(frozen=True)
class PairRow:
    """One pair, as stored: two identifiers and the evidence for the match."""

    left_id: str
    right_id: str
    method: str
    #: ``"link"`` or ``"review"``.  Review-zone pairs are those a probabilistic
    #: run scored between the lower and upper thresholds: they are candidates
    #: for a human to decide, and no analysis in this package counts them as
    #: links.  They are stored in the same file precisely so that the size of
    #: the undecided zone cannot be forgotten.
    zone: str = "link"
    score: Optional[float] = None
    #: Which fields matched only through a source's alternative readings.
    via_alternative: Tuple[str, ...] = ()
    #: True if the pair came from the relaxed second pass.
    relaxed: bool = False
    #: True if it was formed only through a part of a hyphenated name
    #: (:attr:`linkkit.linkage.Pair.name_part`).  Written only when true, so
    #: that a file from before the flag existed reads exactly as it did.
    name_part: bool = False

    @property
    def is_link(self) -> bool:
        return self.zone == "link"

    def to_json(self) -> Dict[str, object]:
        row = {
            "l": self.left_id, "r": self.right_id, "method": self.method,
            "zone": self.zone,
            "score": None if self.score is None else round(float(self.score), 6),
            "via": list(self.via_alternative), "relaxed": self.relaxed,
        }
        if self.name_part:
            row["part"] = True
        return row

    @classmethod
    def from_json(cls, row: Dict[str, object]) -> "PairRow":
        return cls(
            left_id=str(row["l"]), right_id=str(row["r"]),
            method=str(row.get("method", "exact")),
            zone=str(row.get("zone", "link")),
            score=row.get("score"),  # type: ignore[arg-type]
            via_alternative=tuple(row.get("via", ()) or ()),
            relaxed=bool(row.get("relaxed", False)),
            name_part=bool(row.get("part", False)),
        )


@dataclass
class PairSet:
    """One linkage run's output: its header and its rows."""

    left_source: str
    right_source: str
    left_records: int
    right_records: int
    #: The full :meth:`linkkit.config.LinkConfig.describe` of the run, so that
    #: any table in the paper can be traced to the settings that produced it.
    config: Dict[str, object] = field(default_factory=dict)
    #: ``LinkResult.stats`` verbatim.
    stats: Dict[str, object] = field(default_factory=dict)
    rows: List[PairRow] = field(default_factory=list)
    #: Where it was read from; empty for a set built in memory.
    path: str = ""

    @property
    def name(self) -> str:
        """``jms__mg64`` -- the stem used for filenames and table rows."""
        return f"{self.left_source}__{self.right_source}"

    def links(self) -> List[PairRow]:
        return [r for r in self.rows if r.is_link]

    def review(self) -> List[PairRow]:
        return [r for r in self.rows if not r.is_link]

    def resolve(self, left: Sequence[Record], right: Sequence[Record],
                zone: str = "link") -> Iterator[Tuple[Record, Record, PairRow]]:
        """Yield ``(left_record, right_record, row)`` for each stored pair.

        ``left`` and ``right`` are the record lists the linkage was run over,
        in any order; they are indexed by identifier here.  An identifier that
        does not resolve stops the run: it means the pair file and the build
        have come apart, and continuing would silently drop pairs from a count
        the manuscript quotes.
        """
        left_index = index(left)
        right_index = index(right)
        _check(self, left_index, right_index)
        for row in self.rows:
            if zone and row.zone != zone:
                continue
            yield left_index[row.left_id], right_index[row.right_id], row


def index(data: Iterable[Record]) -> Dict[str, Record]:
    """``record_id`` -> record, for resolving stored pairs."""
    return {str(r["record_id"]): r for r in data}


def _check(pairset: PairSet, left_index: Dict[str, Record],
           right_index: Dict[str, Record]):
    """Refuse to resolve a pair file against a build it was not made from."""
    for side, got, expected, source in (
            ("left", len(left_index), pairset.left_records, pairset.left_source),
            ("right", len(right_index), pairset.right_records, pairset.right_source)):
        if expected and got != expected:
            raise SystemExit(
                f"{pairset.path or pairset.name}: the {side} source ({source}) now "
                f"has {got:,} records but the pairs were made against {expected:,}.\n"
                "Record identifiers are positional, so these pairs no longer point "
                "at the records they were made from.\n"
                "Re-run:  python3 -m analysis.link_all")
    missing = next((r for r in pairset.rows
                    if r.left_id not in left_index or r.right_id not in right_index), None)
    if missing is not None:
        raise SystemExit(
            f"{pairset.path or pairset.name}: {missing.left_id} / {missing.right_id} "
            "does not resolve against the loaded records.\n"
            "Re-run:  python3 -m analysis.link_all")


# --------------------------------------------------------------- filenames

def path_for(paths: Paths, left_source: str, right_source: str) -> str:
    """Where the pairs for one source combination live."""
    return os.path.join(paths.pairs, f"{left_source}__{right_source}.jsonl")


def available(paths: Paths) -> List[str]:
    """The pair files present in the build, as ``left__right`` stems."""
    if not os.path.isdir(paths.pairs):
        return []
    return sorted(os.path.splitext(f)[0] for f in os.listdir(paths.pairs)
                  if f.endswith(".jsonl"))


# ------------------------------------------------------------------- write

def from_result(left_source: str, right_source: str, result: LinkResult) -> PairSet:
    """Convert a :class:`linkkit.linkage.LinkResult` into a storable set.

    Both zones are carried over.  Sorting is by identifier pair, which is
    stable across runs; the linkage produces pairs in block order, and block
    order depends on a dictionary the interpreter is free to lay out
    differently.
    """
    rows = [
        PairRow(left_id=str(p.left["record_id"]), right_id=str(p.right["record_id"]),
                method=p.method, zone=p.zone, score=p.score,
                via_alternative=tuple(p.via_alternative), relaxed=p.relaxed,
                name_part=p.name_part)
        for p in list(result.links) + list(result.review)
    ]
    rows.sort(key=lambda r: (r.left_id, r.right_id, r.zone))
    return PairSet(
        left_source=left_source, right_source=right_source,
        left_records=int(result.stats.get("left_records", 0) or 0),
        right_records=int(result.stats.get("right_records", 0) or 0),
        config=result.config.describe() if result.config else {},
        stats=dict(result.stats), rows=rows,
    )


def write(path: str, pairset: PairSet) -> str:
    """Write one pair file.  Returns the path, for logging."""
    emit.ensure_dir(os.path.dirname(os.path.abspath(path)))
    header = {
        "_format": FORMAT,
        "left_source": pairset.left_source,
        "right_source": pairset.right_source,
        "left_records": pairset.left_records,
        "right_records": pairset.right_records,
        "config": pairset.config,
        "stats": pairset.stats,
        "rows": len(pairset.rows),
    }
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(header, ensure_ascii=False, sort_keys=True) + "\n")
        for row in pairset.rows:
            fh.write(json.dumps(row.to_json(), ensure_ascii=False, sort_keys=True) + "\n")
    pairset.path = path
    return path


# -------------------------------------------------------------------- read

def read(path: str) -> PairSet:
    """Read one pair file."""
    if not os.path.exists(path):
        raise SystemExit(
            f"no linked pairs at {path}.\n"
            "Produce them with:  python3 -m analysis.link_all")
    with open(path, "r", encoding="utf-8") as fh:
        first = fh.readline()
        if not first.strip():
            raise SystemExit(f"{path}: empty pair file; re-run analysis.link_all")
        header = json.loads(first)
        if header.get("_format") != FORMAT:
            raise SystemExit(
                f"{path}: format {header.get('_format')!r}, expected {FORMAT!r}.\n"
                "Re-run:  python3 -m analysis.link_all")
        rows = [PairRow.from_json(json.loads(line)) for line in fh if line.strip()]
    return PairSet(
        left_source=str(header["left_source"]), right_source=str(header["right_source"]),
        left_records=int(header.get("left_records", 0) or 0),
        right_records=int(header.get("right_records", 0) or 0),
        config=header.get("config", {}), stats=header.get("stats", {}),
        rows=rows, path=path,
    )


def load(paths: Paths, left_source: str, right_source: str) -> PairSet:
    """Read the pairs for one source combination from a build."""
    return read(path_for(paths, left_source, right_source))
