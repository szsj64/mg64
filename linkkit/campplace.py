#!/usr/bin/env python3
"""Single shared classifier for "is this death place at the Jasenovac
sites (Jasenovac, Stara Gradiška, and the sites counted with them)?".

Every script that needs the test imports it from here instead of keeping its
own keyword tuple: :mod:`analysis.aggregate` -- and through it
:mod:`analysis.sensitivity`, :mod:`analysis.combat_deaths`,
:mod:`analysis.match_provenance` and :mod:`analysis.adjudicate` --
:mod:`analysis.verifiability`, :mod:`analysis.triangulate` and
:mod:`export.casebook`.  The copy-per-file arrangement that preceded this
required the same fix to be applied four times (the "logor Star Gradišak" OCR
metathesis) and left a latent mirror-image bug: the bare substring "gradiska"
also matches the real non-camp towns Nova Gradiška and Bosanska Gradiška.

Rules implemented here:

* the Jasenovac family ("jasenovac" and its oblique cases, in which the
  fugitive 'a' of the nominative drops out: "jasenovca", "jasenovcu",
  "jasenovcem") counts as the Jasenovac sites.
* the Gradiška family ("gradiska"/"gradiška", the vowel slip
  "grediska"/"grediška" and the OCR metatheses "gradišak"/"gradisak", with
  arbitrary inflectional endings) counts as the Jasenovac sites ONLY when it says
  **Stara**: "Stara", "Star", "Staroj", "Stare", "St.", "S." immediately
  before it, or "Staragradiška" written as one word.  A bare "Gradiška" is NOT
  the camp -- Bosanska Gradiška is officially called just "Gradiška", and Nova
  Gradiška is called that too -- and neither is "Kod gradiške", "Mala",
  "Velika" or "Donja Gradiška", nor anything naming another town.  (Until
  2026-09-27 any Gradiška not preceded by "Nova" or "Bosanska" was read as
  the camp, which swept in "Gradiška bosans", "Srbac,gradiška", "Noava
  gradiška" and 73 bare forms: 110 register records, 16 principal pairs.
  Decided by the author, 2026-09-27.)
* a closed list of misspellings of either camp that neither family reaches
  ("Jasnovac", "Stara gardiška"), matched as whole words and never by edit
  distance; see ``_JAS_MISSPELT`` and ``_STARA_MISSPELT``.
* "Gradište" and other gradi- place names never matched and still do not.
* the outlying Jasenovac sites -- Mlaka, Jablanac, Krapje,
  Ustica, Gradina, Dubica and the rest -- also count as the Jasenovac sites.  They
  were parts of it, and a source naming one of them is not naming a place
  outside it.  WHICH sites count among the Jasenovac sites is an open question on which
  compilers differ, and this study does not settle it: it adopts one fixed,
  fairly broad list as a free choice -- by default the sites tabulated
  in L64, an early and not yet public version of the 1964 register, whose list
  of place names is the only thing taken from it -- and keeps that list in the
  data file ``camp_places.txt`` beside this module, where it can be edited.
  Because those names are shared with unrelated villages -- and one of them,
  Dubica, with a sizeable town -- they are matched as whole folded strings
  against that closed list and never by prefix; see
  :func:`names_a_complex_locality`.

The narrow reading -- the two camps only -- remains available as
:func:`names_the_two_camps`, and the analyses report the figure it produces
beside the figure they use.  The boundary is a choice, and a study whose subject
is how often two sources disagree cannot leave the rule that defines
disagreement unstated.

The classifier above answers "is this place at the Jasenovac sites?".  A separate
question is "do these two places agree?", and the module answers it at two
levels, both reported side by side wherever it is asked:

* :func:`places_compatible` -- the LOCALITY reading.  Generous about spelling,
  declension and granularity, but it keeps the individual sites apart, so
  Jasenovac against Stara Gradiska is a disagreement.
* :func:`places_agree_for_the_camp_system` -- the JASENOVAC-SITES reading.  Two
  sources naming two different Jasenovac sites are not in conflict
  about whether the death was a death at the Jasenovac sites, and this is the reading
  the headline figures use.  It falls back on the first, so it can only ever
  turn a disagreement into an agreement, never the reverse.

Neither says which locality is right.  That is not a question this project
answers about any individual.

The cases above, and the worked examples in the two functions below, are the
specification.  They are now also executable: ``tests/test_places.py`` asserts
each of them, including the mistakes recorded here in both directions -- the
inflected "Kod jasenovca" that was being counted as a place outside the Jasenovac
sites, the abbreviated "N.gradiška" that was being counted as the camp -- so a
change is checked against them by running

    cd code && python3 -m unittest discover -s tests -t .

rather than by hand.  A failure there means either this rule has changed or
this docstring has become untrue, and the second is the one that would
otherwise survive review.  The tests sit outside the code digest, so they can
be added to or corrected without touching a published figure.
"""

