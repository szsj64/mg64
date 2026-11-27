# -*- coding: utf-8 -*-
"""A father's name printed in the genitive, put back into the nominative.

Many post-war rosters and memorial books print a person as *surname, father's
name in the genitive, given name* -- ``BABIĆ Petra Marko`` is "Marko, son of
Petar".  The two principal lists print the father in the nominative, so a
genitive ``Petra`` never agrees with ``Petar`` and a roster record that states
its father can only pair with a record that states none.  This module is the
conversion, for the sources whose printed case is genitive; the printed form
is always kept beside the converted one, never overwritten.

Where it comes from
-------------------
It is a port, not a new design.  The predecessor project
(``various/znaci_sources``) parsed each znaci.org roster with its own
``parse.py``, and nineteen of those carried a ``genitive_to_nominative``, each
tuned on its own book: the ending rules (``Petra`` -> ``Petar`` with the
fleeting *a*, ``Marka`` -> ``Marko`` after a consonant cluster, ``Nikole`` ->
``Nikola``, ``Vasilija`` -> ``Vasilije``) and three lists of names the rules
would get wrong.  The rules are those of the most developed variants; the
three lists are the UNION of all nineteen, taken mechanically from their
source (2026-09-28).  The predecessor's parsed OUTPUT is not used here and
never enters a build; it is the evidence this module is measured against
(:mod:`tests.test_patronymic`).

What it does not do
-------------------
It does not guess the sex of the father, which is always a man, and it does
not rewrite a name that is already nominative: a name in
:data:`NOMINATIVE_E` (``Mile``, ``Rade``, ``Ante``, ``Đorđe``) or
:data:`NOMINATIVE_A` (``Ilija``, ``Nikola``, ``Mustafa``) is returned as it
stands, because books print some fathers in the nominative whatever their own
convention.  Cyrillic is transliterated first.
"""

from __future__ import annotations

import re
from typing import FrozenSet

from linkkit import namenorm

_VOWELS = frozenset("aeiouàèìòù")

#: Names ending in -e that are already nominative.
NOMINATIVE_E: FrozenSet[str] = frozenset({
    # added 2026-09-28: nominatives in -e the lists print less often than a
    # sibling form, which the arbiter would otherwise prefer
    'đurđe', 'đurđije', 'ignjatije',
    'aksentije', 'andre', 'anibale', 'ante', 'arsenije', 'atanasije', 'bare',
    'blagoje', 'borivoje', 'bude', 'dane', 'dimitrije', 'dobrivoje',
    'dragoje', 'duje', 'dušan', 'frane', 'georgije', 'giuseppe', 'gligorije',
    'imre', 'jandre', 'janićije', 'jere', 'jeremije', 'jovo', 'jure', 'kleme',
    'krste', 'ljuboje', 'lovre', 'mane', 'mate', 'matije', 'mile',
    'milentije', 'milivoje', 'miljko', 'miloje', 'miroje', 'mojsije',
    'nikodije', 'novakle', 'pane', 'pavle', 'prokopije', 'rade', 'radivoje',
    'radoje', 'spasoje', 'sredoje', 'stanoje', 'stipe', 'stojče', 'stole',
    'tale', 'tanasije', 'tode', 'todorije', 'vasilije', 'vaske', 'vaskrsije',
    'vaso', 'vice', 'vidoje', 'vukale', 'vukoje', 'đoko', 'đorđe', 'đorđije',
    'šime',
})

#: Names ending in -a that are already nominative.
NOMINATIVE_A: FrozenSet[str] = frozenset({
    'abdula', 'aga', 'aleksa', 'alija', 'andrea', 'andrija', 'avdija',
    'batista', 'battista', 'bega', 'boja', 'djura', 'dragija', 'edija',
    'elia', 'erna', 'fella', 'giobattista', 'giovanbattista', 'huseina',
    'ilija', 'isa', 'ivica', 'jeremija', 'joka', 'joksa', 'jova', 'joža',
    'julija', 'kadrija', 'kojadin', 'kosa', 'kosta', 'košta', 'kuzma', 'laza',
    'luca', 'luka', 'mališa', 'marija', 'matija', 'mika', 'mileta', 'milica',
    'mića', 'musa', 'mustafa', 'nicola', 'nikola', 'ostoja', 'paja', 'paša',
    'pera', 'radeta', 'radoica', 'radojica', 'rama', 'sava', 'sekula',
    'stana', 'steva', 'tasa', 'vasa', 'đoka', 'đua', 'đuka', 'đura', 'žiga',
    'života',
})

