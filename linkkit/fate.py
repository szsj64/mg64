# -*- coding: utf-8 -*-
"""Reading a source's own statement of what happened to a person.

Every source in this study states a fate, and every one of them states it
differently: the 1964 register writes ``ubijen od ustaša``, the Jasenovac list
writes ``killed (ubijen)``, the communities' register writes ``žrtva`` or
``preživjeli``, the Italian internment files write ``Da nije preživio``, the
Miletić rosters write ``likvidiran``.  Four of the scripts this package
replaces each carried their own set of strings for this, and the sets had come
apart: one of them counted ``žrtva`` as a death and another did not, so two
tables in the same directory disagreed about the same people.

There is now one vocabulary and it is this file.

What the classification is, and what it is not
----------------------------------------------
:func:`classify` reports **what the source says**, in three values:

``"died"``      the source states that the person did not survive
``"survived"``  the source states that they did
``"unknown"``   the source says nothing, or says it does not know

That is all it does.  It never decides which of two disagreeing sources is
right, and it never converts a silence into a death.  ``nepoznato`` is
``"unknown"`` and stays ``"unknown"`` all the way into the published table,
because the difference between a source that says a person died and a source
that says it does not know is exactly the kind of difference this study exists
to measure.

Negation
--------
The Italian files are the reason there is negation handling: their translated
outcome column reads ``Da nije preživio`` -- "yes, did not survive" -- and a
naive search for ``preživ`` reads that as a survival.  A marker preceded
anywhere in the value by one of :data:`NEGATIONS` is not counted.

Two values are deliberately not interpreted at all.  A bare ``da`` or ``ne``
occurs in the internment files as the answer to a different question (whether
the person was deported), and reading it as a fate would manufacture thousands
of statements no source made.
"""

from __future__ import annotations

import unicodedata
from typing import Iterable

DIED = "died"
SURVIVED = "survived"
UNKNOWN = "unknown"

#: Any of these anywhere in the value negates a *survival* marker.  They are
#: not applied to the death markers, and the asymmetry is deliberate rather
#: than an oversight: withdrawing a death on the strength of a negation word
#: elsewhere in a free-text field would be this package deciding that a source
#: did not mean what it wrote, which is the one thing it must never do, whereas
#: withdrawing a *survival* only ever moves a record toward ``UNKNOWN`` or
#: toward the death the source's own words state.  The consequence is that
#: ``nije ubijen`` classifies as ``DIED``; that is a known limitation of a
#: substring vocabulary and is preferred to the alternative.  Its cost has
#: been measured and is currently nil: across all 1,008,399 records of the ten
#: sources, 602 carry a negation and every one of them negates a *survival* --
#: ``da nije preživio``, ``no non sopravvissuta`` -- for which ``DIED`` is the
#: right reading.  Not one negates a death.  One value, ``No Vittima in Italia
#: non sopravvissuto``, carries a negation and a death marker at once, but the
#: ``non`` there governs ``sopravvissuto`` and not ``vittima``, and the record
#: classifies ``DIED`` either way.  ``ne`` is not here as a bare word: see the
#: module docstring.
NEGATIONS = ("nije", "nisu", "non ", "nicht ", " not ")

#: Substrings that state survival.  Matched against the diacritic-folded,
#: lower-cased value, so ``preziv`` covers ``preživio``, ``preživjela``,
#: ``preživeo`` and ``preživjeli`` at once.
#:
#: ``osloboden`` and ``oslobodjen`` are both listed because :func:`fold` maps
#: ``đ`` to ``d`` and not to ``dj``: a source writing ``oslobođen`` folds to
#: the first, one writing the digraph form ``oslobodjen`` folds to the second,
#: and a single spelling here would silently miss one of them.  (It did: the
#: list carried only the digraph form, so ``oslobođen`` -- the spelling a
#: Croatian or Serbian source actually uses -- classified as ``UNKNOWN``.  No
#: record in the ten sources carries either value today, so no published
#: number moved, but the marker was unreachable.)
#:
#: ``sopravviss`` covers the Italian ``sopravvissuto``/``sopravvissuta``.  It is
#: needed even though ``acquire/crossref/pizzuti/translate.py`` renders that
#: column into Croatian, because that table matches a whole cell and the file
#: also prints compound cells -- ``No Non sopravvissuta``, where the ``No``
#: answers the deportation question and the rest states the outcome -- which no
#: key in the table matches, so they reach here as printed.  Four records did,
#: and read as ``UNKNOWN`` while saying, in words, did not survive.
SURVIVED_MARKERS = (
    "preziv", "survived", "liberated", "escaped", "released",
    "osloboden", "oslobodjen", "pobjegao", "pobegao", "otpusten",
    "sopravviss",
)

