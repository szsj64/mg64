# -*- coding: utf-8 -*-
"""Comparison keys: how a canonical record is read when it is being compared.

Kept apart from both the record definition and the matcher because both the
deterministic and the probabilistic matcher need exactly the same readings,
and because the earlier code that inlined them ended up with the two paths
subtly disagreeing -- the probabilistic path folded "Zagreb IV" onto "Zagreb"
in one place and not in another, so a pair could clear the deterministic test
and fail the probabilistic one for no reason a reader could see.

Everything here is applied *symmetrically to both sides*.  That is the only
property that makes these collapses safe: they may lose information, but they
cannot favor one source over the other.
"""

from __future__ import annotations

import functools
import re
from typing import Callable, Dict, Optional, Tuple

from . import namenorm, records, unknown
from .config import LinkConfig

#: Settlements that the sources subdivide in one list and not in the other.
#: The 1964 list writes "Zagreb", "Zagreb II", "Zagreb - Trešnjevka"; the
#: Jasenovac list usually writes "Zagreb" alone.  Comparing them as printed
#: would score a disagreement that is an artifact of how each compiler recorded
#: a city district.  Only the two largest cities are collapsed, because only
#: for those is the subdivision systematic enough to be safe; every other
#: place is compared as printed.
COLLAPSED_CITY_PREFIXES = ("zagreb", "beograd")


#: How many distinct strings each key cache below remembers (see
#: :data:`linkkit.namenorm._FOLD_CACHE`).  Every cache in this module is keyed
#: on strings and on the configuration's own values, never on a record: a record
#: is a mutable dict, a string is not, so a remembered key can never outlive the
#: value it was computed from (added 2026-09-29, the refactor's second step).
_KEY_CACHE = 1 << 21


@functools.lru_cache(maxsize=_KEY_CACHE)
def block_token(value: str) -> str:
    """Fold a value into the form used inside a blocking key.

    Lower-cased, with the separators the sources use inconsistently removed and
    whitespace squeezed.  Hyphens go because one list hyphenates compound
    place names and the other spaces them.
    """
    text = value.lower().replace("-", " ")
    return " ".join(text.split())


def place_key(value: str) -> str:
    """A birth or death place folded for comparison. See COLLAPSED_CITY_PREFIXES.

    Note what this does *not* do: it does not strip diacritics, although
    :func:`name_key` and :func:`father_key` do, by way of
    :func:`linkkit.namenorm.prepare_name`.  The asymmetry is deliberate and is
    recorded here because it is the first thing a reader comparing the two
    functions will ask about.

    A name and a place fail differently.  Two spellings of one person's name
    are two attempts at the same word, so folding them together recovers a
    person.  Two spellings of a place may be two different places: Čukovi and
    Ćukovi, Šaš and Sas are distinct settlements, and a fold that merges them
    merges the people born in them.  Since birth place is a *corroborating*
    field -- it is what licenses a pair that the name alone would not justify
    -- a false agreement there is worth more than a missed one.

    The choice was measured rather than assumed.  Of the birth places in the
    two principal lists, 169 folded forms carry more than one spelling
    (modrica/modriča, sibenik/šibenik, babići/babiči and so on).  Applying the
    fold anyway takes the principal linkage from 43,379 pairs to 43,081 -- it
    *loses* 298 -- because merging place values turns matches that were unique
    into ties, and the principal configuration keeps only an unambiguous best
    counterpart per record.  So the fold is not the more generous option, and
    the conservative reading and the larger linkage agree here.
    """
    text = block_token(value)
    for prefix in COLLAPSED_CITY_PREFIXES:
        if text.startswith(prefix):
            return prefix
    return text


def name_preparer(config: LinkConfig) -> Callable[[str], str]:
    """The name-folding function this configuration calls for."""
    return namenorm.prepare_name if config.prepare_names else namenorm.identity


def father_preparer(config: LinkConfig) -> Callable[[str], str]:
    """The folding a father's name gets: the name folding plus the forms the
    Jasenovac list equates for fathers only (:func:`namenorm.prepare_father`)."""
    return namenorm.prepare_father if config.prepare_names else namenorm.identity


