# -*- coding: utf-8 -*-
"""Who is attested by more than one source, and what that question costs.

    python3 -m analysis.person_resolution -v

Seventeen linkages join a source to a source.  This module asks the question
they cannot answer between them -- *how many people does this study see at
all, and how many of them does more than one source name* -- and it asks it
once, over every record in the corpus, rather than by adding the 27 linkages up.

Why the linkages cannot be added up
------------------------------------
:mod:`analysis.link_all` is **hub and spoke**.  Every linkage has one of the
two principal lists on one side, so of the 105 unordered pairs the fifteen
datasets admit, 27 exist and 78 do not (``triangulate.all_against_all`` forms
those 78 in memory for one comparison, and writes none of them).  There is no ``romano__miletic``, no
``cendo__auschwitz``, no cross-reference-to-cross-reference edge anywhere.
A person named by Romano and by Miletić and by neither principal list is, in
that design, structurally invisible.

That is a real limitation and this module's first job is to measure it rather
than to describe it.  The measurement is at the foot of the report and it is
small (the count is printed there, from the build).  Small is the useful answer -- it is what licenses the
hub-and-spoke design instead of excusing it -- but it could not have been known
without doing the work, and a referee is entitled to the number.

One global blocking pass, never an enumeration of source pairs
--------------------------------------------------------------
Enumerating pairs is the wrong shape and gets worse the more sources arrive:
fifteen datasets already admit 105 pairs.  So nothing here iterates over pairs of
sources.  Every record in the corpus is put into a block by its **compared
name** -- the same folded, part-sorted key :mod:`linkkit.keys` gives the
linkage -- and records are compared only inside a block.  That is linear in the
corpus rather than quadratic in the sources, it yields every source pair as a
by-product, and it is the standard entity-resolution shape.

The identity this module uses, and why it is not the closure
------------------------------------------------------------
**A person is a compared name plus a stated birth year.**  That is exactly the
key :mod:`analysis.triangulate` already uses, deliberately: a study should have
one notion of "the same person" and not two that drift.  A record with no birth
year does not take part, which is a real cost -- five sixths of the Miletić
rosters are excluded by it -- and it is stated with every figure below.

The obvious alternative was tried first and is reported here as a diagnostic
rather than adopted, because trying it is what settled the question.  Load the
17 pair files, treat each link as an edge, take connected components, call each
component a person.  The result:

    150,010 edges over 159,411 records give 53,719 components.  55.5% of the
    records sit in a plain component of two, which is the healthy case.  But
    1,424 components hold more than ten records, and between them they hold
    36,695 records -- **23.0% of every record the linkage touches**.  The
    largest holds 288.

Those large components are not people.  The seventh largest holds 136 records
of *Milan Popović*, from four datasets, with different fathers, different birth
places and birth years from 1905 to 1926.  Nothing joined those 136 records to
each other; the closure joined them, one generous pairwise link at a time.
A ~ B and B ~ C does not make A ~ C, and connected components assert that it
does.

This is why the closure is computed, reported and refused.  The size
distribution is the evidence, and it is printed in full rather than summarized,
because a count of components looks perfectly reasonable and only the
distribution shows the defect.

MAX_COMPONENT is the declared threshold and it is the number of datasets, ten.
The justification is structural, not tuned: a component larger than the number
of sources must contain at least one record twice from a single source.  That
may be legitimate -- lists do repeat people -- so exceeding it is not called an
error, it is called out separately and counted, which is what the size
distribution is for.

Three things that are not the same thing
----------------------------------------
"Found in two sources" is a claim about texts; "is the same person" is a claim
about the world.  Collapsing them is how a module like this goes wrong quietly,
so three categories are counted separately, over cross-source record pairs
inside a block:

``LINKED``
    A linkage joined these two records.

``CO-NAMED``
    Same compared name, same stated birth year, and no link.  Split in two,
    because the single figure hides the distinction the whole module is for:

    * *structural* -- the two sources have no linkage between them at all, so
      no matcher ever looked.  This is the hub-and-spoke gap: 1,456 record
      pairs, over 25 of the 28 missing source pairs.
    * *declined* -- a linkage does exist and did not join these two records,
      because the matcher wanted more than a name and a year.  53,618 record
      pairs.  This is not a gap; it is the matcher working.

``NAME COLLISION``
    Same compared name, both sources state a birth year, and the years differ.
    **957,694 record pairs** -- more than six times the number linked.

The third is not a nuisance to be filtered away.  It is the honest denominator
for the other two: in this material a shared South-Slavic name is overwhelmingly
two people, and the count says by how much.  A method that reported only the
first two would be reporting its successes without its opportunities.

What this module does not do
----------------------------
It does not produce a population estimate.  The k-source attestation profile
below is formally the input to multiple-systems estimation, and MSE on victim
lists is a live technique in this literature -- which is exactly why the
refusal is written down here rather than left implicit.  An estimated total for
Jasenovac is the single most contested number in the historiography; the
closure and independence assumptions MSE requires are not met by ten lists that
demonstrably copied from one another; and the project's neutrality rule governs
the question absolutely.  The counts are published, the inference is not, and
that boundary is a decision for the authors and not for this file.

It also does not say which source is right.  Where two datasets name a person
and state different things, both statements are reported at equal weight, here
as everywhere else in the package.
"""