import functools
import os
import re

from . import unknown

# Diacritic folding for the letters that occur in the corpus place strings.
_DIA = str.maketrans({
    "č": "c", "ć": "c", "đ": "d", "š": "s", "ž": "z",
    "Č": "c", "Ć": "c", "Đ": "d", "Š": "s", "Ž": "z",
})

# Jasenovac-family occurrence.  A bare substring test for "jasenovac" -- which
# is what this module did until review 5 -- is wrong, because South-Slavic case
# inflection deletes the fugitive 'a' of the nominative ending -ac: the camp is
# "Jasenovac" but one dies *u Jasenovcu*, *kod Jasenovca*, *pod Jasenovcem*.
# The register's canvassers wrote exactly those forms, and 40 pairs printed
# "Gradina kod jasenovca" or "Kod jasenovca" were being counted as places
# OUTSIDE the Jasenovac sites while saying, in words, at Jasenovac.  That error ran
# in the direction of overstating how often the two sources disagree, which is
# the worst direction for this study's headline number to be wrong in.
#
# The endings are enumerated rather than left open, because "jasenov" is also
# the stem of several unrelated settlements and a loose \w* sweeps them in.
# These are every "jasenov..." token that occurs in the register, with the
# number of records each appears in:
#
#   camp     jasenovac 64571, jasenovca 509, jasenovcu 1, jasenovacu 1,
#            jasenovc 1 (truncated), jasenovavc 1 (metathesis),
#            jasenovacki 1 (the adjective, as in "jasenovacki logor")
#   not      jasenovo 62, jasenovik 10, jasenovi 9, jasenovcani 9 (a village
#            in Bosnia), jasenova 7, jasenovica 3, jasenovaca 1 (Jasenovaca,
#            near Djakovo), jasenovacani 1, jasenov 3 (too truncated to tell)
#
# A form that is not listed stays on the "elsewhere" side.  That is the safe
# direction: an unlisted camp spelling would overstate the disagreement between
# the two sources, whereas an over-eager pattern would quietly erase one.
_JAS = re.compile(r"jasenov(?:c|ac|ca|cu|cem|acu|avc|acki\w*)\b")

# Misspellings of the two camps that do not begin with the stems above, and so
# were never enumerated there.  Found 2026-09-26 by sweeping every source's
# death places for camp-like strings read as "elsewhere"; seven of them sat in
# differing pairs of the principal linkage, counted as a place outside the Jasenovac
# sites while naming the camp.  A CLOSED list of whole words, exactly like the
# spelling variants in ``camp_places.txt`` -- no edit distance, because
# "Jasenovčani", "Jasenovica" and "Jesenovec" are real villages one or two
# letters away.  "Jesenovac" (1 record) is left out for the same reason: it
# cannot be told from a village name.  Counts are records, register unless
# marked:
#
#   jasnovac 1, jasanovac 1, jasenbovac 1, jasenvac 1, jasenpvac 1,
#   jasenivac 1, jasennovac 1, jasneovac 1 (CENDO), jasenenovac 1 (CENDO)
_JAS_MISSPELT = re.compile(
    r"\b(?:jasnovac|jasanovac|jasenbovac|jasenvac|jasenpvac|jasenivac"
    r"|jasennovac|jasneovac|jasenenovac|jaenovac"
    # Tulekovic's own misprint "Jaseovac" (entry 265, 2026-09-28)
    r"|jaseovac)\b")

