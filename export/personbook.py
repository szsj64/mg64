# -*- coding: utf-8 -*-
"""Every record this study holds about one person, and why there are no others.

    python3 -m export.personbook --shard mi

:mod:`export.casebook` builds the rows of the case worklist and
:mod:`export.pairbook` the rows of one linkage.  This builds the third thing a
reader asks for and neither of those answers: *what does this study hold about
this person?*  It is the row builder only; :mod:`export.person_browser` writes
the pages.

What a person is here
---------------------
A ``(compared name, stated birth year)`` key, computed by
:func:`analysis.person_resolution.person_key` and by nothing of this module's
own.  That is the study's identity and its limits are argued at length in
:mod:`analysis.person_resolution`: in particular the transitive closure over
the links is **not** used, because it chains -- one component joined 136
different *Milan Popović* records one generous pairwise link at a time -- and
an interface that joined people through their links would put that chaining
back in by the front door.  So a person here is a key, never a component, and
this module never follows a link from one person to another.

A record that states no birth year has no key and appears under no person.
That is not a silent loss: :attr:`Person.co_named_without_a_year` counts the
records that carry the same compared name and could not be keyed, and the
browser prints that count as one of the reasons a person may stand alone.

The address of a person
-----------------------
The **lexicographically smallest ``record_id`` among the records naming them**.
Record ids are the source's own and are stable from build to build; a cluster
sequence number is not, and a person addressed by one would be a person whose
address changed every time the pipeline ran.  The browser prints what the
address means on every page, so that an address written down today can still
be resolved by hand after the next build.

Why absence is a value and not an empty page
--------------------------------------------
Nine people in ten here are named by exactly one of the ten sources.  A
browser that answered a search for such a person with an empty page would be
saying nothing when it could say a good deal, so :class:`Person` carries the
three things that can be known about why nothing else names them, and the
browser prints whichever apply:

* nothing else in the study carries this name at all;
* other records carry the name but state no birth year, so nothing could be
  matched on the name alone;
* the name is carried by a great many records, which is a fact about the name.

None of the three is a claim about the person, and none of them says a source
is wrong to be silent.  They say what the corpus contains.
"""

from __future__ import annotations

import argparse
import collections
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import corpus as corpus_module, link_all, person_resolution
from analysis.paths import Paths

from export import casebook, pairbook
from linkkit import keys

Record = Dict[str, object]

#: ``(compared name, birth year)``, exactly
#: :data:`analysis.person_resolution.PersonKey`.
PersonKey = Tuple[str, int]

#: The configuration the compared name is built under.  The hub's, because the
#: person key is the hub's: see :func:`analysis.person_resolution.person_key`.
CONFIG = link_all.PRINCIPAL_CONFIG

#: How many characters of the compared name name a group of files.  Two is
#: roughly "by surname initial", which is the axis the corpus is spread over,
#: and it gives file names a reader can recognize: ``io_3.html`` holds names
#: beginning *io*.  It does **not** bound the size of anything -- see
#: :func:`cut`, which does.
PREFIX = 2

#: The most records one file may hold.  A person is never split across two, so
#: a person with more records than this gets a file of their own.
#:
#: **Measured, not guessed.**  Pages of 70, 4,510, 13,188 and 14,275 records
#: were loaded in Chrome from disk and took 0.08 s, 2.4 s, 9.0 s and 11.2 s to
#: finish loading.  The cost is not linear in the rows and it is nearly all
#: parsing and laying out the table -- answering a search took 8 ms on every
#: one of them, because :data:`export.htmlkit.SCRIPT` folds each row's text
#: once and then only scans strings.  Two thousand records is about a second,
#: which is the most a reader should wait to be shown a name.
#:
#: It also decides how many files there are, and each carries its own copy of
#: the chrome and the four translations, about 56 KB.  On this corpus the rule
#: gives 879 files over 945,809 records: 49 MB of chrome against 805 MB of
#: rows, so the cap could be halved again before the overhead began to matter.
RECORDS_PER_FILE = 2000


