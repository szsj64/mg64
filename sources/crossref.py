# -*- coding: utf-8 -*-
"""Cross-reference sources: independent records against which a link can be checked.

None of the sources in this module is a Jasenovac victim list.  Each was
compiled for a different purpose, by different people, from different
evidence.  That is exactly why they are here.  A pair of records from the two
principal lists is a pair of *post-war compilations* agreeing or disagreeing
with each other; on its own it cannot say whether either is right.  A third
record, made independently, turns some of those pairs into something that can
actually be checked -- and, just as importantly, leaves the rest visibly
unchecked.

Measuring that division is what ``analysis/verifiability.py`` does, and it is
the empirical content of what this study calls the Jasenovac pattern: not a
claim that the unchecked remainder is wrong, but a measurement of how small the
checkable part is.

The five sources
----------------
**Romano** -- Jaša Romano, *Jevreji Jugoslavije 1941--1945: žrtve genocida i
učesnici narodnooslobodilačkog rata* (Belgrade, 1980).  A scholarly monograph
with a name register giving occupation, place of origin, manner and year of
death.  Compiled from community records and survivor testimony in the 1970s.

**CENDO / Švob** -- the register of the Jewish communities of Croatia, giving
for each person the community that recorded them, parents' names, and place and
year of death.  Compiled from community sources, and so from a body of evidence
largely disjoint from the state registers.

**Pizzuti** -- Anna Pizzuti's database of foreign Jews interned in Italy, built
from the Italian internment files.  Wartime administrative records of a
neighboring state: where a person appears here, an Italian file says where
they were on a given date, which is an unusually hard kind of evidence.

**Auschwitz death certificates** -- the surviving *Sterbebücher* registrations
for 1941--1943.  Contemporaneous German camp administration.  A person recorded
as having died at Auschwitz on a certain date is a person about whom another
list's placement can be compared.

**Lexicon entries** -- see :mod:`sources.lexicon`.

A caution that is carried into the paper
----------------------------------------
These sources are not a random sample of the victims.  Romano and the lexicons
cover the documented and the notable; Pizzuti covers those who reached Italy;
the *Sterbebücher* cover the fraction of Auschwitz deaths that were registered
at all and whose registers survived.  Coverage by any of them is correlated
with having been well documented in the first place.  Nothing in this package
extrapolates from the checkable subset to the rest, and the reason is this
paragraph.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List, Optional

from linkkit import fate as fate_module
from linkkit import records

_YEAR = re.compile(r"\b(1[89]\d{2})\b")


def _year(value: object) -> str:
    found = _YEAR.search(str(value or ""))
    return found.group(1) if found else ""


# ------------------------------------------------------------------ Romano

def load_romano(path: str) -> List[Dict[str, object]]:
    """Romano's name register, as parsed from the printed monograph.

    Three fields the register prints were once not read at all, and the history
    is kept here because each of them is the same mistake in a different place
    and the mistake is easy to make again.  The parse produces one dictionary
    per entry; a field absent from the call below is not a field the source
    lacks, it is a field nobody thought to pass on.  When a field is genuinely
    withheld -- as ``approx_age`` is -- the reason is written down.

    * ``birth_year`` is printed for 3,720 of the 4,435 entries and reached the
      matcher on none of them.  Birth year is one of the three corroborating
      fields, so every published Romano link was corroborated by father's name
      or birth place alone, with the strongest available corroborator thrown
      away on five entries in six.
    * ``birth_place`` used to fall back to ``origin_place``.  The register
      distinguishes them and often prints both -- "iz Zagreba, rođen u Beču" is
      a person from Zagreb born in Vienna -- and the fallback overwrote a birth
      place with a residence on 2,780 entries.  The comparison configuration
      compares birth places, so a residence was being compared against a birth,
      which can corroborate a link that should not be and block one that should.
      Nothing is lost by removing the fallback: ``origin_place`` is carried in
      ``extra`` below, as it always was.
    * ``father_name`` passed on the printed genitive although the parser had
      computed the nominative (``father_name_nominative``) for all 2,169
      entries that state a father; see the call below.
    * ``death_place`` is printed for 922 entries and was dropped entirely, which
      kept Romano out of the death-place comparison that is this study's main
      result.  It is a place the register states in its own words and is passed
      on as such; whether it agrees with another list is not decided here.
    """
    with open(path, "r", encoding="utf8") as fh:
        raw = json.load(fh)
    out = []
    for i, row in enumerate(raw):
        out.append(records.make_record(
            "romano", f"romano/{i:05d}",
            name=row.get("given_name", ""),
            surname=row.get("surname", ""),
            # Romano prints the father in the genitive ("Rafaela Albert").  It
            # is passed on AS PRINTED and put into the nominative by the one
            # converter every genitive source goes through
            # (analysis.corpus.Corpus._nominative_fathers, linkkit.patronymic),
            # the author's decision of 2026-09-28: one rule, not a second one
            # tuned on this book.  The parser's own reading is kept in
            # ``extra`` as ``father_name_parser_nominative`` for comparison.
            father_name=row.get("father_name", ""),
            birth_year=_year(row.get("birth_year", "")),
            birth_place=row.get("birth_place", ""),
            death_year=_year(row.get("death_year", "")),
            death_place=row.get("death_place", ""),
            fate=row.get("death_type", ""),
            extra={
                "occupation": row.get("occupation", ""),
                "father_name_printed": row.get("father_name", ""),
                "father_name_parser_nominative": row.get("father_name_nominative") or "",
                # Where the person came from, which is not where they were
                # born.  Kept, and kept out of birth_place; see the docstring.
                "origin_place": row.get("origin_place", ""),
                # Romano gives an approximate age rather than a birth year for
                # some entries.  It is kept as an age and never converted:
                # subtracting it from a death year would manufacture a birth
                # year the source does not state, and that manufactured year
                # would then be compared against real ones.  This is the one
                # field here that is deliberately withheld from the matcher.
                "approx_age": row.get("approx_age", ""),
                "status": row.get("status", ""),
                "name_raw": row.get("name_raw", ""),
            },
        ))
    return out


# ------------------------------------------------------------------- CENDO

def load_cendo(path: str) -> List[Dict[str, object]]:
    """The Croatian Jewish communities' register."""
    with open(path, "r", encoding="utf8") as fh:
        raw = json.load(fh)
    out = []
    for i, row in enumerate(raw):
        alternates = [row.get("Alternativno ime", ""), row.get("Alternativno prezime", ""),
                      row.get("Djevojačko prezime", "")]
        out.append(records.make_record(
            "cendo", f"cendo/{i:05d}",
            name=row.get("Ime", ""),
            surname=row.get("Prezime", ""),
            father_name=row.get("Ime oca", ""),
            birth_year=_year(row.get("Godina rođenja", "")),
            birth_place=row.get("Mjesto rođenja", ""),
            death_year=_year(row.get("Godina stradanja", "")),
            death_place=row.get("Mjesto stradanja", ""),
            fate=row.get("Sudbina", ""),
            # the register's own alternative spellings and maiden name
            alt_text="; ".join(a for a in alternates if a),
            extra={"community": row.get("community", ""),
                   "title": row.get("Titula", ""),
                   "name_raw": row.get("Prezime i ime", "")},
        ))
    return out


