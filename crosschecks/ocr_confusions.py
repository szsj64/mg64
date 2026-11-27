# -*- coding: utf-8 -*-
"""A4: which one-letter name differences are the scanner's, and does it matter?

The exact rule needs names to fold to the same key, so a roster line the
scanner misread by a letter never meets its person.  The paper's sensitivity
table measures what allowing *any* one edit would add; this asks which of
those edits are the kind the scans actually produce, learned from the corpus
itself, and whether the pairs they would form look better than the rest.

**Learning the confusions.**  Volume III of Miletić prints an index of the
personal names in all three volumes (``Registar ličnih imena``) with the pages
each appears on.  It was typeset separately from the rosters, so where an index
entry and a roster line on the same page name the same person, the two OCR
renderings err independently.  For every index entry, the roster names on its
volume and printed page are compared; the closest is taken when it is unique
and at most two edits away.  Both names are folded exactly as the linkage folds
names (:func:`linkkit.namenorm.prepare_name`), so only the confusions that
*survive* the fold are learned -- a diacritic misread is already harmless.
Every edit of every aligned pair is counted; a substitution, insertion or
deletion seen at least :data:`KNOWN_AT` times is a *known confusion*.

What is learned is every way the index and the roster render one name
differently, which is the scanner's errors *and* the index editor's: some of
the frequent pairs (``m``/``n``, ``i``/``l``, ``h``/``k``) are classic misreads,
others (``a``/``o``, ``a``/``e``) may be the editor putting a name into a
standard form.  Both are differences a linkage of these scans meets, so both
are kept, and the report says which is which only where it is plain.

**Applying them.**  Miletić's rosters are linked against both principal lists
with names allowed one edit apart (the setting of the paper's
``names_within_one_edit`` row).  Of the pairs the published rule did not form,
those whose one name edit is a known confusion are *OCR-plausible*, the rest
*other*; each group is described by how many corroborating fields it agrees
on.  If the confusions mean anything, OCR-plausible pairs corroborate more.
Nothing here changes a published pair.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List, Optional, Tuple

from analysis import pairs as pairs_module
from analysis.link_all import CROSSREF_CONFIG
from linkkit import keys, namenorm, records
from linkkit.linkage import link_records

#: A confusion seen this often in the aligned index/roster pairs is "known".
KNOWN_AT = 5
#: Aligned pairs further apart than this are not taken as one person.
MAX_EDITS = 2
#: Shorter folded names are too easily a different person at one edit.
MIN_LENGTH = 5


def edits(a: str, b: str) -> List[Tuple[str, str]]:
    """The edit operations turning ``a`` into ``b``, from a Levenshtein
    backtrace: ``(x, y)`` substitutes, ``(x, "")`` deletes, ``("", y)`` inserts.
    Ties are broken toward substitution, then deletion, deterministically."""
    n, m = len(a), len(b)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1,
                          d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    ops, i, j = [], n, m
    while i or j:
        if i and j and d[i][j] == d[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            if a[i - 1] != b[j - 1]:
                ops.append((a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif i and d[i][j] == d[i - 1][j] + 1:
            ops.append((a[i - 1], ""))
            i -= 1
        else:
            ops.append(("", b[j - 1]))
            j -= 1
    return ops[::-1]


def _canonical(op: Tuple[str, str]) -> Tuple[str, str]:
    """A confusion is symmetric: two renderings, neither the truth."""
    return tuple(sorted(op))  # type: ignore[return-value]


def learn(corpus, register_rows) -> Dict[str, object]:
    by_page: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    for rec in corpus.miletic():
        extra = rec.get("extra") or {}
        folded = namenorm.prepare_name(records.full_name(rec))
        if folded:
            by_page[(str(extra.get("volume")), str(extra.get("printed_page")))].append(folded)
    from linkkit.compare import levenshtein_distance
    confusions: Counter = Counter()
    aligned = exact = 0
    for row in register_rows:
        index_name = namenorm.prepare_name(f"{row['given_name']} {row['surname']}")
        if len(index_name.replace(" ", "")) < MIN_LENGTH:
            continue
        for page in str(row.get("printed_pages") or "").split():
            names = by_page.get((row["volume"], page))
            if not names:
                continue
            scored = sorted({(levenshtein_distance(index_name, n), n) for n in names})
            best_d, best = scored[0]
            if best_d > MAX_EDITS or (len(scored) > 1 and scored[1][0] == best_d):
                continue
            aligned += 1
            if best_d == 0:
                exact += 1
                continue
            for op in edits(index_name, best):
                confusions[_canonical(op)] += 1
    known = {op for op, n in confusions.items() if n >= KNOWN_AT}
    return {"aligned": aligned, "exact": exact, "confusions": confusions, "known": known}


def _one_edit_is_known(a: str, b: str, known) -> Optional[bool]:
    ops = edits(a, b)
    if len(ops) != 1:
        return None
    return _canonical(ops[0]) in known


def run(paths, corpus) -> Dict[str, object]:
    import csv
    with open(paths.miletic_register, encoding="utf-8") as fh:
        register_rows = list(csv.DictReader(fh))
    learned = learn(corpus, register_rows)
    known = learned["known"]
    out: Dict[str, object] = {
        "index_entries": len(register_rows),
        "aligned_index_roster_pairs": learned["aligned"],
        "of_those_identical_after_folding": learned["exact"],
        "known_at_least": KNOWN_AT,
        "known_confusions": len(known),
        "most_frequent_confusions": [
            {"between": " / ".join(repr(x) if x else "(nothing)" for x in op), "seen": n}
            for op, n in learned["confusions"].most_common(25)],
    }
    config = CROSSREF_CONFIG.but(fuzzy_method="ld", fuzzy_threshold=1, deletion_blocking=True)
    for principal in ("jms", "mg64"):
        left, right = corpus.miletic(), corpus.get(principal)
        published = {(r.left_id, r.right_id)
                     for r in pairs_module.load(paths, "miletic", principal).links()}
        result = link_records(left, right, config)
        groups: Dict[str, Counter] = {"ocr_plausible": Counter(), "other": Counter()}
        records_gaining = {"ocr_plausible": set(), "other": set()}
        linked = {l for l, _r in published}
        for pair in result.links:
            key = (str(pair.left["record_id"]), str(pair.right["record_id"]))
            if key in published:
                continue
            a = keys.name_key(pair.left, config)
            b = keys.name_key(pair.right, config)
            verdict = _one_edit_is_known(a, b, known)
            if verdict is None:
                continue                         # not a one-edit name difference
            group = "ocr_plausible" if verdict else "other"
            groups[group][len(keys.compared_fields(pair.left, pair.right, config))] += 1
            if key[0] not in linked:
                records_gaining[group].add(key[0])
        summary = {}
        for group, counts in groups.items():
            total = sum(counts.values())
            summary[group] = {
                "pairs": total,
                "corroborating_fields": dict(sorted(counts.items())),
                "mean_corroborating_fields":
                    round(sum(k * v for k, v in counts.items()) / total, 3) if total else None,
                "pct_with_two_or_more_fields":
                    round(100.0 * sum(v for k, v in counts.items() if k >= 2) / total, 2) if total else None,
                "roster_records_with_no_published_pair_that_gain_one": len(records_gaining[group]),
            }
        out[f"miletic__{principal}"] = summary
    return out
