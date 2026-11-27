# -*- coding: utf-8 -*-
"""A2: does a pair's family come along with it?

Both principal lists record families: brothers and sisters printed with the
same surname, the same father and the same village.  A household here is
exactly that -- the folded surname, the father's name as the linkage compares
it, and the birth place as the linkage compares it, all three stated -- and a
sibling is another member of it with a different given name (the same given
name is a duplicate of one person, not a sibling).  The Jasenovac list has no
surname field; its surname is the last word of the name, which is how the
copy reads for 77,379 of its 83,812 two-word names against 11 the other way
round (measured against the register's own surname field).

For each published pair (list record *l*, register record *r*), the rest of
*l*'s household is looked up in the published linkage:

* **supported** -- at least one sibling of *l* is linked into *r*'s household;
* **contradicted** -- siblings of *l* are linked, none into *r*'s household, and
  at least one into a *different* register household;
* **siblings linked to records with a blank** -- siblings of *l* are linked only
  to register records that belong to no household (a surname, father or birth
  place left blank), so there is nothing to compare;
* **family unlinked** -- *l* has siblings, none of them linked at all;
* **no family** -- *l* has no sibling on the list, or *r* none in the register.

Read with care.  A household is defined by the fields the linkage compares, so
"supported" is a check of coherence, not new evidence; what it adds is the
register's own grouping of the same children.  A contradiction needs the
linkage to have accepted something other than an exact match -- a variant
reading, an initial for a father, or one of the fathers-only name equivalences
-- which is what makes it worth looking at.  Measured, most are
the register writing the same children's father two ways; how, is counted in
``father_only_how_the_two_are_written``.  Nothing here changes a published pair.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, Optional, Tuple

from analysis import pairs as pairs_module
from analysis.link_all import PRINCIPAL_CONFIG
from crosschecks.common import principal_rows
from export import pairbook
from linkkit import keys, namenorm, records

NOT_COMPARABLE = (pairbook.RELATION_VALUES[4], pairbook.RELATION_VALUES[5])


def _jms_parts(rec) -> Tuple[str, str]:
    words = records.full_name(rec).split()
    if len(words) < 2:
        return "", ""
    return namenorm.prepare_name(words[-1]), namenorm.prepare_name(" ".join(words[:-1]))


def _mg64_parts(rec) -> Tuple[str, str]:
    return (namenorm.prepare_name(str(rec.get("surname") or "")),
            namenorm.prepare_name(str(rec.get("name") or "")))


def _households(recs, parts):
    """record id -> household key, and household key -> {record id: given name}."""
    of, members = {}, defaultdict(dict)
    for rec in recs:
        surname, given = parts(rec)
        father = keys.father_key(rec, PRINCIPAL_CONFIG)
        place = keys.birth_place_key(rec)
        if not (surname and given and father and place):
            continue
        key = (surname, father, place)
        rid = str(rec["record_id"])
        of[rid] = key
        members[key][rid] = given
    return of, members


def _siblings(rid, of, members):
    key = of.get(rid)
    if key is None:
        return set()
    mine = members[key][rid]
    return {other for other, given in members[key].items() if other != rid and given != mine}


def run(paths, corpus) -> Dict[str, object]:
    jms, mg64 = corpus.jms(), corpus.mg64()
    l_of, l_members = _households(jms, _jms_parts)
    r_of, r_members = _households(mg64, _mg64_parts)
    stored = pairs_module.load(paths, "jms", "mg64")
    links = [(r.left_id, r.right_id) for r in stored.links()]
    right_of = defaultdict(set)
    for l, r in links:
        right_of[l].add(r)

    rows, _review, _near = principal_rows(paths, corpus)
    relation = {(row.left.record_id, row.right.record_id): row.death_place_relation for row in rows}
    fields = {(row.left.record_id, row.right.record_id): len(row.corroborating) for row in rows}
    via = {(row.left.record_id, row.right.record_id): bool(row.via_alternative) for row in rows}

    status: Dict[Tuple[str, str], str] = {}
    what_differs: Counter = Counter()
    father_forms: Counter = Counter()
    for l, r in links:
        sib_l = _siblings(l, l_of, l_members)
        if not sib_l or r not in r_of:
            status[(l, r)] = "no_family"
            continue
        household_r = set(r_members[r_of[r]])
        # sorted: sib_l is a set, and set order changes from one process to
        # the next, and the breakdown below takes "the first" sibling, which
        # would otherwise vary between runs
        linked = sorted((s, t) for s in sib_l for t in right_of.get(s, ()))
        if not linked:
            status[(l, r)] = "family_unlinked"
        elif any(t in household_r for _s, t in linked):
            status[(l, r)] = "supported"
        elif any(t in r_of for _s, t in linked):
            # a sibling linked into a DIFFERENT register household; which of
            # the three household fields differ, for the first such sibling
            status[(l, r)] = "contradicted"
            t = next(t for _s, t in linked if t in r_of)
            differs = [name for name, a, b in zip(("surname", "father", "birth_place"),
                                                  r_of[r], r_of[t]) if a != b]
            what_differs["+".join(differs)] += 1
            if differs == ["father"]:
                a, b = r_of[r][1], r_of[t][1]
                if len(a.rstrip(".")) == 1 or len(b.rstrip(".")) == 1:
                    father_forms["one_is_an_initial"] += 1
                elif a.startswith(b) or b.startswith(a):
                    father_forms["one_is_a_prefix_of_the_other"] += 1
                else:
                    father_forms["two_different_names"] += 1
        else:
            # siblings linked only to register records in no household (one
            # of surname, father or birth place left blank): not a
            # contradiction, just nothing to compare
            status[(l, r)] = "siblings_linked_to_records_with_a_blank"

    out: Dict[str, object] = {
        "list_records_in_a_household_of_two_or_more":
            sum(1 for k, m in l_members.items() if len(set(m.values())) > 1 for _ in m),
        "register_records_in_a_household_of_two_or_more":
            sum(1 for k, m in r_members.items() if len(set(m.values())) > 1 for _ in m),
    }
    for name in ("supported", "contradicted", "siblings_linked_to_records_with_a_blank",
                 "family_unlinked", "no_family"):
        keys_ = [k for k, v in status.items() if v == name]
        both = [k for k in keys_ if relation.get(k) not in NOT_COMPARABLE]
        differ = [k for k in both if relation.get(k) in pairbook.DIFFERING]
        out[name] = {
            "pairs": len(keys_),
            "differing": len(differ),
            "differing_pct_of_both": round(100.0 * len(differ) / len(both), 2) if both else None,
            "corroborating_fields": dict(sorted(Counter(fields.get(k, 0) for k in keys_).items())),
            "formed_through_a_variant_reading": sum(1 for k in keys_ if via.get(k)),
        }
    out["contradicted"]["which_household_fields_differ"] = dict(what_differs.most_common())
    # where only the father differs: how the two fathers are written (measured:
    # many "different names" are spellings of one name -- Mardehaj,
    # Mordehaj -- and some are plainly different people, which this does not
    # try to tell apart)
    out["contradicted"]["father_only_how_the_two_are_written"] = dict(father_forms.most_common())
    return out