def name_key(rec: Dict[str, object], config: LinkConfig) -> str:
    """The full name as compared: folded, and optionally order-insensitive."""
    return _name_key(records.full_name(rec), config.prepare_names,
                     config.sort_name_parts)


@functools.lru_cache(maxsize=_KEY_CACHE)
def _name_key(name: str, prepare: bool, sort: bool) -> str:
    value = namenorm.prepare_name(name) if prepare else name
    if sort:
        value = namenorm.sorted_parts(value)
    return block_token(value)


def blocking_name(rec: Dict[str, object], config: LinkConfig) -> str:
    """The name component of the blocking key.

    Fuzzy runs block on the sorted initials, because blocking on the whole name
    would require the names to agree exactly and so would exclude precisely the
    pairs a fuzzy method exists to find.
    """
    return _blocking_name(records.full_name(rec), config.prepare_names,
                          config.uses_initial_blocking, config.block_letters,
                          config.sort_name_parts)


@functools.lru_cache(maxsize=_KEY_CACHE)
def _blocking_name(name: str, prepare: bool, initials: bool, letters: int,
                   sort: bool) -> str:
    value = namenorm.prepare_name(name) if prepare else name
    if initials:
        return namenorm.sorted_initials(value, num_letters=letters)
    if sort:
        value = namenorm.sorted_parts(value)
    return block_token(value)


def father_key(rec: Dict[str, object], config: LinkConfig) -> str:
    """The father's name, folded for comparison -- or empty if it is a marker.

    The marker test runs on the RAW value, before folding, and that order is the
    point: folding collapses a doubled letter, so the register's ``Nn`` (father
    unknown) and a genuine initial ``N`` would both become ``"n"`` and could no
    longer be told apart.  See :mod:`linkkit.unknown`.
    """
    raw = rec.get("father_name", "")
    if isinstance(raw, str):
        return _father_key(raw, config.prepare_names)
    if unknown.is_unknown(raw):
        return ""
    return block_token(father_preparer(config)(str(raw)))


@functools.lru_cache(maxsize=_KEY_CACHE)
def _father_key(raw: str, prepare: bool) -> str:
    if unknown.is_unknown(raw):
        return ""
    return block_token(namenorm.prepare_father(raw) if prepare else raw)


def birth_place_key(rec: Dict[str, object]) -> str:
    """The birth place, folded for comparison -- or empty if it is a marker
    (the register's ``Nepoznato``; the Jasenovac list's ``Null``).  See
    :mod:`linkkit.unknown`."""
    raw = rec.get("birth_place", "")
    if isinstance(raw, str):
        return _birth_place_key(raw)
    if unknown.is_unknown(raw):
        return ""
    return place_key(str(raw))


@functools.lru_cache(maxsize=_KEY_CACHE)
def _birth_place_key(raw: str) -> str:
    if unknown.is_unknown(raw):
        return ""
    return place_key(raw)


def birth_year(rec: Dict[str, object]) -> int:
    return records.birth_year_int(rec)


def father_fold(config: LinkConfig) -> Callable[[str], str]:
    """The fold :func:`father_key` applies, as a function over free text.

    Passed to :func:`alt_states` so that a father's name and the alternative
    readings it is looked for in have been through the same collapses.  It is
    the composition the key itself uses, written once here rather than spelled
    out at the call site, because the two drifting apart is the failure the
    whole module exists to prevent.
    """
    prepare = father_preparer(config)
    return lambda text: block_token(prepare(text))


def place_fold(text: str) -> str:
    """The fold :func:`place_key` applies, minus the city collapse.

    The collapse is deliberately not applied.  It rewrites a value that
    *starts* with a large city's name onto the bare city, which is a statement
    about a whole field and means nothing applied to a paragraph of compound
    text.  Leaving it out costs nothing, because the collapse only ever
    shortens the value being looked for, and the shortened value is what the
    caller passes in.
    """
    return block_token(text)


