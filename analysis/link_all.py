# -*- coding: utf-8 -*-
"""Run the linkage over every configured pair of sources.

    python3 -m analysis.link_all -v
    python3 -m analysis.link_all --only jms__mg64 --only jms__miletic

This is the only script in the package that links anything.  Everything
downstream reads the pair files it writes (:mod:`analysis.pairs`), so a
question like "how many pairs are there" has exactly one answer in this study
and it is the number in these files.

The 27 linkages
---------------
**One principal linkage.**  ``jms__mg64``: the Jasenovac Memorial Site list
against the whole 1964 register.  The register is *not* pre-filtered to the
records it already assigns to the camps, because both directions are results:
a pair where the register also says Jasenovac corroborates the placement, and a
pair where it says somewhere else does not.  Filtering first would leave only
the second kind and make the linkage look like a disagreement-finding machine.

**Twenty-six cross-reference linkages.**  Each principal list against each of
the thirteen other sources.  These are what make any part of the linkage
checkable, and they are also what make the size of the *unchecked* part
measurable; :mod:`analysis.verifiability` does both from these files.

One configuration, on both sides alike
--------------------------------------
All 27 linkages use the same settings (``PRINCIPAL_CONFIG`` and
``CROSSREF_CONFIG`` describe identically): the same set of name tokens, plus
agreement on father's name, birth year and birth place, where each of the three
may also be satisfied by an *alternative reading* the source itself records,
and each may be blank -- on EITHER record (``empty_forgiven_on_left_only`` is
off since 2026-09-26).  A field is compared, and can corroborate, only where
both records state it (:func:`linkkit.keys.compared_fields`).  The tolerance is
symmetric, so which source goes on the left no longer changes the pairs; until
2026-09-26 it was one-sided and the sparser source was put on the left.

No source is penalized for a field it does not record at all.  The sources
differ enormously in this respect: the Miletić rosters give a birth year for
about one record in six but a father's name for one in three; the Auschwitz
certificates give a birth year and a birthplace for almost every entry and a
father's name for none.  Requiring what a source does not have would be a
silent decision not to consult it.

What this does *not* do is guarantee that every pair rests on more than a name.
A pair in which neither record states a field the other states matches on name
alone, and for common South-Slavic names that is a homonym more often than a
person.  Such pairs are not excluded here -- excluding them would hide how many
there are -- they are counted separately: :mod:`analysis.verifiability` tiers
every pair by how many corroborating fields were actually compared.

``match_all`` is on for every linkage.  Keeping every qualifying candidate
rather than the best one is what allows the records with *more than one*
plausible counterpart to be counted, and a pair asserts nothing about identity.

Cost
----
The register holds 657,101 records and is grouped fourteen times, once per
linkage that involves it.  ``--reuse`` skips any linkage whose pair file is
already present and was made from the same configuration and the same number of
records on both sides; it is for iterating on the analyses, not for producing a
result, and a run that reused anything says so in its report.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit import campplace, fate, keys
from linkkit.config import LinkConfig
from linkkit.linkage import link_records

from analysis import corpus as corpus_module
from analysis import parallel
from analysis import pairs as pairs_module
from analysis import paths as paths_module
from analysis import runner

#: The principal linkage's settings.  Every relaxation here is deliberate and
#: each is reported separately in the outputs; see the module docstring.
PRINCIPAL_CONFIG = LinkConfig(
    compare_father_names=True,
    compare_birth_years=True,
    compare_birth_places=True,
    prepare_names=True,
    sort_name_parts=True,
    max_birth_year_difference=0,
    # accept a value the source records among its alternative readings
    allow_alternative_father_name=True,
    allow_alternative_birth_year=True,
    allow_alternative_birth_place=True,
    # a father given as an initial is compatible with a name it begins, and
    # earns no corroboration (keys.father_initial, keys.compared_fields)
    allow_initial_father_name=True,
    # accept a pair where EITHER record leaves the field blank (symmetric since
    # 2026-09-23; before that only the left, which is why orientation mattered)
    allow_empty_father_name=True,
    allow_empty_birth_year=True,
    allow_empty_birth_place=True,
    # Keep EVERY qualifying counterpart, not the best one per left-hand record.
    #
    # Deciding that two register rows describe one person is an identity
    # judgment, and this package makes none: "Nothing in this module decides
    # that two records *are* the same person."  Keeping one of several equally
    # qualified counterparts made that judgment anyway, silently, and -- with no
    # fuzzy method set anywhere in this study -- by sort order alone.  For 1,528
    # list records more than one register row qualifies; for 145 of them the
    # candidates do not all place the death alike, so the alphabet decided
    # whether those people appeared among the differing-place cases.
    #
    # The old behavior was also asymmetric, which is what settled it: where
    # several LIST records matched one register row, every one of them became a
    # pair (155 register rows appear in more than one pair), while several
    # REGISTER rows matching one list record were collapsed to one.  No
    # principle produces that.  Every record pair that passes the comparison is
    # now a pair, in both directions, and whether two of them are one person is
    # left to the historian -- which is what the paper says the pipeline does.
    #
    # Consequence to carry: the pair count no longer equals the count of
    # distinct list records.  43,379 list records still link (coverage is
    # unchanged); they now yield 45,085 pairs.
    match_all=True,
)

#: The cross-reference settings are the principal ones with every candidate
#: kept rather than only the best.  Deliberately not a second, separately
#: maintained configuration: the two runs differ in what is being asked of
#: them, not in how a pair is judged, and a reader comparing the tables should
#: not have to check whether a difference in the numbers comes from a
#: difference in the settings.
CROSSREF_CONFIG = PRINCIPAL_CONFIG.but(match_all=True)

#: The cross-reference sources that are *larger* than one of the principal
#: lists, and which one.
#:
#: For fifteen of the sixteen linkages the question does not arise: every
#: cross-reference source is smaller than both principal lists, so putting it
#: on the left satisfies the rule without anybody having to think about it, and
#: for eight years nobody did.  The znaci.org rosters break that.  They hold
#: 139,861 records against the Jasenovac list's 83,837, so ``znaci`` goes on
#: the *right* of that one linkage and on the left of the register's, and the
#: pair file is named ``jms__znaci`` accordingly.
#:
#: Declared rather than derived, because :func:`linkages` is a description of
#: the study that can be read without loading 657,101 records, and because a
#: declaration that goes stale is caught: :func:`_check_orientation` compares
#: the real counts on every run and stops it.  So this table cannot quietly
#: come to disagree with the corpus -- it can only be wrong loudly.
LARGER_THAN_PRINCIPAL: Dict[str, Sequence[str]] = {
    "znaci": ("jms",),
}


#: The two orientations a build can be linked in.  ``published`` is the rule
#: above; ``reversed`` puts the principal list on the left of every
#: cross-reference linkage, the question ``orientation/`` asks (task 23).
ORIENTATIONS: Tuple[str, ...] = ("published", "reversed")


def orientation() -> str:
    """The orientation this process links and reads in (``JRL_ORIENTATION``).

    Read on every call, not once at import, so that one process can read a
    published build and then a reversed one (``matchstats`` does) and go back
    again.  Until 2026-09-29 the reversal was a run-time patch of
    :data:`LARGER_THAN_PRINCIPAL` and :func:`_check_orientation` that could not
    be undone and that nothing recorded: a reversed build was
    indistinguishable from a published one by its files, and "a digest cannot
    see a run-time override" was a standing warning.  Now it is a named
    setting, written into every stats file's provenance
    (:meth:`analysis.runner.Run.provenance`), and a run refuses a build linked
    the other way round (:func:`analysis.runner.check_orientation_of_build`).
    """
    value = os.environ.get("JRL_ORIENTATION", "published") or "published"
    if value not in ORIENTATIONS:
        raise SystemExit(f"JRL_ORIENTATION={value!r}: expected one of "
                         f"{', '.join(ORIENTATIONS)}")
    return value


def _larger_than_principal() -> Dict[str, Sequence[str]]:
    if orientation() == "reversed":
        return {source: corpus_module.PRINCIPAL_SOURCES
                for source in corpus_module.CROSSREF_SOURCES}
    return LARGER_THAN_PRINCIPAL


def crossref_pair(source: str, principal: str) -> Sequence[str]:
    """``(left, right)`` for one cross-reference linkage, sparser side first.

    Every module that reads a cross-reference pair file goes through this, so
    that the file name, the order the records are loaded in and the order the
    linkage was run in are one decision rather than five copies of it.

    >>> tuple(crossref_pair("miletic", "jms"))
    ('miletic', 'jms')
    >>> tuple(crossref_pair("znaci", "jms"))
    ('jms', 'znaci')
    >>> tuple(crossref_pair("znaci", "mg64"))
    ('znaci', 'mg64')
    """
    if principal in _larger_than_principal().get(source, ()):
        return principal, source
    return source, principal


@dataclass(frozen=True)
class Linkage:
    """One configured linkage: which two sources, under which settings, why."""

    left: str
    right: str
    config: LinkConfig
    purpose: str

    @property
    def name(self) -> str:
        return f"{self.left}__{self.right}"


def linkages() -> List[Linkage]:
    """Every linkage the study runs, in the order they are reported.

    The sparser source is on the left in each one; see the module docstring on
    why that is the whole of the orientation rule.  For the principal linkage
    that is the Jasenovac list, and for fifteen of the sixteen others it is the
    cross-reference source.  The sixteenth is ``jms__znaci``, where the
    cross-reference source is the larger of the two and the rule therefore puts
    it on the right; :func:`crossref_pair` is where that is decided, and every
    module that reads a pair file asks it rather than assuming.

    "Sparser" is applied here at the level of the *source*, and what is checked
    at run time is the record count: :func:`_check_orientation` fails the run if
    any left-hand source is the larger of the two.  That is a weaker statement
    than it looks, and the difference was found by measuring rather than by
    reading.  The tolerance ``allow_empty_*`` grants is per *field*, so the
    orientation that matters is per field too, and source-level order does not
    imply it.  In thirteen of the seventeen it happens to: the left-hand source
    leaves each of the three compared fields blank at least as often as the
    right-hand one does.  In four it does not.

    * ``pizzuti__jms`` -- Pizzuti states a father's name for 93.3% of its
      records against the Jasenovac list's 78.1%.
    * ``auschwitz__jms`` and ``auschwitz__mg64`` -- the certificates state a
      birth year for 99.9% and a birth place for 100.0%, which is above both
      principal lists on the year and above the Jasenovac list on the place.
      They state no father's name at all, so on that field they are as sparse
      as a source can be, and the exception is confined to the other two.
    * ``jms__znaci`` -- the one linkage where a cross-reference source is the
      larger by record count, and the Jasenovac list, put on the left by the
      rule, turns out to be the fuller side on all three fields.

    In each of the four, putting the sparser source on the left withholds the
    blank tolerance from the side that would have used it, and the linkage is
    the stricter for it.  Reversing one does not relax it into a superset
    either: the two orientations select overlapping but different sets of
    links, because each forgives blanks on a different side.  Nothing is
    reversed -- one orientation rule applied everywhere is worth more than
    seventeen defended individually -- but the rule is not the field-level
    statement the module docstring's examples might be read as making, and this
    is where it stops being one.

    Neither half of that has to be taken on trust.  The record-count rule is
    enforced on every run by :func:`_check_orientation`.  The field-level
    reading is readable off the "what each source states, field by field" table
    that :mod:`analysis.inventory_table` prints, which is where all four were
    found.
    """
    out = [Linkage(
        "jms", "mg64", PRINCIPAL_CONFIG,
        "the two principal lists against each other")]
    for source in corpus_module.CROSSREF_SOURCES:
        for principal in corpus_module.PRINCIPAL_SOURCES:
            left, right = crossref_pair(source, principal)
            out.append(Linkage(
                left, right, CROSSREF_CONFIG,
                f"{corpus_module.TITLES[source]} against "
                f"{corpus_module.TITLES[principal]}"))
    return out


def _remove_unconfigured(paths, configured: List[Linkage], log) -> List[str]:
    """Delete pair files in the build that no configured linkage produces.

    The pairs directory is read by glob -- :func:`analysis.pairs.available`
    returns whatever is on disk -- so every downstream count is taken over the
    files that are *present*, not over the linkages that are *configured*.  A
    file left behind by an earlier run with different settings is therefore not
    inert: it silently joins the evidence.

    It did.  An earlier version of :func:`linkages` put the principal list on
    the left of the cross-reference runs, and wrote ``jms__hbl`` and
    ``jms__romano``.  The orientation rule was then reversed -- the sparser
    source goes left, see the module docstring -- and the new run wrote
    ``hbl__jms`` and ``romano__jms`` beside them instead of over them.  Both
    orientations of both linkages then sat in the directory, and every module
    that counts "records appearing in a link" counted the stale pairs too.

    The directory is therefore owned by a full run: anything in it that this
    configuration does not produce is removed, and the removal is reported
    rather than done quietly.  A ``--only`` run owns nothing and removes
    nothing, because the linkages it was not asked to run are not stale.
    """
    if not os.path.isdir(paths.pairs):
        return []
    keep = {f"{link.name}.jsonl" for link in configured}
    removed = []
    for name in sorted(os.listdir(paths.pairs)):
        if name.endswith(".jsonl") and name not in keep:
            os.remove(os.path.join(paths.pairs, name))
            removed.append(os.path.splitext(name)[0])
            log(f"removed stale pair file: {name}")
    return removed


def _check_orientation(name: str, left_n: int, right_n: int) -> None:
    """Fail the run if a linkage has been set up the wrong way round.

    ``allow_empty_*`` forgives a blank on the left-hand record only, so the
    orientation is not a presentational choice: it decides which source is
    allowed to be silent about a field, and therefore which pairs exist.  The
    rule is stated in the module docstring and was, until this check existed,
    enforced by nothing but the order of the arguments in :func:`linkages`.

    Reversing an orientation has already gone wrong once here, and quietly --
    see :func:`_remove_unconfigured`, which exists because a reversal left both
    orientations of two linkages in the pairs directory at the same time.  That
    guard catches the stale *file*; this one catches the stale *argument*.  A
    swap that produced no leftover file -- editing :func:`linkages` in place --
    would have passed the first and been invisible.

    The comparison is on record count, which is the reading of "sparser" the
    rule can actually enforce cheaply and which holds for all seventeen.  It is
    not the field-level reading; see :func:`linkages` for the one linkage where
    the two disagree.

    It is also what keeps :data:`LARGER_THAN_PRINCIPAL` honest.  That table
    says which cross-reference source outnumbers which principal list, and it
    is a declaration, not a measurement; if a re-parse or a change to the run
    selection made it false, this check is what says so, by name, instead of
    letting the linkage run the wrong way round.
    """
    if orientation() == "reversed":
        return      # deliberately the other way round; see orientation()
    if left_n > right_n:
        raise SystemExit(
            f"{name}: the left-hand source has {left_n:,} records and the "
            f"right-hand one {right_n:,}. The sparser source goes on the left "
            f"because allow_empty_* forgives blanks on the left record only, "
            f"so this orientation would change which pairs are found. See the "
            f"module docstring of analysis.link_all.")


def _reusable(path: str, linkage: Linkage, left_n: int, right_n: int) -> bool:
    """True if the pair file on disk was made from this exact input.

    Compares the stored configuration and both record counts.  It cannot detect
    a source that changed without changing its record count, which is why
    ``--reuse`` is off by default and why a run that used it says so.
    """
    if not os.path.exists(path):
        return False
    try:
        existing = pairs_module.read(path)
    except SystemExit:
        return False
    return (existing.config == linkage.config.describe()
            and existing.left_records == left_n
            and existing.right_records == right_n)


def _inferred_place(rec) -> bool:
    return bool((rec.get("extra") or {}).get("birth_place_inferred"))


def _death_place_kind(rec, place: str) -> str:
    """:func:`linkkit.campplace.classify_place`, except that a camp is a place
    of DEATH only when the record states a death -- in its fate or by a year.
    A wartime roster's camp is where the person was held: presence, not death
    (the rule of :func:`analysis.verifiability.external_verdict`; found by a
    referee's reading 2026-10-03, when Miletić's rosters were counted here as
    naming the camp as the place of death)."""
    kind = campplace.classify_place(place)
    # The two principal lists are lists of the dead: the list places every
    # death at the camp by construction, and the register's camp is read as
    # a death by internal_verdict too.  Exempting them keeps Table 4's
    # principal cell equal to the headline (it read 2,478 against 2,484 on
    # the first build with the rule, from six list records with no fate field).
    if rec.get("source") in ("jms", "mg64"):
        return kind
    if kind == "camp" and fate.record_fate(rec) != fate.DIED:
        year = str(rec.get("death_year", "") or "").strip()[:4]
        if not (year.isdigit() and len(year) == 4):
            return "none"
    return kind


def death_comparison(pairs) -> Dict[str, int]:
    """How a set of linked record pairs compares on the death.

    ``pairs`` yields ``(left_record, right_record)``.  A death place differs
    when both records name one and the two are not the same place, all the
    Jasenovac sites counting as one -- the review tool's reading
    (``export.pairbook.DIFFERING``, written on the same
    :mod:`linkkit.campplace`, and tested to agree with it).  A fate differs
    when one record states a death and the other a survival
    (:func:`linkkit.fate.record_fate`); a record silent on either counts in
    neither.  A camp counts as a place of death only where the record states a
    death (:func:`_death_place_kind`).  Shared by Table 4's columns and the all-against-all comparison
    in :mod:`analysis.triangulate`, so that the two cannot count differently.
    """
    out = {"pairs": 0, "places_comparable": 0, "places_differ": 0,
           "fates_comparable": 0, "fates_differ": 0}
    for left_rec, right_rec in pairs:
        out["pairs"] += 1
        lp = str(left_rec.get("death_place", "")).strip()
        rp = str(right_rec.get("death_place", "")).strip()
        lk, rk = _death_place_kind(left_rec, lp), _death_place_kind(right_rec, rp)
        if lk != "none" and rk != "none":
            out["places_comparable"] += 1
            if lk != rk or (lk == "elsewhere" and not campplace.places_compatible(lp, rp)):
                out["places_differ"] += 1
        lf, rf = fate.record_fate(left_rec), fate.record_fate(right_rec)
        if fate.UNKNOWN not in (lf, rf):
            out["fates_comparable"] += 1
            if lf != rf:
                out["fates_differ"] += 1
    return out


def death_disagreements(pairset, left, right) -> Tuple[int, int]:
    """``(death places differ, fates differ)`` over a linkage's pairs:
    Table 4's two columns (2026-10-03).  See :func:`death_comparison`."""
    c = death_comparison((a, b) for a, b, _row in pairset.resolve(left, right))
    return c["places_differ"], c["fates_differ"]