#: Substrings that state a death.  ``zrtva`` (victim) is here because the
#: communities' register uses it as its death value and nothing else.
#:
#: ``vittima`` and ``morto`` are the Italian file's own words, here for the
#: reason given above ``sopravviss``: they arrive untranslated inside a compound
#: cell.  ``No Vittima in Italia`` (27 records) was already read; ``No Morto in
#: Italia in stato di detenzione`` (2) was not, and read as ``UNKNOWN``.
#: Adding the two Italian markers reclassifies six records in the whole corpus,
#: all of them Pizzuti, all ``UNKNOWN`` to ``DIED``, and touches nothing else --
#: no Croatian, German or Polish value anywhere in the 868,359 contains either
#: substring.
#:
#: The last five markers were added after the whole corpus was swept for values
#: that state a death in words and classified ``UNKNOWN`` here.  It carries only
#: 289 distinct ``(source, field, value)`` combinations in these two fields, so
#: the sweep is exhaustive rather than a sample, and it found 99 such records:
#:
#: * ``objesen`` and ``hanged`` -- 78 Jasenovac-list records printing ``hanged
#:   (objesen)`` or ``hanged (objesena)``.  This is the same trap as
#:   ``osloboden``/``oslobodjen`` above, in the other direction: the list above
#:   carried the ekavian ``obesen`` and not the ijekavian ``objesen`` that a
#:   Croatian source writes, and carried no English form at all, so a record
#:   saying *hanged* twice over read as saying nothing.
#: * ``utopljen`` -- 14 register records, ``utopljen/utopljena od ustaša``,
#:   ``od Nemaca``, ``od Italijana``, ``utopljeno``.  ``utopio``/``utopila``
#:   were already here; the passive participle was not.  It is deliberately
#:   *not* added to :data:`COMBAT_MARKERS`: ``utopio se`` is a death in the
#:   water, ``utopljen od ustaša`` is a killing, and only the reflexive forms
#:   belong in a list of deaths outside custody.
#: * ``samoub`` -- 6 records, ``suicide (samoubojstvo)`` and ``samoubistvo``.
#:   A suicide is a statement that the person did not survive, which is the
#:   only question :func:`classify` answers; it is not a statement about who
#:   caused the death, and this module does not ask that question.
#: * ``morta`` -- 1 Pizzuti record, ``Si Morta in stato di detenzione``, the
#:   feminine of the ``morto`` immediately above and missed with it.
#:
#: All 99 move ``UNKNOWN`` to ``DIED`` and nothing else moves: sweeping the
#: 868,359 records for every occurrence of the five substrings returns exactly
#: these 99 and no other value, so none of them can have promoted a record that
#: was already classified.
#: ``str. u jasen`` is the one *abbreviation* in the list, and it is here rather
#: than expanded at the point of reading because expanding it would be a guess
#: with consequences.  Volume III's Prilog 16, a village SUBNOR's list of the
#: victims of fascist terror from Adasevci, prints ``str.`` and ``u Jasen.`` in
#: two columns of its first row and dittoes both down the page.  ``str.`` is
#: either *streljan* or *stradao*; the page does not say which, and the two are
#: not interchangeable here, because ``strada`` is in :data:`COMBAT_MARKERS` and
#: ``strelja`` is not -- so guessing *stradao* would file forty-eight deaths in
#: a camp as deaths in the field, which is a difference
#: :mod:`analysis.combat_deaths` exists to measure.  Matching the printed
#: abbreviation itself decides only what both expansions agree on, that the
#: person did not survive, and leaves the rest unasserted: the value stored in
#: ``fate`` is the text as printed, so a reader can see the abbreviation and
#: judge it.
#:
#: It cannot promote anything that was already classified.  Sweeping the
#: ``fate`` of all 1,008,399 records of the ten sources for the folded substring
#: returns **47**, every one of them Miletić: the phrase reaches a ``fate``
#: field only by the route :func:`linkkit.listparse` opens for it, and no
#: record of any other source anywhere in the corpus holds it.
DEATH_MARKERS = (
    "ubij", "poginu", "strelja", "strijelja", "umro", "umrla", "umrl",
    "strada", "obesen", "objesen", "hanged", "likvidiran", "zrtva",
    "vittima", "morto", "morta",
    "killed", "shot", "died", "perished",
    "smrznu", "utopio", "utopila", "utopljen", "samoub",
    "podlegao", "zaklan", "spaljen", "otrovan",
    "str. u jasen",
)

