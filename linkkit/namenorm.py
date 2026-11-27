# -*- coding: utf-8 -*-
"""Name normalization for South Slavic, German and Hebrew/Sephardic name forms.

The sources linked in this package were compiled over eighty years, in three
alphabets, by people who wrote down what they heard.  The same person appears
as Jakov, Jakob, Jacob, Jaakow and Yaakov; as Schwarz, Schwarc and Švarc; as
Alkalaj, Alkalay, Alcalay, Alkelai and Elkelai.  Comparing such strings
character by character measures the transliteration, not the person.

:func:`prepare_name` folds these variants onto a common form in four passes:

1. **Alphabet.**  Serbian Cyrillic is transliterated to Gaj's Latin
   (:func:`transliterate`).  Nothing else in the fold knows what a Cyrillic
   letter is, so without this pass Марковић and Marković are simply two
   different strings, sharing no blocking key and comparable only by accident.
   The rosters that need it are the ones printed in Serbia; the sources linked
   here at the time of writing are all Latin, and this pass is the identity on
   every one of their records -- see below on what that buys.

2. **Diacritics.**  Croatian č ć đ š ž and German ä ö ü ß are folded to their
   base letters.  This runs second because pass 1 *produces* those letters:
   ``Марковић`` becomes ``Marković`` and only then ``Markovic``.

3. **A reviewed synonym table** (:data:`SYNONYM_PAIRS`, 155 pairs).  These are
   *not* derived automatically.  Each pair was read off pairs of records that
   other evidence already identified as the same person, and each is a
   substring rewrite, so ``avram`` also normalizes ``avramovic``.  The table is
   ordered, and the order matters: ``hajnrich -> heinrich -> henrik`` is a
   deliberate two-step chain.

   The order also costs something, and the cost was found late.  The table is
   sorted alphabetically by the string being replaced, which is not the same as
   sorting it by specificity, and it is applied once from top to bottom rather
   than to a fixed point.  Five of the 155 entries therefore failed to deliver
   the equation they were written to make.  Since 2026-09-28 two of them
   (``elias``, ``eliash``) reach it after all, through the list-attested
   Elias = Elijas of :data:`FORMS_THE_LIST_EQUATES`, so the reviewed vocabulary
   is 152 equations and not 155.  Each of the five was a real miss, not a redundant
   line -- the first reading of this, recorded here before the outputs were
   checked, was that four of them were consumed by an earlier entry that made
   the same equation anyway, and that was wrong:

   ===============  ==============  =====================================
   entry            folds to        against the target, which folds to
   ===============  ==============  =====================================
   ``elias``        ``ilias``       ``ilija`` -> ``ilia``
   ``eliash``       ``ilias``       ``ilija`` -> ``ilia``
   ``avramovicj``   ``abramovici``  ``abramovic`` -> ``abramovic``
   ``awinon``       ``abinon``      ``abinon`` -> ``abinum``
   ``heinrih``      ``heinrih``     ``heinrich`` -> ``henrik``
   ===============  ==============  =====================================

   The mechanism differs by row and the outcome does not.  ``elias`` is caught
   by the earlier ``elia -> ilija``, but that leaves ``ilijas``, and the
   orthographic pass folds that to ``ilias`` while ``ilija`` itself folds to
   ``ilia``: the trailing *s* survives both passes, so Elias and Eliash equate
   to each other and neither equates to Ilija.  ``avramovicj`` is caught by the
   earlier ``avram -> abram`` and keeps its final *j*, which becomes an *i*.
   ``awinon`` does rewrite to ``abinon``, one entry too late for
   ``abinon -> abinum`` to see it.  ``heinrih`` is simply never reached: the
   pass turned ``heinrich`` into ``henrik`` on the line above, so by the time
   ``heinrih -> heinrich`` fires there is no ``heinrich`` left for the next
   rule to consume -- and, unlike its sibling ``hajnrih``, which has its own
   direct entry to ``henrik``, nothing else carries it there.

   :func:`analysis.match_provenance.inert_synonym_pairs` computes this table on
   every run and the provenance report prints it, with both foldings, so that
   the count is checked rather than asserted.  Nothing here is changed, for the
   reason in the last paragraph of this docstring.

4. **Orthographic simplification** (:data:`LETTER_SIMPLIFICATIONS`), followed by
   a collapse of any remaining doubled letter.

   Most of that table is what its name suggests: digraphs that distinguish
   German, Hungarian, Italian and Yugoslav renderings of one sound
   (``ph``/``f``, ``sh``/``s``, ``tz``/``c``, ``ch``/``h``, ``th``/``t``).
   ``dj -> d`` belongs with them and is the most heavily used of the lot,
   because ``đ`` is written ``dj`` whenever the diacritic is unavailable, which
   in these sources is most of the time: it is what equates Djuro with Đuro and
   Djordje with Đorđe.

   Three of the rules are **not** digraph rules, and describing the table as a
   digraph table -- as this docstring did until the rules were run against the
   sources rather than read -- understates what the fold does to a name:

   * ``z -> s`` and ``j -> i`` are **single-letter** merges. They exist because
     an *s* between vowels is read /z/ in German and /s/ in Croatian, and
     because *j* and *i* trade places freely across these orthographies. Their
     reach is much wider than that: ``z -> s`` folds Zorić and Sorić onto one
     key, and those are two different surnames.
   * ``ije -> je -> e`` collapses the ijekavian and ekavian reflexes, so
     Bijelić and Belić are one key. That is a dialect difference rather than a
     spelling one, and for a population drawn from both sides of that isogloss
     it is the intended behavior, but it is a much stronger claim than
     transliteration.

   The merges are deliberate and the table is frozen (see the last paragraph),
   so the point of saying this here is not to invite a repair. It is that the
   fold's false-merge rate is a real cost of the method, it is larger than a
   reader of the old description would assume, and the paper's precision
   figures are the place it shows up. ``test_namenorm.py`` pins the cases named
   above, so the description cannot drift from the table again.

The result is lossy and is used *only* as a comparison key.  Everything the
package exports carries the name as the source printed it; the folded form is
never shown to the reader as though it were the source's own reading.

The table and the rules are reproduced unchanged from the matcher used for the
earlier study of these two lists, so that results computed with this package
remain comparable with the ones published there.

Pass 1 was added afterward, and it is worth saying why that does not spend the
comparability the other three were frozen to keep.  :func:`transliterate` maps
Cyrillic letters and copies everything else through untouched, so on a string
with no Cyrillic in it the pass is the identity and passes 2 to 4 receive
exactly what they received before.  That is not an argument from the code
alone: when the pass was added, every canonical field of all nine sources then
loaded was scanned for a character in the Cyrillic block and none was found, so
no figure published at that point moved.  The pass was deliberately put in
first -- before the rosters it was meant for, on a corpus where it provably did
nothing -- precisely so that its arrival could be told apart from theirs.

Those rosters have since arrived, and the pass is now load-bearing rather than
idle: of the ten sources, :mod:`sources.znaci` is the one that keeps a name in
the alphabet its book printed, and 39,546 of its 139,861 records carry
Cyrillic in ``surname``, ``name`` or ``father_name``.  The same scan over the
whole corpus finds Cyrillic in no canonical field of any other source, and
finds none surviving pass 1 in this one: all sixty distinct characters the
rosters use are mapped, digraphs included -- ``Љ`` to ``Lj``, ``Њ`` to ``Nj``,
``Џ`` to ``Dž`` -- so a Serbian roster and a Croatian list reach passes 2 to 4
written the same way.  Without the pass they would agree on nothing at all.
"""