# "Stara" followed by a mangled "Gradiška" the Gradiška pattern below cannot
# see.  Anchored on "stara" so that "Nova gardiška" stays Nova Gradiška:
#
#   stara gardiška 9, stara grdiška 2, stara gbradiška 1, stara gtradiška 1,
#   stara gadiška 1, stara gradišika 1
_STARA_MISSPELT = re.compile(
    r"\bstar\w*\s+(?:gardis|grdis|gbradis|gtradis|gadis|gradisik)\w*")

# Gradiška-family occurrence: "gradisk...", the vowel slip "gredisk..." (the
# register has "Stara grediška") or the OCR metathesis "gradisak...".
_GRAD = re.compile(r"gr[ae]dis(?:k|ak)\w*")

# The camp's own name: a Gradiška-family word that SAYS Stara -- "Stara",
# "Star" (the metathesis "logor Star Gradišak"), "Staroj"/"Stare" (inflected),
# "St."/"S." (abbreviated), or "Staragradiška" run together.  Only these are the
# camp; every other Gradiška stays elsewhere, the direction that never hides a
# disagreement (see the module docstring).  Nova and Bosanska Gradiška, and
# their abbreviations below, therefore fall outside without a rule of their
# own.  The two tuples below serve :func:`names_a_camp_in_a_camp_document`.
_STARA_GRAD = re.compile(
    r"(?:^|[^a-z])(?:star[a-z]*|st|s)\.?[\s\-]*gr[ae]dis(?:k|ak)"
    r"|(?:^|[^a-z])star[ao]gr[ae]dis(?:k|ak)")

# Preceding words that mark a DIFFERENT town than Stara Gradiška.  Matching on
# the word prefix covers all case inflections (nova/novoj/nove...,
# bosanska/bosanskoj/bosanske...) and the abbreviation "bos.".
_NOT_CAMP_PREFIXES = ("nov", "bos")

# The same two towns written with the initial alone, which is how the register
# most often abbreviates them: "N.gradiška", "B. gradiška", "Kod n.gradiške".
# These cannot go in the tuple above, because a prefix test on a single letter
# would also discard "Nova"'s unrelated neighbors in the field -- any word
# beginning with n or b, "blizu gradiške" among them.  They are therefore
# matched as the whole preceding token, after the same punctuation strip.
#
# This was a real hole and it ran in the direction that flatters the study.
# Of the 657,101 register records, 86 name Nova or Bosanska Gradiška in an
# abbreviated form (N.gradiška 51, B.gradiška 13, N. gradiška 12, B. gradiška
# 4, N gradiška 2, and four longer phrases), and every one of them was being
# read as the Stara Gradiška camp.  Six of them are inside a published pair,
# and correcting them moves the headline disagreement rate from 4.16% to
# 4.17% -- that is, it makes the two sources disagree slightly more often than
# the paper would otherwise have reported.
_NOT_CAMP_INITIALS = ("n", "b")


def _fold(text):
    return (text or "").lower().translate(_DIA)


def names_the_two_camps(place):
    """True if the place names Jasenovac or Stara Gradiska themselves.

    The narrow reading of "the Jasenovac sites".  Kept as its own function because
    every analysis reports the figures it produces alongside the figures from
    the wider reading, so that the effect of the boundary is visible.
    """
    p = _fold(place)
    if _JAS.search(p) or _JAS_MISSPELT.search(p) or _STARA_MISSPELT.search(p):
        return True
    return bool(_STARA_GRAD.search(p))


def names_a_camp_in_a_camp_document(text):
    """True if ``text`` names one of the camps, read as a camp document reads.

    For the roster parser (:mod:`linkkit.tables`), which has to decide whether
    the word after a name in Miletić's volumes -- documents OF the Jasenovac
    sites -- is a surname or the camp.  There a bare "Gradiška" is the
    camp, because nothing else is in view; in the register's country-wide
    death-place column it is ambiguous and is NOT read as the camp
    (:func:`names_the_two_camps`).  The two contexts differ, so they get two
    functions rather than one rule that is wrong in one of them.  This is the
    reading every roster was parsed with before 2026-09-27, kept unchanged so
    that the parse did not move: any Gradiška-family word not preceded by a
    word marking Nova or Bosanska Gradiška.
    """
    if is_camp_place(text):
        return True
    p = _fold(text)
    for m in _GRAD.finditer(p):
        before = p[: m.start()].split()
        prev = before[-1].strip(".,;:()-") if before else ""
        if prev.startswith(_NOT_CAMP_PREFIXES) or prev in _NOT_CAMP_INITIALS:
            continue
        return True
    return False