# ----------------------------------------------------------------- Pizzuti

#: Italian given names as Pizzuti's Italian files print them, and the form the
#: other sources print.  Ported 2026-09-28 from the predecessor's Pizzuti
#: matcher (``various/ap/match.py``), which added them to the shared variant
#: table; here they apply to Pizzuti's records only, and to WHOLE words only,
#: because as substrings ``carlo``, ``marco`` and ``sado`` rewrite unrelated
#: Croatian names.  ``alhalel`` is left out (see linkkit.namenorm).
ITALIAN_GIVEN_NAMES: Dict[str, str] = {
    "abramo": "abram", "adolfo": "adolf", "alfredo": "alfred",
    "arnaldo": "arnold", "arturo": "artur", "beniamino": "benjamin",
    "bernardo": "bernard", "bertoldo": "bertold", "carlo": "karlo",
    "davide": "david", "edmondo": "edmund", "edoardo": "eduard",
    "elisabetta": "elizabeta", "elisier": "eleazar", "emilio": "emil",
    "emanuele": "emanuel", "enrico": "henrik", "ernesto": "ernest",
    "eugenio": "eugen", "federico": "fridrik", "ferdinando": "ferdinand",
    "francesco": "franjo", "giacobbe": "jakov", "giacomo": "jakov",
    "giorgio": "djordje", "giovanni": "ivan", "giulio": "julio",
    "giuseppe": "josef", "guglielmo": "vilim", "gustavo": "gustav",
    "isacco": "isak", "isidoro": "izidor", "ladislaus": "ladislav",
    "leone": "leon", "leopoldo": "leopold", "lodovico": "ludvig",
    "ludovico": "ludvig", "marco": "marko", "martino": "martin",
    "mauro": "mavro", "michele": "mihael", "paolo": "pavao",
    "pietro": "petar", "raffaele": "rafael", "roberto": "robert",
    "rodolfo": "rudolf", "salomone": "salamon", "samuele": "samuel",
    "samuil": "samuel", "sado": "sadik", "sigismondo": "sigmund",
    "sigfrido": "sigfrid", "stanislao": "stanislav", "stefano": "stjepan",
    "teodoro": "teodor", "vladimiro": "vladimir",
    # Added 2026-09-28 (the author's decision on the inquiry of that day):
    # frequent Pizzuti forms the name fold does not already bring to the local
    # one (Alberto/Albert, Maria/Marija and the like it does).
    "margherita": "margareta", "rachele": "rahela", "maurizio": "moric",
    "vittorio": "viktor", "riccardo": "rikard", "gertrude": "gertruda",
    "giulia": "julija", "giovanna": "ivana", "matilde": "matilda",
    "adele": "adela", "bianca": "blanka", "massimiliano": "maksimilijan",
    "paola": "paula", "ugo": "hugo", "teresa": "terezija",
    "carlotta": "šarlota", "caterina": "katarina", "clara": "klara",
    "irene": "irena",
}

