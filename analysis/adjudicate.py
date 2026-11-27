# -*- coding: utf-8 -*-
"""How securely identified are the people the two lists describe differently.

    python3 -m analysis.adjudicate -v

:mod:`analysis.aggregate` counts the linked pairs where the 1964 register names
a place of death outside the Jasenovac sites, or records a survival.
Before any of those counts can be discussed, one question has to be answered
about them: **are they the same person at all?**

That is the only question this module answers.

What "adjudicate" means here, and what it does not
--------------------------------------------------
It means adjudicating the *identification*.  A pair of records that agree on a
name and nothing else may well be two people who happened to share a name --
in a register of 657,101 entries, with the given-name and surname stock of the
region, they very often are.  A pair that agrees on the name, the father's
name, the birth year and the birth place is a much harder coincidence to
arrange.  This module sorts the differing pairs by how much they agree on, adds
whether any independent source names the same person, and reports the
distribution.

It does **not** adjudicate the difference.  Where a securely identified pair
has the Jasenovac list placing a death at the Jasenovac sites and the register
placing it in Sisak, this module records that a securely identified person is
described differently by two compilations.  It does not record which of them is
right, because nothing in the two lists can establish that, and the study does
not claim to.  Readers who want to weigh a particular case are given both
readings and both citations by the export layer; several such cases are set out
in the paper, in each instance with both statements printed and neither
endorsed.

The word "precision" is deliberately not used for the numbers below.  In the
record-linkage literature it means the share of proposed links that are true
links, and that is close to what the top rows here measure -- but a reader
skimming a table headed "precision" next to a count of disagreements will read
it as the precision of the disagreements, i.e. as a claim about which source is
correct.  The headings therefore say what they measure in words.

The labels
----------
Each differing pair gets exactly one, from the strongest down:

``three corroborating fields``  father's name, birth year and birth place all
                                agreed, on top of the name.
``two corroborating fields``    two of the three.
``one corroborating field``     one of the three.
``name only, unique name``      nothing beyond the name agreed, but the name
                                occurs once in each list, so there is no other
                                candidate it could be confused with.
``name only, shared name``      nothing beyond the name, and the name is borne
                                by more than one person in at least one of the
                                lists.  These are the ones to distrust, and
                                they are counted so that a reader can subtract
                                them.

Two facts are recorded alongside the label rather than folded into it, because
they cut across it:

* whether an **independent source** -- one of the eight cross-reference
  datasets -- also names the person with something beyond a bare name.  This is
  the strongest identification evidence available anywhere in the study and it
  can appear at any label.
* whether the pair was formed **through an alternative reading**: a value the
  Jasenovac list itself flags with an asterisk as contested between its own
  sources.  Such a pair did agree, but with a reading its compilers had already
  marked as uncertain.

Per-person output
-----------------
Off by default.  ``--cases N`` writes the first N differing pairs into the
report, strongest identification first, which is where the paper's worked
examples were found; but the place for per-person output is the export layer,
which produces it with the citations attached and under the conditions set out
in the paper's section on responsible use.  The default run of this module
writes counts only.
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit import fate, keys

from analysis import corpus as corpus_module
from analysis import pairs as pairs_module
from analysis import runner
from analysis import verifiability
from analysis.aggregate import PLACE_OTHER, place_relation
from analysis.link_all import PRINCIPAL_CONFIG

Record = Dict[str, object]

#: The identification labels, strongest first.  The order is the order they
#: are printed in and the order the ``--cases`` listing is sorted by.
L_THREE = "three_corroborating_fields"
L_TWO = "two_corroborating_fields"
L_ONE = "one_corroborating_field"
L_UNIQUE = "name_only_but_the_name_is_unique"
L_SHARED = "name_only_and_the_name_is_shared"
LABEL_ORDER = (L_THREE, L_TWO, L_ONE, L_UNIQUE, L_SHARED)

LABEL_TEXT = {
    L_THREE: "father, birth year and birth place agreed",
    L_TWO: "two of the three agreed",
    L_ONE: "one of the three agreed",
    L_UNIQUE: "name only; the name occurs once in each list",
    L_SHARED: "name only; the name is shared",
}

#: The labels this study is willing to call a secure identification.  Quoted in
#: the paper as a single number, so it is defined once, here, and nowhere else.
SECURE_LABELS = (L_THREE, L_TWO)

#: How an independent source stands to a differing pair.
EXT_CORROBORATES = "an_independent_source_names_the_person"
EXT_NAME_ONLY = "an_independent_source_touches_the_name_only"
EXT_NONE = "no_independent_source"
EXT_ORDER = (EXT_CORROBORATES, EXT_NAME_ONLY, EXT_NONE)

EXT_TEXT = {
    EXT_CORROBORATES: "independent source, beyond the name",
    EXT_NAME_ONLY: "independent source, name only",
    EXT_NONE: "no independent source",
}

#: The two ways a pair can differ.  Kept apart because they are different
#: statements: naming another place is a disagreement about where, recording a
#: survival is a disagreement about whether.
DIFF_PLACE = "the_register_names_another_place"
DIFF_SURVIVED = "the_register_records_a_survival"
DIFF_ORDER = (DIFF_PLACE, DIFF_SURVIVED)


def difference_kind(register_rec: Record) -> Optional[str]:
    """Which kind of difference this pair shows, or ``None`` for no difference."""
    if place_relation(register_rec) == PLACE_OTHER:
        return DIFF_PLACE
    if fate.record_fate(register_rec) == fate.SURVIVED:
        return DIFF_SURVIVED
    return None


def label_for(fields: Tuple[str, ...], unique_name: bool) -> str:
    """The identification label for one differing pair."""
    if len(fields) >= 3:
        return L_THREE
    if len(fields) == 2:
        return L_TWO
    if len(fields) == 1:
        return L_ONE
    return L_UNIQUE if unique_name else L_SHARED


def name_frequencies(records: Sequence[Record]) -> Counter:
    """How many records in a list bear each compared name.

    Uses the same folding the linkage used, so "occurs once" means "the linkage
    had exactly one candidate to choose from", which is the property that makes
    a name-only match believable.
    """
    return Counter(keys.name_key(r, PRINCIPAL_CONFIG) for r in records)


def _external_view(run: runner.Run) -> Dict[str, Dict[str, list]]:
    """Every cross-reference linkage, indexed by the principal record it touches."""
    coverage: Dict[str, Dict[str, list]] = {}
    for source in corpus_module.CROSSREF_SOURCES:
        coverage[source] = {
            "jms": verifiability.coverage_index(run.paths, run.corpus, source, "jms"),
            "mg64": verifiability.coverage_index(run.paths, run.corpus, source, "mg64"),
        }
        run.log(f"{source}: indexed")
    return coverage


def _external_standing(coverage, jms_rec, mg_id: str) -> Tuple[str, Tuple[str, ...]]:
    """How the independent sources stand to one pair, and which ones they are."""
    corroborating: List[str] = []
    touching: List[str] = []
    jms_id = str(jms_rec["record_id"])
    for source, sides in coverage.items():
        hits = sides["jms"].get(jms_id, []) + sides["mg64"].get(mg_id, [])
        if not hits:
            continue
        touching.append(source)
        # a source the list entry itself cites is no independent check of it
        # (verifiability.cited_by_the_list)
        if any(fields and not verifiability.cited_by_the_list(source, rec, jms_rec)
               for rec, fields, _alt in hits):
            corroborating.append(source)
    if corroborating:
        return EXT_CORROBORATES, tuple(sorted(corroborating))
    if touching:
        return EXT_NAME_ONLY, tuple(sorted(touching))
    return EXT_NONE, ()


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("--cases", type=int, default=0, metavar="N",
                    help="Write the first N differing pairs into the report, "
                         "named, strongest identification first. Off by "
                         "default: per-person output belongs in the export "
                         "layer, with its citations.")
    args = ap.parse_args(argv)
    run = runner.Run("adjudicate", args)

    jms_records = run.corpus.jms()
    register = run.corpus.mg64()
    pairset = pairs_module.load(run.paths, "jms", "mg64")
    resolved = list(pairset.resolve(jms_records, register))
    run.log(f"principal linkage: {len(resolved):,} pairs")

    jms_freq = name_frequencies(jms_records)
    register_freq = name_frequencies(register)
    run.log("name frequencies counted on both sides")

    coverage = _external_view(run)

    # -- label every differing pair ----------------------------------------
    labels: Counter = Counter()
    kinds: Counter = Counter()
    label_by_kind: Counter = Counter()
    label_by_external: Counter = Counter()
    external_totals: Counter = Counter()
    via_alt_by_label: Counter = Counter()
    corroborating_sources: Counter = Counter()
    cases: List[Tuple[int, str, Record, Record, str, str, Tuple[str, ...]]] = []

    for jms_rec, register_rec, row in resolved:
        kind = difference_kind(register_rec)
        if kind is None:
            continue
        jms_id = str(jms_rec["record_id"])
        mg_id = str(register_rec["record_id"])
        # blank tolerance is symmetric, so only a field BOTH records state was
        # compared and can corroborate
        fields = keys.compared_fields(jms_rec, register_rec, PRINCIPAL_CONFIG)
        name = keys.name_key(jms_rec, PRINCIPAL_CONFIG)
        unique = jms_freq.get(name, 0) <= 1 and register_freq.get(name, 0) <= 1
        label = label_for(fields, unique)
        external, sources = _external_standing(coverage, jms_rec, mg_id)

        kinds[kind] += 1
        labels[label] += 1
        label_by_kind[(label, kind)] += 1
        label_by_external[(label, external)] += 1
        external_totals[external] += 1
        if row.via_alternative:
            via_alt_by_label[label] += 1
        for source in sources:
            if external == EXT_CORROBORATES:
                corroborating_sources[source] += 1
        cases.append((LABEL_ORDER.index(label), jms_id, jms_rec, register_rec,
                      label, kind, sources))

    total = sum(labels.values())
    secure = sum(labels.get(name, 0) for name in SECURE_LABELS)
    with_external = external_totals.get(EXT_CORROBORATES, 0)

    # -- statistics ---------------------------------------------------------
    run.stats["differing_pairs"] = {
        "pairs_in_the_principal_linkage": len(resolved),
        "pairs_where_the_two_lists_differ": total,
        "pct_of_the_linkage": runner.pct(total, len(resolved), 2),
        "by_kind": {name: kinds.get(name, 0) for name in DIFF_ORDER},
    }
    run.stats["identification"] = {
        "labels": {name: labels.get(name, 0) for name in LABEL_ORDER},
        "labels_pct": {name: runner.pct(labels.get(name, 0), total, 2)
                       for name in LABEL_ORDER},
        "by_kind": {name: {kind: label_by_kind.get((name, kind), 0)
                           for kind in DIFF_ORDER}
                    for name in LABEL_ORDER},
        "resting_on_at_least_two_corroborating_fields": secure,
        "resting_on_at_least_two_corroborating_fields_pct":
            runner.pct(secure, total, 2),
        "formed_through_an_alternative_reading":
            {name: via_alt_by_label.get(name, 0) for name in LABEL_ORDER},
    }
    run.stats["independent_sources"] = {
        "counts": {name: external_totals.get(name, 0) for name in EXT_ORDER},
        "pct": {name: runner.pct(external_totals.get(name, 0), total, 2)
                for name in EXT_ORDER},
        "by_label": {name: {ext: label_by_external.get((name, ext), 0)
                            for ext in EXT_ORDER}
                     for name in LABEL_ORDER},
        "which_source_corroborates": dict(corroborating_sources.most_common()),
    }

    _write_report(run, len(resolved), total, secure, with_external, kinds,
                  labels, label_by_kind, label_by_external, external_totals,
                  via_alt_by_label, corroborating_sources, cases,
                  int(args.cases))
    return run.write()


def _write_report(run, linked, total, secure, with_external, kinds, labels,
                  label_by_kind, label_by_external, external_totals,
                  via_alt_by_label, corroborating_sources, cases, n_cases):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "This report asks one question about the linked pairs the two lists "
        "describe differently: how securely is the person identified. It does "
        "not ask, and does not answer, which of the two lists is right about "
        "any of them.")

    report.heading("the pairs in question")
    report.kv("pairs in the principal linkage", linked)
    report.kv("pairs where the two lists differ", total,
              f"{runner.pct(total, linked, 2)}% of the linkage")
    report.blank()
    report.table(["the difference", "pairs"],
                 [[name.replace("_", " "), kinds.get(name, 0)] for name in DIFF_ORDER])

    report.heading("how securely the person is identified")
    report.paragraph(
        "What agreed, besides the name, for the pair to be formed at all. The "
        "bottom two rows rest on the name alone and differ only in whether "
        "the name is shared with anybody else; the last row is the one to "
        "distrust.")
    report.blank()
    report.table(
        ["what agreed", "pairs", "% of differing", "another place", "a survival",
         "via alt. reading"],
        [[LABEL_TEXT[name], labels.get(name, 0),
          runner.pct(labels.get(name, 0), total, 2),
          label_by_kind.get((name, DIFF_PLACE), 0),
          label_by_kind.get((name, DIFF_SURVIVED), 0),
          via_alt_by_label.get(name, 0)]
         for name in LABEL_ORDER])
    report.blank()
    report.kv("resting on at least two corroborating fields", secure,
              f"{runner.pct(secure, total, 2)}% of the differing pairs")
    report.paragraph(
        "That figure says how many of these people are identified securely "
        "enough for the difference between the two records to be a difference "
        "about one person rather than a collision between two. It says "
        "nothing whatever about which record is correct.")
    report.paragraph(
        "'Via alt. reading' counts pairs formed using a value the Jasenovac "
        "list itself marks as contested between its own sources. Those pairs "
        "agreed, but with a reading its compilers had already flagged, and "
        "they are shown in their own column rather than being subtracted, "
        "because whether to subtract them is the reader's decision.")

    report.heading("what the independent sources add")
    report.paragraph(
        "Whether any of the eight cross-reference datasets also names the "
        "person. Where one does, and states more than a name, the "
        "identification no longer rests on the two lists alone. This is "
        "evidence about identity; what those sources say about the death is "
        "measured in analysis.verifiability.")
    report.blank()
    report.table(
        ["what agreed"] + [EXT_TEXT[ext] for ext in EXT_ORDER],
        [[LABEL_TEXT[name]] + [label_by_external.get((name, ext), 0)
                               for ext in EXT_ORDER]
         for name in LABEL_ORDER])
    report.blank()
    report.kv("differing pairs an independent source names", with_external,
              f"{runner.pct(with_external, total, 2)}% of the differing pairs")
    report.blank()
    report.line("which independent source it is (a pair may have several):")
    report.table(["source", "differing pairs"],
                 [[source, count] for source, count in corroborating_sources.most_common()])

    report.heading("named cases")
    if n_cases <= 0:
        report.paragraph(
            "None printed. Per-person output is off by default and belongs in "
            "the export layer, which emits it with the source citations "
            "attached and under the conditions set out in the paper's section "
            "on responsible use. Re-run with --cases N to list the N most "
            "securely identified cases here.")
        return

    report.paragraph(
        f"The first {n_cases} differing pairs, ordered by how much agreed and "
        "then by record identifier -- not by any measure of how interesting "
        "the case is, which would be a judgment this module is in no "
        "position to make. Both readings are printed. Neither is endorsed: "
        "these are two records about one person that do not say the same "
        "thing, and that is the whole of the statement being made.")
    report.blank()
    listed = sorted(cases, key=lambda c: (c[0], c[1]))[:n_cases]
    report.table(
        ["what agreed", "name", "born", "the list says", "the register says",
         "independent"],
        [[LABEL_TEXT[label],
          str(jms_rec.get("name_full", "")),
          f"{jms_rec.get('birth_year', '') or '?'} "
          f"{jms_rec.get('birth_place', '') or '?'}",
          str(jms_rec.get("extra", {}).get("camp", "")) or "?",
          (str(register_rec.get("death_place", "")) or "?") if kind == DIFF_PLACE
          else "survived",
          ", ".join(sources) or "-"]
         for _rank, _rid, jms_rec, register_rec, label, kind, sources in listed])


if __name__ == "__main__":
    raise SystemExit(main())