def alt_text(rec: Dict[str, object]) -> str:
    """The record's alternative readings, lower-cased.

    Returned raw for callers that parse the field's own structure --
    :mod:`analysis.declared_provenance` reads the source sigla out of it.  A
    caller asking whether the field *states a value* must go through
    :func:`alt_states`, which is not the same question.
    """
    return str(rec.get("alt_text", "")).lower()


#: Characters that must not sit against a value for it to count as stated.
#:
#: The alternative-readings field is a compound: on the Jasenovac list the
#: field of record ``jms/000000`` reads ``SZSJ64*ĐEMAL,1917,UBIJEN;
#: BI.64*ĐEMAL,1917,UBIJEN=780; NH-BOŠ*1917=471; SUB-SA=1``, so a source sigil,
#: a name, a year, a fate and a page reference all sit in one
#: string, separated by punctuation.  A bare ``in`` test against that string was
#: what this module did, and it is not a test of anything: 56,232 of the 1964
#: register's records carry a father's name that :func:`father_key` reduces to a
#: single letter, and a one-letter value is a substring of almost any text.
#: ``g`` was matching ``bš-grb=422``, a page reference, and the pair was
#: recorded as corroborated on the father's name.
#:
#: Those 56,232 are two populations, and they are worth keeping apart, because
#: the obvious reading of the number -- "the register abbreviates" -- is the
#: wrong one for most of it.  4,417 records give the father's name as a genuine
#: single initial.  The other 51,815 give ``Nn``, the register's marker for a
#: father it does not record, and it arrives here as one letter only because
#: :func:`linkkit.namenorm.prepare_name` reduces a doubled letter: ``Nn`` folds
#: to ``n``.  Those 51,815 cannot manufacture a father-name agreement in the
#: published linkage, because no record on the Jasenovac list has a father key
#: of ``n``, so the value is never looked for on this side.  That is a fact
#: about the two sources in hand and not a property of the rule, which is why
#: the boundary below does not lean on it.
#:
#: Punctuation is a boundary and a letter or digit is not, so the value has to
#: occupy a whole field of the entry.  Years get their own, looser rule: see
#: :func:`alt_states_year`.
_ALT_BOUNDARY = r"\w"


@functools.lru_cache(maxsize=4096)
def _alt_pattern(value: str, boundary: str) -> "re.Pattern":
    return re.compile(f"(?<!{boundary}){re.escape(value)}(?!{boundary})")


@functools.lru_cache(maxsize=1 << 17)
def _folded(text: str, fold: Callable[[str], str]) -> str:
    """``fold(text)``, remembered.

    Folding a name runs nearly two hundred substring rewrites, and the inner
    loop of a linkage asks for the same record's alternative readings once per
    candidate on the other side of the block.  Caching on the text itself
    rather than on the record also collapses the many records whose
    alternative-readings field is the single sigil ``szsj64``.  ``fold`` is
    part of the key because two fields fold differently; it must therefore be a
    stable object, which is why :func:`father_fold` is called once per run and
    not once per comparison.
    """
    return fold(text)


def alt_states(rec: Dict[str, object], value: str,
               fold: Optional[Callable[[str], str]] = None) -> bool:
    """Whether the record's alternative readings state ``value``.

    ``fold`` is the same folding the compared value has already been through,
    and passing it is not optional politeness.  This module's contract is that
    every collapse is applied symmetrically to both sides -- that is what makes
    a lossy key safe -- and the alternative-readings test used to be the one
    place that broke it, comparing a diacritic-folded father's name against
    unfolded text.  ``Đemal`` folds to ``demal``, the field says ``đemal``, and
    the reading the Jasenovac list preserved precisely so that it could be used
    was silently unusable.

    One consequence of that symmetry deserves stating, because it looks worse
    than it is.  ``fold`` is :func:`linkkit.namenorm.prepare_name`, which is a
    substring rewriter built for *names*, and this field is not a name: applied
    to the whole entry it also rewrites the parts that are not names, so the
    sigil ``szsj64`` folds to ``si64`` and the fate ``ubijen`` to ``uben``.
    That is harmless but not self-evidently harmless, so it was measured rather
    than argued.  Of the 65,460 Jasenovac-list records that state a father's
    name and carry this field, 853 have the name found here; 852 of those land
    on a reading -- the comma-separated fields following a ``*`` -- and none
    lands inside a source sigil or a page reference.  The one remainder is
    ``IZ=JOZEF,1922``, where the list itself has typed ``=`` for ``*``, so the
    span found is a genuine reading reached by an ungrammatical route.  A
    rewritten sigil has never yet been mistaken for somebody's father.
    """
    if not value:
        return False
    text = alt_text(rec)
    if not text:
        return False
    if fold is not None:
        text = _folded(text, fold)
    return _alt_pattern(value, _ALT_BOUNDARY).search(text) is not None