#: Stems whose nominative ends in -o: the genitive ``Mila`` is ``Milo``, not
#: ``Mil``; ``Save`` is ``Savo``.
O_STEMS: FrozenSet[str] = frozenset({
    'abram', 'andr', 'ank', 'ant', 'ars', 'august', 'avd', 'baj', 'bariš',
    'bartul', 'baš', 'blaž', 'boj', 'bor', 'boz', 'boš', 'bošk', 'bož',
    'bran', 'branisl', 'brank', 'can', 'cvij', 'dak', 'danil', 'dik',
    'dobril', 'dom', 'drag', 'duj', 'duk', 'dur', 'duš', 'fic', 'franc',
    'franj', 'gaj', 'gavr', 'gavril', 'glig', 'gliš', 'gojk', 'goš', 'grg',
    'gruj', 'hajr', 'has', 'hus', 'ibr', 'is', 'iv', 'jak', 'jan', 'jank',
    'jeft', 'jevt', 'jok', 'jol', 'jos', 'jov', 'joz', 'još', 'jur', 'kaj',
    'kik', 'kić', 'koj', 'kost', 'kres', 'krst', 'laz', 'lek', 'ljak', 'ljub',
    'ljubomir', 'mak', 'maks', 'maksimilijan', 'marin', 'mark', 'mart', 'mat',
    'maš', 'meh', 'mic', 'mih', 'mihail', 'mihajil', 'mihajl', 'mij',
    'mijail', 'mikail', 'mil', 'milad', 'milan', 'milank', 'milenk',
    'milisav', 'milivoj', 'milos', 'milov', 'milovan', 'milut', 'milош',
    'miodrag', 'mir', 'mirk', 'mić', 'mič', 'miš', 'mom', 'momčil', 'moš',
    'muh', 'muj', 'ned', 'neš', 'nik', 'novak', 'obrad', 'paj', 'pant', 'pav',
    'pej', 'pejč', 'per', 'prok', 'rad', 'radenk', 'radojl', 'radosl',
    'radoslav', 'radul', 'rafail', 'raj', 'rajk', 'rak', 'ram', 'rank',
    'ratk', 'rist', 'rok', 'samuil', 'sant', 'sav', 'sejd', 'sim', 'slav',
    'slavk', 'smaj', 'spas', 'spir', 'srećk', 'stan', 'stank', 'stanojl',
    'stev', 'stip', 'stoj', 'stojk', 'sulj', 'svet', 'ted', 'teš', 'tod',
    'todor', 'tom', 'trip', 'triv', 'tur', 'vaj', 'van', 'vas', 'vek', 'velj',
    'veljk', 'vid', 'vink', 'vlad', 'vlas', 'voj', 'vuj', 'vuk', 'vuč', 'vид',
    'zak', 'zdravk', 'zek', 'ður', 'ćir', 'čed', 'đok', 'đur', 'šaj', 'šak',
    'špir', 'šut', 'šćep', 'živk', 'žuj',
})


#: The printed form's advantage over the other candidates: it is converted only
#: when the best candidate is attested more than this many times as often.  At
#: 3, Maksa (68) gives way to Makso (213) and Matija (2,123) stays Matija
#: against Matije (12); measured 2026-09-28 on the two principal lists.
PRINTED_ADVANTAGE = 3
#: The same for a printed form the predecessor's reviewed lists record as a
#: nominative: Đurđe (223) stays Đurđe against Đurađ (1,574), Matije (12)
#: still gives way to Matija (2,123).
PRINTED_ADVANTAGE_REVIEWED = 10


def _case_like(model: str, text: str) -> str:
    return text.upper() if model.isupper() and len(model) > 1 else text


