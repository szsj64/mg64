# -*- coding: utf-8 -*-
"""String comparison functions and their thresholds.

Five methods are offered, because no single one is right for the kinds of
disagreement these sources contain, and because a linkage result that holds
under only one similarity measure is a result about the measure:

``jwd``  Jaro-Winkler similarity, higher is better.  Favors agreement in the
        leading characters, which suits surnames whose endings were adapted
        (Kohn / Kohnov).
``ld``   Levenshtein edit distance, lower is better.  The plain count of
        insertions, deletions and substitutions.
``dld``  Damerau-Levenshtein distance, lower is better.  Adds transposition as
        a single edit, which is the commonest typing and typesetting error and
        the commonest OCR error on these scans.
``nld``  Levenshtein distance divided by the longer length and subtracted from
        one, higher is better.  Length-independent, so one wrong letter in a
        four-letter name is not treated as the equal of one wrong letter in a
        twelve-letter name.
``bm``   Beider-Morse phonetic matching, higher is better.  Built for exactly
        this problem -- Ashkenazi and Sephardic surnames rendered into several
        European orthographies -- and scored here as the Jaccard overlap of the
        two names' sets of phonetic codes.

The distinction between "higher is better" and "lower is better" runs through
the whole package, which is why it is expressed once here as two sets rather
than as a sign convention that each caller has to remember.

The implementations are deliberately plain Python with no third-party
dependency except ``abydos`` for Beider-Morse, which is optional and is only
imported when that method is asked for.  The corpus is large but the blocking
keeps the number of comparisons small enough that this costs minutes, not
hours, and a reader can check the code against the published definitions
without installing anything.
"""

from __future__ import annotations

import re
from typing import Dict, Optional, Sequence

JARO_WINKLER = "jwd"
LEVENSHTEIN = "ld"
DAMERAU_LEVENSHTEIN = "dld"
NORMALIZED_LEVENSHTEIN = "nld"
BEIDER_MORSE = "bm"

METHODS = (JARO_WINKLER, LEVENSHTEIN, DAMERAU_LEVENSHTEIN, NORMALIZED_LEVENSHTEIN, BEIDER_MORSE)

#: Which methods score a better match higher.  The other two are edit counts
#: and score it lower; there is deliberately no complementary frozenset saying
#: so, because every test below reads "in this set, or else", and a set nothing
#: consults is a definition free to fall out of step with the one that decides.
HIGHER_IS_BETTER_METHODS = frozenset({JARO_WINKLER, NORMALIZED_LEVENSHTEIN, BEIDER_MORSE})

DEFAULT_THRESHOLDS = {
    JARO_WINKLER: 0.85,
    LEVENSHTEIN: 3,
    DAMERAU_LEVENSHTEIN: 3,
    NORMALIZED_LEVENSHTEIN: 0.85,
    BEIDER_MORSE: 0.5,
}

_bm_encoder = None
_bm_import_error: Optional[str] = None


def _beider_morse_encoder():
    """Import abydos lazily, so that the other four methods need no dependency."""
    global _bm_encoder, _bm_import_error
    if _bm_encoder is None and _bm_import_error is None:
        try:
            from abydos.phonetic import BeiderMorse
            _bm_encoder = BeiderMorse()
        except ImportError as exc:
            _bm_import_error = str(exc)
    if _bm_encoder is None:
        raise RuntimeError(
            "the 'bm' method needs the abydos package: pip install abydos "
            f"({_bm_import_error})")
    return _bm_encoder


# ------------------------------------------------------------------ metrics

def jaro_similarity(s1: str, s2: str) -> float:
    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    if len1 == 0 or len2 == 0:
        return 0.0
    match_distance = max(0, max(len1, len2) // 2 - 1)
    s1_matches = [False] * len1
    s2_matches = [False] * len2
    matches = 0
    transpositions = 0
    for i in range(len1):
        start = max(0, i - match_distance)
        end = min(i + match_distance + 1, len2)
        for j in range(start, end):
            if s2_matches[j] or s1[i] != s2[j]:
                continue
            s1_matches[i] = True
            s2_matches[j] = True
            matches += 1
            break
    if matches == 0:
        return 0.0
    k = 0
    for i in range(len1):
        if not s1_matches[i]:
            continue
        while not s2_matches[k]:
            k += 1
        if s1[i] != s2[k]:
            transpositions += 1
        k += 1
    return (matches / len1 + matches / len2 + (matches - transpositions / 2) / matches) / 3


def jaro_winkler_similarity(s1: str, s2: str, p: float = 0.1) -> float:
    jaro = jaro_similarity(s1, s2)
    prefix = 0
    for i in range(min(len(s1), len(s2), 4)):
        if s1[i] != s2[i]:
            break
        prefix += 1
    return jaro + prefix * p * (1 - jaro)


def levenshtein_distance(s1: str, s2: str) -> int:
    """The Levenshtein distance, computed bit-parallel (Myers 1999; Hyyrö's
    formulation for the edit distance).

    Exactly the number :func:`_levenshtein_dp` returns -- the textbook dynamic
    program this replaced on 2026-09-29, kept below as the reference -- and
    6.4 times faster on names: checked on all 132,496 pairs of strings up to
    length five over a three-letter alphabet with a diacritic, and on 200,000
    random pairs of up to ninety characters (``tests/test_compare_bitparallel``).
    Python's unbounded integers stand in for the machine word, so there is no
    length limit; every value that should fit the pattern's width is masked.
    """
    if len(s1) < len(s2):
        s1, s2 = s2, s1
    m = len(s2)
    if m == 0:
        return len(s1)
    peq: Dict[str, int] = {}
    for i, c in enumerate(s2):
        peq[c] = peq.get(c, 0) | (1 << i)
    mask = (1 << m) - 1
    last = 1 << (m - 1)
    pv, mv, score = mask, 0, m
    for c in s1:
        eq = peq.get(c, 0)
        xv = eq | mv
        xh = (((eq & pv) + pv) ^ pv) | eq
        ph = (mv | ~(xh | pv)) & mask
        mh = pv & xh
        if ph & last:
            score += 1
        elif mh & last:
            score -= 1
        ph = ((ph << 1) | 1) & mask
        mh = (mh << 1) & mask
        pv = (mh | ~(xv | ph)) & mask
        mv = ph & xv
    return score


def _levenshtein_dp(s1: str, s2: str) -> int:
    """The reference implementation :func:`levenshtein_distance` must equal."""
    if len(s1) < len(s2):
        s1, s2 = s2, s1
    if len(s2) == 0:
        return len(s1)
    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]