@dataclass
class Person:
    """One person key, every record naming them, and the shape of the silence."""

    #: The compared name and the stated birth year.  The compared name is a
    #: normalized form and is shown as such: it is what the linkage compared,
    #: not what any source printed, and the printed names are in the records.
    key: PersonKey
    #: The smallest ``record_id`` among :attr:`records`; see the module
    #: docstring on why it is that and not a sequence number.
    address: str
    #: Every record naming this person, in :data:`analysis.corpus.ALL_SOURCES`
    #: order and then by record id.  **The order is fixed and is the same on
    #: every page**: a browser that put the sources in a different order for
    #: different people would be ranking them page by page.
    records: Tuple[pairbook.Side, ...]
    #: Records anywhere in the study carrying this compared name, whatever
    #: birth year they state -- including this person's own.
    co_named: int
    #: Of those, the ones that state no birth year and so could not be keyed.
    co_named_without_a_year: int

    @property
    def sources(self) -> Tuple[str, ...]:
        """The distinct sources naming this person, in the corpus's order."""
        seen = []
        for record in self.records:
            if record.source not in seen:
                seen.append(record.source)
        return tuple(seen)

    @property
    def alone(self) -> bool:
        """Whether exactly one source names this person."""
        return len(self.sources) == 1


@dataclass
class Shard:
    """The people written to one file, and how that file is described.

    Named by a prefix of the compared name and a part number, because a prefix
    alone cannot bound a file: *Jovanović* folds to ``iovanovic`` and is the
    commonest surname in the corpus, so taking one more character splits
    nothing.  Every long prefix ran into the same wall -- at five characters
    ``iovan`` still held 10,268 people, which Chrome took eleven seconds to
    show.  So the prefix names the neighborhood and :func:`cut` bounds the
    file.
    """

    #: The first :data:`PREFIX` characters of the compared name.
    prefix: str
    #: Which part of that prefix this is, from one.
    part: int
    #: How many parts the prefix was cut into, so that a page can say *2 of 6*
    #: and a reader can see there are others.
    parts: int
    #: The people in this file, in name order.
    keys: Tuple[PersonKey, ...]
    #: How many records they have between them, which is what the cap counts.
    records: int

    @property
    def name(self) -> str:
        """What the file is called on the contents page and in its heading."""
        return self.prefix if self.parts == 1 else f"{self.prefix} {self.part}"

    @property
    def covers(self) -> Tuple[str, str]:
        """The first and last compared name in the file, as an index gives."""
        return self.keys[0][0], self.keys[-1][0]


def cut(keys_in: Sequence[PersonKey],
        records: Dict[PersonKey, int]) -> List[List[PersonKey]]:
    """One prefix's people, in name order, split into files.

    Filled in order until the next person would take the file past
    :data:`RECORDS_PER_FILE`, so the parts of a prefix are contiguous stretches
    of the alphabet and the contents page can name each by the names it runs
    between.  A person is never divided: all of a person's records are in one
    file, whatever that costs, because a person split over two files would be
    a person the browser answered twice and fully neither time.
    """
    out: List[List[PersonKey]] = []
    here: List[PersonKey] = []
    size = 0
    for key in sorted(keys_in):
        count = records[key]
        if here and size + count > RECORDS_PER_FILE:
            out.append(here)
            here, size = [], 0
        here.append(key)
        size += count
    out.append(here)
    return out