#: Italian exonyms Pizzuti prints for places the other sources name in their
#: own language: only those the database actually contains, and only as the
#: whole place (``Zagabria`` 577, ``Vienna`` 990, ``Belgrado`` 355).
ITALIAN_PLACES: Dict[str, str] = {
    "zagabria": "Zagreb", "belgrado": "Beograd", "ragusa": "Dubrovnik",
    "fiume": "Rijeka", "spalato": "Split", "sebenico": "Šibenik",
    "zara": "Zadar", "lubiana": "Ljubljana", "sussak": "Sušak",
    "abbazia": "Opatija", "pola": "Pula", "veglia": "Krk", "arbe": "Rab",
    "carlovac": "Karlovac", "vienna": "Beč", "berlino": "Berlin",
    "varsavia": "Varšava", "praga": "Prag", "cracovia": "Krakov",
    "salonicco": "Solun",
    # Added 2026-09-28: the German cities Pizzuti names in Italian.  NOT
    # "Monaco", which is München or Monaco.
    "lipsia": "Leipzig", "francoforte": "Frankfurt", "colonia": "Köln",
    "amburgo": "Hamburg", "dresda": "Dresden", "breslavia": "Breslau",
}

#: German exonyms the Auschwitz certificates print for places in Yugoslavia,
#: as the whole place, mapped to the local name (2026-09-28).  NOT "Marburg",
#: which is Maribor or Marburg an der Lahn.
GERMAN_PLACES: Dict[str, str] = {
    "agram": "Zagreb", "laibach": "Ljubljana", "esseg": "Osijek",
    "belgrad": "Beograd", "sarajewo": "Sarajevo", "neusatz": "Novi Sad",
}


def _italian_names(value: str) -> str:
    """Whole words of ``value`` rewritten through :data:`ITALIAN_GIVEN_NAMES`."""
    def one(m):
        word = m.group(0)
        hit = ITALIAN_GIVEN_NAMES.get(word.lower())
        if hit is None:
            return word
        return hit.capitalize() if word[:1].isupper() else hit
    return re.sub(r"[^\W\d_]+", one, value or "")


def _italian_place(value: str) -> str:
    hit = ITALIAN_PLACES.get((value or "").strip().lower())
    return hit if hit else (value or "")


def load_pizzuti(path: str) -> List[Dict[str, object]]:
    """Foreign Jews interned in Italy, from the Italian internment files."""
    with open(path, "r", encoding="utf8") as fh:
        raw = json.load(fh)
    out = []
    for i, row in enumerate(raw):
        out.append(records.make_record(
            "pizzuti", f"pizzuti/{i:05d}",
            # Italian forms put into the forms the other sources print; the
            # printed values are kept in extra (see ITALIAN_GIVEN_NAMES)
            name=_italian_names(row.get("given_name", "")),
            surname=row.get("surname", ""),
            father_name=_italian_names(row.get("father_name", "")),
            birth_year=_year(row.get("birth_year", "") or row.get("birth_date", "")),
            birth_place=_italian_place(row.get("birth_place", "")),
            # the translated file writes "Ž" (žensko) for a woman; the schema's
            # code is "F", which every other loader writes (fixed 2026-09-28)
            sex={"M": "M", "Ž": "F", "F": "F"}.get((row.get("sex", "") or "").strip().upper()[:1], ""),
            nationality=row.get("nationality", ""),
            # There is deliberately no death_place.  Pizzuti records where a
            # person was interned, which is not where they died; putting an
            # internment location into the death-place field would manufacture
            # agreement or disagreement with the sources that do record one.
            # The internment data is kept in full below and read directly by
            # whatever wants it.
            fate=_pizzuti_fate(row),
            extra={
                "deported_outcome": row.get("deported_outcome", ""),
                "alive_in_year": _pizzuti_alive_year(row) or "",
                "survived_after_liberation": _names_a_place_after_liberation(row)
                    and fate_module.record_fate({"fate": row.get("deported_outcome", "")})
                    != fate_module.DIED,
                "given_name_printed": row.get("given_name", ""),
                "father_name_printed": row.get("father_name", ""),
                "birth_place_printed": row.get("birth_place", ""),
                "birth_date": row.get("birth_date", ""),
                "mother_name": row.get("mother_name", ""),
                "family_members": row.get("family_members", ""),
                "province": row.get("province", ""),
                "last_internment_location": row.get("last_internment_location", ""),
                "location_in_italy": row.get("location_in_italy", ""),
                "internment_path": row.get("internment_path", ""),
                "origin_before_italy": row.get("origin_before_italy", ""),
                "post_liberation": row.get("post_liberation", ""),
                "sources": row.get("sources", ""),
            },
        ))
    return out