from __future__ import annotations

import functools
import re

#: Serbian Cyrillic to Gaj's Latin, the one-to-one correspondence the two
#: alphabets were designed to have.  Vuk Karadžić's Cyrillic and Gaj's Latin
#: were built as a matched pair, which is why this table can be a plain
#: character map with no context rules and no exceptions: every letter has
#: exactly one Latin form, and the only complication is that three of those
#: forms are two characters long.
#:
#: All sixty entries below -- thirty letters in both cases -- are attested in
#: the rosters this package will read.  The six that follow them are not, and
#: are kept anyway: Ы, Э and І are Russian or pre-reform letters that a scan of
#: older printing can put in front of the OCR, and the alternative to folding
#: them is a comparison key with a Cyrillic character still in it, which fails
#: silently by never matching anything.
CYRILLIC_LETTERS = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D", "Ђ": "Đ", "Е": "E",
    "Ж": "Ž", "З": "Z", "И": "I", "Ј": "J", "К": "K", "Л": "L", "Љ": "Lj",
    "М": "M", "Н": "N", "Њ": "Nj", "О": "O", "П": "P", "Р": "R", "С": "S",
    "Т": "T", "Ћ": "Ć", "У": "U", "Ф": "F", "Х": "H", "Ц": "C", "Ч": "Č",
    "Џ": "Dž", "Ш": "Š",
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "ђ": "đ", "е": "e",
    "ж": "ž", "з": "z", "и": "i", "ј": "j", "к": "k", "л": "l", "љ": "lj",
    "м": "m", "н": "n", "њ": "nj", "о": "o", "п": "p", "р": "r", "с": "s",
    "т": "t", "ћ": "ć", "у": "u", "ф": "f", "х": "h", "ц": "c", "ч": "č",
    "џ": "dž", "ш": "š",
    "Ы": "I", "ы": "i", "Э": "E", "э": "e", "І": "I", "і": "i",
}