def damerau_levenshtein_distance(s1: str, s2: str) -> int:
    len1, len2 = len(s1), len(s2)
    d = [[0] * (len2 + 1) for _ in range(len1 + 1)]
    for i in range(len1 + 1):
        d[i][0] = i
    for j in range(len2 + 1):
        d[0][j] = j
    for i in range(1, len1 + 1):
        for j in range(1, len2 + 1):
            cost = 0 if s1[i - 1] == s2[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and s1[i - 1] == s2[j - 2] and s1[i - 2] == s2[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + cost)
    return d[len1][len2]


def normalized_levenshtein_similarity(s1: str, s2: str) -> float:
    if len(s1) == 0 and len(s2) == 0:
        return 1.0
    return 1.0 - levenshtein_distance(s1, s2) / max(len(s1), len(s2))


def _bm_codes(value: str) -> set:
    encoder = _beider_morse_encoder()
    codes = set()
    for word in value.split():
        if word:
            codes.update(re.split(r"[\s|]+", encoder.encode(word)))
    codes.discard("")
    return codes


def beider_morse_similarity(s1: str, s2: str) -> float:
    codes1, codes2 = _bm_codes(s1), _bm_codes(s2)
    if not codes1 or not codes2:
        return 0.0
    return len(codes1 & codes2) / len(codes1 | codes2)


_DISPATCH = {
    JARO_WINKLER: jaro_winkler_similarity,
    LEVENSHTEIN: levenshtein_distance,
    DAMERAU_LEVENSHTEIN: damerau_levenshtein_distance,
    NORMALIZED_LEVENSHTEIN: normalized_levenshtein_similarity,
    BEIDER_MORSE: beider_morse_similarity,
}


# ------------------------------------------------------------------ policy

def compute_name_score(s1: str, s2: str, method: str) -> float:
    try:
        return _DISPATCH[method](s1, s2)
    except KeyError:
        raise ValueError(f"unknown comparison method {method!r}; expected one of {', '.join(METHODS)}")


def passes_threshold(score: float, threshold: float, method: str) -> bool:
    if method in HIGHER_IS_BETTER_METHODS:
        return score >= threshold
    return score <= threshold


def get_default_threshold(method: str) -> float:
    try:
        return DEFAULT_THRESHOLDS[method]
    except KeyError:
        raise ValueError(f"unknown comparison method {method!r}; expected one of {', '.join(METHODS)}")


def select_best_candidate(candidates: Sequence, method: Optional[str], score_index: int = 1):
    """Pick the best of several candidates, respecting the method's direction.

    With no fuzzy method there is no score to rank by and the candidates are
    exact-equal on the compared fields, so the first is taken.  Callers that
    care about which "first" that is must present the candidates in a sorted
    order; the loaders sort their records for exactly this reason.

    Sorting makes the choice *reproducible*.  It does not make it *justified*,
    and the difference matters here, because the published linkage takes this
    path: no configuration in the study sets ``fuzzy_method``, so every
    principal-linkage pair with more than one qualifying counterpart is decided
    by an alphabet and nothing else.  That is not left as a caveat.
    :func:`analysis.sensitivity.tie_break_bracket` re-runs the same linkage
    with every candidate kept and evaluates the headline place comparison under
    the most and the least favorable choice available at each such record; the
    two results bracket every tie-break rule that could be written, and the
    bracket is printed in the sensitivity report beside the published figure.
    A change here that alters which candidate is kept will move that report,
    which is the point of its being computed rather than remembered.
    """
    if len(candidates) == 1 or method is None:
        return candidates[0]
    key = lambda c: c[score_index]
    return max(candidates, key=key) if method in HIGHER_IS_BETTER_METHODS else min(candidates, key=key)


def normalize_fuzzy_score(score: float, s1: str, s2: str, method: str) -> float:
    """Put any method's score on a common [0, 1] scale, higher meaning closer.

    This is what lets the Fellegi-Sunter model treat the five methods
    interchangeably: the model needs a comparison *level*, and a level cannot
    be cut from a raw edit distance without knowing how long the strings were.
    """
    if method in HIGHER_IS_BETTER_METHODS:
        return score
    max_len = max(len(s1), len(s2))
    if max_len == 0:
        return 1.0
    return max(0.0, 1.0 - score / max_len)


def discretize_score(normalized_score: float, num_levels: int) -> int:
    """Cut a [0, 1] similarity into ``num_levels`` equal-width agreement levels."""
    return min(int(normalized_score * num_levels), num_levels - 1)