def to_nominative(printed: str, attested=None, reviewed=None) -> str:
    """The nominative of a father's name printed in the genitive.

    Only the LAST word is declined (``Petra Pavla`` is one man's two names only
    in a pathological row; a patronymic of that shape is always ``pok. Ivana``
    or a single word).  A leading ``pok.`` (*pokojni*, the late) is dropped.

    ``attested`` is a mapping from a folded name (:func:`fold`) to how often
    the two principal lists, which print fathers in the nominative, print it.
    With it, the rules propose and the lists dispose: every candidate the
    endings allow is scored by that count and the best-attested wins, so a
    genitive ``Save`` becomes whichever of ``Savo`` and ``Sava`` the lists
    actually use, and a name the book already printed in the nominative stays
    as printed because it is itself the best-attested candidate.  Without it,
    the rule's own answer is returned.

    ``reviewed`` is a source's own hand-reviewed genitive-to-nominative table,
    lower-cased printed forms to nominatives, consulted before anything else.  It exists for
    Romano (2026-09-28): made one converter with the rest, its book lost the
    readings its own table had right -- ``Ota`` is Oto, ``Julija`` Julije,
    ``Lea`` Leo -- because the principal lists, which print a few genitives as
    fathers, attest the printed forms.  The table is the book's, and is not
    applied to other sources: ``Sime`` is Sima among Romano's names and Simo
    among the rosters'.
    """
    text = (printed or "").strip()
    if not text:
        return text
    if any("\u0400" <= ch <= "\u04ff" for ch in text):
        text = namenorm.transliterate(text)
    text = re.sub(r"^(?:pok\.|pokojnog|pokojnoga)\s+", "", text, flags=re.I)
    words = text.split()
    if not words:
        return text
    last = words[-1]
    # Matched on the name as printed, lower-cased -- NOT folded: folding merges
    # entries the table keeps apart (``moše`` -> Mošo, ``mose`` -> Mosa).
    if reviewed and last.lower() in reviewed:
        nominative = reviewed[last.lower()]
        if last.isupper():
            nominative = nominative.upper()
        elif last[:1].isupper():
            nominative = nominative[:1].upper() + nominative[1:]
        words[-1] = nominative
        return " ".join(words)
    ruled = _one(last)
    if attested:
        cands = _candidates(last) + [ruled]
        # "Pavia" is the OCR's reading of "Pavla" (143 rows in the rosters):
        # offered only when the printed form is attested nowhere
        if last.lower().endswith("ia") and not attested.get(fold(last), 0):
            cands += _candidates(last[:-2] + ("LA" if last.isupper() else "la"))
        scored = {fold(c): (attested.get(fold(c), 0), c) for c in cands}
        printed_n = attested.get(fold(last), 0)
        # The predecessor's reviewed lists are evidence that the printed form
        # is already a nominative, not a veto: "matije" stands on one of them
        # although it is the genitive of Matija.
        reviewed = last.lower() in NOMINATIVE_E or last.lower() in NOMINATIVE_A
        advantage = PRINTED_ADVANTAGE_REVIEWED if reviewed else PRINTED_ADVANTAGE
        best_n, best = max(scored.values(), key=lambda v: v[0])
        if best_n == 0:
            pass                                   # nothing attested: the rule
        elif printed_n and printed_n * advantage >= best_n:
            ruled = last
        else:
            ruled = best
    words[-1] = ruled
    return " ".join(words)


def fold(name: str) -> str:
    """The key :data:`attested` is indexed by: case, diacritics and script
    folded and nothing else.  Not :func:`linkkit.namenorm.prepare_name`, whose
    letter simplifications fold the genitive ``Milije`` onto the unrelated
    nominative ``Mile``: a candidate must be attested as itself."""
    return namenorm.fold_diacritics(namenorm.transliterate(name).lower()).strip(" .")