def is_camp_place(place):
    """True if the free-text death place refers to the Jasenovac sites.

    The Jasenovac sites, not the two camps: a death at Mlaka or Krapje was a death
    at the Jasenovac sites, and reporting it as a place outside the Jasenovac sites
    would manufacture a disagreement between two sources that are saying the
    same thing.  This is the test every analysis uses.
    """
    return names_the_two_camps(place) or names_a_complex_locality(place)


# Values a source writes into a death-place field to say that it does not know
# one.  Matched as prefixes, which covers "nepoznato", "nepoznat", "nepoznata"
# and "nepoznati logor" together.
# The vocabulary of "the source does not say" used to live here, as prefixes
# and exact forms, and applied to the death place alone.  It is now
# :mod:`linkkit.unknown`, shared with the father's name, the birth place and the
# inventory table's coverage count, which had all been reading these markers as
# values.  One change came with the move: the ``n`` forms (``Nn``, ``N.N.``) now
# match only as the whole field, because as a prefix they erase genuine names
# ("N. Nikola").  That reclassified exactly one death place in the corpus; see
# the module docstring there.


def states_a_place(place):
    """True when the source actually names a place of death.

    The three-way distinction this supports -- the Jasenovac sites, somewhere else,
    or nothing at all -- is used wherever two sources are compared, and the
    third case must not be folded into either of the others.  A source that
    wrote "nepoznato" did not place the death anywhere, and counting that as a
    disagreement with a source that did would invent a conflict; counting it as
    agreement would invent a corroboration.
    """
    folded = _fold(place)
    key = re.sub(r"[\s.]+", " ", folded).strip()
    if key in _UNSPECIFIED_CAMP or key in _not_places():
        return False
    return not unknown.is_unknown_form(unknown.normalize(folded))


