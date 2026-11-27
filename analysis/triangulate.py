# -*- coding: utf-8 -*-
"""Do the independent sources agree with each other?

    python3 -m analysis.triangulate -v

:mod:`analysis.verifiability` measures how much of the principal linkage can be
checked against a source independent of both lists, and what those checks say.
That measurement means one thing if the independent sources agree among
themselves and quite another if they do not, so this module asks the second
question before the first one is quoted.

The design of the question
--------------------------
Take every person named by at least two of the ten datasets, and ask whether
the datasets that name them say the same thing.  Two things are compared:

* **the place of death**, where at least two datasets name one;
* **the fate**, where at least two make a definite statement (died or survived,
  never "says nothing").

The result is reported both overall and as a matrix over every pair of
datasets, because the aggregate hides the interesting part.  Two compilations
drawing on the same district and the same informants will agree more than two
made from unrelated archives, and the reader should be able to see which pairs
are which rather than take one number for all of them.

Identity, and how it differs from the linkage
---------------------------------------------
The linkage in :mod:`analysis.link_all` builds candidate pairs and lets the
downstream analyses weigh them.  This module cannot do that: it compares many
datasets at once, so it needs a single key, and a key that admits homonyms
would produce disagreements that are simply two different people.  The key is
therefore **the compared name plus a stated birth year**, and a record without
a birth year does not take part at all.

That key is not simply a tighter version of the linkage's test, and calling it
one would be wrong in the direction that flatters this module.  It is stricter
in one respect: the linkage tolerates a blank birth year on one side, and here
a blank birth year removes the record.  It is looser in two: it never asks
whether the father's name agrees, and it never asks whether the birth place
does.  The looser respects dominate.  Between the Jasenovac list and the 1964
register this key groups 49,854 people where the linkage makes 43,379 pairs, so
several thousand of the comparisons counted below rest on a name and a year
alone.  A South-Slavic name shared with a birth year is not a rare event in a
register of 657,101 people, and some of the disagreements reported here are
therefore two people rather than one source contradicting another.  That pushes
the agreement rates *down*, which is the safe direction for a study of how far
sources differ, but it is a reason not to read them as measurements of any
single source's reliability.

This has a consequence that must be stated with any figure from this module:
the sources differ enormously in whether they give a birth year.  The Auschwitz
certificates give one for almost every entry; the Miletić rosters give one for
about a sixth of their records, so five sixths of that dataset cannot appear
here at all.  The number of
records each dataset brings to the comparison is in the first table, and a
dataset's absence from a row of the matrix means it had nothing to compare, not
that it agreed.

Comparing two free-text places
------------------------------
At three levels, all three reported side by side, because the boundary that
defines "disagreement" is a choice and this module exists to measure the effect
of choices like it.

1. THE JASENOVAC SITES -- :func:`linkkit.campplace.places_agree_for_the_camp_system`.
   The headline.  Two sources that place a death at two different Jasenovac sites
   -- Jasenovac against Stara Gradiška, Jasenovac against
   Mlaka, Mlaka against Krapje -- are not in conflict about whether it was a
   death at the Jasenovac sites.  They differ about which of the sites, which is
   a different and much smaller claim.  Until this reading was adopted every
   such pair was published as a disagreement, and the places that dominated the
   disagreement column were precisely the Jasenovac sites, so the column
   was substantially reporting the internal geography of Jasenovac rather than
   any conflict between the sources.
2. THE LOCALITY -- :func:`linkkit.campplace.places_compatible`.  What the
   headline used to be, and still reported under its original key names so the
   older figure stays findable.  Deliberately generous: it treats "Sanski Most"
   and "Umci, Sanski Most" as the same place, and "Sutjeska" and "na Sutjesci"
   as the same place, because South-Slavic place names decline and the sources
   differ in granularity.
3. THE FOLDED STRING -- :func:`linkkit.campplace.fold_place`.  Case and
   diacritics set aside and nothing else.  The strictest reading the corpus
   allows.

Each is more generous than the last, so the three agreement rates rise and the
three disagreement counts fall monotonically, and the gaps between them are the
cost of each boundary.  The count of people the first reading rescues from the
second -- those both sources place at the Jasenovac sites but at different ones
-- is reported as its own figure, with a cross-tabulation of which pairs of
sites, because it is a fact about the Jasenovac sites worth having in its own right.

None of the three says which locality is right.  Where two sources name two
sites, this module reports that they both name the Jasenovac sites; it does not
adjudicate between them, here or anywhere else.

Agreement against chance
------------------------
A raw agreement rate is not interpretable by itself, and in this material it is
sometimes the opposite of interpretable.  The two principal lists agree about
the fate of every single person they both name; the rate is 100% and it means
nothing, because both are lists of people who died and neither has any other
verdict to give.  Every pairwise rate is therefore reported beside the rate
chance alone would have produced, given what each dataset actually said about
the people the other also names, and beside Cohen's kappa -- the excess of the
first over the second, scaled so that 1.0 is perfect and 0.0 is chance.  Where
chance alone would give complete agreement the coefficient is undefined and the
table says so rather than printing a number.

The three columns are printed together deliberately.  Kappa has a well-known
pathology on skewed marginals, driving toward zero while raw agreement stays
near one, and the marginals here are very skewed indeed: most of these people
died in a handful of places.  A reader given only the kappa would conclude the
sources contradict each other, and a reader given only the raw rate would
conclude they corroborate each other.  Neither conclusion is available from
this table, which is the point of it.

What this is not
----------------
It is not a ranking of the sources.  A dataset that disagrees with the others
about a place may be the one that is right; several of these compilations were
made from documents the others never saw.  No column here is headed "correct",
and none should be read as if it were.
"""

from __future__ import annotations

import functools
import itertools
import os
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit import campplace, fate, keys

from analysis import corpus as corpus_module
from analysis import runner
from analysis import link_all
from analysis import pairs as pairs_module
from analysis import verifiability
from analysis.link_all import PRINCIPAL_CONFIG
from linkkit.linkage import link_records



def _states_a_year(value: object) -> bool:
    """A year of death, read exactly as :func:`analysis.verifiability._year`
    reads one, so that the two analyses call the same records deaths."""
    text = str(value or "").strip()[:4]
    return text.isdigit() and len(text) == 4

Record = Dict[str, object]

#: ``(compared name, birth year)``.  See the module docstring on why the birth
#: year is required.
PersonKey = Tuple[str, int]

#: The comparison outcomes, in reporting order.
AGREE = "agree"
DIFFER = "differ"


def person_key(rec: Record) -> Optional[PersonKey]:
    """The identity key, or ``None`` for a record that cannot take part.

    Uses the same name folding as the linkage, so that "occurs in two sources"
    means the same thing here as it does everywhere else in the package.
    """
    year = keys.birth_year(rec)
    if not year:
        return None
    name = keys.name_key(rec, PRINCIPAL_CONFIG)
    if not name:
        return None
    return (name, year)