#: Locative endings, for :func:`locative_forms`.  Velar stems palatalize before
#: ``-i`` (Rijeka, u Rijeci); a stem ending in a consonant + ``ak``/``ac``/``al``
#: loses its fleeting ``a`` (Sisak, u Sisku; Brestovac, u Brestovcu).
_PALATAL = {"k": "c", "g": "z", "h": "s"}
_ADJECTIVE = re.compile(r"(sk|šk|čk|ck|ov|ev|in)[aio]$")


def _locative_heads(word: str) -> set:
    out = set()
    if not word:
        return out
    last = word[-1]
    if last in "oe":
        out |= {word[:-1] + "u", word[:-1] + "om"}       # Sarajevo, Sarajevu; Visoko, Visokom
    elif last == "a":
        stem = word[:-1]
        out |= {stem + "i", stem + "oj"}                  # Kostajnica, Kostajnici; Novska, Novskoj
        if stem and stem[-1] in _PALATAL:
            out.add(stem[:-1] + _PALATAL[stem[-1]] + "i")  # Rijeka, Rijeci
    elif last == "i":
        out.add(word[:-1] + "ima")                        # Kalenderi, Kalenderima
    elif last != "u":
        out.add(word + "u")                               # Zagreb, Zagrebu
        if re.search(r"[^aeiou]a[kcl]$", word):
            out.add(word[:-2] + word[-1] + "u")           # Sisak, Sisku
    return out


@functools.lru_cache(maxsize=1 << 16)
def locative_forms(place: str) -> Tuple[str, ...]:
    """The locatives a folded place name may take after *u* (in).

    Generated from the value being compared rather than parsed out of the
    text that might hold it, so that nothing is un-inflected: a form is only
    ever looked for, never inferred.  Over-generation is harmless -- a form no
    place takes matches nothing -- and under-generation only leaves a pair
    unformed, as before.  An adjective before the noun takes ``-om`` or
    ``-oj`` (Slavonski Brod, u Slavonskom Brodu).
    """
    words = place.split()
    if not words:
        return ()
    heads = _locative_heads(words[-1])
    prefixes = [""]
    for word in words[:-1]:
        forms = ({re.sub(r"[aio]$", "", word) + ("oj" if word.endswith("a") else "om")}
                 if _ADJECTIVE.search(word) else {word})
        prefixes = [p + f + " " for p in prefixes for f in forms]
    return tuple(sorted(p + h for p in prefixes for h in heads))


def states_born_in(rec: Dict[str, object], place: str) -> bool:
    """Whether the record's alternative readings say it was born in ``place``,
    in the locative: ``rođ. u Zagrebu``, ``rođen u Sarajevu``.

    Added 2026-10-03 at the author's question.  The Jasenovac list writes a
    variant birth place this way in a few hundred entries, and the whole-word
    test of :func:`alt_states` cannot see ``zagrebu`` as ``zagreb``; Stanko
    Nick's entry was the case in the paper.  Only after the list's own
    *born* marker: a bare ``u Zagrebu`` in this field is usually where a
    person was killed (``ubijen u Zagrebu``), and reading that as a birth
    place would manufacture agreements.  ``place`` is a folded birth place,
    as :func:`birth_place_key` returns it; the text is folded the same way.
    """
    if not place:
        return False
    text = alt_text(rec)
    if "ro" not in text:
        return False
    forms = locative_forms(place)
    if not forms:
        return False
    text = _folded(text, place_fold)
    pattern = r"(?<!\w)rođ\w*\.?\s*u\s+(?:%s)(?!\w)" % "|".join(re.escape(f) for f in forms)
    return re.search(pattern, text) is not None