#: Values that state a death but are too short to be looked for as substrings.
#: Matched against the whole folded, stripped value and never inside one.
#:
#: There is one, and it is the abbreviation ``u.`` for *umro*.  Volume I's Br.
#: 48 -- the Jewish community of Osijek's list of its members deported in 1941
#: -- prints the death of each man as an annotation set after or under his name,
#: and it writes that annotation out in full for the first entry of a block and
#: abbreviates it for the rest, so the same column of the same page reads
#: ``Gross Marko umro 8. IX 41``, ``Abeles Josip u. 12. IX 41``, ``Gerber Pavao
#: u. 14. IX 41``.  :mod:`linkkit.listparse` recognizes the annotation, takes
#: the death word as the fate and the date beside it as ``fate_date``, and
#: stores the word as printed with its abbreviating period removed, so the field
#: arrives here holding a single letter.  ``umro`` is in :data:`DEATH_MARKERS`
#: and ``u`` is not, so the record carried a death date and a fate of
#: ``UNKNOWN``: the parser had read the death and the classifier reported that
#: the source said nothing.
#:
#: The abbreviation is matched **as printed**, for the reason given for ``str.
#: u jasen`` above: the field keeps the text the page carries, so a reader can
#: see that it is an abbreviation and judge the expansion, rather than finding
#: an ``umro`` this package wrote.  Unlike ``str.``, this one has only one
#: expansion, and the page supplies it three lines earlier.
#:
#: It has to be an exact test on the whole value and can never be a substring.
#: ``u`` is the Croatian preposition *in*, and it stands inside a large share of
#: the fate strings in every Croatian source here -- ``ubijen u logoru``,
#: ``umro u Jasenovcu``, ``streljan u Gradiški`` -- so a substring rule would
#: report a death for anything containing the letter between two spaces, and for
#: a good deal else besides.
#:
#: The exact rule cannot promote anything but the intended records: sweeping the
#: ``fate`` and ``circumstances`` of all 1,008,399 records of the ten sources for
#: a folded value equal to ``u`` returns exactly **69**, all of them Miletić,
#: 68 in Br. 48 and 1 in Br. 81, and no record of any other source anywhere in
#: the corpus holds it.  Every other fate value shorter than five characters is
#: already read correctly: ``umro`` (19,964 across four sources), ``umrl``,
#: and the Italian files' bare ``da``/``ne``, which the module docstring
#: explains are deliberately not interpreted.
#:
#: ``u`` is not in :data:`COMBAT_MARKERS` and does not belong there.  Br. 48 is
#: a list of deportees dying in a camp, and the annotations that carry a place
#: at all name the brickworks -- ``u. 18. XI 41. cigl.`` -- so these are deaths
#: in custody.
DEATH_VALUES = ("u",)

#: Values that state a *disappearance*, not a death.  They are deliberately in
#: neither list above, so :func:`classify` returns ``UNKNOWN`` for them.  A
#: source that wrote ``nestao`` recorded that it did not know, and the whole
#: discipline of this package is that such a record is not quietly promoted to
#: a death somewhere between the source and the table.  They are named here
#: only so that the choice is visible and can be argued with.
MISSING_MARKERS = ("nestao", "nestala", "nestalo", "missing", "disappeared")

#: Fates that are a *combat* death rather than a death in custody.  Used by
#: ``analysis.combat_deaths``, which asks a question that is orthogonal to
#: place: where one source records a person as having fallen in action, and
#: another records the same person as having died in the camp, the two
#: statements are about different kinds of event and not only about different
#: locations.  The list is the manner-of-death vocabulary the 1964 register
#: uses for deaths outside custody.
COMBAT_MARKERS = (
    "poginu", "strada", "podlegao ranama", "podlegla ranama", "podlegao",
    "smrznu", "utopio", "utopila",
)


def fold(value: object) -> str:
    """Lower-case and strip diacritics, so one marker covers every spelling."""
    text = str(value or "").lower()
    # the stroke letters do not decompose under NFKD and must be mapped
    text = text.replace("đ", "d").replace("ð", "d")
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def _contains(text: str, markers: Iterable[str]) -> bool:
    return any(marker in text for marker in markers)


def is_negated(text: str) -> bool:
    """True when the value carries an explicit negation. See the docstring."""
    return _contains(text, NEGATIONS)