def _statements(records: Sequence[Record]) -> Tuple[Optional[str], Optional[str]]:
    """One dataset's statement about one person: ``(place, fate)``.

    A dataset holding several records for the same key that do not say the
    same thing has no single statement to contribute, and returns ``None`` for
    that field.  Folding such a case into either the agreement or the
    disagreement column would attribute to the dataset a position it does not
    hold.
    """
    places = {str(r.get("death_place", "")).strip() for r in records
              if campplace.states_a_place(str(r.get("death_place", "")))}
    fates = {fate.record_fate(r) for r in records}
    fates.discard(fate.UNKNOWN)
    return (places.pop() if len(places) == 1 else None,
            fates.pop() if len(fates) == 1 else None)


def _all_compatible(places: Sequence[str]) -> bool:
    """True when no two of the places named are a geographic difference."""
    return all(campplace.places_compatible(a, b)
               for a, b in itertools.combinations(places, 2))


def _all_agree_for_the_camp_system(places: Sequence[str]) -> bool:
    """True when no two of the places named disagree about whether the death was
    at the Jasenovac sites.

    The Jasenovac-sites reading of :func:`_all_compatible`.  Two of the
    Jasenovac sites are not a geographic difference for this purpose.
    """
    return all(campplace.places_agree_for_the_camp_system(a, b)
               for a, b in itertools.combinations(places, 2))


def expected_agreement(left: Counter, right: Counter) -> Optional[float]:
    """How often two datasets would agree if each answered at random.

    ``left`` and ``right`` are the two datasets' own distributions over the
    people both spoke about -- their marginals.  Under independence the chance
    they land on the same value is ``sum_v p_left(v) * p_right(v)``.

    This is the number a raw agreement rate has to be read against, and
    without it the rate can be read exactly backward.  The clearest case in
    this study is the fate: the Jasenovac list and the 1964 register agree on
    it 100% of the time, and that is worth nothing at all, because both are
    lists of people who died and neither has any other verdict to offer.  Their
    marginals are degenerate, so the expected agreement is also 100%, and the
    excess of the one over the other -- which is what agreement actually
    measures -- is zero.
    """
    left_total = float(sum(left.values()))
    right_total = float(sum(right.values()))
    if not left_total or not right_total:
        return None
    return sum((count / left_total) * (right.get(value, 0) / right_total)
               for value, count in left.items())


def cohens_kappa(observed: Optional[float],
                 expected: Optional[float]) -> Optional[float]:
    """``(observed - expected) / (1 - expected)``: agreement above chance.

    1.0 is perfect agreement, 0.0 is exactly what chance would have produced,
    and a negative value is agreement worse than chance.

    ``None`` is returned where ``expected`` is 1, which is not an edge case to
    be tidied away but the substantive answer for the degenerate pairs: if
    chance alone would have produced complete agreement then disagreement was
    never available, and no coefficient can say how much of the observed
    agreement was earned.  Reporting ``n/a`` there is the honest reading, and
    reporting 0 would falsely suggest the question had been asked and answered.

    Two warnings belong with any figure this returns.  A kappa is a comparison
    against *these* marginals and not against a fixed scale, so kappas from
    different dataset pairs are not strictly commensurable; and the well-known
    paradox of the coefficient -- that a very skewed but non-degenerate
    marginal drives it toward zero while raw agreement stays near one -- is
    live in this material, since most of these people died in a handful of
    places.  Both the raw rate and the expected rate are therefore printed
    beside every kappa, so a reader can see which of the two is doing the work.
    """
    if observed is None or expected is None or expected >= 1.0:
        return None
    return round((observed - expected) / (1.0 - expected), 4)


def _with_rates(counts: Dict[str, int]) -> Dict[str, object]:
    out: Dict[str, object] = dict(counts)
    out["places_differ_pct"] = runner.pct(counts["places_differ"],
                                          counts["places_comparable"], 1)
    out["fates_differ_pct"] = runner.pct(counts["fates_differ"],
                                         counts["fates_comparable"], 1)
    return out


def the_list_against_the_other_sources_linked(pairs: Dict[str, Dict]) -> Dict[str, object]:
    """The Jasenovac list against the thirteen other sources (the register
    excepted), pooled over the firm linked pairs of :func:`all_against_all`."""
    fields = ("pairs", "places_comparable", "places_differ",
              "fates_comparable", "fates_differ")
    keys_ = [k for k in pairs if "jms" in k.split("__") and "mg64" not in k.split("__")]

    def pooled(part):
        return _with_rates({name: sum(int(pairs[k][part][name]) for k in keys_)
                            for name in fields})
    out = pooled("firm")
    # split by citation (see all_against_all); the Vrginmost book always
    # falls on the cited side, as verifiability withholds it altogether
    out["where_the_entry_cites_the_source"] = pooled("firm_where_the_entry_cites_the_source")
    out["where_it_does_not"] = pooled("firm_where_it_does_not")
    return out


def totals_by_source(pairs: Dict[str, Dict]) -> Dict[str, Dict[str, object]]:
    """Each source's firm comparisons, summed over all fourteen partners: the
    exact counts the linked-pairs figure prints in its summary columns, so
    that the figure prints what the build states rather than adding cells."""
    names = list(corpus_module.PRINCIPAL_SOURCES) + list(corpus_module.CROSSREF_SOURCES)
    out: Dict[str, Dict[str, object]] = {}
    for source in names:
        rows = [v["firm"] for k, v in pairs.items() if source in k.split("__")]
        total = {name: sum(int(r[name]) for r in rows)
                 for name in ("pairs", "places_comparable", "places_differ",
                              "fates_comparable", "fates_differ")}
        out[source] = _with_rates(total)
    return out


#: The scopes of :func:`disputed_places`: every pair of sources, the pairs
#: without the Jasenovac list, and the pairs without either principal list.
DISPUTE_SCOPES = ("all_pairs_of_sources", "without_the_jasenovac_list",
                  "without_either_principal_list")


@functools.lru_cache(maxsize=1)
def place_variants() -> Dict[str, str]:
    """``linkkit/place_variants.txt``: folded variant -> the name shown."""
    path = os.path.join(os.path.dirname(os.path.abspath(campplace.__file__)),
                        "place_variants.txt")
    out: Dict[str, str] = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            shown, variant = line.rstrip("\n").split("\t")
            out[campplace.fold_place(variant)] = shown
    return out