from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence, Set, Tuple

from linkkit import keys

from analysis import corpus as corpus_module
from analysis import link_all
from analysis import pairs as pairs_module
from analysis import runner

Record = Dict[str, object]

#: ``(compared name, birth year)``.  The same key :mod:`analysis.triangulate`
#: uses; see the module docstring on why the study has one and not two.
PersonKey = Tuple[str, int]

#: A component larger than this is reported separately rather than counted as
#: a person.  It is the number of datasets, and the justification is in the
#: module docstring: beyond it a component must repeat a source.
MAX_COMPONENT = len(corpus_module.ALL_SOURCES)

#: Blocks above this size are not compared pairwise.  The within-block
#: comparison is quadratic, so one block of 919 records costs more than four
#: hundred thousand comparisons on its own, and the blocks that reach this size
#: are not names: they are the placeholders ``N N muškarac``, ``N N žena``,
#: ``N N dijete`` and ``N N.`` -- "unknown man", "unknown woman", "unknown
#: child" -- which no comparison of names could ever resolve.  The cap is
#: declared and every block it excludes is listed in the report by name and
#: size, so it can never quietly remove a real one.
MAX_BLOCK = 400


def person_key(rec: Record) -> Optional[PersonKey]:
    """The identity key, or ``None`` for a record that cannot take part.

    Deliberately the same construction as
    :func:`analysis.triangulate.person_key`, and the two are checked against
    each other on every run: :func:`main` compares this module's person count
    with triangulate's and fails if they have drifted apart.
    """
    year = keys.birth_year(rec)
    if not year:
        return None
    name = keys.name_key(rec, link_all.PRINCIPAL_CONFIG)
    if not name:
        return None
    return (name, year)


def _find(parent: Dict[str, str], node: str) -> str:
    """Union-find with path compression, iterative because the chains are long.

    A recursive version overflows the interpreter's stack on this data, which
    is itself a symptom worth noticing: the components are deep because the
    links chain, which is the finding the closure section reports.
    """
    root = node
    while parent[root] != root:
        root = parent[root]
    while parent[node] != root:
        parent[node], node = root, parent[node]
    return root


def closure(pairdir: str) -> Tuple[Dict[str, List[str]], int]:
    """Connected components over every link in every pair file.

    Returned so that it can be *shown to be unusable*, not so that it can be
    used.  See the module docstring.
    """
    parent: Dict[str, str] = {}
    edges = 0
    for name in sorted(os.listdir(pairdir)):
        if not name.endswith(".jsonl"):
            continue
        for row in pairs_module.read(os.path.join(pairdir, name)).links():
            for side in (row.left_id, row.right_id):
                parent.setdefault(side, side)
            left, right = _find(parent, row.left_id), _find(parent, row.right_id)
            if left != right:
                parent[right] = left
            edges += 1
    components: Dict[str, List[str]] = defaultdict(list)
    for node in parent:
        components[_find(parent, node)].append(node)
    return components, edges