def _corroborated_by_an_inferred_place(pairset, left, right, config) -> int:
    """Pairs whose corroborating fields include a birth place one side inferred."""
    n = 0
    for left_rec, right_rec, _row in pairset.resolve(left, right):
        if not (_inferred_place(left_rec) or _inferred_place(right_rec)):
            continue
        if "birth_place" in keys.compared_fields(left_rec, right_rec, config):
            n += 1
    return n


# -- linking in parallel ---------------------------------------------------
#
# The linkages are independent: each reads two sources and writes its own pair
# file, so since 2026-09-29 they are formed by forked workers
# (:mod:`analysis.parallel`).  Everything *reported* -- the statistics below,
# the order of rows, the log -- is still computed here, in the configured
# order, from the pair sets the workers return.

def _link_one(job):
    """Form one linkage in a worker: link, write its pair file, return the set."""
    link, left, right, path, verbose = job
    config = link.config.but(verbose=verbose)
    result = link_records(left, right, config)
    pairset = pairs_module.from_result(link.left, link.right, result)
    pairs_module.write(path, pairset)
    return pairset


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("--only", action="append", metavar="LEFT__RIGHT",
                    help="Run only this linkage; repeatable.  "
                         "Names are as in the report, e.g. jms__mg64.")
    ap.add_argument("--reuse", action="store_true",
                    help="Skip linkages whose pair file already matches the "
                         "configuration and input sizes.  For iteration only.")
    args = ap.parse_args(argv)

    run = runner.Run("link_all", args)
    if orientation() == "reversed" and os.path.abspath(run.paths.root) == os.path.abspath(
            paths_module.DEFAULT_BUILD):
        # analysis.pairs.available globs the pairs directory, so reversed pair
        # files in the real build would silently join the published evidence
        raise SystemExit("a reversed linkage is never written into the real build: "
                         "pass --build pointing at a scratch root (orientation/)")
    wanted = set(args.only or ())
    configured = linkages()
    if wanted:
        unknown = wanted - {link.name for link in configured}
        if unknown:
            raise SystemExit(
                f"unknown linkage(s): {', '.join(sorted(unknown))}\n"
                f"known: {', '.join(link.name for link in configured)}")
        configured = [link for link in configured if link.name in wanted]

    # Done before the linking, not after, so that a run interrupted half way
    # through still leaves a directory with nothing stale in it.
    removed = [] if wanted else _remove_unconfigured(
        run.paths, configured, run.log)

    rows = []
    per_linkage: Dict[str, Dict[str, object]] = {}
    reused: List[str] = []

    # Every source loaded here, before any worker forks, so that all of them
    # inherit it; then the linkages that are not reused are formed together.
    jobs: List = []
    planned: List = []
    for link in configured:
        left = run.corpus.get(link.left)
        right = run.corpus.get(link.right)
        _check_orientation(link.name, len(left), len(right))
        path = pairs_module.path_for(run.paths, link.left, link.right)
        if args.reuse and _reusable(path, link, len(left), len(right)):
            planned.append((link, left, right, path, None))
        else:
            run.log(f"{link.name}: linking {len(left):,} x {len(right):,}")
            planned.append((link, left, right, path, len(jobs)))
            jobs.append((link, left, right, path, run.verbose))
    formed = dict(enumerate(parallel.map_in_order(_link_one, jobs)))

    for link, left, right, path, job in planned:
        if job is None:
            pairset = pairs_module.read(path)
            reused.append(link.name)
            run.log(f"{link.name}: reused {len(pairset.rows)} rows from {path}")
        else:
            pairset = formed[job]
            run.log(f"{link.name}: {len(pairset.links()):,} links, "
                    f"{len(pairset.review()):,} in the review zone")

        stats = dict(pairset.stats)
        # Recomputed from the rows rather than taken from the linkage stats, so
        # that a reused file and a fresh one are summarized the same way.
        links = pairset.links()
        stats.update({
            "links": len(links),
            "review_pairs": len(pairset.review()),
            "distinct_left_linked": len({r.left_id for r in links}),
            "distinct_right_linked": len({r.right_id for r in links}),
            "links_via_alternative": sum(1 for r in links if r.via_alternative),
            # formed only through a part of a hyphenated name, counted apart
            "links_via_name_part": sum(1 for r in links if r.name_part),
            # pairs whose corroboration counts a birth place that one side
            # INFERRED (a Miletic document's village, a memorial book's village
            # heading) rather than printed: it still counts, by the author's
            # decision of 2026-09-28, and is reported so that it can be told apart
            "links_corroborated_by_an_inferred_birth_place":
                _corroborated_by_an_inferred_place(pairset, left, right, link.config),
            "links_where_the_death_places_differ": None,
            "links_where_the_fates_differ": None,
            "left_records": pairset.left_records,
            "right_records": pairset.right_records,
            "pair_file": os.path.relpath(path, run.paths.root),
            "purpose": link.purpose,
        })
        (stats["links_where_the_death_places_differ"],
         stats["links_where_the_fates_differ"]) = death_disagreements(pairset, left, right)
        per_linkage[link.name] = stats
        rows.append([
            link.name, stats["left_records"], stats["right_records"],
            stats["links"], stats["distinct_left_linked"],
            runner.pct(stats["distinct_left_linked"], stats["left_records"], 2),
            stats["distinct_right_linked"],
            stats["links_via_alternative"], stats["review_pairs"],
        ])

    run.stats["linkages"] = per_linkage
    run.stats["configurations"] = {
        "principal": PRINCIPAL_CONFIG.describe(),
        "crossref": CROSSREF_CONFIG.describe(),
    }
    run.stats["reused"] = sorted(reused)
    run.stats["removed_stale_pair_files"] = removed

    run.report.paragraph(
        "One row per configured linkage, sparser source first. 'linked' counts "
        "candidate pairs; 'left linked' and 'right linked' count the distinct "
        "records on each side that have at least one counterpart, and those "
        "are the numbers to quote for coverage, because a record with three "
        "candidates is still one record. 'via alt' counts pairs that matched "
        "only because a value appears among the alternative readings a source "
        "preserves for that person; 'review' counts pairs a probabilistic run "
        "left undecided, and no analysis in this package treats those as "
        "links.")
    run.report.paragraph(
        "These are candidate pairs. Nothing here asserts that two records are "
        "the same person, and nothing here says which source is right where "
        "two of them disagree.")
    run.report.blank()
    run.report.table(
        ["linkage", "left", "right", "linked", "left linked", "left %",
         "right linked", "via alt", "review"],
        rows)

    run.report.heading("configurations")
    run.report.kv("principal linkage", PRINCIPAL_CONFIG.label())
    run.report.kv("cross-reference linkages", CROSSREF_CONFIG.label())
    run.report.paragraph(
        "The full settings of both are recorded in the stats file and in the "
        "header of every pair file, so any table in the paper can be traced "
        "back to the configuration that produced it.")

    if removed:
        run.report.heading("stale pair files removed")
        run.report.paragraph(
            "The build held pair files that this configuration does not "
            "produce, left behind by an earlier run with different settings. "
            "Every module in the package reads the pairs directory as it "
            "finds it, so these were being counted. They have been deleted "
            "and the counts below and downstream are taken over the "
            f"{len(linkages())} configured linkages only.")
        for name in removed:
            run.report.line(f"  {name}")

    if reused:
        run.report.heading("reused")
        run.report.paragraph(
            "The following linkages were not recomputed; their pair files were "
            "already present with a matching configuration and matching input "
            "sizes. A run that produces a published figure should not use "
            "--reuse.")
        for name in sorted(reused):
            run.report.line(f"  {name}")

    return run.write()


if __name__ == "__main__":
    raise SystemExit(main())