def _candidates(gen: str):
    """Every nominative the endings allow, the printed form included.

    Each reading is offered only where the ending admits it: the -e nominative
    of an -a genitive only after *j*, *đ* or a consonant and *l* (``Blagoja`` -> ``Blagoje``,
    ``Đorđa`` -> ``Đorđe``, ``Pavla`` -> ``Pavle``), since ``Mila`` is never the genitive of ``Mile``;
    the fleeting *a* only after a consonant cluster (``Petra`` -> ``Petar``,
    not ``Marina`` -> ``Marian``).
    """
    g = gen.lower() if gen.isupper() else gen
    out = [gen]

    def add(s):
        if len(s) >= 2:
            out.append(s.upper() if gen.isupper() else s)

    def fleeting(base):
        b = base.lower()
        if len(b) >= 3 and b[-1] not in _VOWELS and b[-2] not in _VOWELS:
            add(base[:-1] + "a" + base[-1])

    low = g.lower()
    if low.endswith("a") and len(g) > 3:
        base = g[:-1]
        add(base); add(base + "o")
        b = base.lower()
        if b[-1:] in ("j", "đ") or (b[-1:] == "l" and len(b) >= 2 and b[-2] not in _VOWELS):
            add(base + "e")              # Blagoja, Đorđa, Pavla -> -e; not Mila
        fleeting(base)
    if low.endswith("e") and len(g) >= 3:
        base = g[:-1]
        add(base + "a"); add(base + "o")
        fleeting(base)
    for suffix in ("ov", "ev", "in"):
        if low.endswith(suffix) and len(g) > len(suffix) + 2:
            base = g[:-len(suffix)]
            add(base); add(base + "o"); add(base + "a")
            if suffix == "in" or base.lower()[-1:] in ("j", "l"):
                add(base + "e")          # Antin <- Ante, Blagojev <- Blagoje
            fleeting(base)
    # the -lj- inserted after a labial: Jakovljev <- Jakov, Stepanov is plain
    if low.endswith("ljev") and len(g) > 6 and low[-5:-4] in ("b", "p", "m", "v"):
        add(g[:-4])
    return out


def lexicon(records) -> dict:
    """``attested`` for :func:`to_nominative`, from records whose fathers are
    printed in the nominative -- the two principal lists."""
    from collections import Counter
    counts = Counter()
    for rec in records:
        value = str(rec.get("father_name", "") or "").strip()
        if value and len(value) > 2:
            counts[fold(value.split()[-1])] += 1
    return dict(counts)


def _one(gen: str) -> str:
    if len(gen) <= 2 or (gen.endswith(".") and len(gen) <= 3):
        return gen
    lower = gen.lower()
    upper = gen.isupper()
    g = gen.lower() if upper else gen

    def out(s: str) -> str:
        return s.upper() if upper else s

    if lower.endswith("ija") and len(gen) > 4:
        if lower[:-1] + "e" in NOMINATIVE_E or lower not in NOMINATIVE_A:
            return out(g[:-1] + "e")

    if lower.endswith("a") and len(gen) > 3:
        if lower in NOMINATIVE_A:
            return gen
        base = g[:-1]
        bl = base.lower()
        if bl + "e" in NOMINATIVE_E and bl[-1:] in ("j", "đ"):
            return out(base + "e")
        if bl in O_STEMS:
            return out(base + "o")
        if len(base) >= 2 and bl[-1] not in _VOWELS and bl[-2] not in _VOWELS:
            last, penult = bl[-1], bl[-2]
            if last in ("k", "l"):
                return out(base + "o")
            if last == "r" and penult in ("t", "d"):
                return out(base[:-1] + "a" + base[-1])
            if last == "j" and penult == "r":
                return out(base[:-1] + "a" + base[-1])
            if last == "đ":
                return out(base + "e")
            return out(base)
        if len(base) >= 2 and bl[-1] == "j" and bl[-2] in ("o", "i"):
            return out(base + "e")
        return out(base)

    if lower.endswith("e") and len(gen) > 3:
        if lower in NOMINATIVE_E:
            return gen
        if lower.endswith(("ppe", "ese", "ele")):
            return gen
        base = g[:-1]
        bl = base.lower()
        if bl in O_STEMS:
            return out(base + "o")
        if len(base) >= 2 and bl[-1] not in _VOWELS and bl[-2] not in _VOWELS:
            last, penult = bl[-1], bl[-2]
            if last in ("k", "l"):
                return out(base + "o")
            if last == "r" and penult in ("t", "d"):
                return out(base[:-1] + "a" + base[-1])
            if last == "đ":
                return out(base + "e")
        return out(base + "a")

    return gen