def _triangulate_person_count(analysis_dir: str) -> Optional[int]:
    """What :mod:`analysis.triangulate` last counted, or ``None`` if it has not run.

    Read from the stats file rather than by importing and re-running
    triangulate, because the point is to compare two *computations* and not two
    calls to one function.  ``None`` when the file is absent is deliberate: in
    :data:`analysis.run_all.ORDER` triangulate runs first and the file will be
    there, but this module has to stay runnable on its own.
    """
    path = os.path.join(analysis_dir, "triangulate_stats.json")
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    value = payload.get("people", {}).get(
        "distinct_people_with_a_name_and_a_birth_year")
    return int(value) if value is not None else None


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    args = ap.parse_args(argv)
    run = runner.Run("person_resolution", args)

    # ---------------------------------------------------------- the blocking pass
    # One traversal of the corpus.  ``info`` is the only per-record state kept,
    # and it is three small values rather than the record, because the register
    # alone is 657,101 records and this module has no use for their fields.
    info: Dict[str, Tuple[str, str, int]] = {}
    blocks: Dict[str, List[str]] = defaultdict(list)
    for source in corpus_module.ALL_SOURCES:
        for rec in run.corpus.get(source):
            name = keys.name_key(rec, link_all.PRINCIPAL_CONFIG)
            if not name:
                continue
            rid = str(rec["record_id"])
            info[rid] = (source, name, keys.birth_year(rec) or 0)
            blocks[name].append(rid)
    run.log(f"{len(info):,} records with a comparable name "
            f"in {len(blocks):,} blocks")

    oversized = sorted(((len(ids), name) for name, ids in blocks.items()
                        if len(ids) > MAX_BLOCK), reverse=True)

    # ------------------------------------------- the closure, computed to be refused
    components, edges = closure(run.paths.pairs)
    sizes = Counter(len(members) for members in components.values())
    in_components = sum(size * count for size, count in sizes.items())
    over = {size: count for size, count in sizes.items() if size > MAX_COMPONENT}
    run.log(f"closure: {edges:,} edges, {len(components):,} components, "
            f"{sum(over.values()):,} larger than {MAX_COMPONENT}")

    # ----------------------------------------------------------- the three categories
    # Only cross-source pairs are counted.  A source that lists the same person
    # twice is a fact about that source, not two sources agreeing, and folding
    # it in here would inflate every figure below.
    configured = {tuple(sorted((link.left, link.right)))
                  for link in link_all.linkages()}
    linked_pairs: Set[Tuple[str, str]] = set()
    for name in sorted(os.listdir(run.paths.pairs)):
        if name.endswith(".jsonl"):
            for row in pairs_module.read(
                    os.path.join(run.paths.pairs, name)).links():
                low, high = sorted((row.left_id, row.right_id))
                linked_pairs.add((low, high))

    n_linked = 0
    gap: Counter = Counter()
    declined: Counter = Counter()
    collision: Counter = Counter()
    for name, ids in blocks.items():
        if len(ids) < 2 or len(ids) > MAX_BLOCK:
            continue
        for i, first in enumerate(ids):
            source_a, _, year_a = info[first]
            for second in ids[i + 1:]:
                source_b, _, year_b = info[second]
                if source_a == source_b:
                    continue
                sources = tuple(sorted((source_a, source_b)))
                if tuple(sorted((first, second))) in linked_pairs:
                    n_linked += 1
                elif year_a and year_b and year_a == year_b:
                    (gap if sources not in configured else declined)[sources] += 1
                elif year_a and year_b:
                    collision[sources] += 1

    # --------------------------------------------- attestation, and the reconciliation
    people: Dict[PersonKey, Set[str]] = defaultdict(set)
    for rid, (source, name, year) in info.items():
        if year:
            people[(name, year)].add(source)
    profile = Counter(len(named_by) for named_by in people.values())

    # The check that keeps the study's two multi-source views from drifting.
    # It is not decoration: this module and triangulate compute the same key by
    # different routes, so if they ever disagree one of them is wrong, and the
    # run stops rather than publishing both.
    stated = _triangulate_person_count(run.paths.analysis)
    if stated is not None and stated != len(people):
        raise SystemExit(
            f"person_resolution counts {len(people):,} people with a name and "
            f"a birth year; analysis.triangulate's stats file says "
            f"{stated:,}. These are the same key computed two ways and they "
            f"have drifted apart. Fix one of them before quoting either.")

    # The number the hub-and-spoke design cannot reach: a person named by two
    # or more datasets, no two of which the study has a linkage between.
    invisible = 0
    for named_by in people.values():
        if len(named_by) < 2:
            continue
        listed = sorted(named_by)
        if not any(tuple(sorted((a, b))) in configured
                   for i, a in enumerate(listed) for b in listed[i + 1:]):
            invisible += 1

    unique: Dict[str, Dict[str, object]] = {}
    for source in corpus_module.ALL_SOURCES:
        total = alone = 0
        for _, (src, name, year) in info.items():
            if src != source or not year:
                continue
            total += 1
            if people[(name, year)] == {source}:
                alone += 1
        unique[source] = {
            "records_with_a_name_and_a_birth_year": total,
            "named_by_no_other_dataset": alone,
            "named_by_no_other_dataset_pct": runner.pct(alone, total, 2),
        }

    # ------------------------------------------------------------------- stats
    run.stats["blocking"] = {
        "records_with_a_comparable_name": len(info),
        "blocks": len(blocks),
        "blocks_of_one": sum(1 for ids in blocks.values() if len(ids) == 1),
        "max_block": MAX_BLOCK,
        "blocks_over_the_cap": [{"name": name, "records": size}
                                for size, name in oversized],
    }
    run.stats["hub_and_spoke"] = {
        "datasets": len(corpus_module.ALL_SOURCES),
        "unordered_pairs_possible": len(corpus_module.ALL_SOURCES)
        * (len(corpus_module.ALL_SOURCES) - 1) // 2,
        "linkages_configured": len(configured),
        "source_pairs_with_no_linkage":
            len(corpus_module.ALL_SOURCES)
            * (len(corpus_module.ALL_SOURCES) - 1) // 2 - len(configured),
    }
    run.stats["transitive_closure"] = {
        "adopted": False,
        "why_not": "components chain: a component of 136 Milan Popovic "
                   "records was joined one generous pairwise link at a time",
        "link_edges": edges,
        "records_touched": in_components,
        "components": len(components),
        "max_component": MAX_COMPONENT,
        "components_over_the_maximum": sum(over.values()),
        "records_in_those": sum(size * count for size, count in over.items()),
        "records_in_those_pct": runner.pct(
            sum(size * count for size, count in over.items()), in_components, 2),
        "largest_component": max(sizes) if sizes else 0,
        "size_distribution": {str(size): sizes[size] for size in sorted(sizes)},
    }
    run.stats["categories"] = {
        "linked": n_linked,
        "co_named_structural_gap": sum(gap.values()),
        "co_named_matcher_declined": sum(declined.values()),
        "name_collision": sum(collision.values()),
        "structural_gap_by_source_pair": {
            f"{a}__{b}": count for (a, b), count in sorted(gap.items())},
    }
    run.stats["attestation"] = {
        "distinct_people_with_a_name_and_a_birth_year": len(people),
        "named_by_k_datasets": {str(k): profile[k] for k in sorted(profile)},
        "named_by_two_or_more": sum(count for k, count in profile.items()
                                    if k >= 2),
        "no_configured_linkage_can_see_them": invisible,
        "per_dataset": unique,
    }
    run.stats["population_estimate"] = {
        "computed": False,
        "why_not": "the k-source profile is the input to multiple-systems "
                   "estimation; the closure and independence assumptions are "
                   "not met by ten lists that copied from each other, and an "
                   "estimated total for Jasenovac is the most contested "
                   "number in this historiography. The counts are published, "
                   "the inference is not.",
    }

    # ------------------------------------------------------------------ report
    run.report.paragraph(
        "Every record in the fifteen datasets is put in a block by its compared "
        "name and compared only inside that block. Nothing here iterates over "
        "pairs of sources: fifteen datasets admit 105 of them and the study "
        "runs 27, so the pairs that do not exist are found as a by-product rather "
        "than looked for.")

    run.report.heading("the shape of the linkage")
    run.report.kv("datasets", len(corpus_module.ALL_SOURCES))
    run.report.kv("unordered source pairs possible",
                  run.stats["hub_and_spoke"]["unordered_pairs_possible"])
    run.report.kv("linkages configured", len(configured))
    run.report.kv("source pairs with no linkage at all",
                  run.stats["hub_and_spoke"]["source_pairs_with_no_linkage"],
                  "every linkage has a principal list on one side")

    run.report.heading("blocking")
    run.report.kv("records with a comparable name", len(info))
    run.report.kv("blocks", len(blocks))
    run.report.kv("blocks holding one record",
                  run.stats["blocking"]["blocks_of_one"])
    run.report.paragraph(
        f"Blocks larger than {MAX_BLOCK} are not compared pairwise, and every "
        "one of them is listed here so that the cap cannot quietly exclude a "
        "real name. They are placeholders rather than names -- the sources' "
        "own way of recording an unidentified person -- and no comparison of "
        "names could resolve them.")
    for size, name in oversized:
        run.report.line(f"  {size:6,}  {name}")

    run.report.heading("the transitive closure, and why it is not used")
    run.report.paragraph(
        "Treating every link as an edge and taking connected components is the "
        "obvious way to turn 27 pairwise linkages into people. It is "
        "computed here so that it can be shown not to work, because the "
        "failure is invisible in a summary count and plain in a size "
        "distribution.")
    run.report.kv("link edges", edges)
    run.report.kv("records touched", in_components)
    run.report.kv("components", len(components))
    run.report.kv("largest component", max(sizes) if sizes else 0)
    run.report.kv(f"components larger than {MAX_COMPONENT}", sum(over.values()))
    run.report.kv("records in those",
                  run.stats["transitive_closure"]["records_in_those"],
                  f"{run.stats['transitive_closure']['records_in_those_pct']}%"
                  " of every record the linkage touches")
    run.report.paragraph(
        "A ~ B and B ~ C does not make A ~ C. Nothing joined the members of "
        "the largest components to each other; the closure joined them, one "
        "pairwise link at a time. This study's person is therefore the "
        "compared name plus a stated birth year -- the key "
        "analysis.triangulate already uses -- and not a component.")
    run.report.blank()
    run.report.table(
        ["component size", "components", "records", "% of records touched"],
        [[size, sizes[size], size * sizes[size],
          runner.pct(size * sizes[size], in_components, 2)]
         for size in sorted(sizes)])

    run.report.heading("linked, co-named, name collision")
    run.report.paragraph(
        "Counted over cross-source record pairs inside a block. A source that "
        "lists the same person twice is a fact about that source, not two "
        "sources agreeing, so same-source pairs are excluded throughout.")
    run.report.kv("linked", n_linked, "a linkage joined these two records")
    run.report.kv("co-named, structural", sum(gap.values()),
                  "same name and birth year; the two sources have no linkage")
    run.report.kv("co-named, matcher declined", sum(declined.values()),
                  "a linkage exists and wanted more than a name and a year")
    run.report.kv("name collision", sum(collision.values()),
                  "same name, both state a birth year, the years differ")
    run.report.paragraph(
        "The last is the honest denominator for the first two rather than a "
        "nuisance to be filtered away: in this material a shared name is "
        "overwhelmingly two people, and this is by how much. Nothing here "
        "asserts that any pair is or is not the same person.")
    run.report.blank()
    run.report.paragraph(
        "The structural figure, by source pair. These are the linkages the "
        "hub-and-spoke design does not have, and this is what they would have "
        "had to look at.")
    run.report.table(
        ["source pair", "co-named record pairs"],
        [[f"{a}__{b}", count] for (a, b), count in gap.most_common()])

    run.report.heading("attestation")
    run.report.paragraph(
        "A person is a compared name and a stated birth year. A record with no "
        "birth year does not take part at all, and the datasets differ "
        "enormously in whether they give one, so a dataset's small showing "
        "here may be a fact about what it records rather than about who it "
        "names. The participation column of analysis.triangulate's report is "
        "the place to read that off.")
    run.report.kv("people with a name and a birth year", len(people))
    run.report.kv("named by two or more datasets",
                  run.stats["attestation"]["named_by_two_or_more"])
    run.report.kv("of those, no configured linkage can see them", invisible,
                  "the measured cost of the hub-and-spoke design")
    run.report.blank()
    run.report.table(
        ["datasets naming them", "people"],
        [[k, profile[k]] for k in sorted(profile)])
    run.report.blank()
    run.report.paragraph(
        "Per dataset: of its records that carry both a name and a birth year, "
        "how many no other dataset names. That fraction is what each list "
        "uniquely contributes, and it is not a quality measure -- the "
        "Auschwitz certificates score highest precisely because they record a "
        "population the other nine were not compiled to cover.")
    run.report.table(
        ["dataset", "with a name and a year", "named by no other", "%"],
        [[source,
          unique[source]["records_with_a_name_and_a_birth_year"],
          unique[source]["named_by_no_other_dataset"],
          unique[source]["named_by_no_other_dataset_pct"]]
         for source in corpus_module.ALL_SOURCES])

    run.report.heading("what is deliberately not computed")
    run.report.paragraph(
        "The table above is formally the input to multiple-systems estimation, "
        "and no estimate is made from it. The closure and independence "
        "assumptions that method requires are not met by ten lists that "
        "demonstrably copied from one another, and an estimated total for "
        "Jasenovac is the most contested number in this historiography. The "
        "counts are published; the inference is not, and it is not this "
        "module's to make.")

    return run.write()


if __name__ == "__main__":
    raise SystemExit(main())