def disputed_places(tally: Dict[str, Counter], printed: Dict[str, Counter],
                    differing: Counter, top: int = 25, comparable=None,
                    residue=None) -> Dict[str, object]:
    """The places named most often where two linked records disagree about the
    place of death (the author's question, 2026-10-04), in three scopes.

    A place counts once per differing pair that names it, on either side; the
    Jasenovac sites count as one place, as in the comparison; spellings of one
    named country or camp are merged by the reviewed
    ``linkkit/place_variants.txt``, every other spelling counted as printed."""
    out: Dict[str, object] = {}
    for scope in DISPUTE_SCOPES:
        rows = []
        for key, n in sorted(tally[scope].items(), key=lambda kv: (-kv[1], kv[0]))[:top]:
            shown = key if key in ("the Jasenovac sites",) or key in place_variants().values() \
                else printed[key].most_common(1)[0][0]
            row = {"place": shown, "pairs": n,
                   "pct_of_differing_pairs": runner.pct(n, differing[scope], 2)}
            if comparable is not None:
                row["pairs_naming_it_that_compare_a_place"] = comparable[scope][key]
                row["dispute_rate_pct"] = runner.pct(n, comparable[scope][key], 1)
            rows.append(row)
        out[scope] = {"pairs_whose_places_differ": differing[scope],
                      "distinct_places": len(tally[scope]), "most_named": rows}
    if residue is not None:
        show = lambda k: k if k in place_variants().values() or k in ("the Jasenovac sites", "?") \
            else printed[k].most_common(1)[0][0]
        out["without_either_principal_list_by_pair_of_sources"] = dict(
            residue["by_pair_of_sources"].most_common())
        out["without_either_principal_list_the_sites_against"] = {
            show(k): n for k, n in residue["the_sites_against"].most_common()}
        out["without_either_principal_list_fields_each_pair_rests_on"] = {
            pair: dict(c.most_common())
            for pair, c in sorted(residue.get("rests_on", {}).items())}
        out["without_either_principal_list_the_sites_against_by_pair_of_sources"] = {
            pair: {show(k): n for k, n in c.most_common()}
            for pair, c in sorted(residue.get("the_sites_against_by_pair", {}).items())}
        out["without_either_principal_list_fields_where_the_sites_are_named"] = {
            pair: dict(c.most_common())
            for pair, c in sorted(residue.get("rests_on_where_the_sites_are_named", {}).items())}
    return out


def _tally_disputes(a, b, pairs, tally, printed, differing, comparable=None,
                    residue=None):
    """Add one pair of sources' differing firm pairs to the three tallies.

    ``comparable`` counts, per place, the pairs that name it and can be
    compared at all -- the denominator of a place's dispute RATE, without
    which a place named often would read as a place disputed often (the
    Jasenovac sites lead every count but are disputed in 14% of the pairs
    naming them, without either principal list; 2026-10-04).  ``residue``
    breaks down the pairs without either principal list."""
    comparable = comparable if comparable is not None else defaultdict(Counter)
    residue = residue if residue is not None else {
        "by_pair_of_sources": Counter(), "the_sites_against": Counter(),
        "rests_on": defaultdict(Counter),
        "the_sites_against_by_pair": defaultdict(Counter),
        "rests_on_where_the_sites_are_named": defaultdict(Counter)}
    scopes = [DISPUTE_SCOPES[0]]
    if "jms" not in (a, b):
        scopes.append(DISPUTE_SCOPES[1])
        if "mg64" not in (a, b):
            scopes.append(DISPUTE_SCOPES[2])
    for l, r in pairs:
        compared = link_all.death_comparison([(l, r)])
        if not compared["places_comparable"]:
            continue
        named = set()
        for rec in (l, r):
            place = str(rec.get("death_place", "")).strip()
            if campplace.classify_place(place) == "camp":
                key = "the Jasenovac sites"
            else:
                folded = campplace.fold_place(place)
                key = place_variants().get(folded, folded)
                printed[key][place] += 1
            named.add(key)
        for scope in scopes:
            for key in named:
                comparable[scope][key] += 1
        if not compared["places_differ"]:
            continue
        for scope in scopes:
            differing[scope] += 1
            for key in named:
                tally[scope][key] += 1
        if DISPUTE_SCOPES[2] in scopes:
            residue["by_pair_of_sources"][f"{a}__{b}"] += 1
            # what each such pair rests on besides the name: the residue is
            # posed as a question to historians, and how thinly its pairs are
            # identified belongs beside it (2026-10-04: CENDO against the
            # Auschwitz certificates rests on name and birth year, 27 of 28)
            rests_on = "+".join(sorted(keys.compared_fields(l, r, link_all.CROSSREF_CONFIG)))
            residue["rests_on"][f"{a}__{b}"][rests_on] += 1
            if "the Jasenovac sites" in named:
                others = sorted(named - {"the Jasenovac sites"})
                other = others[0] if others else "?"
                residue["the_sites_against"][other] += 1
                # by pair of sources too, with what each such pair rests on:
                # "28 between CENDO and the certificates" was every CENDO --
                # certificate disagreement, of which 22 set the sites against
                # Auschwitz (2026-10-04)
                residue["the_sites_against_by_pair"][f"{a}__{b}"][other] += 1
                residue["rests_on_where_the_sites_are_named"][f"{a}__{b}"][rests_on] += 1