@functools.lru_cache(maxsize=1)
def _not_places() -> frozenset:
    """The reviewed entries of ``not_places.txt``, folded as values are."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "not_places.txt")
    out = set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#"):
                out.add(re.sub(r"[\s.]+", " ", _fold(line)).strip())
    return frozenset(out)


#: A death place that says "a camp" without saying which (the register's
#: ``Logor`` 692, ``Logor nepoznat`` 298, ``Konc.logor`` 178, ``Log.nepo.`` 20).
#: It names no place, so it neither agrees with nor contradicts a camp another
#: source names; until 2026-09-28 it was counted as "another place".  Matched
#: on the whole folded value, full stops read as spaces.  The Slovene village
#: ``Log`` is not here: it is a place.
_UNSPECIFIED_CAMP = frozenset({
    "logor", "logor nepoznat", "logor nepoz", "log nepo", "log nepoznat",
    "konc logor", "koncentracioni logor", "koncentracijski logor",
    "konclogor", "u logoru", "logoru",
})


def classify_place(place):
    """``"camp"``, ``"elsewhere"`` or ``"none"`` for a death-place value."""
    if not states_a_place(place):
        return "none"
    return "camp" if is_camp_place(place) else "elsewhere"


# --- the outlying Jasenovac sites --------------------------
#
# The Jasenovac sites were not one perimeter.  Besides the two camps they are
# named after, the camps ran a ring of estates, brickworks, sub-camps and execution grounds
# -- Krapje (camp I), Brocice (camp II), Mlaka, Jablanac, Strug, Kosutarica,
# Ustica, Gradina and the killing grounds across the Sava around Dubica -- and
# a death at any of them was a death at the Jasenovac sites.  Counting them as places
# outside it would report a disagreement between two sources that are in fact
# saying the same thing.
#
# WHERE THIS LIST COMES FROM.  It is a choice, not a finding, and it is stated
# rather than hidden.  Which sites count among the Jasenovac sites is disputed -- compilers
# and historians draw the boundary differently -- and a study that counts how
# often two sources name DIFFERENT places cannot avoid drawing it somewhere,
# because the boundary decides what a different place is.  Rather than
# adjudicate that, the study adopts one fixed list.
#
# By default it is L64's table of the Jasenovac sites --
# ``StratisteJasenovac`` in the Access database ``ZrtveRata.mdb``, 18 rows,
# Jasenovac 67,854 ... Brocice 1, read and checked 2026-09-26 -- L64 being an
# early version of the 1964 register that is not yet publicly available.  That
# list of place names is the ONLY thing taken from L64: no record or figure from
# it enters any result, and the list itself is printed in full in
# ``camp_places.txt``, so nothing depends on obtaining L64 in order to check or
# change it.  Any other agreed list can be substituted by editing that file.
#
# CORRECTION, 2026-09-26.  This comment used to say the list was "the 1964
# census's own", taken from "a small auxiliary table ... beside its per-republic
# victim tables", and that "the boundary drawn here is therefore the compiling
# source's own ... and not a judgment of ours".  None of that could be verified:
# the table is in none of the eight Museum of Genocide Victims PDFs this pipeline
# reads, the Statistical Office's 2009 edition was never downloaded (and now
# returns 403 with no archived copy), and no note recorded where the table came
# from.  The user confirmed it is L64's, and it is: every count the old comment
# gave matches StratisteJasenovac to the record, so its DATA was right and only
# its attribution was wrong.  The boundary IS a judgment of ours --
# a declared, replaceable one.
#
# That provenance also settles the homonym problem, which is severe.  These
# names are shared with unrelated settlements and no stem rule survives contact
# with them: "jablanica" occurs 638 times and is a town in Herzegovina,
# "mlakva" 358, "kostajnica" 822, "struga" 65, "suha mlaka" 56, "podgradina"
# 50, "gradina-imotski" 4.  Worst of all, "Dubica" is a common town name --
# "bosanska dubica" 1157, "donja dubica" 680, "hrvatska dubica" 74 -- and only
# the bare unqualified form is taken for the Jasenovac site.  So the match is on
# the whole folded string against this closed list, never on a prefix.
#
# Three kinds of entry appear below and they are marked as such:
#   (a) the sites of that table, less the two camps themselves and "Gradina kod
#       Jasenovca", all of which the Jasenovac rule already accepts;
#   (b) bare "Gradina" (35 records), which the table does not list -- it lists
#       only the qualified form -- but which is one of the Jasenovac sites on the
#       historiography and is included on that ground;
#   (c) forms that are unmistakably one of the above mis-set or inflected.  A
#       variant is admitted only where no other place is a plausible reading.
#
# The forms this list deliberately excludes are not enumerated in this comment.
# They are data, in :data:`REJECTED_NEAR_FORMS` below, each with the reason it
# is excluded, so that an analysis can count what the strictness costs instead
# of a reader having to take a comment's word for it.  They used to be listed
# here with their record counts written in by hand, which asserted a
# measurement in a place where nothing could check it.
#
# Adding a form here moves published figures.  Add one only with a reason that
# could be written in a footnote.
_PLACES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "camp_places.txt")


def _load_complex_forms(path: str = _PLACES_FILE) -> frozenset:
    """The outlying Jasenovac sites, read from ``camp_places.txt``.

    One place per line; ``#`` starts a comment, anywhere on the line; blank
    lines are ignored.  Each entry is folded exactly as a looked-up place is
    folded (:func:`names_a_complex_locality`), so the file may be written in
    ordinary spelling -- "Dubičke krečane" -- and still match.  The file lives
    inside this hashed package on purpose: editing it changes the code digest,
    so a run under another boundary is recorded as such.
    """
    forms = set()
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            entry = line.split("#", 1)[0].strip()
            if entry:
                forms.add(_fold(entry).strip().strip(".,;:"))
    return frozenset(forms)


_COMPLEX_FORMS = _load_complex_forms()


def names_a_complex_locality(place):
    """True when the place is one of the outlying Jasenovac sites."""
    return _fold(place).strip().strip(".,;:") in _COMPLEX_FORMS


#: The place strings a looser rule would have admitted and this one rejects,
#: each with the ground on which it is rejected.  Kept as data rather than as
#: prose for two reasons.  The first is that the exclusions are half the
#: boundary: :data:`_COMPLEX_FORMS` says what the Jasenovac sites are, and this says
#: what they are not, and only one of the two used to be inspectable.  The second
#: is arithmetic -- these are the strings that decide whether whole-string
#: matching was necessary, and an analysis can count them in the register and
#: print the answer, which is what :mod:`analysis.aggregate` does.  While the
#: counts lived in a comment beside them they were an assertion, and an
#: assertion about a source is exactly what this package is written not to make.
#:
#: The folded form is given, because that is what the lookup compares.  A form
#: whose count comes back zero has not been vindicated: it means the register
#: stopped spelling it that way, and the entry should be re-examined rather
#: than quietly dropped.
REJECTED_NEAR_FORMS = (
    ("gredani okucanski", "an estate of the Jasenovac sites, but absent from the "
                          "source's own table and not a misprint of anything "
                          "in it; admitting it would re-widen the boundary "
                          "after adopting the source's"),
    ("gredani okucans", "the same place, differently set"),
    ("struga", "a different town, not an inflection of Strug"),
    ("mlakva", "an unrelated place a stem rule on Mlaka sweeps in"),
    ("suha mlaka", "an unrelated place a stem rule on Mlaka sweeps in"),
    ("mlakovac", "an unrelated place a stem rule on Mlaka sweeps in"),
    ("crna mlaka", "an unrelated place a stem rule on Mlaka sweeps in"),
    ("jablanica", "a town in Herzegovina, not Jablanac"),
    ("kosutica", "an unrelated place a stem rule on Kosutarica sweeps in"),
    ("custica", "an unrelated place a stem rule on Ustica sweeps in"),
    ("lustica", "an unrelated place a stem rule on Ustica sweeps in"),
    ("dubnica", "an unrelated place, not Dubica"),
    ("podgradina", "an unrelated place a stem rule on Gradina sweeps in"),
    ("gradina-imotski", "a Gradina in Imotski, far from the Jasenovac sites"),
    ("gradina, vozuca", "a Gradina near Vozuca, far from the Jasenovac sites"),
    ("kostajnica", "a town on the same stretch of the Una, not one of the "
                   "Jasenovac sites and not in the source's table"),
    ("bosanska dubica", "a qualified Dubica; the source's own table keeps the "
                        "qualified forms apart from the site"),
    ("donja dubica", "a qualified Dubica, kept apart by the source"),
    ("hrvatska dubica", "a qualified Dubica, kept apart by the source"),
    ("d. dubica", "a qualified Dubica, abbreviated"),
    ("bos. dubica", "a qualified Dubica, abbreviated"),
    ("krapje kraj siska", "the canvasser has named a different Krapje and "
                          "said which"),
    ("jablanac,sinj", "the canvasser has named a different Jablanac and said "
                      "which"),
    ("jablanac-zagreb", "the canvasser has named a different Jablanac and "
                        "said which"),
    ("kozara", "not one of the Jasenovac sites at all"),
    ("bistrica", "not one of the Jasenovac sites at all"),
)


# --- comparing two free-text places with each other -----------------------
#
# Used where two sources both name a place of death and the question is
# whether they have named the same one.  Comparing the strings as printed
# answers a different and much less interesting question: the sources differ
# in granularity ("Sanski Most" against "Umci, Sanski Most"), in spelling, and
# above all in case, because South-Slavic place names decline and a source
# writing "died at Sutjeska" writes "na Sutjesci".  Counting those as
# disagreements would fill the disagreement column with grammar.

#: Tokens shorter than this are dropped before comparing: they are the
#: prepositions and conjunctions ("na", "kod", "u") that carry no locality.
_MIN_TOKEN = 4

#: Two tokens count as the same locality when they agree on this many leading
#: characters.  Five is enough to keep distinct places apart in this corpus
#: while absorbing the inflectional endings, which are one or two characters.
#: Tokens shorter than this must match exactly.
_STEM = 5


def fold_place(place):
    """A place string lower-cased and stripped of diacritics.

    The public form of the folding the rest of this module uses internally.
    Callers that want to compare two places as printed -- as strictly as this
    corpus allows, with only case and diacritics set aside -- should use this
    rather than reimplement the fold, so that "as printed" means one thing.
    """
    return _fold(place).strip()


def _place_tokens(place):
    return {t for t in _fold(place).replace("-", " ").split() if len(t) >= _MIN_TOKEN}


def _tokens_compatible(first, second):
    """Same locality up to a Slavic case ending."""
    if first == second:
        return True
    return len(first) >= _STEM and len(second) >= _STEM and first[:_STEM] == second[:_STEM]


@functools.lru_cache(maxsize=1)
def _gazetteer():
    """``place_gazetteer.txt``: folded name -> the folded names it is the same
    as or lies inside (transitively), from the reviewed file."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "place_gazetteer.txt")
    up = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            kind, first, second = line.rstrip("\n").split("\t")
            a, b = _fold(first).strip(), _fold(second).strip()
            up.setdefault(a, set()).add(b)
            if kind == "same":
                up.setdefault(b, set()).add(a)
    closed = {}
    for start in up:
        seen, todo = set(), [start]
        while todo:
            for nxt in up.get(todo.pop(), ()):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        closed[start] = frozenset(seen)
    return closed


