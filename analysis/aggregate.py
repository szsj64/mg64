# -*- coding: utf-8 -*-
"""What the two principal lists say about the people they both name.

    python3 -m analysis.aggregate -v

This is the descriptive analysis of the principal linkage: how large the two
lists are, how much of them the linkage reaches, and -- for the people both
lists name -- whether the two say the same thing about the death.

It answers a question of a different shape from :mod:`analysis.verifiability`.
That module asks how much of the linkage can be checked against a source
outside both lists, and reports a small checkable subset and a large remainder.
This module makes no appeal to anything outside the two lists at all: it simply
reads both statements and counts how often they coincide.  Neither module
adjudicates, and this one is if anything the more exposed to being misread, so
the vocabulary is fixed and dull on purpose.

The vocabulary, and why it is what it is
----------------------------------------
Every record in the Jasenovac Memorial Site list places its person at the
Jasenovac sites: that is what the list is.  The 1964 register places its people
wherever its canvassers wrote, which for a linked person may be the same camp,
some other place, or nowhere at all.  So the comparison has exactly three
outcomes, and they are named for what they are:

``both place the death at the Jasenovac sites``
    the register's place field also names Jasenovac or Stara Gradiška.

``the register names another place``
    the register names a place, and it is not at the Jasenovac sites.  This is a
    **difference between two texts**.  It is not a finding that either text is
    wrong, and this package does not contain the sentence that says it is.

``the register names no place``
    ``nepoznato``, a dash, a blank.  Folded into neither of the other two.  A
    canvasser who did not know where someone died did not thereby agree or
    disagree with anybody, and counting silence as either would manufacture a
    result out of a gap.

The third category is the one that most easily disappears in a summary, and it
is large.  Wherever this report gives a percentage it gives the denominator
next to it, so that a rate over "pairs where both sources name a place" is not
read as a rate over the linkage.

What this module deliberately does not compute
-----------------------------------------------
There is no "accuracy", no "error rate", and no column headed "correct".  A
difference between two compilations is a difference between two compilations.
The individual cases are exported with both readings and both citations by the
export layer, and the historian reading them decides; several are discussed in
the paper by name, in each case with both statements set out and neither
endorsed.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, Optional, Sequence, Tuple

from linkkit import campplace, fate, keys
from sources import jms as jms_source

from analysis import corpus as corpus_module
from analysis import pairs as pairs_module
from analysis import runner
from analysis.link_all import PRINCIPAL_CONFIG

Record = Dict[str, object]

#: The three ways the register's place field can stand to the camp placement
#: the Jasenovac list makes.  Keys of every place-keyed table below, in the
#: order they are printed.
PLACE_AGREES = "both_place_the_death_in_the_camp_system"
PLACE_OTHER = "the_register_names_another_place"
PLACE_SILENT = "the_register_names_no_place"
PLACE_ORDER = (PLACE_AGREES, PLACE_OTHER, PLACE_SILENT)

#: Printable forms, so that the report and the paper use one wording.
PLACE_LABELS = {
    PLACE_AGREES: "both place it at the Jasenovac sites",
    PLACE_OTHER: "the register names another place",
    PLACE_SILENT: "the register names no place",
}

#: The same three, short enough to be column headings in a cross-tabulation.
#: Separate from :data:`PLACE_LABELS` rather than derived from it, because a
#: heading that has been mechanically truncated is a heading nobody checked.
PLACE_HEADINGS = {
    PLACE_AGREES: "Jasenovac sites",
    PLACE_OTHER: "another place",
    PLACE_SILENT: "no place",
}

#: What the register says happened, independently of where.  Same three-way
#: discipline: :data:`linkkit.fate.UNKNOWN` is a statement of ignorance and is
#: never promoted to a death.
FATE_ORDER = (fate.DIED, fate.SURVIVED, fate.UNKNOWN)

#: How many of the most frequent "other places" the report lists.  A round
#: number with no analytical content; the full distribution is in the JSON.
TOP_PLACES = 25

#: How one record's death year stands to another's.  ``Y_SILENT`` is a category
#: of its own for the reason it always is here: a source that gives no year has
#: not dated the death either earlier or later than anything.
Y_LATER = "the_other_source_dates_it_later"
Y_SAME = "the_two_dates_agree"
Y_EARLIER = "the_other_source_dates_it_earlier"
Y_SILENT = "one_or_both_state_no_year"
YEAR_ORDER = (Y_LATER, Y_SAME, Y_EARLIER, Y_SILENT)


def place_relation(register_rec: Record) -> str:
    """How the register's place field stands to the camp placement.

    Reads only the register record: the Jasenovac list side needs no reading
    because every record in it is a camp record by construction, which is
    checked once in :func:`_check_camp_assumption` rather than assumed here.
    """
    classified = campplace.classify_place(str(register_rec.get("death_place", "")))
    if classified == "camp":
        return PLACE_AGREES
    if classified == "elsewhere":
        return PLACE_OTHER
    return PLACE_SILENT


def _check_camp_assumption(run: runner.Run, jms_records: Sequence[Record]) -> int:
    """Count list records whose ``Camp:`` field names neither camp.

    The claim that the Jasenovac list places every record at the Jasenovac sites
    is load-bearing for the whole comparison, so it is measured rather than
    asserted.  A handful of records carry an empty or ``NULL`` camp field; they
    are reported, and they are why the two camp counts below do not add up to
    the size of the list.
    """
    jasenovac = sum(1 for r in jms_records
                    if jms_source.is_camp_record(r, corpus_module.CAMP_JASENOVAC))
    gradiska = sum(1 for r in jms_records
                   if jms_source.is_camp_record(r, corpus_module.CAMP_STARA_GRADISKA))
    unassigned = len(jms_records) - jasenovac - gradiska
    run.stats["jasenovac_list"] = {
        "records": len(jms_records),
        "camp_jasenovac": jasenovac,
        "camp_stara_gradiska": gradiska,
        "camp_field_empty_or_null": unassigned,
    }
    return unassigned


def _corroboration(jms_rec: Record, register_rec: Record,
                   row: pairs_module.PairRow) -> Tuple[int, Tuple[str, ...]]:
    """How much besides the name the linkage had to agree on for this pair.

    Blank tolerance is symmetric, so a field is compared -- and can corroborate
    -- only where BOTH records state it: :func:`linkkit.keys.compared_fields`.
    Until 2026-09-23 this counted the fields the list alone states, which was
    the same thing only while blanks were forgiven on the left and nowhere else.  A pair resting on the name alone is not thereby
    wrong -- the two lists agree about a person for whom the list records
    nothing else -- but it is weaker than one resting on a name, a father and a
    year, and the paper reports the distribution rather than a single figure
    for "the linkage".

    The second element is the fields that matched only through an alternative
    reading: they did agree, but with a value the source itself flagged as
    contested, and that is kept visible rather than folded into the count.
    """
    return (len(keys.compared_fields(jms_rec, register_rec, PRINCIPAL_CONFIG)),
            tuple(row.via_alternative))


def year_relation(reference: Record, other: Record) -> str:
    """How ``other``'s death year stands to ``reference``'s: one of YEAR_ORDER.

    Lives here, beside :func:`place_relation`, because two analyses ask the
    question and must get one answer.  They did not: this module compared the
    two year fields as strings and reported three outcomes, while
    :mod:`analysis.combat_deaths` parsed them as integers and reported four,
    so a year the register wrote as ``1942.`` counted as a disagreement in one
    table and as an unreadable year in the other.  Nothing in the published
    numbers turned on it, which is exactly why it would have gone on being
    true.
    """
    try:
        left = int(str(reference.get("death_year", "")).strip() or 0)
        right = int(str(other.get("death_year", "")).strip() or 0)
    except ValueError:
        return Y_SILENT
    if not left or not right:
        return Y_SILENT
    if right > left:
        return Y_LATER
    if right == left:
        return Y_SAME
    return Y_EARLIER


#: The signed relation collapsed onto the three-way one this module reports.
#: Direction is not dropped because it is uninteresting but because the
#: question here is whether the two lists agree about when the person died,
#: and "the register says a year earlier" and "a year later" are the same
#: answer to that.  :mod:`analysis.combat_deaths` asks the other question and
#: uses the signed form.
_COARSE_YEAR = {
    Y_SAME: "same_year",
    Y_LATER: "different_year",
    Y_EARLIER: "different_year",
    Y_SILENT: "one_or_both_silent",
}


def register_reading(jms_rec: Record) -> Tuple[str, ...]:
    """The values the list quotes from the register itself -- its
    ``SZSJ64*...`` readings, e.g. ``SZSJ64*BLAN,1918,1942,JASENOVAC`` -- one
    value per element, the page number after ``=`` dropped."""
    out = []
    for entry in (keys.alt_text(jms_rec) or "").split(";"):
        entry = entry.strip()
        if entry.upper().startswith("SZSJ64*"):
            out.extend(v.strip() for v in entry.split("*", 1)[1].split("=")[0].split(",")
                       if v.strip())
    return tuple(out)


def quoted_register_place(jms_rec: Record, register_rec: Record) -> str:
    """For a pair in which the register places the death elsewhere: what the
    list's own quotation of the register says (a referee's reading,
    2026-10-03).  ``"the_camp"`` -- the list quotes the register at a site,
    so the register it read and the record linked here part company (a
    duplicate in the register, or another edition); ``"the_registers_place"``
    -- it quotes the very place the linked record names and places the death
    at the camp all the same; ``"neither"``; ``"no_quotation"``."""
    values = register_reading(jms_rec)
    if not values:
        return "no_quotation"
    if any(campplace.classify_place(v) == "camp" for v in values):
        return "the_camp"
    place = str(register_rec.get("death_place", "") or "")
    if any(campplace.places_compatible(v, place) for v in values):
        return "the_registers_place"
    return "neither"


def _year_agreement(jms_rec: Record, register_rec: Record) -> str:
    """Whether the two lists give the same year of death."""
    return _COARSE_YEAR[year_relation(jms_rec, register_rec)]


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = runner.parser(__doc__).parse_args(argv)
    run = runner.Run("aggregate", args)

    jms_records = run.corpus.jms()
    register = run.corpus.mg64()
    pairset = pairs_module.load(run.paths, "jms", "mg64")
    resolved = list(pairset.resolve(jms_records, register))
    total = len(resolved)
    run.log(f"principal linkage: {total:,} pairs")

    unassigned = _check_camp_assumption(run, jms_records)

    # -- the register as published, before any linkage ---------------------
    # One boundary and one three-way split, from campplace, the same function
    # every other table in the package uses.  A second count used to sit in
    # this object under the key
    # "matched_by_the_linkage_population_predicate", computed by a different
    # rule that folded "nepoznato" into the Jasenovac sites; it differed from the
    # row above it by 25,355 records and was named after a population the
    # study does not link against.  It has been removed along with the
    # predicate -- see the note in sources/mg64.py.
    register_places = Counter(
        campplace.classify_place(str(r.get("death_place", ""))) for r in register)
    # The shares are carried here as well as in the report because they are
    # quoted, and a figure quoted from a report but absent from the stats file
    # can only be re-derived by dividing two other numbers -- which is the one
    # thing this package asks its reader not to have to do.
    run.stats["register"] = {
        "records": len(register),
        "places_the_death_in_the_camp_system": register_places.get("camp", 0),
        "names_some_other_place": register_places.get("elsewhere", 0),
        "names_no_place": register_places.get("none", 0),
        "pct": {
            "places_the_death_in_the_camp_system":
                runner.pct(register_places.get("camp", 0), len(register), 2),
            "names_some_other_place":
                runner.pct(register_places.get("elsewhere", 0), len(register), 2),
            "names_no_place":
                runner.pct(register_places.get("none", 0), len(register), 2),
        },
    }

    # -- coverage -----------------------------------------------------------
    per_jms: Counter = Counter()
    per_register: Counter = Counter()
    for jms_rec, register_rec, _row in resolved:
        per_jms[str(jms_rec["record_id"])] += 1
        per_register[str(register_rec["record_id"])] += 1
    run.stats["linkage"] = {
        "configuration": pairset.stats.get("configuration"),
        "pairs": total,
        "distinct_jasenovac_records": len(per_jms),
        "distinct_register_records": len(per_register),
        "share_of_the_jasenovac_list_pct":
            runner.pct(len(per_jms), len(jms_records), 2),
        "share_of_the_register_pct":
            runner.pct(len(per_register), len(register), 2),
        "register_records_claimed_by_more_than_one_list_record":
            sum(1 for n in per_register.values() if n > 1),
        "pairs_resting_on_an_alternative_reading":
            sum(1 for _j, _m, row in resolved if row.via_alternative),
        # Formed only through one part of a hyphenated name -- counted apart
        # from the alternative readings, which name fields; see
        # linkkit.linkage.Pair.name_part.  Their tiers are reported below.
        "pairs_formed_through_a_name_part":
            sum(1 for _j, _m, row in resolved if row.name_part),
    }

    # -- the comparison itself ---------------------------------------------
    place_counts: Counter = Counter()
    fate_counts: Counter = Counter()
    place_by_fate: Counter = Counter()
    other_places: Counter = Counter()
    quoted: Counter = Counter()
    complex_places: Counter = Counter()
    tier_counts: Counter = Counter()
    tier_by_place: Counter = Counter()
    via_counts: Counter = Counter()
    name_part_tiers: Counter = Counter()
    death_place_is_a_birth_place: Counter = Counter()
    year_counts: Counter = Counter()
    camp_side: Counter = Counter()
    relations_by_person: Dict[str, set] = defaultdict(set)

    for jms_rec, register_rec, row in resolved:
        relation = place_relation(register_rec)
        relations_by_person[str(jms_rec["record_id"])].add(relation)
        register_fate = fate.record_fate(register_rec)
        tier, via = _corroboration(jms_rec, register_rec, row)

        place_counts[relation] += 1
        # Is the place the register names the person's own birth place?  The
        # register's place column may hold a birth place or a residence as well
        # as a place of death (L64 shows it), so this is reported beside the
        # differences it could explain -- a death at home, or a column holding
        # the birth place; the two cannot be told apart from these records
        # (a referee's cold read, 2026-09-28).
        named = keys.place_key(str(register_rec.get("death_place", "") or ""))
        if named and named in (keys.birth_place_key(register_rec),
                               keys.birth_place_key(jms_rec)):
            death_place_is_a_birth_place[relation] += 1
        fate_counts[register_fate] += 1
        place_by_fate[(relation, register_fate)] += 1
        tier_counts[tier] += 1
        if row.name_part:
            name_part_tiers[tier] += 1
        tier_by_place[(tier, relation)] += 1
        year_counts[_year_agreement(jms_rec, register_rec)] += 1
        for field_name in via:
            via_counts[field_name] += 1
        if relation == PLACE_OTHER:
            other_places[str(register_rec.get("death_place", "")).strip()] += 1
            quoted[quoted_register_place(jms_rec, register_rec)] += 1
        elif relation == PLACE_AGREES:
            # Pairs that are among the Jasenovac sites only because of the wider
            # reading: the register names an outlying Jasenovac site
            # rather than either camp.  Counted here so the report can say what
            # the boundary is worth without reclassifying anything.
            place = str(register_rec.get("death_place", "")).strip()
            if not campplace.names_the_two_camps(place):
                complex_places[place] += 1
        camp_side[str(jms_rec.get("extra", {}).get("camp", "")).strip() or "(blank)"] += 1

    # The denominator for the place comparison is the pairs where the register
    # names a place at all.  Reported as its own number, never folded in.
    named = place_counts.get(PLACE_AGREES, 0) + place_counts.get(PLACE_OTHER, 0)

    run.stats["place_comparison"] = {
        "pairs": total,
        "counts": {name: place_counts.get(name, 0) for name in PLACE_ORDER},
        "pct_of_all_pairs": {name: runner.pct(place_counts.get(name, 0), total, 2)
                             for name in PLACE_ORDER},
        "pairs_where_the_register_names_a_place": named,
        "pct_of_pairs_where_the_register_names_a_place": {
            name: runner.pct(place_counts.get(name, 0), named, 2)
            for name in (PLACE_AGREES, PLACE_OTHER)},
    }
    # The same comparison counted by PERSON -- distinct Jasenovac-list records
    # -- rather than by pair.  Every linkage keeps every qualifying counterpart,
    # so a person can have several, and they need not agree with each other.
    # The pair is the unit everywhere else (a pair asserts nothing about
    # identity); this is here because a reader will ask how many people, and a
    # number quoted in the paper must come from a stats file.  Added 2026-09-27.
    people_named = [v for v in relations_by_person.values()
                    if PLACE_AGREES in v or PLACE_OTHER in v]
    any_other = sum(1 for v in people_named if PLACE_OTHER in v)
    only_other = sum(1 for v in people_named if PLACE_OTHER in v and PLACE_AGREES not in v)
    run.stats["place_comparison_by_person"] = {
        "list_records_linked": len(relations_by_person),
        "with_a_counterpart_naming_a_place": len(people_named),
        "with_at_least_one_counterpart_naming_another_place": any_other,
        "with_at_least_one_counterpart_naming_another_place_pct":
            runner.pct(any_other, len(people_named), 2),
        "whose_counterparts_naming_a_place_all_name_another": only_other,
        "whose_counterparts_disagree_with_each_other":
            sum(1 for v in people_named if PLACE_OTHER in v and PLACE_AGREES in v),
    }
    run.stats["register_fate"] = {
        "counts": {name: fate_counts.get(name, 0) for name in FATE_ORDER},
        "by_place_relation": {
            relation: {name: place_by_fate.get((relation, name), 0)
                       for name in FATE_ORDER}
            for relation in PLACE_ORDER},
    }
    run.stats["other_places_named_by_the_register"] = dict(other_places.most_common())

    # -- how much of the agreement is the boundary rather than the sources
    # The camp/not-camp split is drawn by a coded rule
    # (linkkit.campplace.is_camp_place), and every headline figure in this
    # study depends on where that rule puts its edge.  The rule counts the
    # outlying sites among the Jasenovac sites, following a
    # declared and editable list (linkkit/camp_places.txt; by default the site
    # list of L64); this measures what that choice is worth, so that the
    # sensitivity of the result to the boundary is
    # a number in the report rather than an objection a reader has to raise.
    # Nothing here is reclassified: the narrow reading is reported beside the
    # figure the analysis uses, and neither is called a correction of the other.
    complex_pairs = sum(complex_places.values())
    other_pairs = place_counts.get(PLACE_OTHER, 0)
    run.stats["outlying_localities_of_the_complex"] = {
        "pairs": complex_pairs,
        "pct_of_pairs_where_the_register_names_a_place":
            runner.pct(complex_pairs, named, 2),
        "places": dict(complex_places.most_common()),
        "under_the_narrow_reading_the_two_camps_only": {
            "another_place": other_pairs + complex_pairs,
            "pct_of_pairs_where_the_register_names_a_place":
                runner.pct(other_pairs + complex_pairs, named, 2),
        },
    }
    # The other half of the boundary: what it refuses.  The rule matches whole
    # folded strings against a closed list rather than stems, and the reason
    # given for that -- in this package's own prose and in the paper drawn from
    # it -- is that these site names are shared with unrelated settlements, some
    # of them far larger than the sites.  That reason is a claim about the
    # register, so it is measured against the register here rather than
    # asserted.  Each rejected form is counted over every register record, not
    # merely over the linked pairs, because the question is how many records a
    # looser rule would have moved across the boundary in total.
    #
    # These are counts of records carrying the form, not of records a stem rule
    # would certainly have admitted: whether any particular loose rule reaches
    # a given string depends on the rule.  They are the size of the exposure,
    # which is the honest thing to report, and they are an upper bound on it.
    # Named for the fold and not "register_places", which is already taken
    # further up by the camp/elsewhere/none classification and is passed from
    # there into the report.  Reusing the name silently replaced that counter
    # and printed three zeros into a published table.
    folded_register_places = Counter(
        campplace.fold_place(str(rec.get("death_place", ""))).strip(".,;:")
        for rec in register)
    run.stats["what_the_boundary_refuses"] = {
        "records_in_the_register": len(register),
        "forms": {form: {"records": folded_register_places.get(form, 0),
                         "why_it_is_refused": reason}
                  for form, reason in campplace.REJECTED_NEAR_FORMS},
        "records_carrying_a_refused_form":
            sum(folded_register_places.get(form, 0)
                for form, _reason in campplace.REJECTED_NEAR_FORMS),
    }

    run.stats["corroboration"] = {
        "fields_the_list_stated_and_the_linkage_agreed_on":
            {str(k): v for k, v in sorted(tier_counts.items())},
        "by_place_relation": {
            str(tier): {relation: tier_by_place.get((tier, relation), 0)
                        for relation in PLACE_ORDER}
            for tier in sorted(tier_counts)},
        # the share of each tier's pairs, among those where the register
        # names a place, in which it names another (the author, 2026-10-03)
        "the_register_names_another_place_pct_by_tier": {
            str(tier): runner.pct(
                tier_by_place.get((tier, PLACE_OTHER), 0),
                tier_by_place.get((tier, PLACE_OTHER), 0)
                + tier_by_place.get((tier, PLACE_AGREES), 0), 2)
            for tier in sorted(tier_counts)},
        "fields_matched_only_via_an_alternative_reading": dict(via_counts.most_common()),
        "pairs_formed_through_a_name_part_by_tier":
            {str(tier): name_part_tiers.get(tier, 0) for tier in sorted(tier_counts)},
    }
    run.stats["what_the_list_quotes_from_the_register_where_they_differ"] = {
        name: quoted.get(name, 0)
        for name in ("the_camp", "the_registers_place", "neither", "no_quotation")}
    run.stats["the_register_place_is_a_birth_place"] = {
        relation: {"pairs": death_place_is_a_birth_place.get(relation, 0),
                   "pct_of_those_pairs": runner.pct(
                       death_place_is_a_birth_place.get(relation, 0),
                       place_counts.get(relation, 0), 2)}
        for relation in (PLACE_OTHER, PLACE_AGREES)}
    run.stats["death_year"] = dict(year_counts.most_common())
    run.stats["jasenovac_side_camp"] = dict(camp_side.most_common())

    _write_report(run, total, named, unassigned, place_counts, fate_counts,
                  place_by_fate, other_places, tier_counts, tier_by_place,
                  via_counts, year_counts, camp_side, len(jms_records),
                  len(register), register_places, per_jms, per_register,
                  pairset, complex_places)
    return run.write()


def _write_report(run, total, named, unassigned, place_counts, fate_counts,
                  place_by_fate, other_places, tier_counts, tier_by_place,
                  via_counts, year_counts, camp_side, jms_n, register_n,
                  register_places, per_jms, per_register, pairset,
                  complex_places):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "This report compares what the Jasenovac Memorial Site list and the "
        "1964 Yugoslav register each say about the people both of them name. "
        "Where the two differ, the report records that they differ. It does "
        "not record that either of them is mistaken, and no number in it "
        "should be read as doing so.")

    report.heading("the two lists as published")
    report.kv("Jasenovac Memorial Site list", jms_n, "records")
    report.kv("  assigned to Jasenovac",
              run.stats["jasenovac_list"]["camp_jasenovac"])
    report.kv("  assigned to Stara Gradiska",
              run.stats["jasenovac_list"]["camp_stara_gradiska"])
    report.kv("  camp field empty or NULL", unassigned)
    report.blank()
    report.kv("1964 Yugoslav register", register_n, "records")
    report.kv("  places the death at the Jasenovac sites", register_places.get("camp", 0),
              f"{runner.pct(register_places.get('camp', 0), register_n, 2)}%")
    report.kv("  names some other place", register_places.get("elsewhere", 0),
              f"{runner.pct(register_places.get('elsewhere', 0), register_n, 2)}%")
    report.kv("  names no place", register_places.get("none", 0),
              f"{runner.pct(register_places.get('none', 0), register_n, 2)}%")

    report.heading("the linkage")
    report.kv("configuration", pairset.stats.get("configuration"))
    report.kv("candidate pairs", total)
    report.kv("distinct list records linked", len(per_jms),
              f"{runner.pct(len(per_jms), jms_n, 2)}% of the list")
    report.kv("distinct register records linked", len(per_register),
              f"{runner.pct(len(per_register), register_n, 2)}% of the register")
    report.kv("register records with more than one counterpart",
              sum(1 for n in per_register.values() if n > 1))
    report.paragraph(
        "A candidate pair is a pair of records the linkage found comparable. "
        "It is not an assertion that the two records are the same person; the "
        "corroboration table below says how much each pair rests on.")

    report.heading("what the two lists say about the place of death")
    report.paragraph(
        "Every record in the Jasenovac list places the death at the "
        "Jasenovac sites, so the rows below are what the register says about the same "
        "person. The third row is neither agreement nor disagreement: the "
        "register names no place there at all.")
    report.blank()
    report.table(
        ["the register", "pairs", "% of pairs", "% where it names a place"],
        [[PLACE_LABELS[name], place_counts.get(name, 0),
          runner.pct(place_counts.get(name, 0), total, 2),
          runner.pct(place_counts.get(name, 0), named, 2)
          if name != PLACE_SILENT else None]
         for name in PLACE_ORDER])
    report.blank()
    report.kv("pairs where the register names a place", named,
              f"{runner.pct(named, total, 2)}% of pairs")
    report.paragraph(
        "The last column is a rate over that smaller number and must be "
        "quoted with it. A rate over the pairs where both sources name a "
        "place is not a rate over the linkage, and it is emphatically not a "
        "rate over either list.")

    report.heading("what the register says happened")
    report.paragraph(
        "The register's own statement of the fate, read separately from the "
        "place. 'Says nothing' includes the entries recording a person as "
        "missing: a canvasser who wrote 'nestao' recorded that they did not "
        "know, and this package never converts that into a death.")
    report.blank()
    report.table(
        ["the register says"] + [PLACE_HEADINGS[name] for name in PLACE_ORDER] + ["total"],
        [[{fate.DIED: "the person died",
           fate.SURVIVED: "the person survived",
           fate.UNKNOWN: "says nothing"}[name]]
         + [place_by_fate.get((relation, name), 0) for relation in PLACE_ORDER]
         + [fate_counts.get(name, 0)]
         for name in FATE_ORDER])

    report.heading("where the register names another place")
    report.paragraph(
        "The places the register names for people the Jasenovac list places "
        "at the Jasenovac sites, most frequent first. Spellings are as printed, "
        "including the canvassers' misspellings; normalizing them would be a "
        "judgment about what somebody meant.")
    report.blank()
    report.table(["pairs", "the register's place of death"],
                 [[count, place] for place, count in other_places.most_common(TOP_PLACES)])
    if len(other_places) > TOP_PLACES:
        report.blank()
        report.kv("distinct places named", len(other_places),
                  f"{TOP_PLACES} shown; all of them are in the stats file")

    report.heading("how much of the agreement is the boundary and not the sources")
    stats = run.stats["outlying_localities_of_the_complex"]
    report.paragraph(
        "The Jasenovac sites were not one perimeter. The camps worked a ring of "
        "estates, brickworks and execution grounds outside the two places they "
        "are named after, and a death at one of them was a death at the Jasenovac sites. The "
        "pairs below are among the Jasenovac sites for that reason and not "
        "because either source named a camp. Which places count among the "
        "Jasenovac sites is an open question on which compilers differ, and this "
        "package does not settle it: it adopts one fixed list as a declared "
        "choice -- by default the sites tabulated in L64, an early and "
        "not yet public version of the 1964 register -- kept in "
        "linkkit/camp_places.txt, where any other list can be substituted. "
        "Entries are matched as whole strings so that the unrelated villages "
        "sharing these names are not swept in.")
    report.blank()
    report.table(["pairs", "outlying Jasenovac site"],
                 [[count, place] for place, count in complex_places.most_common()])
    report.blank()
    report.kv("pairs resting on an outlying Jasenovac site", stats["pairs"],
              f"{stats['pct_of_pairs_where_the_register_names_a_place']}% of "
              f"the pairs where the register names a place")
    report.kv("under the narrow reading, the two camps only",
              stats["under_the_narrow_reading_the_two_camps_only"]["another_place"],
              f"{stats['under_the_narrow_reading_the_two_camps_only']['pct_of_pairs_where_the_register_names_a_place']}%"
              " of pairs where the register names a place would then differ")
    report.paragraph(
        "That second figure is not this study's result and is not offered as "
        "one. It is the same comparison with one coded rule moved, reported "
        "so that the rule is visible. Which of these places belongs inside "
        "the perimeter is a question per name, for an archive, and this "
        "package does not answer it.")

    report.heading("what the boundary refuses, and what refusing it is worth")
    refused = run.stats["what_the_boundary_refuses"]
    report.paragraph(
        "The rule matches whole strings against the closed list above and "
        "never a stem, and the reason is that these site names are shared "
        "with unrelated settlements -- several of which are far larger than "
        "the sites. That is a claim about the register, so it is counted "
        "against the register here rather than asserted. Every record is "
        "counted, not only the linked ones: the question is the size of what "
        "a looser rule would have moved.")
    report.paragraph(
        "Read the column as an exposure and not as a correction already "
        "applied. Whether any particular loose rule would reach any "
        "particular string depends on that rule; what these counts establish "
        "is how much turns on not writing one.")
    report.blank()
    report.table(
        ["records", "refused form", "why it is refused"],
        [[entry["records"], form, entry["why_it_is_refused"]]
         for form, entry in sorted(refused["forms"].items(),
                                   key=lambda kv: (-kv[1]["records"], kv[0]))])
    report.blank()
    report.kv("records carrying a refused form",
              refused["records_carrying_a_refused_form"],
              f"of {refused['records_in_the_register']:,} in the register")

    report.heading("how much each pair rests on")
    report.paragraph(
        "Besides the name, the fields the Jasenovac list states -- father's "
        "name, birth year, birth place -- had to agree for the pair to be "
        "formed. This is how many of them there were. Pairs resting on the "
        "name alone are the weakest and are counted here so that they can be "
        "set aside by any reader who wants to.")
    report.blank()
    report.table(
        ["fields agreed", "pairs", "% of pairs"] + [PLACE_HEADINGS[n] for n in PLACE_ORDER],
        [[tier, tier_counts.get(tier, 0), runner.pct(tier_counts.get(tier, 0), total, 2)]
         + [tier_by_place.get((tier, relation), 0) for relation in PLACE_ORDER]
         for tier in sorted(tier_counts)])
    report.blank()
    report.line("fields that matched only through an alternative reading:")
    report.table(["field", "pairs"],
                 [[name, count] for name, count in via_counts.most_common()])
    report.paragraph(
        "An alternative reading is a value the Jasenovac list itself records "
        "as contested, marked with an asterisk in its Source field. A pair "
        "that needed one still agreed, but it agreed with a reading the "
        "compilers had already flagged, and it is kept visible here for that "
        "reason.")

    report.heading("the year of death")
    report.table(
        ["", "pairs", "% of pairs"],
        [[name.replace("_", " "), year_counts.get(name, 0),
          runner.pct(year_counts.get(name, 0), total, 2)]
         for name in ("same_year", "different_year", "one_or_both_silent")])

    report.heading("which camp the list assigns")
    report.paragraph(
        "The camp field of the Jasenovac-list side of each pair. An asterisk "
        "is the list's own mark that its sources disagreed about the value.")
    report.blank()
    report.table(["camp", "pairs"],
                 [[camp, count] for camp, count in camp_side.most_common()])


if __name__ == "__main__":
    raise SystemExit(main())