def alt_states_year(rec: Dict[str, object], year: int) -> bool:
    """Whether the record's alternative readings state ``year``.

    The boundary is a digit rather than any alphanumeric, which is looser than
    :func:`alt_states` and deliberately so.  A four-digit year is specific
    enough that a letter beside it does not make it a different year, and the
    field runs a year into the following word often enough to matter --
    ``szsj64*1943koprivna požeška`` is one entry of several.  What the digit
    boundary still refuses is the reading that made the looser test worthless:
    ``1917`` inside the record count ``=19171``.

    What it does *not* refuse, and the reason it is left that way.  In this
    notation ``*`` introduces a reading and ``=`` a page reference (the worked
    entry is in :mod:`sources.jms`), so a four-digit page reference is
    indistinguishable here from a year: 12,860 of the Jasenovac list's
    references are four digits and 117 of those fall in the plausible range of
    a birth year.  The tempting repair is to refuse a match preceded by ``=``,
    and it is wrong, because the list does not keep to its own notation --
    ``IZ=JOZEF,1922=4-14/09`` types ``=`` where ``*`` was meant, and the
    repair would discard that reading to remove an artifact.

    So the artifact is left in place and bounded instead.  Across all 83,837
    records, exactly one -- ``jms/032386``, whose field reads
    ``szsj64*ljuba,1925,1944; abh-asubnor-bl; up-43=1926`` -- states its own
    birth year *only* as a page reference, and it is the uncomfortable case:
    the entry's actual reading gives a different year, 1925.  That record forms
    no pair in any published linkage, so the cost of the choice is currently
    nil; ``tests/test_keys.py`` asserts the behavior so that the figure is
    re-checked rather than trusted.
    """
    text = alt_text(rec)
    if not text:
        return False
    return _alt_pattern(str(year), r"\d").search(text) is not None


#: The three corroborating fields, besides the name, that a linkage can compare.
#: Named here in the order they are reported everywhere else.
CORROBORATING_FIELDS = ("father_name", "birth_year", "birth_place")


def stated_fields(rec: Dict[str, object], config: LinkConfig) -> tuple:
    """Which of :data:`CORROBORATING_FIELDS` this record actually states.

    Lives here rather than in an analysis because it is a question about how a
    record is *read for comparison*, and because three analyses ask it and must
    get the same answer.  It is emptiness after folding that counts: a father's
    name of ``"-"`` folds to nothing and is not a stated field.

    This is a property of ONE record: what it says.  It is **not** the
    corroboration behind a pair, and must not be used as one -- that is
    :func:`compared_fields`.

    It used to double as both.  While ``allow_empty_*`` forgave a blank on the
    left-hand record only, the fields the left record stated were exactly the
    fields that had to agree, so this function could tier a pair from one
    side.  Blank tolerance became symmetric on 2026-09-23, and a field the left
    states can now meet a blank on the right and be forgiven without ever being
    compared; counting it here would report corroboration that did not happen.
    The record-level callers (:mod:`analysis.dq_audit`,
    :class:`export.pairbook.Side`) still want exactly this.
    """
    stated = []
    if father_key(rec, config):
        stated.append("father_name")
    if birth_year(rec):
        stated.append("birth_year")
    if birth_place_key(rec):
        stated.append("birth_place")
    return tuple(stated)


#: The folded forms a single LETTER takes.  Most letters fold to one character;
#: three Serbo-Croatian letters written with two fold to two: Dž/Џ -> "ds",
#: Lj/Љ -> "li", Nj/Њ -> "ni".  (Đ/Ђ fold to "d".)  No father's name in the
#: corpus is one of these two-character strings.
_DIGRAPH_FOLDS = frozenset({"ds", "li", "ni"})