def all_against_all(run: runner.Run, disputes: Optional[Dict] = None
                    ) -> Dict[str, Dict[str, object]]:
    """Every pair of the fifteen sources linked by the study's own rule, and
    how often the linked records disagree about the death.

    Added 2026-10-03 at the author's suggestion: the comparison of every pair
    of sources above groups records on name and birth year alone, a weaker
    basis than the linkage's.  Here every pair of sources is linked under the
    cross-reference configuration -- the 27 configured linkages read from
    their pair files, so that they are counted exactly as published, the
    other 78 formed in memory and never written -- and compared with
    :func:`analysis.link_all.death_comparison`, the reading of Table 4.  The
    keys are ``left__right`` in :data:`corpus.SOURCES` order.
    """
    configured = {(link.left, link.right): link for link in link_all.linkages()}
    names = list(corpus_module.PRINCIPAL_SOURCES) + list(corpus_module.CROSSREF_SOURCES)
    out: Dict[str, Dict[str, object]] = {}
    for a, b in itertools.combinations(names, 2):
        if (a, b) in configured or (b, a) in configured:
            left, right = (a, b) if (a, b) in configured else (b, a)
            pairset = pairs_module.load(run.paths, left, right)
            pairs = [(l, r) for l, r, _row in pairset.resolve(
                run.corpus.get(left), run.corpus.get(right))]
            formed = "configured linkage"
        else:
            result = link_records(run.corpus.get(a), run.corpus.get(b),
                                  link_all.CROSSREF_CONFIG)
            pairs = [(p.left, p.right) for p in result.links]
            formed = "formed here, not written"
        counts = _with_rates(link_all.death_comparison(pairs))
        # The firm pairs: those agreeing on at least one corroborating field
        # besides the name, the paper's definition of a pair worth checking.
        # A pair resting on the name alone is as likely two namesakes as one
        # person, and two namesakes "disagreeing" about a death says nothing
        # about either source (the author, 2026-10-03).  The figure draws these.
        counts["firm"] = _with_rates(link_all.death_comparison(
            (l, r) for l, r in pairs
            if keys.compared_fields(l, r, link_all.CROSSREF_CONFIG)))
        if "jms" in (a, b) and "mg64" not in (a, b):
            # The list against another source, split by whether the list
            # entry cites that source -- verifiability's own rule, so that a
            # comparison with a source the entry was compiled from is not
            # pooled with a check (a referee's reading, 2026-10-03).
            other = b if a == "jms" else a
            split = {True: [], False: []}
            for l, r in pairs:
                if not keys.compared_fields(l, r, link_all.CROSSREF_CONFIG):
                    continue
                jms_rec, rec = (l, r) if l.get("source") == "jms" else (r, l)
                if jms_rec.get("source") != "jms" or rec.get("source") != other:
                    raise RuntimeError(f"{a} x {b}: cannot tell the list's record apart")
                split[verifiability.cited_by_the_list(other, rec, jms_rec)].append((l, r))
            counts["firm_where_the_entry_cites_the_source"] = _with_rates(
                link_all.death_comparison(split[True]))
            counts["firm_where_it_does_not"] = _with_rates(
                link_all.death_comparison(split[False]))
        if disputes is not None:
            _tally_disputes(a, b, [(l, r) for l, r in pairs
                                   if keys.compared_fields(l, r, link_all.CROSSREF_CONFIG)],
                            disputes["tally"], disputes["printed"], disputes["differing"],
                            disputes["comparable"], disputes["residue"])
        counts["formed"] = formed
        out[f"{a}__{b}"] = counts
        run.log(f"{a} x {b}: {counts['pairs']:,} pairs, "
                f"{counts['places_differ']:,} of {counts['places_comparable']:,} places differ; "
                f"firm {counts['firm']['places_differ']:,} of {counts['firm']['places_comparable']:,}")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("--sources", default=None, metavar="A,B,C",
                    help="Comma-separated datasets to compare "
                         f"(default: all of {','.join(corpus_module.ALL_SOURCES)}).")
    args = ap.parse_args(argv)
    run = runner.Run("triangulate", args)

    names = tuple(s.strip() for s in args.sources.split(",")) if args.sources \
        else corpus_module.ALL_SOURCES

    # -- index every dataset by person key ---------------------------------
    by_person: Dict[PersonKey, Dict[str, List[Record]]] = defaultdict(
        lambda: defaultdict(list))
    contributed: Counter = Counter()
    for name in names:
        data = run.corpus.get(name)
        for rec in data:
            key = person_key(rec)
            if key is None:
                continue
            by_person[key][name].append(rec)
            contributed[name] += 1
        run.log(f"{name}: {contributed[name]:,} of {len(data):,} records "
                "carry a name and a birth year")

    shared = {key: sources for key, sources in by_person.items() if len(sources) >= 2}
    run.log(f"{len(shared):,} people named by two or more datasets")

    # -- compare -----------------------------------------------------------
    place_exact: Counter = Counter()
    place_relaxed: Counter = Counter()
    fate_result: Counter = Counter()
    #: (source, source) -> Counter of outcomes, for the matrices
    pair_place: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
    pair_fate: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
    pair_shared: Counter = Counter()
    #: Agreement on the folded place string rather than on the generous
    #: compatibility test.  Needed because the chance correction below is
    #: computed from marginal distributions over values, and
    #: ``places_compatible`` is not an equivalence relation -- it can hold
    #: between A and B and between B and C while failing between A and C, so
    #: there are no classes to take marginals over.  The strict comparison has
    #: classes, so the correction is applied to that and reported against it.
    #:
    #: The same objection applies, and more strongly, to the Jasenovac-sites
    #: reading that is now the headline: it is a wider relation than
    #: ``places_compatible`` and inherits its intransitivity.  So the
    #: chance-corrected figures below are deliberately NOT the headline
    #: figures, and a reader comparing the two will find the corrected one
    #: lower.  That is a change of comparison, not a contradiction, and the
    #: report says so where it prints them.  Correcting the headline instead
    #: would mean inventing categories -- "the Jasenovac sites" against a residual
    #: "elsewhere" -- and taking marginals over them, which would state a
    #: two-valued classification of every death place that neither compilation
    #: made and this package does not assert.
    pair_place_folded: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
    #: ``(a, b) -> (what a said, what b said)`` over the people both spoke
    #: about, which is what :func:`expected_agreement` needs.  Kept per pair
    #: rather than per dataset because a dataset's overall distribution is not
    #: its distribution over the particular people some other dataset also
    #: names, and it is the latter that chance would have to reproduce.
    pair_place_marginals: Dict[Tuple[str, str], Tuple[Counter, Counter]] = \
        defaultdict(lambda: (Counter(), Counter()))
    pair_fate_marginals: Dict[Tuple[str, str], Tuple[Counter, Counter]] = \
        defaultdict(lambda: (Counter(), Counter()))
    #: The Jasenovac-sites reading, both pooled and per pair.  Declared beside the
    #: other two rather than derived from them afterward: the readings are
    #: nested, but the people they separate are not recoverable from the counts.
    place_camp_system: Counter = Counter()
    pair_place_camp_system: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
    disagreeing_places: Counter = Counter()
    #: Differences at the LOCALITY reading in which at least one dataset names
    #: the Jasenovac sites.  Most of these are two of the Jasenovac sites, which is
    #: why the Jasenovac-sites reading exists; the counterpart below is the same
    #: count taken after those have been rescued, and it is the one that says
    #: what the residual disagreement is actually made of.
    camp_involved = 0
    camp_involved_after = 0
    #: People both sources place among the Jasenovac sites but at different ones
    #: -- exactly the cases the Jasenovac-sites reading rescues from the
    #: locality reading, and the number the user asked to see kept separately.
    both_camp_different_localities = 0
    #: Which two sites, folded, for the cross-tabulation in the report.  Stored
    #: as a sorted pair so that Jasenovac/Mlaka and Mlaka/Jasenovac are one row.
    camp_locality_pairs: Counter = Counter()

    for key, sources in shared.items():
        statements = {name: _statements(recs) for name, recs in sources.items()}
        for a, b in itertools.combinations(sorted(sources), 2):
            pair_shared[(a, b)] += 1

        # -- place
        placed = {name: place for name, (place, _f) in statements.items() if place}
        if len(placed) >= 2:
            values = list(placed.values())
            exact = len({campplace.fold_place(v) for v in values}) == 1
            relaxed = _all_compatible(values)
            camp_system = _all_agree_for_the_camp_system(values)
            place_exact[AGREE if exact else DIFFER] += 1
            place_relaxed[AGREE if relaxed else DIFFER] += 1
            place_camp_system[AGREE if camp_system else DIFFER] += 1
            # The people the Jasenovac-sites reading rescues: every source named a
            # place, they are not the same locality, and every one of those
            # places is among the Jasenovac sites.  Counted and cross-tabulated rather
            # than merely absorbed, because which sites the sources pair off
            # against each other is a fact about the Jasenovac sites worth reporting.
            if camp_system and not relaxed:
                both_camp_different_localities += 1
                folded = sorted({campplace.fold_place(v) for v in values})
                for one, other in itertools.combinations(folded, 2):
                    camp_locality_pairs[(one, other)] += 1
            if not relaxed:
                if any(campplace.is_camp_place(v) for v in values):
                    camp_involved += 1
                for place in sorted(values):
                    disagreeing_places[place] += 1
            if not camp_system and any(campplace.is_camp_place(v)
                                       for v in values):
                camp_involved_after += 1
            for a, b in itertools.combinations(sorted(placed), 2):
                pair_place[(a, b)][
                    AGREE if campplace.places_compatible(placed[a], placed[b])
                    else DIFFER] += 1
                pair_place_camp_system[(a, b)][
                    AGREE if campplace.places_agree_for_the_camp_system(
                        placed[a], placed[b]) else DIFFER] += 1
                folded_a = campplace.fold_place(placed[a])
                folded_b = campplace.fold_place(placed[b])
                pair_place_folded[(a, b)][
                    AGREE if folded_a == folded_b else DIFFER] += 1
                pair_place_marginals[(a, b)][0][folded_a] += 1
                pair_place_marginals[(a, b)][1][folded_b] += 1

        # -- fate
        stated = {name: value for name, (_p, value) in statements.items() if value}
        if len(stated) >= 2:
            fate_result[AGREE if len(set(stated.values())) == 1 else DIFFER] += 1
            for a, b in itertools.combinations(sorted(stated), 2):
                pair_fate[(a, b)][AGREE if stated[a] == stated[b] else DIFFER] += 1
                pair_fate_marginals[(a, b)][0][stated[a]] += 1
                pair_fate_marginals[(a, b)][1][stated[b]] += 1

    # -- statistics ---------------------------------------------------------
    place_total = sum(place_relaxed.values())
    fate_total = sum(fate_result.values())

    run.stats["participation"] = {
        name: {
            "records": len(run.corpus.get(name)),
            "usable_here": contributed.get(name, 0),
            "usable_here_pct": runner.pct(contributed.get(name, 0),
                                          len(run.corpus.get(name)), 2),
        } for name in names}
    run.stats["people"] = {
        "distinct_people_with_a_name_and_a_birth_year": len(by_person),
        "named_by_two_or_more_datasets": len(shared),
    }
    # The three readings, most generous first.  ``agreement_pct`` is the
    # headline and is now the Jasenovac-sites figure; the locality figure it used
    # to hold keeps every one of its original key names, and gains an explicit
    # percentage key of its own, so that the older published number stays
    # findable rather than silently changing meaning under a stable name.
    run.stats["place_of_death"] = {
        "comparable_people": place_total,
        # (1) the Jasenovac sites -- the headline
        "agree_on_the_camp_system": place_camp_system.get(AGREE, 0),
        "differ_on_the_camp_system": place_camp_system.get(DIFFER, 0),
        "agreement_pct": runner.pct(place_camp_system.get(AGREE, 0),
                                    place_total, 2),
        "both_name_the_camp_system_but_different_localities_within_it":
            both_camp_different_localities,
        # (2) the locality -- what the headline was before the Jasenovac-sites
        # reading was adopted.  Same keys, same meaning, same values.
        "agree_allowing_for_spelling_and_granularity": place_relaxed.get(AGREE, 0),
        "differ_allowing_for_spelling_and_granularity": place_relaxed.get(DIFFER, 0),
        "agreement_on_the_locality_pct":
            runner.pct(place_relaxed.get(AGREE, 0), place_total, 2),
        # (3) the folded string.  Named for what the comparison does rather
        # than for what it is nearly: campplace.fold_place lower-cases and
        # strips diacritics, so "as printed" would have overstated the
        # strictness of the one row a reader takes to be the strict one.
        "agree_on_the_string_case_and_diacritics_folded": place_exact.get(AGREE, 0),
        "agreement_on_the_folded_string_pct":
            runner.pct(place_exact.get(AGREE, 0), place_total, 2),
        # Retained unchanged: disagreements at the LOCALITY level in which at
        # least one source named the Jasenovac sites.  Not the same quantity as
        # the rescued count above, which requires that *every* source did.
        "differences_where_one_source_names_the_camp_system": camp_involved,
        # The same count taken at the Jasenovac-sites reading, where it means
        # something different and more useful: one source put the death inside
        # the Jasenovac sites and another put it somewhere else entirely.  Reported
        # because the key above, read beside the new headline, invites a wrong
        # subtraction -- it is larger than the whole Jasenovac-sites difference
        # column, since most of what it counts has become agreement.
        "camp_system_differences_where_one_source_names_the_camp_system":
            camp_involved_after,
        "which_localities_within_the_camp_system_are_paired": {
            f"{one} / {other}": count
            for (one, other), count in camp_locality_pairs.most_common(25)},
    }
    run.stats["fate"] = {
        "comparable_people": fate_total,
        "agree": fate_result.get(AGREE, 0),
        "differ": fate_result.get(DIFFER, 0),
        "agreement_pct": runner.pct(fate_result.get(AGREE, 0), fate_total, 2),
    }
    def _corrected(counter: Counter,
                   marginals: Tuple[Counter, Counter]) -> Dict[str, object]:
        """Observed rate, chance rate and kappa for one field of one pair."""
        total = sum(counter.values())
        observed = (counter.get(AGREE, 0) / float(total)) if total else None
        expected = expected_agreement(*marginals)
        return {
            "expected_by_chance_pct":
                None if expected is None else round(100.0 * expected, 2),
            "kappa": cohens_kappa(observed, expected),
        }

    run.stats["per_dataset_pair"] = {
        f"{a}__{b}": {
            "people_named_by_both": pair_shared[(a, b)],
            "place_comparable": sum(pair_place[(a, b)].values()),
            # The headline per-pair rate, Jasenovac-sites-aware, matching the
            # pooled figure above.  The locality rate keeps its own key below.
            "place_agree": pair_place_camp_system[(a, b)].get(AGREE, 0),
            "place_agreement_pct":
                runner.pct(pair_place_camp_system[(a, b)].get(AGREE, 0),
                           sum(pair_place_camp_system[(a, b)].values()), 2),
            "place_agree_on_the_locality": pair_place[(a, b)].get(AGREE, 0),
            "place_agreement_on_the_locality_pct":
                runner.pct(pair_place[(a, b)].get(AGREE, 0),
                           sum(pair_place[(a, b)].values()), 2),
            # The chance correction is attached to the strict comparison, not
            # to the generous one two lines above, for the reason given where
            # pair_place_folded is declared.  The strict agreement rate is
            # carried here beside it so that the kappa is never read against
            # the relaxed rate by mistake.
            "place_agree_on_the_folded_string":
                pair_place_folded[(a, b)].get(AGREE, 0),
            "place_agreement_on_the_folded_string_pct":
                runner.pct(pair_place_folded[(a, b)].get(AGREE, 0),
                           sum(pair_place_folded[(a, b)].values()), 2),
            "place_chance_corrected": _corrected(pair_place_folded[(a, b)],
                                                 pair_place_marginals[(a, b)]),
            "fate_comparable": sum(pair_fate[(a, b)].values()),
            "fate_agree": pair_fate[(a, b)].get(AGREE, 0),
            # published so that Figure 7 prints it rather than subtracting
            # (2026-09-29: no figure computes a number it prints)
            "fate_differ": sum(pair_fate[(a, b)].values())
                           - pair_fate[(a, b)].get(AGREE, 0),
            "fate_agreement_pct": runner.pct(pair_fate[(a, b)].get(AGREE, 0),
                                             sum(pair_fate[(a, b)].values()), 2),
            "fate_chance_corrected": _corrected(pair_fate[(a, b)],
                                                pair_fate_marginals[(a, b)]),
        }
        for (a, b) in sorted(pair_shared)}
    # The Jasenovac list against every other source but the register, pooled:
    # the pairs of Figure 7 that have the list on one side, summed, so that
    # the paper can state how often the list and the other sources disagree
    # about a death without anyone adding rows by hand (2026-10-01, at the
    # author's request: stated, not interpreted).  Camp-aware, as the
    # per-pair rate above.
    others = [(a, b) for (a, b) in pair_shared
              if "jms" in (a, b) and "mg64" not in (a, b)]
    place_n = sum(sum(pair_place_camp_system[k].values()) for k in others)
    place_agree = sum(pair_place_camp_system[k].get(AGREE, 0) for k in others)
    fate_n = sum(sum(pair_fate[k].values()) for k in others)
    fate_agree = sum(pair_fate[k].get(AGREE, 0) for k in others)
    run.stats["the_jasenovac_list_against_the_other_sources"] = {
        "sources": len(others),
        "place_comparable": place_n,
        "place_differ": place_n - place_agree,
        "place_differ_pct": runner.pct(place_n - place_agree, place_n, 1),
        "fate_comparable": fate_n,
        "fate_differ": fate_n - fate_agree,
    }
    disputes = {"tally": defaultdict(Counter), "printed": defaultdict(Counter),
                "differing": Counter(), "comparable": defaultdict(Counter),
                "residue": {"by_pair_of_sources": Counter(),
                            "the_sites_against": Counter(),
                            "rests_on": defaultdict(Counter),
                            "the_sites_against_by_pair": defaultdict(Counter),
                            "rests_on_where_the_sites_are_named": defaultdict(Counter)}}
    run.stats["linked_pairs_all_against_all"] = all_against_all(run, disputes)
    run.stats["places_named_where_linked_records_disagree"] = disputed_places(
        disputes["tally"], disputes["printed"], disputes["differing"],
        comparable=disputes["comparable"], residue=disputes["residue"])
    run.stats["linked_pairs_by_source"] = totals_by_source(
        run.stats["linked_pairs_all_against_all"])
    run.stats["the_jasenovac_list_against_the_other_sources_linked"] = \
        the_list_against_the_other_sources_linked(run.stats["linked_pairs_all_against_all"])
    run.stats["places_appearing_in_a_disagreement"] = dict(
        disagreeing_places.most_common(50))

    # The overall figures above are a pooled rate over every pair of datasets,
    # and one pair dominates the pool.  The Jasenovac list and the 1964
    # register are the two largest sources here by an order of magnitude, so
    # almost every comparison the pooled rate averages is those two comparing
    # with each other -- which is the *principal linkage*, not an independent
    # check on it.  Reported alone, the pooled rate would read as corroboration
    # from unrelated archives and it is mostly nothing of the kind.  What the
    # smaller compilations say when the two principal lists are set aside is
    # therefore computed here and printed beside it, so that the difference
    # between the two is a number in the report rather than something a reader
    # has to suspect.  The fate rate is the sharper case: between the two
    # principal lists it is exactly 100%, because both of them are lists of
    # people who died and neither has any other verdict to give.
    #
    # The place rate here follows the headline and is Jasenovac-sites-aware, so
    # that it can be read against the pooled figure it exists to qualify.  The
    # locality reading is carried beside it under its own key for the same
    # reason it is carried everywhere else.
    without_principal = {}
    for label, counters, locality in (("place", pair_place_camp_system, pair_place),
                                      ("fate", pair_fate, None)):
        agree = comparable = locality_agree = 0
        for (a, b), counter in counters.items():
            if {a, b} == set(corpus_module.PRINCIPAL_SOURCES):
                continue
            agree += counter.get(AGREE, 0)
            comparable += sum(counter.values())
            if locality is not None:
                locality_agree += locality[(a, b)].get(AGREE, 0)
        # Named "comparisons" and not "people", which is what it was called
        # until the wording was checked against the arithmetic.  These counters
        # are accumulated per *pair* of datasets, so a person placed by three
        # of them contributes three comparisons and would be counted three
        # times by any total taken over pairs.  The headline rates further up
        # are counted per person and cannot be compared with these directly;
        # the figure these belong beside is the pooled pairwise rate below,
        # whose denominator is the same kind of thing.
        without_principal[label] = {
            "comparisons": comparable,
            "agree": agree,
            "agreement_pct": runner.pct(agree, comparable, 2),
        }
        if locality is not None:
            without_principal[label]["agree_on_the_locality"] = locality_agree
            without_principal[label]["agreement_on_the_locality_pct"] = \
                runner.pct(locality_agree, comparable, 2)
    run.stats["excluding_the_two_principal_lists"] = without_principal

    # Which datasets are able to state a survival at all is the ground of the
    # warning the next block gives about the fate rate, so it is measured here
    # rather than asserted.  Every record of every dataset is classified once,
    # and a dataset that never once says "survived" is one for which agreement
    # about a fate is a property of the source and not a finding about it.
    # Note that this is a statement about the whole dataset, not about the
    # records that take part in a comparison: a source that cannot say it
    # anywhere cannot say it in a comparison either.
    #
    # A record with no fate word that gives the year of a death states a death
    # all the same -- a lexicon's "died 1942 in Jasenovac" -- and is counted as
    # one, the rule :func:`analysis.verifiability.external_verdict` applies to
    # the same records (decided with the author 2026-09-29; before, both
    # lexicons were drawn as stating neither for every record).  How many
    # deaths rest on the year alone is published beside the total.
    survival = {}
    for name in names:
        counts = Counter()
        by_year = 0
        for r in run.corpus.get(name):
            stated = fate.record_fate(r)
            if stated == fate.UNKNOWN and _states_a_year(r.get("death_year")):
                stated = fate.DIED
                by_year += 1
            counts[stated] += 1
        survival[name] = {
            "records": sum(counts.values()),
            "states_a_survival": counts.get(fate.SURVIVED, 0),
            "states_a_death": counts.get(fate.DIED, 0),
            "states_a_death_by_its_year_alone": by_year,
            "states_neither": counts.get(fate.UNKNOWN, 0),
        }
    run.stats["survival_statements_by_dataset"] = survival

    # The pooled rates reported above have the same defect as the pairwise
    # ones, and worse: 99.84% of comparable people are agreed about the fate,
    # which invites the reading that the compilations corroborate each other,
    # when in truth most datasets never record a survival at all: only five of
    # the fifteen do (survival_statements_by_dataset -- CENDO, Pizzuti, the
    # znaci.org rosters, Dizdarević and the Miletić rosters, as of 2026-09-29),
    # and the rest say only that a person died or state no fate whatever.
    # Silence about the people who came home is not a second verdict.  The
    # pooled chance rate is therefore computed here too.
    #
    # It is pooled by weighting each dataset pair's own expected agreement by
    # the number of comparisons that pair contributed.  The marginals are
    # deliberately *not* merged across pairs first: chance has to reproduce
    # what each pair of datasets actually said about the people that pair
    # shares, and a distribution merged over unrelated pairs is nobody's
    # distribution.  Weighting the per-pair expectations is the arithmetic that
    # matches how the observed rate is pooled, so the two are comparable.
    pooled = {}
    for label, counters, marginals in (
            ("place", pair_place_folded, pair_place_marginals),
            ("fate", pair_fate, pair_fate_marginals)):
        agree = comparable = 0
        expected_sum = 0.0
        for pair, counter in counters.items():
            weight = sum(counter.values())
            expected = expected_agreement(*marginals[pair])
            if not weight or expected is None:
                continue
            agree += counter.get(AGREE, 0)
            comparable += weight
            expected_sum += expected * weight
        observed = (agree / float(comparable)) if comparable else None
        expected = (expected_sum / comparable) if comparable else None
        pooled[label] = {
            "comparisons": comparable,
            "observed_agreement_pct": runner.pct(agree, comparable, 2),
            "expected_by_chance_pct":
                None if expected is None else round(100.0 * expected, 2),
            "kappa": cohens_kappa(observed, expected),
        }
    run.stats["pooled_chance_corrected"] = pooled

    _write_report(run, names, contributed, by_person, shared, place_total,
                  place_exact, place_relaxed, place_camp_system,
                  both_camp_different_localities, camp_locality_pairs,
                  fate_total, fate_result,
                  camp_involved, camp_involved_after,
                  pair_shared, pair_place, pair_fate,
                  disagreeing_places, without_principal,
                  run.stats["per_dataset_pair"], survival)
    return run.write()