def _gazetteer_agrees(first, second):
    """True when the reviewed gazetteer says one name is the other, or lies
    inside it (2026-10-04: Maksimir and Zagreb, Dolža and Dolže)."""
    a, b = _fold(first).strip(), _fold(second).strip()
    g = _gazetteer()
    return b in g.get(a, ()) or a in g.get(b, ())


def places_compatible(first, second):
    """True when two free-text places may be naming the same locality.

    Deliberately generous.  This function is used to decide whether two
    sources *disagree*, and a generous test makes the disagreement count a
    lower bound rather than an artifact of orthography -- which is the safer
    direction for a study whose whole subject is how often sources differ.
    Two strings sharing no stem at all ("Jasenovac" against "Sutjeska") are a
    real geographic difference and are reported as one.
    """
    folded_first, folded_second = _fold(first), _fold(second)
    if not folded_first or not folded_second:
        return True
    if folded_first in folded_second or folded_second in folded_first:
        return True
    # a reviewed gazetteer of spellings and of places inside others
    # (place_gazetteer.txt, 2026-10-04): the rules above miss a short stem
    # ("Dolža", "Dolže") and know nothing of geography ("Maksimir", "Zagreb")
    if _gazetteer_agrees(first, second):
        return True
    return any(_tokens_compatible(a, b)
               for a in _place_tokens(first) for b in _place_tokens(second))


