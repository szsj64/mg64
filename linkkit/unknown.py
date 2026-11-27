# -*- coding: utf-8 -*-
"""What a source writes when it does not know: one definition for every field.

A source that writes ``Nepoznato`` ("unknown") in a field has not stated a
value in it.  Reading the marker as a value makes two errors at once, and
:func:`linkkit.campplace.states_a_place` names both: counting it as a
disagreement with a source that did state a value "would invent a conflict",
and counting two such markers as agreeing "would invent a corroboration".

That principle was applied to the death place from the start, and nowhere
else.  Until 2026-09-26 the 1964 register's ``Nn`` (*nomen nescio*) for a father
it does not record was folded to ``"n"`` and matched as a name, so a list
record's "Avram" was scored as DISAGREEING with the register about the father;
its ``Nepoznato`` as a birth place was a place called *nepoznato*; and the
inventory table counted every marker as a stated value, printing 100% coverage
for the register's father's name when 7.9% of those names are "unknown".  This
module is the single vocabulary all of those now share.

Two ways a value can be a marker
--------------------------------
**Whole field.**  The value, lower-cased, whitespace collapsed and edge
punctuation stripped, is exactly one of :data:`EXACT`.  The ``n`` forms --
``Nn``, ``N.N.``, ``N. N.`` -- are matched ONLY as the whole field, and that is
deliberate: as a prefix they would erase genuine names.  ``N. Nikola`` (an
initial and a name, in a znaci.org roster) starts with ``n. n``, and a lone
``N`` is one of the 4,417 genuine single initials the register prints.  Both
stay values.  The test runs on the RAW value, before any name folding, because
folding collapses a doubled letter and would make ``Nn`` and ``N`` identical.

**Prefix.**  The value starts with one of :data:`PREFIXES`.  Only the stem of
*nepoznat-* is used this way, which covers its inflections and qualified forms
("nepoznata", "Nepoznat logor", "Nepozn. logor") and the register's typo
"Nepoznt"; no place or personal name in the corpus begins with it.

Measured on the 2026-09-26 build, every marker this reads as unknown is a
marker: the register's father field (``Nn`` 51,524, ``Nepoznat`` 163,
``Nepoznato`` 78, and five stray forms), its birth place (``Nepoznato`` 1,599),
the Jasenovac list's birth place (``Null`` 5, a database null exported as text),
death place (``Null`` 5) and one fate written bilingually as ``NULL (NULL)``, CENDO's fate (``nepoznato`` 3,062, which :mod:`linkkit.fate`
already read as unknown), and 24 forms of the register's death place (26,473).

Moving the ``n`` forms from prefix to whole-field matching changed exactly one
death place in the corpus: the register's ``N.na i.``, whose meaning cannot be
settled either way, is now read as a stated place rather than as unknown.

**Word by word** (added at the next digest, 2026-09-26).  A value every word of
which is either an "unknown" word or a generic noun -- *logor* (camp),
*jedinica* (unit), *divizija*, *podaci* (data) and their abbreviations -- names
nothing.  This closes an inconsistency found by sweeping every source for the
forms the prefix rule missed: the register's ``Nepoznat logor`` ("unknown
camp") was read as no place, and the SAME words in the other order,
``Logor nepoznat`` (298 records), as a place outside the Jasenovac sites.  The
sweep's other misses are covered the same way: the abbreviation ``Nepoz.``
(35, alone or as ``Nepoz. logor``, ``Nepoz.jedinica``; but not
``Nepoz.mađarska``, which names Hungary), ``Log. nepoznat`` (7),
``Jedinica nepoznata`` (7), ``Nep.jedinica`` / ``Nep.jed.``, the typos
``Napoznato`` and ``Nepozanto``, and znaci.org's birth place ``Ostali podaci
nepoznati`` ("other data unknown", 12).  A value that ALSO names something
stays a value: ``Vaganac.nep.div`` states Vaganac, ``Oteran u nepoz.prav.``
("driven off in an unknown direction") states a circumstance, and
``ostali podaci nepoznati- PETROVIĆ MARKO`` (a constructed example) a name.  The bare abbreviation ``nep`` counts only
beside a generic noun, never alone.
"""

from __future__ import annotations

import re

#: Values that are a marker when they make up the whole field.
EXACT = frozenset({
    "", "-", "--", "---", "?", "*", "/", "()", "(null)", "null",
    # the Jasenovac list writes values bilingually as "value (VALUE)"; a
    # database null leaked into one fate in that form
    "null (null)",
    "nn", "n.n", "n. n",
})

#: Stems that make a value a marker wherever they begin it.  ``napozn`` is the
#: register's typo for it.  The abbreviation ``nepoz`` is deliberately NOT a
#: prefix: "Nepoz.mađarska" and "Nepoz. na drini" go on to name Hungary and the
#: Drina, so it is handled word by word instead (:func:`_only_unknown_words`).
PREFIXES = ("nepozn", "napozn")

#: Words that say "unknown" (the stems above, plus one transposition typo).
_UNKNOWN_WORD = re.compile(r"^(?:nepoz|napozn|nepozanto)")

#: Generic nouns that name no particular place, unit or person.
_GENERIC_WORDS = frozenset({
    "logor", "log", "jedinica", "jedin", "jed", "divizija", "div",
    "brigada", "brig", "partizan", "partizanska", "vojna", "ostali", "podaci",
})

#: The abbreviation "nep." -- a marker only beside a generic noun.
_NEP = "nep"


def _only_unknown_words(value: str) -> bool:
    """True when every word of ``value`` is an unknown-word or a generic noun,
    and at least one says "unknown"."""
    words = [w for w in re.split(r"[\s.,;:()\-]+", value) if w]
    if not words:
        return False
    says_unknown = any(_UNKNOWN_WORD.match(w) for w in words)
    if not says_unknown and _NEP in words:
        says_unknown = any(w in _GENERIC_WORDS for w in words)
    return says_unknown and all(
        _UNKNOWN_WORD.match(w) or w in _GENERIC_WORDS or w == _NEP
        for w in words)


def normalize(raw: object) -> str:
    """Lower-cased, whitespace collapsed, edge punctuation stripped.

    Diacritics are not folded here; no marker carries one.  Callers that have
    already folded a value (:mod:`linkkit.campplace`) use :func:`is_unknown_form`
    on their own folded string instead.
    """
    return " ".join(str(raw or "").lower().split()).strip(".,;: ")


def is_unknown_form(value: str) -> bool:
    """True for an already-normalized value that is a marker."""
    return (value in EXACT or value.startswith(PREFIXES)
            or _only_unknown_words(value))


def is_unknown(raw: object) -> bool:
    """True when ``raw`` states nothing: empty, or a marker for "unknown"."""
    return is_unknown_form(normalize(raw))


def states_a_value(raw: object) -> bool:
    """True when ``raw`` actually states something."""
    return not is_unknown(raw)
