# -*- coding: utf-8 -*-
"""What the Jasenovac list says its records came from, and how much of that the
linkage gets back.

    python3 -m analysis.declared_provenance -v
    python3 -m analysis.declared_provenance --family Ražokrak -v

Why this analysis exists
------------------------
Every other module in this package measures the linkage against itself: how
many pairs, how much each rests on, how the count moves when a setting is
relaxed.  None of that answers the question a reviewer asks first, which is how
much of the truth the linkage found.  There is no gold standard for these two
lists, and constructing one by hand over 83,837 records is not possible.

But there is something almost as good, and it is already in the data.  The
Jasenovac list publishes, for each record, the compilations that record was
drawn from -- the ``Source:`` field, in an abbreviated notation of about a
thousand distinct tags.  One of those tags is the 1964 register.  When the list
names it, the list is asserting that this person has a counterpart in the
register: not that our matcher can find it, but that the compilers, working by
hand and with access to both texts, did find it.

That assertion is an external, independent, per-record statement about where a
link ought to exist.  It gives three things no internal measure can:

*recall*
    Of the records that declare the register, how many does the matcher link?
    This is a lower bound on recall, not an estimate of it -- see the caveats.

*discriminant validity*
    Records that do **not** declare the register should link far less often.
    If they linked at the same rate, the linkage would be finding name
    coincidences rather than people, and no amount of internal consistency
    would show that.

*a diagnosis*
    For every declared link the matcher missed, the module recomputes the three
    field comparisons against every register record in the same block and
    reports the smallest obstacle: the field or fields that at least one
    candidate would have needed relaxed.  That turns "the matcher is
    conservative" into a table saying exactly how it is conservative and on
    which field, which is what a reader deciding whether to relax a setting
    actually needs.

Caveats, which are not small
----------------------------
**A declaration is not a link.**  The tag says the record was compiled with the
register among its sources.  It does not identify *which* register entry, and
the compilers may have used the register for one field of a record built mainly
from something else.  A record can therefore declare the register honestly and
have no single counterpart in it.

**The register is one book and the list is about the Jasenovac sites.**  The 1964
register covers the whole of Yugoslavia's war dead; a Jasenovac record whose
person the 1964 canvass never reached has no counterpart to find, whatever the
list declares.

**So the recall figure is a floor and is reported as one.**  A matcher that
recovered every recoverable declared link would still not reach 100% here.  The
number is useful because it is a floor computed the same way for every
configuration, so the *comparison* between configurations is sound even where
the level is not.

**And the discriminant contrast is the stronger of the two results.**  It needs
no assumption about what a declaration means, only that declarations are not
assigned at random.

The worked example
------------------
The last section prints one surname's records from both lists side by side.  It
exists because a table of obstacle counts does not show a reader what an
obstacle looks like, and because the paper needs one worked case that anybody
can re-derive.  ``--family`` takes any surname; the default is the one the paper
prints.  Nothing in the analysis depends on the choice, and the section can be
skipped with ``--family ""``.

What this module does not say
-----------------------------
Nothing here is a judgment about either list.  A record the matcher missed is
a record the matcher missed.  A field on which two records disagree is a field
on which two records disagree.  Neither is evidence that a compiler was wrong,
and the report is written so that no row of it can be quoted as if it were.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence, Set, Tuple

from linkkit import keys
from linkkit.linkage import _field_verdict, _year_verdict

from analysis import pairs as pairs_module
from analysis import runner
from analysis.link_all import PRINCIPAL_CONFIG

Record = Dict[str, object]

#: The tag the Jasenovac list uses for the 1964 register -- the source this
#: study links it against.  Matched case-insensitively against the part of a
#: ``Source:`` entry that precedes any ``*`` or ``=``.
REGISTER_TAG = "szsj64"

#: The Bosniac Institute's 1992 republication of the same 1964 canvass.  Kept
#: separate rather than merged: it is a different book with a different
#: editorial history, and a reader who thinks it should not count as a
#: declaration of the register can read the two rows separately.  The union is
#: reported as well, and the headline figure uses REGISTER_TAG alone, which is
#: the conservative choice.
REPUBLICATION_TAG = "bi.64"

#: The misspellings of the tags that matter to this study, read by a person
#: off the list's own strings (2026-09-27, at the author's question).  The list
#: writes one compilation many ways -- "szsj6", "stsj64", "szsj644" for the
#: register -- so counting distinct strings counts spellings, not compilations:
#: 1,084 strings for some 250 compilations.  A variant is listed here only where
#: its reading is not in doubt; every other string is left as printed.  The
#: Memorial Site publishes its key to the abbreviations at
#: https://www.jusp-jasenovac.hr/Default.aspx?sid=6054 (fetched 2026-09-27;
#: copy kept with the study's review notes), which spells Yad Vashem ``JAD-V``
#: where the list itself writes ``yad-v``.
TAG_VARIANTS: Dict[str, Tuple[str, ...]] = {
    "szsj64": ("szsj6", "szsj", "szs64", "stsj64", "szaj64", "szsj65", "szj64",
               "szsz64", "szsj4", "szsj63", "szjs64", "szshj64", "szsj644",
               "szsj76", "szsj74", "szsjh64", "szsdj64", "szsk64", "sz6sj64",
               "ssj64", "szsjj64", "stzsj64", "szsj46", "zsj64", "szsu64",
               "sztsj64", "szja64", "s6zsj64", "szsj645", "szsj674", "sazsj64",
               "szsjk64", "szsj6464", "szsdj65"),
    "bi.64": ("bi. 64", "bi-64", "bi.6", "bi64", "bi,64", "bi.644", "bi.66",
              "bi.,64", "bi 64", "bi.65", "bi.94"),
    "mil-2": ("mil-12",),
    "mil-3": ("mil.3", "mil3"),
    "sam-bd": ("sam.bd", "sambd", "sam--bd", "sam-bnd"),
    "lukic": ("luklic", "lukuc", "lukuic", "lukicc"),
    "vrg-zj": ("vrgzj",),
    "yad-v": ("jad-v",),
}
_CANONICAL = {v: k for k, vs in TAG_VARIANTS.items() for v in vs}
_CANONICAL.update({k: k for k in TAG_VARIANTS})
#: Two tags run together ("szsj64,lukic", "szsj64:lukic") are split on these.
_RUN_TOGETHER = re.compile(r"\s*[,:+]\s*")


def canonical_tags(rec: Record) -> Tuple[str, ...]:
    """The tags a record declares, with the known misspellings read as the
    compilation they misspell, and two tags run together separated.

    :func:`declared_tags` is kept exactly as it was -- the strings as printed --
    so that the old count can still be reproduced and compared.
    """
    found = set()
    for tag in declared_tags(rec):
        parts = [p for p in _RUN_TOGETHER.split(tag.strip(" .,")) if p]
        for part in parts:
            part = part.strip(" .,")
            found.add(_CANONICAL.get(part, part))
    return tuple(sorted(found))


def declares(rec: Record, canonical: str) -> bool:
    return canonical in canonical_tags(rec)


def miletic_citations(rec: Record) -> Tuple[Tuple[str, str], ...]:
    """(volume, page) for every Miletić citation a Jasenovac record makes.

    Written ``mil-1=314`` -- volume, then the printed page -- or with the page
    left off.  Volume IV (``mil-4``, 2007) is not in this corpus.  The page lets
    a citation be matched to the document on it, not merely to the volume.
    """
    out = []
    text = keys.alt_text(rec) or ""
    for entry in text.split(";"):
        m = re.match(r"\s*mil[-.]?([1-4])\b[^=]*(?:=\s*(\d+))?", _fold(entry))
        if m:
            out.append(({"1": "I", "2": "II", "3": "III", "4": "IV"}[m.group(1)],
                        m.group(2) or ""))
    return tuple(out)


#: How many rows of each ranked table the report prints.  The full tables are
#: in the stats file.
TOP_ROWS = 25

#: Buckets for the birth-year obstacle, as ``(label, test)`` in the order they
#: are tried.  A raw histogram of the signed difference runs to nearly two
#: hundred rows and buries the only distinction that matters, which is between
#: a difference small enough to be a transcription slip and one large enough
#: that the two records are more likely two people.  ``the register states no
#: year`` is first because it is not a difference at all: the register simply
#: leaves the field empty, and the configuration's ``allow_empty`` applies to
#: the sparser left-hand list only.
#:
#: The table has no catch-all, and the lookup below is a bare :func:`next` that
#: would raise rather than silently miscount.  That is safe rather than lucky:
#: the buckets are exhaustive for every gap a *birth-year obstacle* can have.
#: A gap of zero means the years agree, and agreeing years are not an obstacle
#: at any tolerance this study uses.  Widen the buckets before widening the
#: tolerance below zero, if that ever becomes a thing.
YEAR_BUCKETS: Tuple[Tuple[str, object], ...] = (
    ("the register states no year", lambda gap, both: not both),
    ("1 year", lambda gap, both: abs(gap) == 1),
    ("2 years", lambda gap, both: abs(gap) == 2),
    ("3 to 5 years", lambda gap, both: 3 <= abs(gap) <= 5),
    ("6 to 10 years", lambda gap, both: 6 <= abs(gap) <= 10),
    ("more than 10 years", lambda gap, both: abs(gap) > 10),
)

#: The surname printed in the worked example.  See the module docstring: this
#: is a presentational choice and no measurement depends on it.
DEFAULT_FAMILY = "Ražokrak"

#: One ``Source:`` entry is ``TAG``, ``TAG*reading`` or ``TAG*reading=page``.
_TAG_SPLIT = re.compile(r"[*=]")


def _fold(value: str) -> str:
    """Lower-case and strip combining marks, for tag and surname comparison only.

    Deliberately not :func:`linkkit.namenorm.fold_diacritics`, which is this
    package's folding for *names* and which also rewrites the letters that carry
    no combining mark -- ``d`` with stroke among them.  What this function folds
    is mostly not a name but the list's own vocabulary of source abbreviations,
    and 26 of those abbreviations contain that letter.  Rewriting it would merge
    each of them with the plain-``d`` abbreviation of the same shape if one
    exists, and this module has no evidence about whether such a pair is one
    abbreviation misprinted or two abbreviations, so it does not decide.  The
    names this is also used on -- the worked example's surname, matched as a
    whole token against both lists with the same fold applied to each side --
    are unaffected by the difference for the paper's default surname.
    """
    decomposed = unicodedata.normalize("NFD", str(value).lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def declared_tags(rec: Record) -> Tuple[str, ...]:
    """The source tags one Jasenovac record declares, folded and de-duplicated.

    The field is read through :func:`linkkit.keys.alt_text`, which is the same
    accessor the matcher uses for the alternative readings, so that the tags
    counted here and the readings the matcher consulted come from one string
    and cannot drift apart.
    """
    text = keys.alt_text(rec)
    if not text:
        return ()
    found = []
    for entry in text.split(";"):
        tag = _TAG_SPLIT.split(entry.strip(), 1)[0].strip()
        if tag:
            found.append(_fold(tag))
    return tuple(sorted(set(found)))


# --------------------------------------------------------------- the obstacle

# A third copy of the three compared field names used to be declared here.
# Nothing read it: the vocabulary of the obstacle diagnosis is the matcher's
# own, keys.CORROBORATING_FIELDS, and a private duplicate of a shared tuple is
# how the two come to disagree.

#: What the diagnosis reports when the record's name key puts it in no block
#: the register also occupies -- that is, no register record has that name at
#: all, once the name normalization has been applied.
NO_SHARED_NAME = "no register record shares the name"


#: Built once, as the matcher builds it once per pass: it is the cache key
#: under which folded alternative readings are remembered.
_FATHER_FOLD = keys.father_fold(PRINCIPAL_CONFIG)


def _failures(left: Record, right: Record) -> Tuple[str, ...]:
    """Which of the three comparisons this candidate pair fails.

    The matcher short-circuits on the first failure, so it cannot answer this;
    the three verdicts are therefore recomputed here, all of them, using the
    matcher's own functions and the matcher's own configuration.  Importing the
    private ``_field_verdict`` and ``_year_verdict`` is deliberate: a
    re-implementation would be a second definition of agreement that could
    drift from the first, and the whole point of the diagnosis is that it says
    what *this* matcher did.
    """
    failed: List[str] = []

    # Every argument the matcher passes (linkage._deterministic_pass), not
    # only the required ones: without the fold, an alternative reading was
    # compared unfolded, and without ``allow_initial`` a father the register
    # gives as an initial failed here although the matcher accepted it --
    # until 2026-09-28, when the inquiry found the diagnosis disagreeing with
    # the matcher it describes.
    ok, _alt = _field_verdict(
        left, right, PRINCIPAL_CONFIG,
        reader=lambda r: keys.father_key(r, PRINCIPAL_CONFIG),
        allow_empty=PRINCIPAL_CONFIG.allow_empty_father_name,
        allow_alternative=PRINCIPAL_CONFIG.allow_alternative_father_name,
        fuzzy=PRINCIPAL_CONFIG.fuzzy_father,
        alt_fold=_FATHER_FOLD,
        allow_initial=PRINCIPAL_CONFIG.allow_initial_father_name)
    if not ok:
        failed.append("father_name")

    ok, _alt = _year_verdict(left, right, PRINCIPAL_CONFIG)
    if not ok:
        failed.append("birth_year")

    ok, _alt = _field_verdict(
        left, right, PRINCIPAL_CONFIG,
        reader=keys.birth_place_key,
        allow_empty=PRINCIPAL_CONFIG.allow_empty_birth_place,
        allow_alternative=PRINCIPAL_CONFIG.allow_alternative_birth_place,
        fuzzy=False,
        alt_fold=keys.place_fold)
    if not ok:
        failed.append("birth_place")

    return tuple(failed)


def smallest_obstacle(left: Record, candidates: Sequence[Record]
                      ) -> Tuple[str, Optional[Record]]:
    """The fewest comparisons any candidate in the block fails, and which one.

    Returns a label and the candidate that achieved it.  The minimum over the
    block is the right summary because a link needs only one candidate to
    agree: if the best candidate fails on birth place alone, then birth place
    alone is what stands between this record and a link, whatever the other
    candidates do.  The minimum is never empty here -- a candidate failing
    nothing would have been linked -- and an empty block is reported as
    :data:`NO_SHARED_NAME`.
    """
    best: Optional[Tuple[str, ...]] = None
    best_record: Optional[Record] = None
    for candidate in candidates:
        failed = _failures(left, candidate)
        if best is None or len(failed) < len(best):
            best, best_record = failed, candidate
            if len(failed) == 1:
                # Cannot do better than one without having been a link, so
                # stop; over a corpus this size the saving is worth the note.
                break
    if best is None:
        return NO_SHARED_NAME, None
    return " and ".join(f.replace("_", " ") for f in best), best_record


# ------------------------------------------------------------------ the work

def _measure(run: runner.Run) -> Tuple[Dict[str, object], Set[str]]:
    """Declared provenance against realized linkage, plus the diagnosis.

    Returns the measurements and the identifiers of every record on either
    side of a link, which the worked example annotates its rows with.
    """
    jms = run.corpus.jms()
    register = run.corpus.mg64()
    pairset = pairs_module.load(run.paths, "jms", "mg64")
    # ``links()`` and not ``rows``: a review-zone row is an undecided
    # candidate, and counting one as a recovered link would flatter the
    # measurement this module exists to make honest.
    links = pairset.links()
    linked: Set[str] = {row.left_id for row in links}
    linked_either: Set[str] = linked | {row.right_id for row in links}

    # Which tags each record declares, and how often each tag appears at all.
    tag_counts: Counter = Counter()
    declares_register: Set[str] = set()
    declares_republication: Set[str] = set()
    canonical_counts: Counter = Counter()
    declares_register_as_printed = 0
    for rec in jms:
        tags = declared_tags(rec)
        tag_counts.update(tags)
        canonical = canonical_tags(rec)
        canonical_counts.update(canonical)
        # The headline reads the canonical tags: a declaration of the register
        # written "szsj6" or "stsj64" is a declaration of the register.  The
        # count as printed is kept beside it (2026-09-27).
        if REGISTER_TAG in canonical:
            declares_register.add(str(rec["record_id"]))
        if REGISTER_TAG in tags:
            declares_register_as_printed += 1
        if REPUBLICATION_TAG in canonical:
            declares_republication.add(str(rec["record_id"]))
    run.log(f"{len(jms):,} list records, {len(tag_counts):,} distinct source "
            f"tags, {len(declares_register):,} declare the register")

    all_ids = {str(rec["record_id"]) for rec in jms}
    silent = all_ids - declares_register

    # The register, grouped by the matcher's own blocking key, so that the
    # candidate set examined below is exactly the candidate set the matcher
    # examined and no other.
    # A record with a hyphenated name is in the blocks of its parts as well
    # (keys.alternate_blocking_keys), exactly as linkage.group_records puts it.
    blocks: Dict[tuple, List[Record]] = defaultdict(list)
    for rec in register:
        blocks[keys.blocking_key(rec, PRINCIPAL_CONFIG)].append(rec)
        for extra in keys.alternate_blocking_keys(rec, PRINCIPAL_CONFIG):
            blocks[extra].append(rec)

    def candidates_of(rec: Record) -> List[Record]:
        found, seen = [], set()
        for key in (keys.blocking_key(rec, PRINCIPAL_CONFIG),
                    *keys.alternate_blocking_keys(rec, PRINCIPAL_CONFIG)):
            for other in blocks.get(key, ()):
                if id(other) not in seen:
                    seen.add(id(other))
                    found.append(other)
        return found

    obstacles: Counter = Counter()
    place_pairs: Counter = Counter()
    year_gaps: Counter = Counter()
    missed = 0
    for rec in jms:
        record_id = str(rec["record_id"])
        if record_id in linked or record_id not in declares_register:
            continue
        missed += 1
        candidates = candidates_of(rec)
        label, best = smallest_obstacle(rec, candidates)
        obstacles[label] += 1
        if best is None:
            continue
        if label == "birth place":
            place_pairs[(str(rec.get("birth_place", "")),
                         str(best.get("birth_place", "")))] += 1
        elif label == "birth year":
            register_year, list_year = keys.birth_year(best), keys.birth_year(rec)
            both = bool(register_year and list_year)
            gap = register_year - list_year
            year_gaps[next(name for name, test in YEAR_BUCKETS if test(gap, both))] += 1
    run.log(f"{missed:,} declared links the matcher did not make; "
            f"commonest obstacle: {obstacles.most_common(1)}")

    found = len(declares_register & linked)
    found_silent = len(silent & linked)
    return {
        "list_records": len(jms),
        "distinct_source_tags": len(tag_counts),
        "most_frequent_tags": dict(tag_counts.most_common()),
        # The same, with the known misspellings of the tags that matter read as
        # the compilation they misspell (TAG_VARIANTS).  The distinct-string
        # count above counts spellings; the Memorial Site's own key lists some
        # 250 compilations.
        "distinct_tags_after_reading_the_known_misspellings": len(canonical_counts),
        "register_declarations_as_printed": declares_register_as_printed,
        "tags_used_once": sum(1 for n in tag_counts.values() if n == 1),

        "declare_the_register": len(declares_register),
        "pct_declaring_the_register": runner.pct(len(declares_register), len(jms), 2),
        "declare_the_republication": len(declares_republication),
        "declare_either": len(declares_register | declares_republication),

        "declared_and_linked": found,
        "pct_of_declared_that_are_linked": runner.pct(found, len(declares_register), 2),
        "declared_and_not_linked": missed,

        "do_not_declare_the_register": len(silent),
        "not_declared_but_linked": found_silent,
        "pct_of_undeclared_that_are_linked": runner.pct(found_silent, len(silent), 2),

        "links": len(linked),
        "pct_of_links_that_were_declared": runner.pct(found, len(linked), 2),

        "smallest_obstacle_to_a_declared_link": dict(obstacles.most_common()),
        # The two subtotals that split the table above into the part a single
        # relaxation could recover and the part it could not.  They are stored
        # rather than left to the reader to add up because the manuscript
        # quotes the second one, and a number a manuscript quotes has to be
        # printed by a report: a figure arrived at by summing four rows of a
        # table in prose is a figure nothing re-runs and nothing rechecks.  A
        # label naming one field is one relaxation away; ``no register record
        # shares the name`` names no field at all and is counted with neither,
        # because no relaxation of a field comparison reaches a block that is
        # empty.
        "single_field_obstacle": sum(
            n for label, n in obstacles.items() if " and " not in label
            and label != NO_SHARED_NAME),
        "multi_field_obstacle": sum(
            n for label, n in obstacles.items() if " and " in label),
        # the single-field links the birth-place spelling does NOT account
        # for, which the manuscript quotes beside it (2026-09-29: it had been
        # a sum written into the prose, the thing the comment above forbids)
        "single_field_obstacle_other_than_the_birth_place": sum(
            n for label, n in obstacles.items() if " and " not in label
            and label not in (NO_SHARED_NAME, "birth place")),
        "birth_place_obstacle_pairs": {f"{a} / {b}": n
                                       for (a, b), n in place_pairs.most_common()},
        "birth_year_obstacle_gaps": {name: year_gaps.get(name, 0)
                                     for name, _test in YEAR_BUCKETS},
    }, linked_either


def _family(run: runner.Run, surname: str, linked: Set[str]) -> Dict[str, object]:
    """Both lists' records for one surname, as printed, for the worked example.

    Matching is on a whole folded token so that a surname is not found inside
    another one: a substring test for the paper's default would also return
    every record whose name merely contains it.

    Each row carries whether the record declares the register and whether the
    matcher linked it, so that the example is a reading of the two tables above
    it rather than an unrelated illustration.
    """
    wanted = _fold(surname)
    out: Dict[str, object] = {"surname": surname}
    for source in ("jms", "mg64"):
        rows = []
        for rec in run.corpus.get(source):
            name = str(rec.get("name_full") or
                       f"{rec.get('surname', '')} {rec.get('name', '')}")
            if wanted not in _fold(name).replace(",", " ").replace("-", " ").split():
                continue
            record_id = str(rec["record_id"])
            rows.append({
                "record_id": record_id,
                "name": name.strip(),
                "father": str(rec.get("father_name", "")),
                "born": str(rec.get("birth_year", "")),
                "birth_place": str(rec.get("birth_place", "")),
                "died": str(rec.get("death_year", "")),
                "death_place": str(rec.get("death_place", "")),
                "states": str(rec.get("fate", "")),
                "declares_the_register": REGISTER_TAG in canonical_tags(rec),
                "linked": record_id in linked,
                "declared_sources": keys.alt_text(rec),
            })
        out[source] = sorted(rows, key=lambda d: (d["name"], d["record_id"]))
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = runner.parser(__doc__)
    parser.add_argument(
        "--family", default=DEFAULT_FAMILY, metavar="SURNAME",
        help="Surname to print side by side in the worked example. Pass an "
             "empty string to skip that section. Presentational only: no "
             "measurement in this module depends on it.")
    args = parser.parse_args(argv)
    run = runner.Run("declared_provenance", args)

    measured, linked = _measure(run)
    run.stats.update(measured)
    if args.family:
        run.stats["worked_example"] = _family(run, args.family, linked)

    _write_report(run, measured, run.stats.get("worked_example"))
    return run.write()


def _write_report(run, m, example):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "The Jasenovac list records, for each of its entries, which "
        "compilations that entry was drawn from. One of them is the 1964 "
        "register this study links it against. Where the list names the "
        "register, the list is asserting that a counterpart exists, and this "
        "report asks how often the matcher finds it. The assertion comes from "
        "outside the matcher, which is what makes it worth having: nothing "
        "else in this package can say how much of the truth the linkage "
        "reached.")

    report.heading("what the list declares")
    report.kv("records in the list", m["list_records"])
    report.kv("distinct source tags used", m["distinct_source_tags"])
    report.kv("records naming the register", m["declare_the_register"],
              f"{m['pct_declaring_the_register']}% of the list")
    report.kv("records naming its 1992 republication",
              m["declare_the_republication"])
    report.kv("records naming either", m["declare_either"])
    report.blank()
    report.line("the most frequently declared tags:")
    report.table(
        ["records", "tag"],
        [[count, tag]
         for tag, count in list(m["most_frequent_tags"].items())[:TOP_ROWS]])

    report.heading("how much of it the linkage recovers")
    report.kv("records naming the register", m["declare_the_register"])
    report.kv("of those, linked", m["declared_and_linked"],
              f"{m['pct_of_declared_that_are_linked']}%")
    report.kv("of those, not linked", m["declared_and_not_linked"])
    report.blank()
    report.kv("records not naming the register", m["do_not_declare_the_register"])
    report.kv("of those, linked", m["not_declared_but_linked"],
              f"{m['pct_of_undeclared_that_are_linked']}%")
    report.paragraph(
        "The gap between those two percentages is the result that needs no "
        "assumptions. A record the list says came from the register is linked "
        "far more often than one it does not, which is what a linkage finding "
        "people rather than name coincidences should do. The absolute level is "
        "weaker evidence and is a floor rather than an estimate: a declaration "
        "names a source, not a counterpart entry, and the 1964 canvass did not "
        "reach every person the list names, so some declared links do not "
        "exist to be found.")

    report.heading("what stood in the way")
    report.paragraph(
        "For every declared link the matcher did not make, the three field "
        "comparisons were recomputed against every register record sharing the "
        "name, and the smallest number any single candidate failed is reported "
        "below. It is the minimum over the block because a link needs only one "
        "candidate to agree. A row naming one field is a link that a single "
        "relaxation would produce; a row naming two or three is not.")
    report.blank()
    # The share is printed beside the count because the count on its own is
    # quoted as a cost of blocking, and a cost has to be a cost of something.
    # The denominator is every record that names the register, which is the
    # population in which a declared link could have been made at all.
    report.table(
        ["records", "% of those naming the register", "smallest obstacle"],
        [[count, runner.pct(count, m["declare_the_register"], 2), label]
         for label, count in m["smallest_obstacle_to_a_declared_link"].items()])
    report.blank()
    # The two subtotals of that table, printed rather than left to be added up,
    # because the second of them is quoted outside this package.
    report.kv("of those, one field away from a link", m["single_field_obstacle"])
    report.kv("of those, two or three fields away", m["multi_field_obstacle"])

    report.blank()
    report.line("where birth place alone stood in the way, the two spellings:")
    report.table(
        ["records", "the list / the register"],
        [[count, pair]
         for pair, count in list(m["birth_place_obstacle_pairs"].items())[:TOP_ROWS]])
    report.paragraph(
        "Most of these are one settlement written two ways -- a bare "
        "settlement name against the same name with its district appended, or "
        "a village against the municipality it belongs to. They are worth "
        "seeing as a list because they are the concrete content of the phrase "
        "'the configuration is conservative', and because a reader can judge "
        "from them whether relaxing the field would buy links or noise. This "
        "study does not relax it; the sensitivity analysis reports what "
        "happens if one does.")

    report.blank()
    report.line("where birth year alone stood in the way, by the difference:")
    report.table(
        ["records", "the two years differ by"],
        [[count, label] for label, count in m["birth_year_obstacle_gaps"].items()])
    report.paragraph(
        "The first two rows are of a different kind from the last two. A year "
        "apart is the commonest transcription difference in either list and "
        "the sensitivity analysis reports what tolerating it does to every "
        "figure in the study. A gap of more than ten years is more likely two "
        "people who shared a name and a father's name than one person "
        "recorded twice, and tolerating it would buy links this study does "
        "not want.")

    if example:
        report.heading(f"worked example: {example['surname']}")
        report.paragraph(
            "One surname, as both lists print it. The two columns are put "
            "beside each other and nothing is concluded from the comparison: "
            "where the two texts differ, the report says that they differ and "
            "stops there. Deciding which reading to prefer, or whether two "
            "entries are one person, needs archival work that no part of this "
            "package attempts.")
        for source, label in (("jms", "the Jasenovac list"),
                              ("mg64", "the 1964 register")):
            rows = example[source]
            report.blank()
            report.line(f"{label}: {len(rows)} records, "
                        f"{sum(1 for r in rows if r['linked'])} of them linked")
            report.table(
                ["name", "father", "born", "birth place", "died", "place",
                 "declared", "linked"],
                [[r["name"], r["father"], r["born"], r["birth_place"],
                  r["died"], r["death_place"],
                  "yes" if r["declares_the_register"] else "",
                  "yes" if r["linked"] else ""] for r in rows])
        report.paragraph(
            "The 'declared' column is blank for the register's own records, "
            "which have no such field: only the Jasenovac list publishes its "
            "sources, and that asymmetry is the reason this whole report is "
            "possible in one direction and not the other.")


if __name__ == "__main__":
    raise SystemExit(main())