def places_agree_for_the_camp_system(first, second):
    """True when two places agree about the death being a death at the Jasenovac sites.

    :func:`places_compatible` answers a LOCALITY question: did these two
    sources name the same place?  It is generous about orthography, grammar and
    granularity, but it does not fold the individual sites together, so "Jasenovac"
    against "Stara Gradiska" -- and "Jasenovac" against "Mlaka", and "Mlaka"
    against "Krapje" -- come back as disagreements.  For the question this
    study actually asks of its headline figure, that is the wrong reading.  Two
    sources that place a death at two different Jasenovac sites
    are not in conflict about whether it was a death at the Jasenovac sites;
    they differ only about which of the sites it happened at.  Counting that as a
    disagreement fills the disagreement column with the internal geography of
    the Jasenovac sites.

    So: two places agree if both name the Jasenovac sites, whichever of the sites
    each names, or if they are compatible as localities in the older sense.

    WHAT THIS DOES NOT SAY.  It does not say the two localities are the same
    place, and it does not say either source is wrong about which one it was.
    The locality-level reading remains available as
    :func:`places_compatible` and every analysis reports both, because the
    boundary is a choice and a study about how often sources disagree cannot
    leave the rule that defines disagreement unstated.

    Both sides must state a place before the Jasenovac-sites branch can fire.  A
    source that wrote "nepoznato" placed the death nowhere, and the three-way
    distinction :func:`states_a_place` draws must survive this function: it is
    neither an agreement nor a disagreement, and callers filter it out before
    comparing.  The guard is repeated here so that a caller which forgets
    cannot turn two "unknown"s into a corroboration.

    Because the fallback is :func:`places_compatible` itself, this test can
    only ever convert a disagreement into an agreement, never the reverse.
    """
    if (states_a_place(first) and states_a_place(second)
            and is_camp_place(first) and is_camp_place(second)):
        return True
    return places_compatible(first, second)


# Retained only as documentation of the historical keyword set; do NOT use for
# classification -- call is_camp_place() instead.
JAS_KEYS = ("jasenovac", "gradiska", "gradiška", "gradišak", "gradisak")