_PIZZUTI_YEAR = re.compile(r"\b(19[34]\d)\b")
#: A post-liberation cell that lists the file's sources ("H12,ITS,LDM,MG")
#: rather than a place.
_SOURCE_CODES = re.compile(r"^[A-Z0-9]{1,5}(?:\s*,\s*[A-Z0-9]{1,5})*$")


def _names_a_place_after_liberation(row) -> bool:
    value = str(row.get("post_liberation", "") or "").strip()
    return bool(value) and not _SOURCE_CODES.match(value)


def _pizzuti_alive_year(row) -> Optional[int]:
    """The latest year the file places the person alive: a dated internment
    ("A Ferramonti il 14.07.1942"), the last internment ("Campagna 17.06.1943"),
    or a place after liberation ("Bari 26.02.1945").  Added 2026-09-28 at the
    author's request, for :func:`analysis.verifiability.alive_after_a_stated_death`:
    a person the file has alive in 1943 cannot have died at Jasenovac in 1942,
    whatever else is true of the two records."""
    fields = [row.get("internment_path", ""), row.get("last_internment_location", "")]
    if _names_a_place_after_liberation(row):
        fields.append(row.get("post_liberation", ""))
    years = [int(y) for f in fields for y in _PIZZUTI_YEAR.findall(str(f or ""))
             if 1938 <= int(y) <= 1946]
    return max(years) if years else None


def _pizzuti_fate(row) -> str:
    """The deportation outcome as printed, or -- where the file names a place
    the person was in after liberation and states no death -- a survival of
    the war, read from that field (the author's decision, 2026-09-28; like the
    znaci.org rosters' post-war deaths, and unlike a silence).  Flagged in
    ``extra["survived_after_liberation"]``."""
    printed = row.get("deported_outcome", "") or ""
    if _names_a_place_after_liberation(row) and fate_module.record_fate(
            {"fate": printed}) not in (fate_module.DIED, fate_module.SURVIVED):
        return "preživio"
    return printed


# --------------------------------------------------------------- Auschwitz

AUSCHWITZ_COLUMNS = ("Last Name", "First Name(s)", "Date of Birth", "Date of Death",
                     "Birthplace", "Residence", "Religion")


def load_auschwitz(path: str) -> List[Dict[str, object]]:
    """The surviving Auschwitz death registrations for 1941--1943.

    Requires ``openpyxl``.  The workbook is read row by row rather than loaded
    whole, because the only thing needed from it is seven columns of text.
    """
    try:
        import openpyxl
    except ImportError as exc:
        raise RuntimeError("reading the Auschwitz workbook needs openpyxl: "
                           f"pip install openpyxl ({exc})")
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    rows = sheet.iter_rows(values_only=True)
    header = [str(c or "").strip() for c in next(rows)]
    missing = [c for c in AUSCHWITZ_COLUMNS if c not in header]
    if missing:
        raise ValueError(f"{path}: missing expected columns {missing}; found {header}")
    index = {name: header.index(name) for name in AUSCHWITZ_COLUMNS}

    out = []
    for i, row in enumerate(rows):
        if row is None or not any(row):
            continue
        get = lambda name: str(row[index[name]] or "").strip()
        birth_date, death_date = get("Date of Birth"), get("Date of Death")
        out.append(records.make_record(
            "auschwitz", f"auschwitz/{i:05d}",
            name=get("First Name(s)"),
            surname=get("Last Name"),
            birth_year=_year(birth_date),
            birth_place=GERMAN_PLACES.get(get("Birthplace").strip().lower(),
                                          get("Birthplace")),
            death_year=_year(death_date),
            # the certificate records the death at the camp; the place is not
            # a separate column, it is the source
            death_place="Auschwitz",
            # A death certificate states a death: that is what it is.  Until
            # 2026-09-28 the fate was left empty, and 65,280 certificates were
            # counted as stating nothing about the death (found by a referee's
            # cold read; the author's decision of that day).
            fate="umro",
            # The certificate states a religion, not a nationality; until
            # 2026-09-28 it was filed as the nationality (found by the inquiry
            # of that day).  Kept, under its own name.
            extra={"birth_date": birth_date, "death_date": death_date,
                   "residence": get("Residence"), "religion": get("Religion"),
                   "birth_place_printed": get("Birthplace")},
        ))
    workbook.close()
    return out
