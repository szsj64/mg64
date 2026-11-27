"""A place printed in the locative ("u Miškovcima"), put back into the nominative
only where the nominative is attested.

The pipeline does not de-inflect place names by rule, because rules invent
forms (listparse: "Foča" -> "Foč").  Here a rule proposes and the 1964
register disposes: each candidate nominative is kept only if the register
prints it as a birth or death place, folded the way every place is folded.  A
locative with no attested nominative is kept as printed and no nominative is
claimed -- the field is then empty, which says "not known", rather than wrong.
"""

from __future__ import annotations

import functools
import itertools
from collections import Counter
from typing import Optional

from linkkit import keys

# (locative ending, nominative ending); a word may take any of them, and the
# register's own frequency decides between the candidates
_RULES = (
    ("ovcima", "ovci"), ("evcima", "evci"), ("ancima", "anci"), ("cima", "ci"),
    ("anima", "ani"), ("ima", "i"), ("ama", "e"), ("skoj", "ska"), ("čkoj", "čka"),
    ("oj", "a"), ("sku", "sak"), ("ku", "ak"), ("skom", "ski"), ("čkom", "čki"), ("om", ""), ("om", "o"), ("em", "i"), ("jem", "ji"), ("vcu", "vac"), ("ncu", "nac"), ("tku", "tak"), ("cu", "ac"),
    ("ici", "ica"), ("ci", "ca"), ("ci", "ka"), ("zi", "ga"), ("gi", "ga"), ("ki", "ka"), ("ji", "ja"),
    ("i", "a"), ("u", ""), ("u", "o"), ("u", "e"), ("e", "a"),
)


# (genitive ending, nominative ending), for "iz Rapćana", "iz Dervente"
_GENITIVE_RULES = (
    ("ovaca", "ovci"), ("evaca", "evci"), ("anaca", "anci"), ("aca", "ci"),
    ("ana", "ani"), ("ića", "ići"), ("ina", "ine"), ("ske", "ska"), ("čke", "čka"),
    ("e", "a"), ("ca", "ac"), ("ka", "ak"), ("skog", "ski"), ("og", "o"), ("a", ""),
    ("a", "i"), ("a", "o"),
)


@functools.lru_cache(maxsize=1)
def attested() -> Counter:
    """How often the register prints each birth and death place, folded."""
    from analysis import runner, corpus as corpus_module
    corpus = corpus_module.Corpus(runner.Paths(None))
    out = Counter()
    for r in corpus.mg64():
        for field in ("birth_place", "death_place"):
            k = keys.birth_place_key({"birth_place": r.get(field, "")})
            if k:
                out[k] += 1
    return out


def _forms(word: str, rules=_RULES):
    yield word
    for loc, nom in rules:
        if word.endswith(loc) and len(word) > len(loc) + 2:
            yield word[: -len(loc)] + nom


def genitive_to_nominative(place: str) -> Optional[str]:
    """The nominative of a genitive place ("iz Rapćana"), if attested."""
    return to_nominative(place, _GENITIVE_RULES)


def to_nominative(place: str, rules=_RULES) -> Optional[str]:
    """The nominative of a locative place, if the register attests one: the
    candidate (the printed form included) the register prints most often."""
    place = (place or "").strip(" .,")
    if not place:
        return None
    words = place.split()
    # an abbreviated first word ("Sl. Požegi", "Kot. Varoši", "N. Lužanima")
    # is printed the same in every case: keep it and de-inflect the rest
    if len(words) > 1 and words[0].endswith(".") and len(words[0]) <= 5:
        rest = to_nominative(" ".join(words[1:]), rules)
        if rest is None:
            rest = " ".join(words[1:])
        return words[0] + " " + rest[:1].upper() + rest[1:]
    if len(words) > 3:
        return None
    known = attested()
    best, best_n = None, 0
    for combo in itertools.product(*[list(dict.fromkeys(_forms(w, rules))) for w in words]):
        text = " ".join(combo)
        n = known.get(keys.birth_place_key({"birth_place": text}), 0)
        # the input is known to be a locative, so on a tie a de-inflected
        # candidate beats the printed form
        if n > best_n or (n == best_n and n and text != place and best == place):
            best, best_n = text, n
    return best
