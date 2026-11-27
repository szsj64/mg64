# -*- coding: utf-8 -*-
"""Terminal-digit preference in the reported ages, and what it costs a linkage.

    python3 -m analysis.age_heaping -v

The birth years in these ten sources are not spread evenly over the digits.
They pile up on years ending in zero, and also on years ending in **two**,
which in most of these sources is preferred over five.

How far that goes is left to the report, which computes it, and is not restated
here.  The reason for the caution is that this docstring used to say two is the
second-preferred digit and is ahead of five "in every source with enough years
for the comparison to mean anything", and that was false in both halves: in the
ŽBL five is ahead of two, and the ŽBL has more usable years than the Miletić
rosters the same sentence offered as an example of a source that qualifies;
while in three sources two is not second but first.  The claim was contradicted
by a table printed a few lines below it in this module's own report.

The pile-up on zero is the classic signature of *age heaping*: an age reported
approximately by somebody who did not know it exactly, or read off a document
whose compiler did the same.  Every source here was assembled from testimony,
from wartime paperwork of very uneven quality, or from both, so the pattern is
expected.  Reporting it is not a criticism of any of them.

The digit two is reported in a column of its own throughout, because the
standard index for heaping cannot see it.  Whipple's index is *defined* on
digits zero and five, so a preference for two contributes nothing to it however
large it grows -- and in several of these sources two is the largest
terminal-digit effect of all.  A reader given only Whipple would be told the
largest thing in the data does not exist.  The report prints the digit shares
beside the indices for that reason, and offers no explanation of why the digit
is two -- see the section below on what this module does not claim.

Why an analysis in *this* package measures it
---------------------------------------------
Because the birth year is one of the three fields that corroborate a link, and
a heaped field corroborates less than an even one.

The point is easiest to see at the extreme.  If every record in both lists gave
1900 as the birth year, then every pair of records would agree on it, and the
agreement would tell a reader nothing at all about whether the two records are
the same person.  Heaping is a weaker version of exactly that: it moves
probability mass onto a few values, so two unrelated people are more likely to
share a birth year, so an agreement is weaker evidence.  The report therefore
does not stop at the indices.  It computes the probability that two records
drawn at random from the two principal lists agree on a birth year, and
compares it with what that probability would be if the same records were spread
evenly over the same span.  The ratio between those two numbers is the price
the heaping charges, stated as a number rather than as a worry.

That price is already implicit elsewhere in the package.  The Fellegi--Sunter
run in :mod:`analysis.fs_crossref` estimates, for each linkage, how often a
birth-year agreement occurs among non-matches; that is the same quantity,
measured within blocks rather than across the whole source.  This module
measures it directly and from the sources alone, so the two can be read against
each other.

What the indices are
--------------------
**Myers' blended index** (Siegel and Swanson, *The Methods and Materials of
Demography*) measures concentration on particular terminal digits while
canceling the spurious trend a raw tally would show simply because a
population thins out across cohorts.  For each terminal digit ``i`` two
overlapping decade tallies are blended::

    blended_i = (i + 1) * A_i + (9 - i) * B_i

where ``A_i`` sums the records whose birth year ends in ``i`` over the decades
from the first decade boundary, and ``B_i`` the same over the decades from one
boundary later.  The blended shares are compared with the ten percent expected
under no preference::

    Myers = 0.5 * sum_i |100 * blended_i / sum(blended) - 10|

It runs from 0, no preference at all, to 90, everything on one digit.

**Whipple's index** isolates the 0-and-5 rounding that dominates heaping::

    Whipple = 500 * n(year ends in 0 or 5) / n

100 is no preference and 500 is total preference.

The United Nations attaches accuracy labels to bands of this index -- under 105
highly accurate, 105--109.9 fairly accurate, 110--124.9 approximate, 125--174.9
rough, 175 and above very rough.  **This module deliberately does not print
them, and no table here carries one.**  They are recorded in this docstring so
that a reader who knows the convention can see that the omission is a decision
rather than an oversight, and the decision has two reasons.

The first is that the bands were calibrated on *ages* in censuses, and what is
measured here is terminal-digit preference in *birth years* -- see the section
below.  The two coincide only for people enumerated in a year ending in zero,
so a band boundary drawn for the one does not transfer to the other, and
printing the label anyway would lend a borrowed authority to a number that has
not earned it.

The second is that the labels are verdicts, and every other verdict in this
module is left to the reader for the same reason: the digit shares are printed
beside the index precisely because the index alone misleads here, and stamping
"rough" on a source would undo that.  A source is not rough because it wrote
down an approximate year; it is honest about not knowing one.

One thing this module does not claim
------------------------------------
Age heaping proper is a preference for round *ages*.  A round age does not
become a round birth year unless the year it was reported in also ends in zero:
somebody who gave their age as forty in 1942 has a birth year ending in two.
What is measured here is therefore terminal-digit preference in the birth years
*as the sources state them*, whatever produced it -- rounding at the moment of
reporting, rounding by a later compiler, or a genuine ``ca. 1900``.  For the
purpose this package has, the origin does not matter and the concentration
does, so no attempt is made to infer the one from the other.

That arithmetic is worth keeping in view when reading the digit-two column,
but it is not asserted there as the cause of it.  A round age reported for the
year of the events would land on a birth year ending in one of 1941--1945, and
two is one of those five; so is five itself, which would make part of the
Whipple reading an artifact of the same arithmetic rather than of rounding to
five.  Establishing that from the data would need the year each statement was
made in, and most of these records do not carry one.  So the report prints
what the digits do and stops there.  Naming a cause it cannot check would be
the analyst's inference wearing a measurement's clothes.

Window
------
:data:`WINDOW` restricts the analysis to birth years that are plausible for a
person present in the 1941--1945 war.  It spans whole decades, which Myers'
method requires, and it excludes the handful of out-of-range values that
survive the parse and would otherwise move the index.  How many records each
source loses to it is reported, because a window that quietly discarded a tenth
of a source would be doing more than tidying.

Cost
----
Loads all ten sources, including the 657,101-record register.  A minute or so,
almost all of it the loading.  Nothing is linked; the pair files are read but
not recomputed.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit.records import birth_year_int

from analysis import corpus as corpus_module
from analysis import pairs as pairs_module
from analysis import runner

Record = Dict[str, object]

#: The birth years the analysis considers.  Ten whole decades, as Myers'
#: method requires whole decades, and wide enough to hold everyone the sources
#: actually name.
#:
#: The width is deliberate and the reason is worth stating.  A conventional age
#: study of a wartime population would use an adult window, something like
#: 1870--1929.  That would be wrong here: the two principal lists between them
#: name more than seventy thousand people born in the 1930s and 1940s, and an
#: adult window would drop every one of them -- which is to say it would drop
#: the children.  A methodological convenience is not a reason to leave them
#: out of a table, so the window is set to the data instead.  What it excludes
#: is a few hundred records at the far ends, most of them transcription slips
#: such as a 1960s birth year on a 1940s death.
WINDOW: Tuple[int, int] = (1850, 1949)

#: The two lists whose linkage the last section is about.  Taken from
#: :data:`analysis.corpus.PRINCIPAL_SOURCES` rather than written out again,
#: because two copies of the same pair of names is exactly the kind of
#: duplication that survives a rename of one of them.
PRINCIPAL_LEFT, PRINCIPAL_RIGHT = corpus_module.PRINCIPAL_SOURCES


def years_in_window(records: Sequence[Record]) -> Tuple[List[int], int, int]:
    """``(years inside the window, records stating none, records outside it)``.

    The three numbers are returned together because a table that showed only
    the first would let a source with two hundred usable birth years out of
    twenty thousand sit next to one with twenty thousand out of twenty
    thousand, and read the same.
    """
    inside: List[int] = []
    unstated = 0
    outside = 0
    for record in records:
        year = birth_year_int(record)
        if not year:
            unstated += 1
        elif WINDOW[0] <= year <= WINDOW[1]:
            inside.append(year)
        else:
            outside += 1
    return inside, unstated, outside


def myers_index(years: Sequence[int],
                window: Tuple[int, int] = WINDOW) -> Optional[float]:
    """Myers' blended index over ``years``, or ``None`` if it cannot be formed.

    The decade boundaries come from ``window`` and not from the data, which is
    a deliberate departure from the usual recipe.  Deriving them from each
    source's own minimum and maximum would give each source a different span,
    and the whole purpose of the table below is to set the sources side by
    side.  Empty decades contribute nothing to any digit, so widening the span
    beyond a source's data does not bias its index.
    """
    if not years:
        return None
    start = (window[0] // 10) * 10
    end = (window[1] // 10) * 10
    if end - start < 10:            # fewer than two decade boundaries
        return None
    counts = Counter(years)
    blended = []
    for digit in range(10):
        first = sum(counts.get(decade + digit, 0)
                    for decade in range(start, end + 1, 10))
        second = sum(counts.get(decade + digit, 0)
                     for decade in range(start + 10, end + 1, 10))
        blended.append((digit + 1) * first + (9 - digit) * second)
    total = sum(blended)
    if not total:
        return None
    return round(0.5 * sum(abs(100.0 * b / total - 10.0) for b in blended), 1)


def whipple_index(years: Sequence[int]) -> Optional[float]:
    """Whipple's index of preference for the digits 0 and 5.

    The window spans whole decades, so under no preference exactly a fifth of
    the years end in 0 or 5 and the scaling constant is 500.
    """
    if not years:
        return None
    on_round = sum(1 for year in years if year % 10 in (0, 5))
    return round(500.0 * on_round / len(years), 1)


def _distribution(years: Sequence[int]) -> Dict[int, float]:
    """``year -> share of the records``, over the years actually present."""
    counts = Counter(years)
    total = float(len(years))
    return {year: count / total for year, count in counts.items()}


def smoothed_distribution(years: Sequence[int]) -> Dict[int, float]:
    """The same distribution with the terminal-digit spikes averaged away.

    A centered ten-year moving average, with half weight on the two end terms so
    that the window is symmetric about the year and exactly ten years wide.  A
    ten-wide average annihilates any pattern with a period of ten, which is
    what terminal-digit preference is, while leaving the underlying shape of
    the cohorts -- which is not heaping and must not be charged to it.

    This is the baseline the observed collision rate is compared with.  The
    obvious alternative, an even spread over the whole window, would be a much
    worse one: birth years are not evenly spread for reasons that have nothing
    to do with rounding, and comparing against a flat line would report the
    ordinary demography of a population as though it were a reporting defect.
    """
    counts = Counter(years)
    smoothed: Dict[int, float] = {}
    for year in counts:
        # Neighbors are read from the raw counts, so years just outside the
        # set contribute their true zero rather than being clipped.
        total = 0.5 * counts.get(year - 5, 0) + 0.5 * counts.get(year + 5, 0)
        total += sum(counts.get(year + offset, 0) for offset in range(-4, 5))
        smoothed[year] = total / 10.0
    scale = sum(smoothed.values())
    if not scale:
        return {}
    return {year: value / scale for year, value in smoothed.items()}


def collision_rate(left: Dict[int, float],
                   right: Optional[Dict[int, float]] = None) -> Optional[float]:
    """How often two records drawn at random state the same birth year.

    With one distribution this is ``sum_y p_y^2``, the Herfindahl
    concentration.  With two it is ``sum_y p_y q_y``, the cross-source version,
    which is the one that matters for a linkage between them.

    This is the chance-agreement rate the corroborating field has to be judged
    against.  It is not a claim about any particular pair: it is what a
    birth-year agreement would be worth between two records known in advance to
    be different people.
    """
    if not left or (right is not None and not right):
        return None
    other = left if right is None else right
    return sum(share * other.get(year, 0.0) for year, share in left.items())


def effective_distinct_years(probability: Optional[float]) -> Optional[float]:
    """The reciprocal of a collision rate.

    A distribution spread evenly over ``k`` years has a collision rate of
    ``1/k``, so the reciprocal of the observed rate is the number of
    evenly-spread years that would be as easy to collide in.  It is the
    plainest way to say what the concentration amounts to: "a hundred years of
    birth dates behave like forty".
    """
    if not probability:
        return None
    return round(1.0 / probability, 1)


def _ratio(observed: Optional[float], baseline: Optional[float]) -> Optional[float]:
    """``observed / baseline``, or ``None`` where there is no basis for one."""
    if not observed or not baseline:
        return None
    return round(observed / baseline, 3)


def ratio_null_floor(observed: Optional[float],
                     n: Optional[int]) -> Optional[float]:
    """What :func:`_ratio` would read on a source with **no heaping at all**.

    The ratio does not sit at 1.0 under the null, and a reader who assumes it
    does will read sampling noise as digit preference on the smaller sources.
    This function says how much of the excess is owed before any is charged to
    heaping.

    Why there is a floor
    --------------------
    A collision rate is a Herfindahl sum, and a Herfindahl sum computed from a
    sample is biased upward.  Writing ``q_y`` for the true share of year ``y``
    and ``p_y`` for the observed one, ``p_y`` has variance ``q_y(1-q_y)/n``,
    and because the sum is quadratic that variance is added to the answer::

        E[sum_y p_y^2] = sum_y (q_y^2 + q_y(1-q_y)/n) = C + (1 - C) / n

    where ``C = sum_y q_y^2`` is the truth.  The numerator of the ratio carries
    that whole term.  The denominator does not: smoothing averages ten
    neighboring counts, so the noise entering each smoothed share is about a
    tenth as large and the same bias appears divided by ten.  The ratio of the
    two expectations is therefore above 1 even when nothing is heaped::

        floor = (C + (1 - C) / n) / (C + (1 - C) / (10 * n))

    ``C`` is not known, so the observed rate is substituted for it.  The
    substitution is conservative in the direction that matters: the observed
    rate is the larger of the two, and putting a larger value in raises the
    denominator of ``(1 - C)/(n * C)`` more than the numerator, so the floor
    reported here is if anything slightly *under*-stated -- it will not excuse
    heaping that is really there.

    Two things this floor is not
    ----------------------------
    It is a first-order approximation, not an exact null distribution; it gives
    the mean of the ratio under no heaping and says nothing about its spread,
    so a source whose ratio merely exceeds its floor has not thereby been shown
    to heap.  And it is derived rather than simulated, which is deliberate:
    nothing anywhere in this package draws a random number, so a Monte Carlo
    null would be the one result in it that a re-run could change.

    The cross-source rate needs none of this.  ``sum_y p_y q_y`` is formed from
    two independently sampled distributions, so the two errors are independent,
    their product has expectation zero, and the estimate is unbiased.  The
    floor for the principal pair is exactly 1.0, which is why the figure this
    package actually relies on is the one that needs no correction.
    """
    if not observed or not n:
        return None
    inflation = (1.0 - observed) / float(n)
    return round((observed + inflation) / (observed + inflation / 10.0), 4)


def _source_row(records: Sequence[Record]) -> Dict[str, object]:
    """Everything the per-source table reports about one dataset."""
    years, unstated, outside = years_in_window(records)
    observed = collision_rate(_distribution(years))
    smoothed = collision_rate(smoothed_distribution(years))
    return {
        "records": len(records),
        "birth_years_in_window": len(years),
        "no_birth_year_stated": unstated,
        "birth_year_outside_the_window": outside,
        "myers_index": myers_index(years),
        "whipple_index": whipple_index(years),
        "pct_ending_in_zero": runner.pct(
            sum(1 for year in years if year % 10 == 0), len(years)),
        "pct_ending_in_zero_or_five": runner.pct(
            sum(1 for year in years if year % 10 in (0, 5)), len(years)),
        # Two is reported beside zero and five because in most of these
        # sources it is preferred over five, and in three of them it is the
        # most preferred digit of all ten.  How far that goes is counted from
        # this table by the report, not asserted here: see
        # ``rank_of_digit_two`` and ``digit_two_ahead_of_digit_five`` below,
        # which exist because a hand-written claim about this digit stood
        # wrong for some time.  Whipple's index looks only at zero and five
        # and therefore misses the digit entirely, which is the reason to
        # print the digit shares and not only the index.
        "pct_ending_in_two": runner.pct(
            sum(1 for year in years if year % 10 == 2), len(years)),
        # Five gets its own entry although the pair 0-or-5 is already here,
        # because the claim made about it below -- that two is ahead of five --
        # is otherwise a claim the reader cannot check against anything
        # printed, and because the paper quotes the share on five directly.
        # Subtracting the zero column from the 0-or-5 column recovers it, but
        # only from two figures already rounded to one place, and a number in
        # a paper should be one the code states rather than one the reader
        # reconstructs.
        "pct_ending_in_five": runner.pct(
            sum(1 for year in years if year % 10 == 5), len(years)),
        "by_terminal_digit": {
            str(digit): sum(1 for year in years if year % 10 == digit)
            for digit in range(10)},
        # Where digit two stands, computed rather than asserted.
        #
        # This exists because the assertion was wrong.  The docstring, the
        # report and the paper all said that two is the second-preferred digit
        # and is ahead of five "in every source with enough years for the
        # comparison to mean anything".  It is not.  In the ŽBL five is ahead
        # of two (315 against 283) -- and the ŽBL has 2,814 usable years,
        # more than the Miletić rosters the same sentence cited as qualifying,
        # so the escape clause did not cover it.  In three other sources two is
        # not second but *first*, and in the HBL it is fourth.
        #
        # The claim was checkable from the table printed directly above it and
        # nobody checked it.  It is therefore no longer written down anywhere:
        # the report sentence is generated from these two entries, so it cannot
        # disagree with the data it sits under.
        "rank_of_digit_two": sorted(
            range(10),
            key=lambda d: -sum(1 for year in years if year % 10 == d)
        ).index(2) + 1 if years else None,
        "digit_two_ahead_of_digit_five": (
            sum(1 for year in years if year % 10 == 2)
            > sum(1 for year in years if year % 10 == 5)) if years else None,
        "collision_rate": None if observed is None else round(observed, 6),
        "collision_rate_with_the_spikes_smoothed":
            None if smoothed is None else round(smoothed, 6),
        "what_the_heaping_costs": _ratio(observed, smoothed),
        # What the column beside it would read with no heaping at all.  On the
        # small sources this is most of what the ratio shows, and without it
        # printed the ratio invites a reading it cannot support.
        "what_that_ratio_would_be_with_no_heaping":
            ratio_null_floor(observed, len(years)),
        "effective_distinct_years": effective_distinct_years(observed),
        # The distribution itself, one entry per year of the window.  It is
        # here rather than left to be recomputed because :mod:`figures` draws
        # it, and a figure that counted the years for itself would be a second
        # implementation of this module's central quantity -- free to disagree
        # with the indices printed beside it in the same paper.  Keys are
        # strings because JSON object keys are.
        "birth_year_counts": {
            str(year): sum(1 for y in years if y == year)
            for year in range(WINDOW[0], WINDOW[1] + 1)
        },
        # The same years rolled up to decades.  This is the cohort shape that
        # Myers' blending is supposed to cancel and cannot fully cancel here,
        # so the caveat printed beside the index needs it -- and a caveat that
        # says "three times as many in one decade as the next" while leaving
        # the reader to add up ten entries of the table above is a claim
        # resting on arithmetic nobody performed.  Stated so it can be checked.
        "birth_years_by_decade": {
            str(decade): sum(1 for y in years if y // 10 * 10 == decade)
            for decade in range((WINDOW[0] // 10) * 10,
                                (WINDOW[1] // 10) * 10 + 10, 10)
        },
    }


#: A four-digit year in a variant reading, not inside a longer number.
_VARIANT_YEAR = re.compile(r"(?<!\d)(18[5-9]\d|19[0-4]\d)(?!\d)")

#: What, just before a year in a reading, marks it as the year of a DEATH: a
#: day and month (``UBIJEN 22.09.1942``) or a verb of dying.
_DEATH_CONTEXT = re.compile(
    r"(?:\d{1,2}\.\s?\d{1,2}\.?\s*|(?i:ubijen\w*|umr\w*|ubij\w*|poginu\w*|"
    r"streljan\w*|strijeljan\w*|stradal\w*|nestal\w*|zaklan\w*)[\s,.]*)$")


def variant_birth_years(records: Sequence[Record]) -> Dict[str, object]:
    """The Jasenovac list's own second readings of a birth year.

    Heaping is a reason to test a birth-year tolerance as well as a reason to
    distrust a heaped year: a year rounded in one compilation may be exact in
    another, and the list records both (2026-10-03, at the author's
    suggestion).  For every entry whose birth date the compilers marked as
    contested (``extra.conflict_marked``), the years among its variant
    readings -- the text after a source's ``*`` and before any ``=`` page
    reference -- other than the year printed.  Set aside as death years, not
    second birth years: a year of 1941--1945 for anyone printed as born before
    1930 (``SZSJ64*1943,STARA GRADIŠKA``); a year equal to the entry's own
    death year; and a year written after a day and month or a verb of dying
    (``PM-SBB*VID,1933,UBIJEN 22.09.1942``; a referee's reading, 2026-10-03,
    found 324 such years read as births).  What is left is a reading, not a
    verdict on which year is right.

    Reported: how far the nearest second reading lies from the printed year
    (1 to 10 years, and more), and whether exactly one of the two ends in 0
    or 5 -- the round years heaping produces -- beside what that split would
    be if terminal digits were uniform: for a gap that is not a multiple of
    five, exactly one of the two years is round with probability 2/5 and both
    never; for a multiple of five, both with probability 1/5 and exactly one
    never.
    """
    contested = read = 0
    distance: Counter = Counter()
    rounding: Counter = Counter()
    expected: Counter = Counter()
    for rec in records:
        marked = (rec.get("extra") or {}).get("conflict_marked") or ()
        if "birth_year" not in marked:
            continue
        contested += 1
        printed = birth_year_int(rec)
        if not printed:
            continue
        died = str(rec.get("death_year", "") or "").strip()[:4]
        died = int(died) if died.isdigit() else None
        others = set()
        for segment in str(rec.get("alt_text", "")).split(";"):
            if "*" not in segment:
                continue
            reading = segment.split("*", 1)[1].split("=", 1)[0]
            for match in _VARIANT_YEAR.finditer(reading):
                year = int(match.group(1))
                if (year == printed or year == died
                        or (1941 <= year <= 1945 and printed < 1930)
                        or _DEATH_CONTEXT.search(reading[:match.start()])):
                    continue
                others.add(year)
        if not others:
            continue
        read += 1
        nearest = min(others, key=lambda y: (abs(y - printed), y))
        gap = abs(nearest - printed)
        distance[str(gap) if gap <= 10 else "more than 10"] += 1
        round_printed, round_other = printed % 5 == 0, nearest % 5 == 0
        rounding["exactly one ends in 0 or 5" if round_printed != round_other
                 else "both end in 0 or 5" if round_printed
                 else "neither ends in 0 or 5"] += 1
        if gap % 5:
            expected["exactly one ends in 0 or 5"] += 0.4
            expected["neither ends in 0 or 5"] += 0.6
        else:
            expected["both end in 0 or 5"] += 0.2
            expected["neither ends in 0 or 5"] += 0.8
    order = [str(n) for n in range(1, 11)] + ["more than 10"]
    return {
        "entries_with_a_contested_birth_date": contested,
        "entries_with_a_second_year_read": read,
        "distance_to_the_nearest_second_reading": {k: distance.get(k, 0) for k in order},
        "rounding": {k: rounding.get(k, 0) for k in ("exactly one ends in 0 or 5",
                                                    "both end in 0 or 5",
                                                    "neither ends in 0 or 5")},
        "rounding_expected_if_terminal_digits_were_uniform": {
            k: int(round(expected.get(k, 0))) for k in ("exactly one ends in 0 or 5",
                                                       "both end in 0 or 5",
                                                       "neither ends in 0 or 5")},
    }


def _linked_pair_years(run: runner.Run) -> Dict[str, object]:
    """Terminal digits of the birth years the principal linkage agreed on.

    The linkage compares the two years but does not require them to be equal:
    a blank on the left is tolerated, and a pair can be formed on a year among
    the alternative readings while the two headline years differ.  Only the
    pairs whose two headline years are equal and inside the window are counted
    here, so that the digit being asked about is unambiguously one digit.  The
    three excluded populations are returned beside the total and printed, not
    dropped.  What the section is for is the comparison with the base rate: if
    the links were concentrated on heaped years well beyond the rate at which
    the sources state them, that would be a sign that the heaping is doing
    some of the matching, and the reader should be able to see either way.
    """
    pairset = pairs_module.load(run.paths, PRINCIPAL_LEFT, PRINCIPAL_RIGHT)
    left_index = pairs_module.index(run.corpus.get(PRINCIPAL_LEFT))
    right_index = pairs_module.index(run.corpus.get(PRINCIPAL_RIGHT))

    digits: Counter = Counter()
    agreed = 0
    disagreed = 0
    unstated = 0
    outside = 0
    for row in pairset.links():
        left_year = birth_year_int(left_index[row.left_id])
        right_year = birth_year_int(right_index[row.right_id])
        if not left_year or not right_year:
            unstated += 1
        elif left_year != right_year:
            # Possible despite max_birth_year_difference=0: the rule may have
            # been satisfied by a year among the source's alternative readings
            # rather than by its headline one.
            disagreed += 1
        elif not WINDOW[0] <= left_year <= WINDOW[1]:
            outside += 1
        else:
            agreed += 1
            digits[left_year % 10] += 1
    return {
        "links": len(pairset.links()),
        "both_state_the_same_year_in_the_window": agreed,
        "one_or_both_state_no_year": unstated,
        "headline_years_differ": disagreed,
        "agreed_year_outside_the_window": outside,
        "by_terminal_digit": {str(d): digits.get(d, 0) for d in range(10)},
        "pct_ending_in_zero": runner.pct(digits.get(0, 0), agreed),
        "pct_ending_in_zero_or_five":
            runner.pct(digits.get(0, 0) + digits.get(5, 0), agreed),
        "pct_ending_in_two": runner.pct(digits.get(2, 0), agreed),
        "pct_ending_in_five": runner.pct(digits.get(5, 0), agreed),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = runner.parser(__doc__).parse_args(argv)
    run = runner.Run("age_heaping", args)

    rows: Dict[str, Dict[str, object]] = {}
    years_by_source: Dict[str, List[int]] = {}
    for name in corpus_module.ALL_SOURCES:
        run.log(f"age_heaping: {name}")
        records = run.corpus.get(name)
        rows[name] = _source_row(records)
        years_by_source[name] = years_in_window(records)[0]

    cross = collision_rate(_distribution(years_by_source[PRINCIPAL_LEFT]),
                           _distribution(years_by_source[PRINCIPAL_RIGHT]))
    cross_smoothed = collision_rate(
        smoothed_distribution(years_by_source[PRINCIPAL_LEFT]),
        smoothed_distribution(years_by_source[PRINCIPAL_RIGHT]))
    span = WINDOW[1] - WINDOW[0] + 1

    run.stats["window"] = {"first_year": WINDOW[0], "last_year": WINDOW[1],
                           "years_spanned": span}
    run.stats["sources"] = rows
    run.stats["principal_pair_chance_agreement"] = {
        "left": PRINCIPAL_LEFT,
        "right": PRINCIPAL_RIGHT,
        "collision_rate": None if cross is None else round(cross, 6),
        "collision_rate_with_the_spikes_smoothed":
            None if cross_smoothed is None else round(cross_smoothed, 6),
        "what_the_heaping_costs": _ratio(cross, cross_smoothed),
        "effective_distinct_years": effective_distinct_years(cross),
        "collision_rate_if_spread_evenly": round(1.0 / span, 6),
    }
    run.stats["principal_linkage_agreed_years"] = _linked_pair_years(run)
    run.stats["the_list_s_variant_birth_years"] = variant_birth_years(run.corpus.jms())

    _write_report(run, rows, cross, cross_smoothed, span)
    return run.write()


def _write_report(run, rows, cross, cross_smoothed, span):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report
    linked = run.stats["principal_linkage_agreed_years"]

    report.paragraph(
        "The birth years these sources state are not spread evenly over the "
        "last digit. They collect on zero, and in most of these sources they "
        "collect on two as well. How far that goes is counted from the table "
        "below rather than stated here, because a sentence written out by "
        "hand once claimed it held everywhere and one source contradicted "
        "it. "
        "This report measures that with the two standard indices and then "
        "says what it costs the linkage, which is the reason a "
        "record-linkage package measures it at all. A heaped field "
        "corroborates less than an even one, because two unrelated people "
        "are likelier to share a heaped value.")
    report.paragraph(
        "Two is reported in its own column throughout, beside zero and five. "
        "Whipple's index is defined on zero and five only, so a preference "
        "for two is invisible to it however large it is -- and in some of "
        "these sources, as the table below counts, it is larger than the "
        "preference for zero. An index that can be blind to the biggest "
        "terminal-digit effect in a source should not be the only thing "
        "printed about that source. Why the "
        "digit is two is not settled in this report and no explanation is "
        "offered for it.")
    report.paragraph(
        "None of this is a criticism of a source. Every one of them was "
        "assembled from testimony or from wartime paperwork, often decades "
        "after the fact, and an approximate birth year is what an honest "
        "compiler writes when an exact one is not available. The indices "
        "describe the reporting, not the scholarship.")
    report.blank()
    report.kv("birth years considered", f"{WINDOW[0]}-{WINDOW[1]}",
              f"{span} years, {span // 10} whole decades")
    report.kv("Myers' index", "0 to 90", "0 = no terminal-digit preference")
    report.kv("Whipple's index", "100 to 500", "100 = no preference for 0 or 5")

    report.heading("terminal-digit preference, source by source")
    report.paragraph(
        "Every source in the study, in the order the package reports them. "
        "'Usable' is the birth years inside the window; the two columns after "
        "it account for the rest, and a source can have very few usable years "
        "without anything being wrong with it -- the Miletic rosters are lists "
        "of names and print a birth year for about a sixth of their lines, and "
        "where Romano prints no year it prints an approximate age instead, "
        "which is carried as an age and never turned into one.")
    report.blank()
    report.table(
        ["source", "records", "usable", "no year", "out of range",
         "Myers", "Whipple", "% on 0", "% on 2", "% on 5", "% on 0/5"],
        [[name, rows[name]["records"], rows[name]["birth_years_in_window"],
          rows[name]["no_birth_year_stated"],
          rows[name]["birth_year_outside_the_window"],
          rows[name]["myers_index"], rows[name]["whipple_index"],
          rows[name]["pct_ending_in_zero"],
          rows[name]["pct_ending_in_two"],
          rows[name]["pct_ending_in_five"],
          rows[name]["pct_ending_in_zero_or_five"]]
         for name in corpus_module.ALL_SOURCES])
    with_years = [name for name in corpus_module.ALL_SOURCES
                  if rows[name]["birth_years_in_window"]]
    ahead = [n for n in with_years if rows[n]["digit_two_ahead_of_digit_five"]]
    behind = [n for n in with_years if not rows[n]["digit_two_ahead_of_digit_five"]]
    first = [n for n in with_years if rows[n]["rank_of_digit_two"] == 1]
    second = [n for n in with_years if rows[n]["rank_of_digit_two"] == 2]
    report.paragraph(
        "Under no preference the last four columns would read 10, 10, 10 and "
        f"20. Digit two is ahead of digit five in {len(ahead)} of the "
        f"{len(with_years)} sources with any usable years"
        + (f", the exception being {', '.join(behind)}. " if behind else ". ")
        + f"It is the most preferred digit of the ten in {len(first)} of them "
        f"({', '.join(first) if first else 'none'}) and the second in "
        f"{len(second)} ({', '.join(second) if second else 'none'}). The "
        "Whipple column records none of that, which is the point: it is "
        "defined on zero and five and cannot see any other digit. These two "
        "sentences are generated from the table above rather than written "
        "out, because an earlier version of them was written out, claimed "
        "more than the table supported, and stood uncorrected. Read "
        "the Myers column against the number of usable years beside it: an "
        "index computed on a few hundred years is unstable, and some of these "
        "sources are in that position. A Whipple below 100 is not an error "
        "either; it means the source states 0 and 5 slightly less often than "
        "chance would give, which a couple of the compilations here do. Nor "
        "is a large 'out of range' count a defect: the two biographical "
        "lexicons cover Croatian and Jewish public life generally rather than "
        "the camps, so a fair number of the people they name were born "
        "outside any window a study of the camps would draw.")
    decades = rows[PRINCIPAL_RIGHT]["birth_years_by_decade"]
    twenties, thirties = decades.get("1920", 0), decades.get("1930", 0)
    report.paragraph(
        "One limit of Myers' index applies with some force to this "
        "population. The blending cancels the trend of a cohort structure "
        "that thins out smoothly; these cohorts do not thin out smoothly. "
        f"The register names {twenties:,} people born in the 1920s against "
        f"{thirties:,} born in the 1930s, a step of "
        f"{round(twenties / thirties, 2) if thirties else 'n/a'} to one at a "
        "single decade boundary. What is left of a break that abrupt after "
        "the blending is charged to digit preference along with the real "
        "thing, so the indices above are indicative rather than exact. The "
        "next section measures the same question in a way that does not "
        "assume anything about the shape, and it is the one to prefer.")
    report.blank()
    report.table(
        ["decade"] + [name for name in corpus_module.ALL_SOURCES],
        [[decade] + [rows[name]["birth_years_by_decade"].get(decade, 0)
                     for name in corpus_module.ALL_SOURCES]
         for decade in sorted(decades)])

    report.heading("what the concentration costs a birth-year agreement")
    report.paragraph(
        "The same distributions, restated as the thing a linkage actually "
        "cares about. 'Collision rate' is the probability that two records "
        "picked at random from the source, both stating a birth year in the "
        "window, state the same one. 'Smoothed' is the same rate computed "
        "after a ten-year moving average has flattened the terminal-digit "
        "spikes but left the shape of the cohorts alone. The ratio of the two "
        "is what the heaping costs, and only that ratio should be charged to "
        "heaping: birth years are not evenly spread over a century for "
        "reasons that have nothing to do with rounding, and comparing against "
        "a flat line would report ordinary demography as a reporting defect.")
    report.blank()
    report.table(
        ["source", "usable", "collision rate", "smoothed", "ratio",
         "ratio if nothing heaped", "behaves like ... years"],
        [[name, rows[name]["birth_years_in_window"],
          rows[name]["collision_rate"],
          rows[name]["collision_rate_with_the_spikes_smoothed"],
          rows[name]["what_the_heaping_costs"],
          rows[name]["what_that_ratio_would_be_with_no_heaping"],
          rows[name]["effective_distinct_years"]]
         for name in corpus_module.ALL_SOURCES])
    report.paragraph(
        "The last column is the collision rate turned upside down: the number "
        "of evenly-spread birth years that would collide as often. The window "
        "holds " + str(span) + " years, and the gap between that and the "
        "figures in the column is mostly the cohorts rather than the digits.")
    report.paragraph(
        "Read the 'ratio' column against the column beside it and not against "
        "1.0. A collision rate computed from a sample is biased upward, the "
        "smoothed one much less so because averaging ten neighboring counts "
        "removes most of the noise, and the ratio of the two therefore sits "
        "above 1 even where nothing whatever is heaped. The 'ratio if nothing "
        "heaped' column is that floor, derived in the docstring of "
        "ratio_null_floor rather than simulated, since nothing in this "
        "package draws a random number. It falls as the source grows, so it "
        "is negligible for the two principal lists and is most of the story "
        "for the smallest ones. On the sources with a few thousand usable "
        "years the excess over the floor is thin enough that no claim about "
        "heaping should be built on it, and none is built on it here. The "
        "floor is a mean and not a threshold: exceeding it is not a test "
        "passed.")
    report.paragraph(
        "The figure this package actually relies on needs none of that "
        "correction. The cross-source rate below multiplies shares from two "
        "independently sampled distributions, so the two errors are "
        "independent and cancel in expectation; its floor is exactly 1.0. "
        "The per-source column is reported for completeness, the cross-source "
        "one is the one that bears weight.")

    report.blank()
    report.line("across the two principal lists, which is the linkage that matters:")
    report.blank()
    report.kv("chance two unrelated records share a year",
              None if cross is None else round(cross, 6),
              f"{PRINCIPAL_LEFT} against {PRINCIPAL_RIGHT}")
    report.kv("the same with the digit spikes smoothed away",
              None if cross_smoothed is None else round(cross_smoothed, 6),
              "cohort shape kept, terminal-digit preference removed")
    report.kv("so the heaping costs a factor of",
              run.stats["principal_pair_chance_agreement"]["what_the_heaping_costs"],
              "how much likelier heaping makes a chance agreement")
    report.kv("and a chance agreement is as likely as one year in",
              run.stats["principal_pair_chance_agreement"]["effective_distinct_years"])
    report.paragraph(
        "Those numbers are the honest size of the caveat, and the honest "
        "shape of it too: the heaping factor is the smaller of the two "
        "effects, and most of what makes a birth-year agreement cheaper than "
        "the width of the window suggests is that these people were not born "
        "uniformly across a century. Either way a birth-year agreement is "
        "real evidence and not proof, which is why no link in this study "
        "rests on one alone: the evidence tiers reported throughout the "
        "package count how many fields agreed, and a one-field tier is never "
        "presented as settled.")

    report.heading("the years the principal linkage agreed on")
    report.paragraph(
        "The digits below are counted over the links whose two headline birth "
        "years are equal and inside the window, so that each contributes one "
        "digit and not two. The linkage does not require that: the three "
        "other populations -- a blank year tolerated on the left, a pair "
        "formed on a year among the alternative readings while the headline "
        "years differ, and an agreed year outside the window -- are printed "
        "beside the total rather than dropped. The question here is whether "
        "the links sit on heaped years more often than the sources state "
        "them, which would mean the heaping was doing some of the matching.")
    report.blank()
    report.kv("links in the principal linkage", linked["links"])
    report.kv("both state the same year, inside the window",
              linked["both_state_the_same_year_in_the_window"])
    report.kv("one or both state no year", linked["one_or_both_state_no_year"])
    report.kv("headline years differ",
              linked["headline_years_differ"],
              "matched on a year among the alternative readings")
    report.kv("agreed year outside the window",
              linked["agreed_year_outside_the_window"])
    report.blank()
    report.table(
        ["last digit", "links", "% of them"],
        [[digit, linked["by_terminal_digit"][str(digit)],
          runner.pct(linked["by_terminal_digit"][str(digit)],
                     linked["both_state_the_same_year_in_the_window"])]
         for digit in range(10)])
    report.blank()
    report.kv("of the agreed years, share ending in zero",
              linked["pct_ending_in_zero"], "%")
    report.kv("in the Jasenovac list as a whole",
              rows[PRINCIPAL_LEFT]["pct_ending_in_zero"], "%")
    report.kv("in the register as a whole",
              rows[PRINCIPAL_RIGHT]["pct_ending_in_zero"], "%")
    report.blank()
    report.kv("of the agreed years, share ending in two",
              linked["pct_ending_in_two"], "%")
    report.kv("in the Jasenovac list as a whole",
              rows[PRINCIPAL_LEFT]["pct_ending_in_two"], "%")
    report.kv("in the register as a whole",
              rows[PRINCIPAL_RIGHT]["pct_ending_in_two"], "%")
    report.paragraph(
        "Compare each triple. If the first were far above the other two, the "
        "linkage would be finding its pairs disproportionately among the "
        "years both lists heap on, and a share of those pairs would be "
        "coincidences of a round number. The three figures are printed "
        "together, without a threshold and without a verdict, because what "
        "counts as far above is a judgment and the reader is better placed "
        "to make it than a constant in this file would be.")


if __name__ == "__main__":
    raise SystemExit(main())