#: The three letters whose Latin form is a digraph.  A capital one of these is
#: the only place the map is not enough: Њ opens Његош, which is *Njegoš* in a
#: name and *NJEGOŠ* in a heading, and the printed form differs.
_DIGRAPH_CAPITALS = ("Љ", "Њ", "Џ")

CROATIAN_LETTERS = (
    ("č", "c"), ("ć", "c"), ("đ", "d"), ("š", "s"), ("ž", "z"),
    ("Č", "C"), ("Ć", "C"), ("Đ", "D"), ("Š", "S"), ("Ž", "Z"),
)

GERMAN_LETTERS = (
    ("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "ss"),
    ("Ä", "A"), ("Ö", "O"), ("Ü", "U"),
)

#: Reviewed name-variant pairs, applied as ordered substring rewrites.
SYNONYM_PAIRS = (
    ("abenon", "abinum"),
    ("abinon", "abinum"),
    ("abinun", "abinum"),
    ("aharon", "aron"),
    ("ahron", "aron"),
    ("alberto", "albert"),
    ("alcalay", "alkalaj"),
    ("aleksander", "aleksandar"),
    ("alessandro", "aleksandar"),
    ("alexandar", "aleksandar"),
    ("alexander", "aleksandar"),
    # ("alhalel", "alkalaj") was removed 2026-09-28, following the predecessor
    # project, which had withdrawn it on 2026-07-03 as two distinct Sephardic
    # surnames (znaci_sources/code/match.py:87).  79 pairs rested on it.
    ("alkajal", "alkalaj"),
    ("alkalay", "alkalaj"),
    ("alkelai", "alkalaj"),
    ("alnahari", "albahari"),
    ("altarak", "altarac"),
    ("altaras", "altarac"),
    ("altaratz", "altarac"),
    ("altaraz", "altarac"),
    ("altarec", "altarac"),
    ("alterac", "altarac"),
    ("andjela", "andela"),
    ("angela", "andela"),
    ("aronne", "aron"),
    ("ashkenazi", "eskenazi"),
    ("askenazi", "eskenazi"),
    ("attias", "atias"),
    ("avigail", "abigal"),
    ("avram", "abram"),
    ("avramovicj", "abramovic"),
    ("awinon", "abinon"),
    ("bencijon", "bencion"),
    ("beniamin", "benjamin"),
    ("bension", "bencion"),
    ("bentzion", "bencion"),
    ("benzion", "bencion"),
    ("bernhard", "bernard"),
    ("bernhart", "bernard"),
    ("blanca", "blanka"),
    ("bogdanovitz", "bogdanovic"),
    ("cabiglio", "kabiljo"),
    ("cabilio", "kabiljo"),
    ("cohen", "koen"),
    ("conforti", "konforti"),
    ("elazar", "eleazar"),
    ("elia", "ilija"),
    ("eliash", "ilija"),
    ("elias", "ilija"),
    ("elieser", "eleazar"),
    ("eliezer", "eleazar"),
    ("elijas", "ilija"),
    ("elijau", "ilija"),
    ("elisha", "ilija"),
    ("elkelai", "alkalaj"),
    ("engel", "angel"),
    ("eshenazi", "eskenazi"),
    ("eskanazi", "eskenazi"),
    ("esparansa", "esperanca"),
    ("esperansa", "esperanca"),
    ("estera", "ester"),
    ("esther", "ester"),
    ("eugel", "eugen"),
    ("fincy", "finci"),
    ("finki", "finci"),
    ("fintzi", "finci"),
    ("gott", "got"),
    ("grunwald", "grinvald"),
    ("hajnrich", "heinrich"),
    ("hajnrich", "henrik"),
    ("hajnrih", "heinrich"),
    ("hajnrih", "henrik"),
    ("hayim", "haim"),
    ("heim", "haim"),
    ("heinrich", "henrik"),
    ("heinrih", "heinrich"),
    ("henrich", "henrik"),
    ("hertzer", "hercer"),
    ("icchak", "isak"),
    ("israejl", "israel"),
    ("izak", "isak"),
    ("izrael", "israel"),
    ("jaakow", "jakov"),
    ("jacob", "jakov"),
    ("jacov", "jakov"),
    ("jakob", "jakov"),
    ("jakow", "jakov"),
    ("janihel", "jahiel"),
    ("jcchak", "isak"),
    ("jichak", "isak"),
    ("johann", "johan"),
    ("josif", "josef"),
    ("josip", "josef"),
    ("jozef", "josef"),
    ("julius", "julio"),
    ("jzaak", "isak"),
    ("kabiglio", "kabiljo"),
    ("kabilio", "kabiljo"),
    ("kabilo", "kabiljo"),
    ("khana", "hana"),
    ("kohen", "koen"),
    ("komforte", "konforti"),
    ("komforti", "konforti"),
    ("konforte", "konforti"),
    ("kunorti", "konforti"),
    ("liliana", "ljiljana"),
    ("lilli", "lili"),
    ("lilly", "lili"),
    ("lily", "lili"),
    ("macstro", "maestro"),
    ("mekhael", "mihael"),
    ("menaham", "menahem"),
    ("mihajlo", "mihael"),
    ("moise", "mose"),
    ("moisie", "mose"),
    ("moiso", "mose"),
    ("mojsije", "mose"),
    ("mordechai", "mordehaj"),
    ("mosche", "mose"),
    ("moshe", "mose"),
    ("moso", "mose"),
    ("mosze", "mose"),
    ("nadezhda", "nadezda"),
    ("pinhas", "pinkas"),
    ("pollak", "polak"),
    ("rafajl", "rafael"),
    ("rakhel", "rahel"),
    ("refael", "rafael"),
    ("rifca", "rifka"),
    ("rifha", "rifka"),
    ("rifika", "rifka"),
    ("rivka", "rifka"),
    ("riwka", "rifka"),
    ("sabedaj", "sabetaj"),
    ("salomon", "salamon"),
    ("samoel", "samuel"),
    ("schwarc", "svarc"),
    ("schwarz", "svarc"),
    ("shabtai", "sabetaj"),
    ("shimshon", "simson"),
    ("shmuel", "samuel"),
    ("shtern", "stern"),
    ("smuel", "samuel"),
    ("sofie", "sofija"),
    ("solomon", "salamon"),
    ("szalom", "salamon"),
    ("tzadok", "zadok"),
    ("yaakov", "jakov"),
    ("yacob", "jakov"),
    ("yakow", "jakov"),
    ("yehoshua", "jesua"),
    ("yekhiel", "jahiel"),
    ("yisrael", "israel"),
    ("yitzkhak", "isak"),
    ("yosef", "josef"),
    ("ytzkhak", "isak"),
)

#: Orthographic collapses, applied in order after the synonym table.
LETTER_SIMPLIFICATIONS = (
    ("hh", "h"), ("ll", "l"), ("ph", "f"), ("dj", "d"), ("ch", "h"),
    ("th", "t"), ("y", "j"), ("kh", "h"), ("sh", "s"), ("ae", "a"),
    ("oe", "o"), ("ue", "u"), ("tz", "c"), ("z", "s"), ("ss", "s"),
    ("ije", "je"), ("je", "e"), ("ij", "i"), ("j", "i"), ("w", "v"),
)

_DOUBLED = re.compile(r"(\w)\1+")


def transliterate(value: str) -> str:
    """Serbian Cyrillic to Gaj's Latin, case preserved, everything else copied.

    Anything not in :data:`CYRILLIC_LETTERS` -- Latin letters, digits, spaces,
    punctuation, and any Cyrillic letter outside the table -- passes through
    unchanged, so this is safe to run on a string of unknown script and is the
    identity on a string that has no Cyrillic in it.  That property is what lets
    :func:`prepare_name` apply it unconditionally.

    Copying unknown characters through rather than dropping them also matters
    for the mixed-script strings these scans produce.  Half the Cyrillic
    alphabet has a Latin homoglyph -- А О Е С Р Х look like A O E S P X and OCR
    reads them either way -- so a surname can come back part in one script and
    part in the other.  Folding the Cyrillic side and leaving the Latin side
    alone is the right answer for exactly those strings: they converge.

    The one rule beyond the table is the casing of the three digraphs.  A
    lower-case љ is always ``lj``, but a capital Љ is ``Lj`` inside a name and
    ``LJ`` in a heading set in capitals, and the two are not interchangeable in
    print.  The convention here, taken from the transliterator that produced
    the roster texts so that this package agrees with them character for
    character, reads the *next* character: upper-case, in either alphabet,
    gives ``LJ``; anything else, including the end of the string, gives ``Lj``.
    ``str.isupper`` is Unicode-aware and answers for Cyrillic capitals too, so
    "in either alphabet" needs no table of its own.
    """
    out = []
    for position, character in enumerate(value):
        latin = CYRILLIC_LETTERS.get(character)
        if latin is None:
            out.append(character)
        elif character in _DIGRAPH_CAPITALS:
            following = value[position + 1:position + 2]
            out.append(latin.upper() if following.isupper() else latin)
        else:
            out.append(latin)
    return "".join(out)


def neutralize_croatian_letters(value: str) -> str:
    for a, b in CROATIAN_LETTERS:
        value = value.replace(a, b)
    return value


def neutralize_german_letters(value: str) -> str:
    for a, b in GERMAN_LETTERS:
        value = value.replace(a, b)
    return value


def fold_diacritics(value: str) -> str:
    """Both alphabets' diacritics removed, case preserved."""
    return neutralize_german_letters(neutralize_croatian_letters(value))


#: How many distinct strings each fold remembers.  The two principal lists and
#: the cross-reference sources hold well under a million distinct names; the
#: bound only keeps a pathological caller from growing it without limit.
_FOLD_CACHE = 1 << 21


@functools.lru_cache(maxsize=_FOLD_CACHE)
def prepare_name(name: str, use_synonyms: bool = True) -> str:
    """Fold a name onto its comparison key.  See the module docstring.

    Remembered, on the string itself (added 2026-09-29).  The fold is a pure
    function of its argument and of this module's tables, which nothing
    changes at run time, and blocking asked for the same register names once
    per linkage: 27 million calls, three quarters of ``link_all``'s time.  A
    remembered result is the result, so nothing computed can move.

    ``use_synonyms=False`` runs the same four passes with the third one --
    the reviewed variant table -- omitted.  It exists for one caller,
    :mod:`analysis.match_provenance`, which needs to know which links hold
    together *only* because of that table: a name equality that survives
    without it rests on orthography, and one that does not rests on an
    editorial judgment that somebody made and that a reader may want to
    inspect.  The distinction was asked for after a single disputed link in an
    earlier study turned out to depend entirely on one table entry.
    """
    # The alphabet first, so that the diacritics it produces reach pass 2.  Its
    # digraph-casing rule is wasted here, since the next line discards case
    # altogether; the rule earns its keep in the callers that transliterate a
    # name for display rather than for comparison.
    name = transliterate(name)
    name = name.lower()
    name = fold_diacritics(name)

    if use_synonyms:
        for a, b in SYNONYM_PAIRS:
            name = name.replace(a, b)

    for a, b in LETTER_SIMPLIFICATIONS:
        name = name.replace(a, b)

    name = _DOUBLED.sub(r"\1", name)
    if use_synonyms:
        # whole words only: see GIVEN_NAME_SHORT_FORMS.  A word is a run of
        # letters, not a run between spaces, so a short form set against a
        # comma or an asterisk -- as the Jasenovac list's variant readings
        # print it, ``szsj64*stevo,1906`` -- folds exactly as the same name
        # does in a name field.  Until 2026-09-28 only space-separated words
        # were rewritten, and a father's key ``stevan`` could no longer be
        # found in a reading that still said ``stevo``: 112 principal pairs.
        name = _WORD.sub(lambda m: _SHORT_FORM_KEY.get(m.group(0), m.group(0)), name)
    return name


#: Given-name short and regional forms, equated as WHOLE names only (added
#: 2026-09-27 at the author's request).  The substring table above is built for
#: surnames and must not carry these: "jovo -> jovan" applied as a substring
#: would rewrite the surname Jovović.  Read off the data: pairs of an unlinked
#: Jasenovac-list record and a register record that agree on surname, father,
#: birth year and birth place and differ only in the given name, where the two
#: forms are the same name.  Kept only where both forms are of the same sex and
#: one is the recognized short or regional form of the other.  NOT equated,
#: though they co-occur in the same way: Marko/Mirko, Milan/Miloš, Branka/
#: Branko, Sara/Sava, Albert/Avram, Daniel/David -- different names, so the
#: agreement of the other fields makes them namesakes, siblings or a misprint --
#: nor Mile (short for Milan, Milutin, Milorad and more), nor Ljuba, Sava or
#: Bora, each a woman's name as well as a man's (Savo/Sava and Bora/Boro were in
#: the table's first version and joined fourteen women the Jasenovac list
#: records as female to a man's form; removed the same day).  Written in natural spelling; folded here by the same passes
#: as every name.
GIVEN_NAME_SHORT_FORMS: Tuple[Tuple[str, str], ...] = (
    # men
    ("Jovo", "Jovan"), ("Stevo", "Stevan"), ("Pero", "Petar"), ("Pera", "Petar"),
    ("Đuro", "Đorđe"), ("Đura", "Đorđe"), ("Đorđo", "Đorđe"), ("Đoko", "Đorđe"),
    ("Đoka", "Đorđe"), ("Tomo", "Toma"), ("Rado", "Rade"), ("Vlado", "Vladimir"),
    ("Niko", "Nikola"), ("Riste", "Risto"), ("Krsta", "Krsto"), ("Vasa", "Vaso"),
    ("Laza", "Lazar"), ("Lazo", "Lazar"), ("Mihajlo", "Mihailo"),
    ("Mikailo", "Mihailo"), ("Pavle", "Pavao"), ("Mita", "Mito"),
    ("Blagoja", "Blagoje"), ("Spasoja", "Spasoje"), ("Dragoja", "Dragoje"),
    # women
    ("Anka", "Ana"), ("Anica", "Ana"), ("Draga", "Dragica"), ("Mara", "Marija"),
    ("Katica", "Katarina"), ("Stajka", "Stojka"),
)


#: Name forms the Jasenovac list itself equates (2026-09-28, the author's
#: decision on the table in ``name_equivalences_review.md``): where the list
#: marks a father as a conflict between its sources and prints the other form
#: among the record's variant readings, at least ten times.  Variants and
#: hypocorisms tied to one name only; applied to names and fathers alike.
#: Rejected there, and kept out here: Mile (short for many names), Rade
#: (likewise), Marko/Mirko, Milan/Miloš, Stevo/Stjepan, Isak/Izidor.
FORMS_THE_LIST_EQUATES: Tuple[Tuple[str, str], ...] = (
    ("Dmitar", "Mitar"), ("Dimitrije", "Mitar"), ("Dimitrije", "Mita"),
    ("Salaman", "Salamon"), ("Maks", "Makso"), ("Joco", "Jovan"),
    ("Teodor", "Tešo"), ("Teodor", "Todor"), ("Ignac", "Ignjac"),
    ("Ignac", "Ignjat"), ("Moise", "Mojse"), ("Đurađ", "Đurđe"), ("Đuko", "Đuro"),
    ("Đorđe", "Đorđija"), ("Abraham", "Avram"), ("Anton", "Antun"),
    ("Ivan", "Ivo"), ("Lavoslav", "Leopold"), ("Vasilije", "Vaso"),
    ("Julije", "Julio"), ("Ibrahim", "Ibro"), ("Josip", "Jozo"), ("Leo", "Leon"),
    ("Jovica", "Jovo"), ("Pane", "Pantelija"), ("Simeon", "Simo"),
    ("Filip", "Pilip"), ("Dane", "Danilo"), ("Mavro", "Moric"),
    ("Elias", "Elijas"), ("Samojlo", "Samuel"), ("Eliš", "Eliša"),
    ("Pavle", "Pavo"), ("Pajo", "Pavle"), ("Beg", "Bego"), ("Jure", "Đuro"),
)

#: FATHERS ONLY: one man's name in its -a/-o (-e/-o) forms, and a genitive the
#: principal lists print as the father.  Kept out of the general table because
#: several of the -a forms are also women's names (Sava, Ljuba, Milana); a
#: father is always a man.  Same source and decision as above.
FATHER_FORMS_THE_LIST_EQUATES: Tuple[Tuple[str, str], ...] = (
    ("Sava", "Savo"), ("Steva", "Stevo"), ("Jova", "Jovo"), ("Sima", "Simo"),
    ("Moša", "Mošo"), ("Ljuba", "Ljubo"), ("Rista", "Risto"), ("Mija", "Mijo"),
    ("Mića", "Mićo"), ("Gliša", "Glišo"), ("Mate", "Mato"), ("Luka", "Luko"),
    ("Gliga", "Gligo"), ("Jefta", "Jefto"), ("Teša", "Tešo"), ("Boža", "Božo"),
    ("Panta", "Panto"), ("Miša", "Mišo"), ("Paša", "Pašo"), ("Paja", "Pajo"),
    ("Gavra", "Gavro"), ("Koja", "Kojo"), ("Proka", "Proko"), ("Toša", "Tošo"),
    ("Joza", "Jozo"), ("Cvija", "Cvijo"), ("Triva", "Trivo"), ("Pava", "Pavo"),
    ("Peja", "Pejo"), ("Grga", "Grgo"), ("Sulja", "Suljo"), ("Jure", "Juro"),
    ("Đure", "Đuro"), ("Vase", "Vaso"), ("Jove", "Jovo"),
    ("Stojana", "Stojan"), ("Milana", "Milan"), ("Stanka", "Stanko"),
    ("Stevana", "Stevan"), ("Marka", "Marko"), ("Nikole", "Nikola"),
    ("Đurđa", "Đurađ"),
)


def _fold_for_short_forms(value: str) -> str:
    """A short-form table entry folded exactly as :func:`prepare_name` folds a
    name up to the short-form pass -- the variant table included.

    Until 2026-09-28 the variant table was left out here, so an entry whose
    name that table rewrites could never fire: ``Mihajlo`` reaches this pass as
    the variant table's ``mihael``, never as ``mihajlo``, and "Mihajlo =
    Mihailo" equated nothing (found by the inquiry of that day).  Folded the
    same way, Mihajlo, Mihailo, Mikailo and the table's Mihael are one name.
    """
    value = fold_diacritics(transliterate(value).lower())
    for a, b in SYNONYM_PAIRS:
        value = value.replace(a, b)
    for a, b in LETTER_SIMPLIFICATIONS:
        value = value.replace(a, b)
    return _DOUBLED.sub(r"\1", value)


_WORD = re.compile(r"[^\W\d_]+")


def _closure(pairs) -> Dict[str, str]:
    """Every folded form mapped to one representative of its class.

    The equivalences chain (Jovica = Jovo, Jovo = Jovan; Jure = Đuro, Đuro =
    Đorđe), and a word is rewritten once, so each form must map straight to
    the class it belongs to, not to its neighbor.  The representative is the
    table's own target where the class has one (so existing keys are
    unchanged), otherwise the alphabetically first form.
    """
    parent: Dict[str, str] = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    targets = set()
    for a, b in pairs:
        fa, fb = _fold_for_short_forms(a), _fold_for_short_forms(b)
        targets.add(fb)
        ra, rb = find(fa), find(fb)
        if ra != rb:
            parent[ra] = rb
    classes: Dict[str, List[str]] = {}
    for x in list(parent):
        classes.setdefault(find(x), []).append(x)
    key: Dict[str, str] = {}
    for members in classes.values():
        preferred = sorted(m for m in members if m in _SHORT_FORM_TARGETS) or \
            sorted(m for m in members if m in targets) or sorted(members)
        for m in members:
            key[m] = preferred[0]
    return key


#: The targets of the original short-form table, which stay the representatives.
_SHORT_FORM_TARGETS = {_fold_for_short_forms(b) for _a, b in GIVEN_NAME_SHORT_FORMS}
_SHORT_FORM_KEY = _closure(GIVEN_NAME_SHORT_FORMS + FORMS_THE_LIST_EQUATES)
_FATHER_FORM_KEY = _closure(GIVEN_NAME_SHORT_FORMS + FORMS_THE_LIST_EQUATES
                            + FATHER_FORMS_THE_LIST_EQUATES)


@functools.lru_cache(maxsize=_FOLD_CACHE)
def prepare_father(name: str, use_synonyms: bool = True) -> str:
    """:func:`prepare_name` for a father's name: the same passes, with the
    fathers-only forms (:data:`FATHER_FORMS_THE_LIST_EQUATES`) in the word
    pass as well."""
    name = prepare_name(name, use_synonyms=use_synonyms)
    if use_synonyms:
        name = _WORD.sub(lambda m: _FATHER_FORM_KEY.get(m.group(0), m.group(0)), name)
    return name


def identity(value: str) -> str:
    """The no-op used when name preparation is switched off."""
    return value


def sorted_initials(name_value: str, num_letters: int = 1) -> str:
    """The blocking key for fuzzy runs: sorted leading letters of each part.

    Sorting makes the key insensitive to the order the source printed the name
    in, which matters because the 1964 list and the Jasenovac list disagree on
    that order for whole districts at a time.
    """
    initials = sorted(part[:num_letters] for part in name_value.split() if part)
    return "".join(initials)


def sorted_parts(name_value: str) -> str:
    """The name with its parts alphabetized, for order-insensitive equality."""
    return " ".join(sorted(name_value.split()))