def father_initial(key: str) -> str:
    """The letter a folded father key abbreviates to, or ``""`` if it is a name.

    The register prints fathers as initials thousands of times -- ``M.`` 949,
    ``M`` 933, and znaci.org's Cyrillic ``М.`` 1,766 -- usually with a stop,
    which :func:`father_key` keeps.  So the stop is stripped here, and a key of
    one letter (or one of the digraph folds) is an initial.  Three-letter names
    -- Vid, Ivo, Iso, Ile -- are names.

    Known limit: the name normalizer folds a standalone ``Nj`` to "ni" but
    ``Njegoš`` to "negos", so an ``Nj.`` initial does not reach a Nj- name.  It
    fails safe -- it stays a disagreement, as before -- and is left unpatched
    rather than special-casing the normalizer.
    """
    k = key.rstrip(".").strip()
    return k if (len(k) == 1 or k in _DIGRAPH_FOLDS) else ""


def compared_fields(left: Dict[str, object], right: Dict[str, object],
                    config: LinkConfig) -> tuple:
    """Which of :data:`CORROBORATING_FIELDS` BOTH records state.

    For a pair the linkage formed, these are the fields that were actually
    compared and passed -- the corroboration behind the pair, and what every
    tier in the package counts.  Blank tolerance is symmetric (see
    :func:`linkkit.linkage._field_verdict`): a field either record leaves
    unstated is forgiven and therefore never compared, so it is not
    corroboration and is not counted.  A pair where one record states a birth
    place and the other says nothing rests on one field fewer than a pair where
    both state it and agree, and the tiers say so.

    This is also exactly the set :func:`linkkit.fellegisunter.compute_comparison_vector`
    weighs -- it adds a field only when both records state it -- so the
    deterministic tiers and the probabilistic model's "weighable fields" are
    now counts of the same thing.

    Emptiness is read after folding, as in :func:`stated_fields`.
    """
    both = []
    # An initial never corroborates.  It may make two records COMPATIBLE on the
    # father (see linkage._field_verdict: "A." does not contradict "Ahmo") but
    # it does not establish the name -- "A." fits Ahmo, Ante, Anton -- so it
    # earns no tier credit, exactly as a forgiven blank earns none.
    lf, rf = father_key(left, config), father_key(right, config)
    if lf and rf and not father_initial(lf) and not father_initial(rf):
        both.append("father_name")
    if birth_year(left) and birth_year(right):
        both.append("birth_year")
    if birth_place_key(left) and birth_place_key(right):
        both.append("birth_place")
    return tuple(both)


#: A word of a name that says the name is not known: the Jasenovac list's
#: ``Nn`` (*nomen nescio*, 1,666 records, "Nn Abinun"), ``N. N.``, and the
#: register's ``Nepoznato`` / ``Nepoznat`` (49).  Whole words only, split at
#: spaces and hyphens ("Nn-dijete").  See :func:`names_no_one`.
_PLACEHOLDER_WORD = re.compile(
    r"(?i)(?:^|[\s-])(?:nn|n\.\s?n\.?|nepoznat[aoi]?|nepoznata)(?=[\s-]|$)")


def names_no_one(rec: Dict[str, object]) -> bool:
    """Does the record's name carry a placeholder for an unknown name?

    Such a record is not compared by name at all (2026-09-28, the author's
    decision on the inquiry of that day).  Until then "Nn Jurković" blocked as
    the name ``nn jurkovic`` and paired with another "Nn Jurković": two
    markers of ignorance agreeing, which :mod:`linkkit.unknown` says invents a
    corroboration, here of the one field every pair rests on.  Dropping only
    the marker would not help -- the surname alone would pair them just the
    same -- so the record stays in its source and out of name blocking, and
    :func:`linkkit.linkage.group_records` counts how many.
    """
    return bool(_PLACEHOLDER_WORD.search(records.full_name(rec)))