@dataclass
class Index:
    """One traversal of the corpus, reduced to what the browser needs.

    Built once and consumed shard by shard.  Only small values are kept per
    record -- the raw records stay where :class:`analysis.corpus.Corpus` has
    them and are reached through :attr:`records` when a shard is rendered --
    because the register alone is 657,101 records and materializing a
    :class:`Person` for every key at once would not fit anywhere sensible.
    """

    #: Person key -> the record ids naming them.
    members: Dict[PersonKey, List[str]]
    #: Record id -> the record, for the second pass.
    records: Dict[str, Record]
    #: Compared name -> records carrying it, keyed or not.
    co_named: Dict[str, int]
    #: Compared name -> records carrying it that state no birth year.
    without_a_year: Dict[str, int]
    #: Records with no comparable name at all, which no person can reach.
    unnamed: int

    def shards(self) -> List[Shard]:
        """The people grouped into the files they will be written to.

        Grouped by :data:`PREFIX` characters of the compared name, each group
        cut by :func:`cut`, in the order the contents page lists them.

        Which file a person lands in therefore depends on how crowded their
        name's neighborhood is, so the next build can split or merge a file.
        That is why a person's address is a record id and not a file name, and
        why the browser prints what the address means on every page.
        """
        by_prefix: Dict[str, List[PersonKey]] = collections.defaultdict(list)
        for key in self.members:
            by_prefix[key[0][:PREFIX]].append(key)
        sizes = {key: len(ids) for key, ids in self.members.items()}
        out: List[Shard] = []
        for prefix, keys_in in sorted(by_prefix.items()):
            parts = cut(keys_in, sizes)
            for number, chunk in enumerate(parts, start=1):
                out.append(Shard(
                    prefix=prefix, part=number, parts=len(parts),
                    keys=tuple(chunk),
                    records=sum(sizes[key] for key in chunk)))
        return out


def build_index(paths: Optional[Paths] = None,
                corpus: Optional[corpus_module.Corpus] = None,
                verbose: bool = False) -> Index:
    """One pass over every source, reduced to keys and counts.

    Deliberately the same construction as
    :func:`analysis.person_resolution.person_key`, reached by calling it, so
    that the browser cannot come to hold a different set of people from the
    analysis the paper quotes.
    """
    paths = paths or Paths()
    corpus = corpus or corpus_module.Corpus(paths, verbose=verbose)
    members: Dict[PersonKey, List[str]] = collections.defaultdict(list)
    records: Dict[str, Record] = {}
    co_named: Dict[str, int] = collections.Counter()
    without_a_year: Dict[str, int] = collections.Counter()
    unnamed = 0
    for source in corpus_module.ALL_SOURCES:
        for record in corpus.get(source):
            name = keys.name_key(record, CONFIG)
            if not name:
                unnamed += 1
                continue
            co_named[name] += 1
            key = person_resolution.person_key(record)
            if key is None:
                without_a_year[name] += 1
                continue
            record_id = str(record["record_id"])
            members[key].append(record_id)
            records[record_id] = record
    if verbose:
        print(f"personbook: {len(members):,} people over {len(records):,} "
              f"records; {unnamed:,} records have no comparable name")
    return Index(members=dict(members), records=records,
                 co_named=dict(co_named), without_a_year=dict(without_a_year),
                 unnamed=unnamed)


def person(key: PersonKey, index: Index) -> Person:
    """One person, with every record naming them rendered as a row."""
    name, _year = key
    order = {source: rank
             for rank, source in enumerate(corpus_module.ALL_SOURCES)}
    ids = sorted(index.members[key],
                 key=lambda rid: (order.get(str(index.records[rid].get(
                     "source", "")), len(order)), rid))
    return Person(
        key=key,
        address=min(index.members[key]),
        records=tuple(pairbook.side(index.records[rid], CONFIG)
                      for rid in ids),
        co_named=index.co_named.get(name, 0),
        co_named_without_a_year=index.without_a_year.get(name, 0))


def people(shard: Shard, index: Index) -> List[Person]:
    """Every person of one shard, in the order the page lists them.

    Ordered by the address, which is a record id and therefore inert.  **A
    sort order is an argument**, and the one order this browser must not
    default to is anything derived from how much the sources differ: it would
    put the disputed people at the top of every page and make a rhetorical
    claim out of a table.
    """
    return sorted((person(key, index) for key in shard.keys),
                  key=lambda entry: entry.address)