def classify(value: object, abbreviations: bool = True) -> str:
    """What the source says happened: :data:`DIED`, :data:`SURVIVED` or :data:`UNKNOWN`.

    Survival is checked first and then withdrawn if the value is negated, which
    is the order that reads ``Da nije preživio`` correctly; a negated survival
    marker falls through to the death markers, and ``nije preživio`` is a
    statement of death, so it lands there.

    :data:`DEATH_VALUES` is consulted alongside :data:`DEATH_MARKERS` and, being
    a test on the whole value rather than on a substring of it, is written out
    here rather than folded into :func:`_contains`.

    ``abbreviations=False`` withholds that list, and a caller that is asking
    about a cell whose *field* is still in doubt must pass it.  A one-letter
    abbreviation is legible only where the field is known to hold a fate: in
    Br. 48 it is, and in volume II's Br. 356 the same letter is a unit label.
    That list numbers its work groups ``I.``, ``VI.``, ``IX.b.``, ``E.``, and
    eight of its rows print a ``U-`` among them -- most likely the scan's
    reading of the ``II.`` and ``HI.`` that stand in the same column a line
    away, and in no reading a death, since the document states its deaths in
    words and in parentheses (``(Likvidiran 5.XI.44.)``, ``(Obješen
    21.IX.1944.)``) further to the right.  :mod:`linkkit.listparse` reads the
    remainder of that column through this function, and without the switch
    those eight rows would be issued a death the page does not state.
    """
    text = fold(value).strip()
    if not text:
        return UNKNOWN
    if _contains(text, SURVIVED_MARKERS) and not is_negated(text):
        return SURVIVED
    if (abbreviations and text in DEATH_VALUES) or _contains(text, DEATH_MARKERS):
        return DIED
    if _contains(text, SURVIVED_MARKERS):
        # a negated survival marker with no death word of its own
        return DIED
    return UNKNOWN


def is_combat(value: object) -> bool:
    """True when the value names a death in action rather than in custody."""
    return _contains(fold(value), COMBAT_MARKERS)


def opens_with_death(value: object) -> bool:
    """True when the value *begins* with a statement that the person died.

    Stricter than ``classify(value) == DIED`` on purpose, and the difference is
    the whole point of having it.  :func:`classify` answers a question about a
    value already known to be a fate; this answers a question about a cell whose
    field is in doubt, and there the position of the death word is evidence.  A
    cell that opens with one is a fate; a cell that opens with something else
    and runs into one is a cell holding two things.

    Both exist in this material.  Prilog 16 prints ``str. u Jasen.`` in a column
    with no caption, and the cell is a fate entire.  Prilog 2 prints
    ``trg- \u201e Umro u Splitu``, where a shortened *trgovac* and a repeat mark
    stand before the death: refiling that cell as a fate would record the death
    correctly and destroy a trade that the page does state.  Requiring the
    marker at the front keeps the first and declines the second, and it does so
    on where the words sit rather than on which document they sit in, so a
    re-scan cannot change the answer.

    Leading punctuation and space are skipped before the test, because a cell
    may open with the debris of a rule or a repeat mark the scan half-read, and
    that is not the page saying the fate came second.

    :data:`DEATH_VALUES` is deliberately not consulted here.  This function
    decides whether a cell whose *field* is in doubt should be refiled as a
    fate, and a cell reading only ``u`` is as likely to be the preposition, or
    the tail of a word the scan cut, as it is to be *umro*: the abbreviation is
    legible in Br. 48 because the annotation it opens carries a date and stands
    where the page sets its deaths, which is what :mod:`linkkit.listparse` reads
    and this function does not see.
    """
    text = fold(value).lstrip(" \t.,;:-\u2013\u2014\u201e\u201c\u201d\u00bb\u00ab")
    if not text:
        return False
    if _contains(text, SURVIVED_MARKERS) and not is_negated(text):
        return False
    return any(text.startswith(marker) for marker in DEATH_MARKERS)


def record_fate(rec: dict) -> str:
    """The fate a canonical record states, read from both fields that carry it.

    Sources split this differently, and some of them split it in a way their
    own column headings disguise -- see the table in :mod:`sources.jms`.  The
    loaders resolve that: by the time a record reaches here, ``fate`` holds the
    manner of death (``ubijen``, ``poginuo``, ``umro``) and ``circumstances``
    holds the setting (``u logoru``, ``in the massacre during raids on
    villages``).  Both are read, because a source may state the manner, the
    setting, or only one of them, and a definite statement in either is taken
    over silence in the other; where the two are definite and disagree,
    ``fate`` wins, because it is the field that answers the question directly.
    """
    primary = classify(rec.get("fate"))
    if primary != UNKNOWN:
        return primary
    return classify(rec.get("circumstances"))