def _write_report(run, names, contributed, by_person, shared, place_total,
                  place_exact, place_relaxed, place_camp_system,
                  both_camp_different_localities, camp_locality_pairs,
                  fate_total, fate_result,
                  camp_involved, camp_involved_after,
                  pair_shared, pair_place, pair_fate,
                  disagreeing_places, without_principal, per_pair,
                  survival):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "Where two or more of the ten datasets name the same person, do they "
        "say the same thing about the death? The answer is the context in "
        "which the verifiability measurement has to be read: a check against "
        "an independent source means less if the independent sources do not "
        "agree with one another.")

    report.heading("what each dataset can contribute")
    report.paragraph(
        "A record takes part only if it carries both a name and a birth year, "
        "because without a year a shared South-Slavic name is as likely to be "
        "two people as one. A dataset that gives few birth years is therefore "
        "under-represented below, and that is a property of the source, not a "
        "finding about it.")
    report.blank()
    report.table(
        ["dataset", "records", "with a name and a year", "%"],
        [[name, len(run.corpus.get(name)), contributed.get(name, 0),
          runner.pct(contributed.get(name, 0), len(run.corpus.get(name)), 2)]
         for name in names])
    report.blank()
    report.kv("distinct people, name and birth year", len(by_person))
    report.kv("named by two or more datasets", len(shared),
              f"{runner.pct(len(shared), len(by_person), 2)}% of them")

    report.heading("do they agree about the place of death")
    report.paragraph(
        "Counted over the people for whom at least two datasets name a place, "
        "and answered three times over, because the answer depends on how "
        "wide a place has to be before two sources count as naming the same "
        "one. Each reading below is more generous than the one under it, so "
        "the rates fall as you read down and the gaps are what each boundary "
        "costs.")
    report.paragraph(
        "The Jasenovac-sites reading is the one this study uses for its headline. "
        "Two sources that put a death at two different Jasenovac sites "
        "-- one saying Jasenovac and the other Stara Gradiska, or "
        "Mlaka, or Krapje -- are not in conflict about whether it was a death "
        "at the Jasenovac sites. They differ about which of the sites, which is a "
        "smaller claim and is counted separately below. The locality reading "
        "under it keeps those apart, and is the figure this study published "
        "before the distinction was drawn; it still treats 'Sanski Most' and "
        "'Umci, Sanski Most' as the same place, and 'Sutjeska' and 'na "
        "Sutjesci' as the same place. The strictest reading compares the "
        "strings as printed except for letter case and diacritics, which are "
        "folded away: 'Jasenovac' and 'jasenovac' count as one string there, "
        "and so do 'Djakovo' and 'Dakovo'. Nothing else is folded. That "
        "qualification is worth stating because it is the row a reader will "
        "read as the raw one.")
    report.paragraph(
        "None of the three says which locality is right. Where two sources "
        "name two of the Jasenovac sites, what is reported is that both name "
        "the Jasenovac sites; this study does not adjudicate between them.")
    report.blank()
    report.kv("people two or more datasets place", place_total)
    report.kv("agree on the Jasenovac sites", place_camp_system.get(AGREE, 0),
              f"{runner.pct(place_camp_system.get(AGREE, 0), place_total, 2)}%")
    report.kv("differ", place_camp_system.get(DIFFER, 0),
              f"{runner.pct(place_camp_system.get(DIFFER, 0), place_total, 2)}%")
    report.kv("agree on the locality, allowing for spelling and granularity",
              place_relaxed.get(AGREE, 0),
              f"{runner.pct(place_relaxed.get(AGREE, 0), place_total, 2)}%")
    report.kv("differ", place_relaxed.get(DIFFER, 0),
              f"{runner.pct(place_relaxed.get(DIFFER, 0), place_total, 2)}%")
    report.kv("agree on the string, case and diacritics folded",
              place_exact.get(AGREE, 0),
              f"{runner.pct(place_exact.get(AGREE, 0), place_total, 2)}%")
    report.blank()
    report.kv("of the Jasenovac-sites differences, those where one dataset does "
              "name the Jasenovac sites", camp_involved_after,
              "the other names a place outside the Jasenovac sites")
    report.kv("of the locality differences, the same count",
              camp_involved,
              "larger, because most of what it counts is now an agreement")
    report.blank()
    report.kv("both name the Jasenovac sites, but different ones",
              both_camp_different_localities,
              "counted as agreement above, and tabulated below")
    if camp_locality_pairs:
        report.blank()
        report.paragraph(
            "Which Jasenovac sites the sources pair off against each "
            "other. This is the internal geography of Jasenovac as the "
            "compilations record it, and it was the largest single component "
            "of the disagreement column before the Jasenovac-sites reading was "
            "adopted. It is not a table of errors: neither column is wrong.")
        report.blank()
        report.table(
            ["one source says", "the other says", "people"],
            [[one, other, count]
             for (one, other), count in camp_locality_pairs.most_common(25)])

    report.heading("do they agree about the fate")
    report.paragraph(
        "Counted over the people for whom at least two datasets state a "
        "definite fate. A dataset that says nothing, or that records a "
        "disappearance, is not counted on either side: it has made no "
        "statement to agree or disagree with.")
    report.blank()
    report.kv("people two or more datasets state a fate for", fate_total)
    report.kv("agree", fate_result.get(AGREE, 0),
              f"{runner.pct(fate_result.get(AGREE, 0), fate_total, 2)}%")
    report.kv("differ", fate_result.get(DIFFER, 0),
              f"{runner.pct(fate_result.get(DIFFER, 0), fate_total, 2)}%")

    report.heading("the same two figures with the principal pair set aside")
    report.paragraph(
        "Both rates above are pooled over every pair of datasets, and one "
        "pair supplies most of the pool. The Jasenovac list and the 1964 "
        "register are far the largest sources here, so most of what the "
        "pooled rate averages is those two compared with each other -- which "
        "is the linkage this study is about, not an independent check on it. "
        "The same two questions asked of the remaining pairs only are "
        "answered here, so that the reader can see how much of the agreement "
        "comes from elsewhere. Neither version is the right one: the pooled "
        "figure describes all the evidence and this one describes the "
        "independent evidence, and the gap between them is the point.")
    report.paragraph(
        "One caution on the denominators. These two lines count comparisons "
        "between pairs of datasets, not people: someone placed by three "
        "datasets is compared three times and counted three times. The "
        "per-person rates further up are therefore not the figures to set "
        "these against. The pooled pairwise rates in the section after next "
        "are, because they are counted the same way, and the totals reconcile "
        "exactly -- the comparisons below plus the principal pair's own are "
        "that section's totals.")
    report.paragraph(
        "The fate row deserves particular care. Between the two principal "
        "lists it is 100%, and that is close to meaningless: both are lists "
        "of people who died, so neither has any other verdict available to "
        "give. Agreement is not informative where disagreement was never "
        "possible, and no reading of the pooled fate figure should treat it "
        "as corroboration.")
    report.blank()
    for label in ("place", "fate"):
        entry = without_principal[label]
        report.kv(f"{label}: comparisons, other pairs only",
                  entry["comparisons"],
                  f"{entry['agreement_pct']}% agree")

    report.heading("dataset against dataset")
    report.paragraph(
        "Every pair of datasets that names at least one person in common. "
        "'both name' counts people; the agreement columns count only those of "
        "them the two datasets both make a statement about, and the "
        "percentage is over that smaller number, which is given next to it. "
        "An empty comparable column means the two never both spoke about the "
        "same person, which is not agreement.")
    report.blank()
    report.table(
        ["dataset", "dataset", "both name", "place cmp", "place agree",
         "place %", "fate cmp", "fate agree", "fate %"],
        [[a, b, pair_shared[(a, b)],
          sum(pair_place[(a, b)].values()), pair_place[(a, b)].get(AGREE, 0),
          runner.pct(pair_place[(a, b)].get(AGREE, 0),
                     sum(pair_place[(a, b)].values()), 2),
          sum(pair_fate[(a, b)].values()), pair_fate[(a, b)].get(AGREE, 0),
          runner.pct(pair_fate[(a, b)].get(AGREE, 0),
                     sum(pair_fate[(a, b)].values()), 2)]
         for (a, b) in sorted(pair_shared)])

    report.heading("how much of the agreement chance would have produced")
    report.paragraph(
        "The place and fate rates, beside the rate chance alone would have "
        "given. Each dataset pair's own expected agreement is computed from "
        "what the two of them actually said about the people they share, and "
        "the pair figures are then weighted by the number of comparisons each "
        "contributed -- the same weighting the observed rate gets, so the two "
        "columns are comparable. Marginals are not merged across pairs first, "
        "because a distribution averaged over unrelated pairs of datasets is "
        "nobody's distribution and chance would not have drawn from it.")
    report.paragraph(
        "The place figure here is the FOLDED-STRING reading, not the "
        "Jasenovac-sites reading the headline uses, and it is therefore lower. "
        "The reason is the statistic, not a second opinion about the Jasenovac "
        "sites: chance agreement is computed from the distribution of the "
        "values each dataset used, so the comparison has to sort places into "
        "classes. Folding the string does that. The other two readings are "
        "relations rather than classifications -- a place can be compatible "
        "with each of two places that are not compatible with each other -- "
        "so there are no classes to take marginals over, and a kappa computed "
        "on them would not mean what a kappa means. Correcting the headline "
        "instead would require sorting every death place into 'the Jasenovac "
        "sites' or 'elsewhere' and treating that as what the sources said, "
        "which is a classification none of them made.")
    report.blank()
    for label in ("place", "fate"):
        entry = run.stats["pooled_chance_corrected"][label]
        report.kv(f"{label}: observed", f"{entry['observed_agreement_pct']}%",
                  f"over {entry['comparisons']:,} comparisons")
        report.kv(f"{label}: expected by chance",
                  f"{entry['expected_by_chance_pct']}%")
        report.kv(f"{label}: kappa", entry["kappa"])
        report.blank()
    # Which datasets can state a survival is read back out of the stats rather
    # than written down here, so that a run over a subset of the datasets says
    # what that subset does and not what the full ten do.
    speakers = sorted(
        ((entry["states_a_survival"], name) for name, entry in survival.items()
         if entry["states_a_survival"]), reverse=True)
    silent = len(survival) - len(speakers)
    report.paragraph(
        "The fate line is the one to read carefully, and it is the reason "
        f"this section exists. {silent} of the {len(survival)} datasets never "
        "record a survival: some say only that a person died and the rest "
        "state no fate at all. Two datasets that can say only 'died' agree "
        "about the fate of everyone they both name, necessarily, and the "
        "agreement is not evidence that either is accurate -- disagreement "
        "was not available to them. The high pooled fate rate should "
        "therefore not be quoted as corroboration between sources, and it is "
        "not quoted as such anywhere in this package. The exceptions are "
        + ", ".join(f"{name} ({count:,} records)" for count, name in speakers)
        + ". The znaci.org rosters are not among them despite being "
        "mostly unit rolls: they are silent about the people who came home "
        "rather than recording them as survivors, and silence is not a second "
        "verdict.")

    report.heading("the same pairs, with chance agreement taken out")
    report.paragraph(
        "An agreement rate on its own cannot be read. Two datasets that both "
        "say 'died' about everybody agree completely and have told the reader "
        "nothing, because disagreement was never available to them. The "
        "columns below give, for each pair, how often chance alone would have "
        "put them on the same answer -- computed from what each of them "
        "actually said about the people the other one also names -- and the "
        "excess of the observed rate over that, scaled so that 1.0 is perfect "
        "agreement and 0.0 is exactly chance. That statistic is Cohen's "
        "kappa.")
    report.paragraph(
        "For the place the correction is attached to the strict comparison, "
        "on the folded string, and the strict rate is repeated here so the "
        "two are read together. It cannot be attached to the generous "
        "comparison used above: that test can hold between one pair of places "
        "and fail between another sharing a member, so there are no classes "
        "for a marginal distribution to be taken over.")
    report.paragraph(
        "'n/a' in the kappa column means chance alone would have produced "
        "complete agreement, so the coefficient is undefined. That is not a "
        "gap in the table, it is the answer: those pairs never disagreed "
        "because neither had a second thing to say. Read the kappa beside "
        "both other columns and not on its own -- where nearly everyone died "
        "in one of a handful of places the coefficient is driven toward zero "
        "by the skew alone, and a low value there is not evidence that the "
        "sources contradict each other.")
    report.blank()
    report.table(
        ["dataset", "dataset", "place %", "place chance %", "place kappa",
         "fate %", "fate chance %", "fate kappa"],
        [[a, b,
          per_pair[f"{a}__{b}"]["place_agreement_on_the_folded_string_pct"],
          per_pair[f"{a}__{b}"]["place_chance_corrected"]["expected_by_chance_pct"],
          per_pair[f"{a}__{b}"]["place_chance_corrected"]["kappa"],
          per_pair[f"{a}__{b}"]["fate_agreement_pct"],
          per_pair[f"{a}__{b}"]["fate_chance_corrected"]["expected_by_chance_pct"],
          per_pair[f"{a}__{b}"]["fate_chance_corrected"]["kappa"]]
         for (a, b) in sorted(pair_shared)])

    report.heading("the places that turn up in a disagreement")
    report.paragraph(
        "Where two datasets name different places for the same person, these "
        "are the places they name, most frequent first. Both sides of every "
        "disagreement are counted, so a place high in this list is one that "
        "is often contradicted, often contradicting, or both -- the table "
        "does not distinguish, and could not.")
    report.blank()
    report.table(["appearances", "place"],
                 [[count, place] for place, count in disagreeing_places.most_common(25)])


if __name__ == "__main__":
    raise SystemExit(main())