#: The heading of the section that explains what a person is and how they are
#: addressed.  Named so that the translations can find it by heading rather
#: than by position, as :mod:`export.pair_workbook` names its own.
IDENTITY_HEADING = "How a person is identified here"


def terms_for(people_here: int, alone_here: int, people_total: int,
              alone_total: int) -> Tuple[Tuple[str, Tuple[str, ...]], ...]:
    """The notice one browser page opens with.

    Three of :data:`export.casebook.TERMS`' five sections are true of any
    export this package makes and are reused **verbatim, looked up by heading**
    rather than by position.  The other three are this browser's own, because
    what it shows is neither a case nor a pair: they say what a person is here,
    what the address means, and that people are never joined through their
    links.

    Every number in it is passed in from the index that built the page, so the
    notice cannot come to state a corpus the page does not show.
    :data:`export.i18n.PERSON_TERMS` carries the same three sections in the
    other three languages.
    """
    shared = {heading: paragraphs for heading, paragraphs in casebook.TERMS}
    return (
        ("What this file is", (
            f"One row for every record this study holds about each of the "
            f"{people_here:,} people on this page. A person is a compared "
            f"name and a stated birth year, and every source naming them has "
            f"a row, in the same order on every page of this browser.",
            "The compared name is a normalized form: it is what the linkage "
            "compared, not what any source printed. What each source printed "
            "is in that source's own row.",
            "A record that states no birth year cannot be placed under a "
            "person and has no row here. The last column counts those, so "
            "that they are visible rather than quietly absent.",
        )),
        (IDENTITY_HEADING, (
            "A person's address is the smallest record id among the records "
            "naming them, shown in the first column. Record ids are the "
            "sources' own and do not change from build to build, which a "
            "number handed out by this software would.",
            "Which file a person sits in is decided by how crowded their "
            "name is, and the next build may split or merge a file. Find a "
            "person by the search box or by their address, and do not write "
            "down the file name.",
            "People are not joined through their links. Following link after "
            "link joins people who are not one person -- one such chain "
            "gathered 136 different men named Milan Popović -- so this "
            "browser follows none of them, and two people who share a page "
            "share nothing but a prefix.",
        )),
        ("What this file does not say", shared["What this file does not say"]),
        ("How to use it", (
            "Read a person's rows together. Where two sources state "
            "different things both statements are shown, in the same order "
            "as everywhere else, and neither is marked as the one to doubt. "
            "This study holds no source to be the reference.",
            "This page records nothing you conclude: to write that down, use "
            "the verdict column of the workbooks written beside it.",
            f"Being named by one source only is the ordinary case here: "
            f"{alone_total:,} of the {people_total:,} people in the study, "
            f"and {alone_here:,} of the {people_here:,} on this page. The "
            f"last column says what else the study holds under that name, "
            f"which is as much as can be known about why nothing else names "
            f"them.",
        )),
        ("What it must not be used for", shared["What it must not be used for"]),
        ("Provenance", shared["Provenance"]),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Report the shards, or one shard's people, without writing anything."""
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--shard", default="", metavar="PREFIX",
                    help="Report this shard's people instead of the summary.")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    index = build_index(Paths(args.build), verbose=args.verbose)
    shards = index.shards()
    if not args.shard:
        alone = sum(1 for key in index.members
                    if len({str(index.records[rid].get("source", ""))
                            for rid in index.members[key]}) == 1)
        print(f"{len(index.members):,} people, {len(shards):,} shards, "
              f"largest {max((s.records for s in shards), default=0):,} "
              f"records")
        print(f"{alone:,} named by one source only")
        return 0
    wanted = [shard for shard in shards if shard.name == args.shard]
    if not wanted:
        print(f"no such shard: {args.shard}")
        return 1
    for entry in people(wanted[0], index):
        print(f"{entry.address}\t{entry.key[0]}\t{entry.key[1]}\t"
              f"{','.join(entry.sources)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