def blocking_key(rec: Dict[str, object], config: LinkConfig) -> tuple:
    """The full blocking key for one record under one configuration.

    A record whose name has no letters in it folds to an empty key, and every
    such record in a source therefore lands in one block together.  Nothing
    here prevents that, and on a source with many nameless records it would be
    the one block whose size is not controlled by the name -- the comparison
    count inside a block is the product of the two sides, so an unbounded block
    is the way this design degrades.

    It does not degrade here, and the reason is worth stating because it is a
    property of the data rather than of this function.  The nameless records
    are counted and published: :mod:`analysis.dq_audit` reports them as the
    "no name" fault, and reports beside it how many appear in a link.  They are
    confined to one cross-reference source, and neither principal list has a
    single one -- so the empty block on the left meets an empty block of size
    zero on the right, and the product that would matter is never formed.  The
    audit's "in a link" column is the running check on that: it is zero, and if
    a reparse ever gave a principal list a nameless record it would stop being
    zero rather than stop being visible.

    Note that "no letters" is not the same as "empty key": a name of ``5370``
    has no letters, and :func:`block_token` keeps digits, so it blocks alone.
    The audit counts it as nameless and this function does not put it in the
    empty block.  The two counts differ by exactly that kind of record.
    """
    parts = [blocking_name(rec, config)]
    if config.block_on_father_name:
        parts.append(father_key(rec, config))
    if config.block_on_birth_year:
        parts.append(str(birth_year(rec) or ""))
    if config.block_on_birth_place:
        parts.append(birth_place_key(rec))
    return tuple(parts)


#: Parts of a hyphenated name that are not a name in their own right: the
#: Jasenovac list's ``Nn-dijete`` (an unnamed child) and the like.
_NOT_A_NAME_PART = frozenset({"nn", "dijete", "dete", "sin", "kci", "kći",
                              "zena", "žena", "udova", "roba"})


def deletion_keys(rec: Dict[str, object], config: LinkConfig) -> Tuple[tuple, ...]:
    """The record's key with its name replaced by each one-letter deletion.

    Only for a ``deletion_blocking`` run.  Two strings are within one edit only
    if one equals the other, or one is a deletion of the other, or a deletion
    of each coincides (a substitution); so blocking on the name together with
    these keys puts every such pair in a common block.  Some pairs two edits
    apart share a key too (a transposition); the threshold, tested on every
    candidate, removes them.
    """
    if not config.deletion_blocking:
        return ()
    own = blocking_key(rec, config)
    name = own[0]
    out = []
    for i in range(len(name)):
        variant = name[:i] + name[i + 1:]
        key = (variant,) + own[1:]
        if key != own and key not in out:
            out.append(key)
    return tuple(out)


def hyphen_part_keys(rec: Dict[str, object], config: LinkConfig) -> Tuple[tuple, ...]:
    """Further keys under which a record with a hyphenated name is compared.

    A double surname -- ``Kohen-Nusbaum Rafael``, ``Santo-Šani`` -- is printed
    whole by one source and by its one part by another, so the full key never
    meets the other record's.  Each part of a hyphenated word, when both parts
    are names of three letters or more, gives one further key with the word
    replaced by that part; the record is compared in those blocks as well as its
    own, and a pair formed only there is flagged ``name_part`` (see
    :func:`linkkit.linkage._deterministic_pass`).  Added 2026-09-28 at the
    author's request; ``split_hyphenated_names=False`` switches it off.
    """
    if not config.split_hyphenated_names or config.uses_initial_blocking:
        return ()
    out = []
    own = blocking_key(rec, config)
    for field in ("name_full", "surname", "name"):
        value = str(rec.get(field, "") or "")
        if "-" not in value:
            continue
        tokens = value.split()
        for i, token in enumerate(tokens):
            parts = [p for p in token.strip("-").split("-") if p]
            if len(parts) < 2:
                continue
            if any(len(p) < 3 or p.lower() in _NOT_A_NAME_PART for p in parts):
                continue
            for part in parts:
                variant = dict(rec)
                variant[field] = " ".join(tokens[:i] + [part] + tokens[i + 1:])
                key = blocking_key(variant, config)
                if key != own and key not in out:
                    out.append(key)
    return tuple(out)


def alternate_blocking_keys(rec: Dict[str, object], config: LinkConfig) -> Tuple[tuple, ...]:
    """Every further key a record is blocked under: hyphen parts, then deletions."""
    extra = list(hyphen_part_keys(rec, config))
    for key in deletion_keys(rec, config):
        if key not in extra:
            extra.append(key)
    return tuple(extra)
