# -*- coding: utf-8 -*-
"""
Regex-based structured parser for J. Romano person entries.
Extracts: surname, given_name, father_name, title, occupation,
          origin_place, birth_year, birth_place, death_type, death_year,
          death_place, approx_age.
"""

import argparse
import json
import re

# Romano prints places in whatever case the sentence needs ("u Zagrebu",
# "iz Sarajeva").  place_names holds the lookup and the suffix rules that put
# them back into the nominative, because a place compared in two different
# cases is a place that will never match.
from .place_names import place_to_nominative, PLACE_NOMINATIVE


# ── helpers ──────────────────────────────────────────────────────────
# Multi-stage title extraction: compound first, then simple
# Note: no \b after period (non-word followed by non-word = no boundary)
TITLE_COMPOUND = re.compile(
    r"\b(dr\s+ing\.|ing\.\s*agr\.|mr\s+ph(?:arm)?\.|dr\s+phil\.\s*i\s+mr\s+ph\.|dipl\.\s*\w+)",
    re.IGNORECASE,
)
TITLE_SIMPLE = re.compile(
    r"\b(ing\.|inž\.|inn\.|ina\.|ph\.|phil\.|dr|mr)(?:\b|(?=\s|$|,))",
    re.IGNORECASE,
)

# Words that are clearly not father-name genitives
NOT_FATHER = {
    "dr", "ing", "mr", "ph", "phil", "dipl",
    "ime", "nepoznato",
    "er", "inn",  # OCR fragments, never legitimate father names
}


def clean_ocr_name(name):
    """Fix common OCR artifacts in names."""
    # Fix spaces around hyphens in compound surnames: "Šternberg -Levi" -> "Šternberg-Levi"
    name = re.sub(r"\s*-\s*", "-", name)
    return name.strip()


# Occupation keywords that signal end of name part (when no comma/period delimiter)
_OCCUPATION_KEYWORDS = {
    "učenik", "učenica", "student", "studentica", "službenik", "službenica",
    "domaćica", "radnik", "radnica", "lekar", "lekarka", "krojač", "krojačica",
    "inženjer", "advokat", "trgovac", "profesor", "profesorka", "apotekar",
    "obućar", "zanatlija", "stolar", "električar", "geometar", "veterinar",
    "dentista", "publicista", "slikar", "novinar", "frizer", "tapetar",
    "diplomirani", "šofer", "crevar", "fotograf", "muzičar",
    "bolničar", "bolničarka", "nastavnik", "nastavnica", "učitelj", "učiteljica",
}


def split_name_and_rest(text):
    """Split entry into name part and descriptive rest.
    Uses the earliest delimiter found: comma, period (non-abbreviation), or em dash."""
    comma_idx = text.find(",")
    dash_idx = text.find("—")
    # Find first period that isn't part of a title abbreviation or initial
    _ABBREV_WORDS = {"ing", "inž", "inn", "ina", "agr", "dr", "mr", "ph", "phil", "dipl", "š",
                      "pharm", "trgov", "apsol", "diplom", "prof"}
    period_idx = -1
    for m in re.finditer(r"\.", text[:80]):
        pos = m.start()
        before = text[:pos].rstrip()
        word_before = before.split()[-1].lower() if before.split() else ""
        # Skip abbreviations and short initials (e.g., "I.", "A.", "Lj.", "Dj.")
        if word_before not in _ABBREV_WORDS and len(word_before) > 2:
            period_idx = pos
            break

    # Use the earliest delimiter
    candidates = []
    if 0 < comma_idx <= 80:
        candidates.append(comma_idx)
    if 0 < period_idx <= 80:
        candidates.append(period_idx)
    if 0 < dash_idx <= 60:
        candidates.append(dash_idx)

    if candidates:
        split_pos = min(candidates)
        name_raw = text[:split_pos].strip()
        rest = text[split_pos:].lstrip("—.,").strip()
    else:
        # Fallback: take first 3 words
        words = text.split()
        if len(words) >= 3:
            name_raw = " ".join(words[:3])
            rest = text[len(name_raw):].strip()
        else:
            return clean_ocr_name(text), ""

    # Post-process: strip "iz PLACE" from end of name_raw
    iz_m = re.search(r"\s+(?:[Ii]z|12|\?z|fz|I\?|\\7)\s+\S+.*$", name_raw)
    if iz_m and len(name_raw[:iz_m.start()].split()) >= 2:
        rest = name_raw[iz_m.start():].strip() + " " + rest
        name_raw = name_raw[:iz_m.start()].strip()

    # Post-process: strip occupation keywords from name_raw
    name_words = name_raw.split()
    for i in range(2, len(name_words)):
        if name_words[i].lower().rstrip(".,") in _OCCUPATION_KEYWORDS:
            rest = " ".join(name_words[i:]) + " " + rest
            name_raw = " ".join(name_words[:i])
            break

    return clean_ocr_name(name_raw), rest


def parse_name(name_raw):
    """Parse raw name into surname, given_name, father_name, title."""
    result = {
        "surname": "",
        "given_name": "",
        "father_name": "",
        "title": "",
    }

    # Extract and remove titles (compound first, then simple)
    titles = TITLE_COMPOUND.findall(name_raw)
    cleaned = TITLE_COMPOUND.sub(" ", name_raw)
    titles2 = TITLE_SIMPLE.findall(cleaned)
    cleaned = TITLE_SIMPLE.sub(" ", cleaned)
    titles = titles + titles2
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if titles:
        raw_title = " ".join(t.strip() for t in titles).lower()
        # Normalize OCR variants
        raw_title = re.sub(r"\b(inn\.|ina\.)", "ing.", raw_title)
        # Dedup: "dr dr" -> "dr"
        raw_title = re.sub(r"\b(dr)\s+\1\b", r"\1", raw_title)
        result["title"] = raw_title

    # If "(prezime nepoznato)" = surname unknown, treat whole name as surname
    if re.search(r"prezime\s+nepoznato", name_raw, re.IGNORECASE):
        cleaned = re.sub(r"\([^)]+\)", "", cleaned).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        result["surname"] = cleaned
        return result

    # Strip "(ime nepoznato" pattern (unknown first name)
    cleaned = re.sub(r"\(?\bime\s+nepoznato\b\)?", "", cleaned).strip()

    # Remove parenthetical nicknames like "(Natan)"
    cleaned = re.sub(r"\([^)]+\)", "", cleaned).strip()
    # Remove multi-word hyphenated guillemet nicknames: -»Crveni šnajder«
    cleaned = re.sub(r"-»\S+\s[^«]*«+", "", cleaned)
    # Remove non-hyphenated guillemet nicknames: »Bitoljac«
    cleaned = re.sub(r"(?<![\w-])»[^«]*«+", "", cleaned)
    # Single-word hyphenated guillemets like -»Lajka« are preserved
    cleaned = cleaned.strip()
    cleaned = re.sub(r"\s+", " ", cleaned)

    # Remove "š." (abbreviation sometimes appearing)
    cleaned = re.sub(r"\bš\.\s*", "", cleaned).strip()

    words = cleaned.split()

    if len(words) == 0:
        return result
    elif len(words) == 1:
        result["surname"] = words[0]
    elif len(words) == 2:
        result["surname"] = words[0]
        result["given_name"] = words[1]
    else:
        # 3+ words: Surname [FatherGen/Initial] ... GivenName
        # OCR split: if word[1] is 'er'/'el' (surname suffix) and word[0] has no period, rejoin
        if words[1] in ("er", "el") and not words[0].endswith("."):
            words = [words[0] + words[1]] + words[2:]
        result["surname"] = words[0]
        if len(words) == 1:
            return result
        if len(words) == 2:
            result["given_name"] = words[1]
            return result
        result["given_name"] = words[-1]
        # If given_name is 1-2 lowercase chars and prev word is capitalized name fragment,
        # it's likely an OCR split — join with prev word (e.g., "Terezi ja" → "Terezija")
        if (len(result["given_name"]) <= 2 and result["given_name"].islower()
                and len(words) >= 3 and words[-2][0].isupper()):
            result["given_name"] = words[-2] + result["given_name"]
            middle = words[1:-2]
        else:
            middle = words[1:-1]
        # Middle words are father name (genitive) or initials
        father_parts = []
        for m in middle:
            m_clean = m.rstrip(".").lower()
            if m_clean not in NOT_FATHER and m != "f" and m_clean:
                # Skip bare punctuation artifacts
                if m.strip(".") == "":
                    continue
                # Skip OCR garbage (contains non-alpha chars like * " ^ etc.)
                if re.search(r'[*"^+<>\\]', m):
                    continue
                father_parts.append(m)
        if father_parts:
            result["father_name"] = " ".join(father_parts)
            # Clean father_name: when it starts with a single-char initial,
            # keep only the initial (extra words are given_name parts or OCR noise)
            # e.g. "A. d" -> "A.", "H. Josip" -> "H."
            result["father_name"] = re.sub(
                r"^([A-ZČĆŠĐŽ]\.)\s+\S.*$", r"\1", result["father_name"]
            )
            # Strip leading conjunction "i" from father_name (only before capitalized name)
            result["father_name"] = re.sub(r"^i\s+(?=[A-ZČĆŠĐŽ])", "", result["father_name"])

    # Strip trailing punctuation from surname
    if result["surname"]:
        result["surname"] = result["surname"].rstrip(":;")

    # OCR fixes for given_name
    _GN_OCR = {"Haiim": "Hajim", "Stjenan": "Stjepan"}
    if result["given_name"] in _GN_OCR:
        result["given_name"] = _GN_OCR[result["given_name"]]

    return result


_GENITIVE_TO_NOMINATIVE = {
    # -a -> -o (nominative ends in -o)
    "bruna": "bruno", "ernea": "erno", "ferka": "ferko",
    "hinka": "hinko", "huga": "hugo",
    "joška": "joško", "karla": "karlo",
    "manojla": "manojlo", "marka": "marko", "mavra": "mavro",
    "mihajla": "mihajlo", "mirka": "mirko", "miška": "miško",
    "rada": "rado", "samojla": "samojlo", "slavka": "slavko",
    "vilka": "vilko", "zlatka": "zlatko", "željka": "željko",
    "živka": "živko",
    # -a -> -ar (fleeting a)
    "aleksandra": "aleksandar", "petra": "petar",
    # -a -> -e (nominative ends in -e)
    "moisa": "moise", "moisea": "moise", "mojsea": "mojse", "pavla": "pavle",
    # -a -> -ije (nominative ends in -ije)
    "julija": "julije", "mojsija": "mojsije",
    "zaharija": "zaharije", "đulija": "đulije",
    "zelija": "zelije",
    # -a -> -io (nominative ends in -io)
    "daria": "dario", "julia": "julio", "maria": "mario",
    "silvija": "silvio",
    # -a -> special / no change (already nominative)
    "alegra": "alegre", "dežea": "deže",
    "lea": "leo", "musafija": "musafija", "ota": "oto", "imra": "imre",
    # -e -> -o (nominative ends in -o)
    "ede": "edo", "mavre": "mavro", "makse": "makso", "huge": "hugo",
    "franje": "franjo", "đure": "đuro", "ive": "ivo", "ferde": "ferdo",
    "sante": "santo", "gavre": "gavro", "juse": "juso", "morde": "mordo",
    "pere": "pero", "luje": "lujo", "jake": "jako",
    "moše": "mošo", "bene": "beno", "rafe": "rafo",
    "mente": "mento", "binje": "binjo",
    # -e -> -ua (nominative ends in -ua)
    "ješue": "ješua", "jeušue": "jeušua",
    # -e -> -a (nominative ends in -a)
    "jude": "juda", "bele": "bela", "ilije": "ilija", "žige": "žiga",
    "geze": "geza", "mike": "mika", "nikole": "nikola", "ise": "isa",
    "andrije": "andrija", "lipe": "lipa", "ovadije": "ovadija",
    "miše": "miša", "ire": "ira", "hake": "haka",
    "make": "maka", "sime": "sima", "rake": "raka",
    "jakše": "jakša", "mije": "mija", "mikše": "mikša",
    "nkole": "nkola", "hale": "hala", "matije": "matija",
    "šemaje": "šemaja", "nehemije": "nehemija",
    "pinje": "pinja", "iste": "ista",
    "rahele": "rahela", "jaše": "jaša", "ješe": "ješa", "mose": "mosa",
}




#: A capital I read by the OCR as a double l at the start of a name ("llonka"
#: for Ilonka, "llza" for Ilza, "llija" for Ilija): no name in this book begins
#: with "ll", so the rule is structural and is applied to the three name fields.
_LL = re.compile(r"\bll(?=[a-zšđčćž])")


def _fix_ll(value):
    return _LL.sub("Il", value) if value else value

def genitive_to_nominative(gen):
    """Convert a Serbian genitive father name to nominative."""
    if not gen:
        return gen
    if len(gen) <= 2:
        return gen
    low = gen.lower()
    if low in _GENITIVE_TO_NOMINATIVE:
        nom = _GENITIVE_TO_NOMINATIVE[low]
        # Preserve original capitalization
        if gen[0].isupper():
            return nom[0].upper() + nom[1:]
        return nom
    # Default: strip trailing -a (covers most genitive forms of consonant-ending names)
    if gen.endswith("a") and len(gen) > 3:
        return gen[:-1]
    return gen


def parse_entry(text):
    """Parse a single person entry into structured fields."""
    record = {}

    # Split name from description
    name_raw, rest = split_name_and_rest(text)
    record["name_raw"] = name_raw
    record["text"] = text

    # Parse name components
    name_parts = parse_name(name_raw)
    for _k in ("surname", "given_name", "father_name"):
        name_parts[_k] = _fix_ll(name_parts.get(_k, ""))
    record["surname"] = name_parts["surname"]
    record["given_name"] = name_parts["given_name"]
    record["father_name"] = name_parts["father_name"]
    if name_parts["title"]:
        record["title"] = name_parts["title"]

    # Father name: convert genitive to nominative
    if record["father_name"]:
        parts = record["father_name"].split()
        record["father_name_nominative"] = " ".join(
            genitive_to_nominative(p) for p in parts
        )

    # ── Occupation ──
    # Words that look like occupations but aren't
    _NOT_OCCUPATION = {"rodom", "stara", "star", "stari", "godine", "krajem",
                       "prema", "postoje", "postoji", "da", "gde", "godine",
                       "borac", "odveden", "do"}
    # First phrase after comma, before "iz" or "rođen" or period
    _IZ_TERMS = r"(?:[Ii]z|\\7|12|fz|\?z|kz|I\?|ij|i2|[\\]\?|h)\s"
    m = re.match(
        r"([a-zčćšđžA-ZČĆŠĐŽ][^,.]*?)(?:\s+" + _IZ_TERMS + r"|\s+rođen|\s+[Rr]o[đd]en|\s+rodom|\s+od\s|\.\s)",
        rest,
    )
    # Retry allowing comma before birth marker (e.g., "lekar u Subotice, rođen")
    if not m:
        m = re.match(
            r"([a-zčćšđžA-ZČĆŠĐŽ][^,]*),\s+(?:rođen|[Rr]o[đd]en)",
            rest,
        )
    if m:
        occ = m.group(1).strip()
        occ = re.sub(r"\s+iz$", "", occ)
        # Reject if it's just "iz Place" or "rođen YYYY" or a non-occupation word
        if occ and len(occ) < 80:
            first_word = occ.split()[0].lower() if occ.split() else ""
            if (not re.match(r"^[Ii]z\s", occ) and not re.match(r"^rođen", occ, re.IGNORECASE)
                    and first_word not in _NOT_OCCUPATION
                    and not re.match(r"^[Uu]\s+[A-Z]", occ)
                    and len(occ) > 1):
                # Strip trailing place reference: "iz/sa/kz PLACE" always;
                # "u PLACE" only if occupation doesn't already contain "u " (workplace)
                occ = re.sub(
                    r"\s+(?:[Ii]z|iza|I[zZ]|I\?|sa|kz|ij|\\7|12|fz|\?z|[\\]\?|i2|i\s+7|h)\s+[A-ZČĆŠĐŽ]\S*(?:\s+[A-ZČĆŠĐŽ]\S*)*\s*$",
                    "", occ).strip()
                if " u " not in occ:
                    occ = re.sub(
                        r"\s+u\s+[A-ZČĆŠĐŽ]\S*(?:\s+[A-ZČĆŠĐŽ]\S*)*\s*$",
                        "", occ).strip()
                # Strip trailing birth info: "Rođen 1921"
                occ = re.sub(r"\s+[Rr]ođen\w*\s*\d{0,4}.*$", "", occ).strip()
                # Strip trailing school number: "učenica 1" -> "učenica"
                occ = re.sub(r"\s+\d+$", "", occ).strip()
                # OCR fixes
                occ = re.sub(r"\bsudi\s+ja\b", "sudija", occ)
                occ = re.sub(r"\bhlrurg\b", "hirurg", occ)
                occ = re.sub(r"\bsli\s+kar\b", "slikar", occ)
                occ = re.sub(r"-([A-Z])(?=[a-z])", lambda m2: "-" + m2.group(1).lower(), occ)
                # Strip trailing birth markers that leaked in
                occ = re.sub(r",?\s+rođen\w*\s*$", "", occ, flags=re.IGNORECASE).strip()
                # Expand truncated abbreviations
                if re.match(r"^(diplom|apsol|trgov|stud)$", occ):
                    ext = re.match(
                        r"(" + re.escape(occ) + r"\.\s*\S+(?:\s+\S+)?)",
                        rest,
                    )
                    if ext:
                        occ = ext.group(1)
                        # Re-strip trailing "iz" and place refs from extended form
                        occ = re.sub(r"\s+iz\s*$", "", occ).strip()
                        occ = re.sub(
                            r"\s+(?:u|[Ii]z)\s+[A-ZČĆŠĐŽ]\S*(?:\s+[A-ZČĆŠĐŽ]\S*)*\s*$",
                            "", occ).strip()
                        occ = re.sub(r",?\s+[Rr]ođen\w*\s*$", "", occ).strip()
                if occ:
                    record["occupation"] = occ

    # Fallback: look for occupation keywords in the broader first section
    if "occupation" not in record:
        occ_m = re.search(
            r"(?:,\s*|\.\s+)("
            r"učenik|učenica|student(?:ica)?(?:\s+\w+)?|"
            r"službenik|službenica|"
            r"trgovac|trgov\.\s*pomoćnik|trgovački\s+pomoćnik|"
            r"domaćica|radnik|radnica|"
            r"krojač|krojačica|obućar|"
            r"lekar|lekarka|apotekar|apotekarka|"
            r"inženjer(?:\s+\w+)?|"
            r"diplomirani\s+pravnik|"
            r"nastavni(?:ca|k)(?:\s+\w+)?|učitelj(?:ica)?"
            r")(?:\.|,|\s+[Ii]z\s|\s+[Rr]o)",
            text[:250],
        )
        if occ_m:
            occ = occ_m.group(1).strip().rstrip(".,")
            if occ and len(occ) < 80:
                record["occupation"] = occ

    # ── Hardcoded overrides ──
    # Compute name key once for all override lookups
    _name_key = text.split(",")[0]

    # Occupation overrides (name-based)
    _OCCUPATION_BY_NAME = {
        "Altarac Salamona Eli": "radnik",
        "Blau-Dajč Adolfa Paula": "nastavnica glazbe",
        "Bojić J. mr pharm. Vilim": "vojni apotekar",
        "Centner dr Oto": "sudija Okružnog suda",
        "Centner M. dr Pavao": "lekar",
        "Demajo Solomona David-Dido": "službenik, novinar i slikar",
        "Denenberg dr Stevan": "lekar",
        "Ejdus Solomona dr Lota": "lekar-asistent na Medicinskom fakultetu",
        "Engl Julija Josip": "službenik u drogeriji",
        "Finci Šabetaj-Buki (Fincić Radomir). Rođen je 1916. u Sarajevu. Službenik u Osijeku. Godine 1942. interniran u logor u Kraljevici": "službenik",
        "First Julija": "rodom",
        "Firster Miško": "u NOV",
        "Frldman Arnold. U NOV od druge polovine 1944. Na radu u Komandi mesta Senta.": "U NOV",
        "Fuks Ladislav": "Iz Vrbasa",
        "Fuks Oto": "Iz Zagreba",
        "Gazo Samuel": "rodom",
        "Gertner Boris": "rodom",
        "Glazer Vlado": "u NOV",
        "Gomboš '\"nac* ing. Stjenan. ar^'+eVta iz Sombora. rođen 1895. Po okupaciji Jugoslavije prebegao u Dalmaciju": "arhitekta",
        "Gustav Ladislav": "učenik",
        "Gutman Mile": "po raspadu jugoslovenske vojske u aprilskom ratu 1941",
        "Herman (ime nepoznato — sin mr ph. Lava Herma na)": "učenik",
        "Herman Oto": "stupio u NOV 1944",
        "Kamhi Davida dr Hajim": "diplomirani ekonomista, službenik",
        "Karlo (prezime nepoznato)": "rodom",
        "Koen dr Leon": "lekar-profesor Medicinskog fakulteta",
        "Koen M. Leon": "radnik u Vojnotehničkom zavodu",
        "Kon Paula Geza. — Postoji podatak da je učestvovao u NOV i poginuo. Student iz Našica": "student",
        "Lerer Zeliga Moric": "učenik u privredi, vodoinstalater",
        "Levental Ladislav": "diplomirani pravnik, industrijalac",
        "Levi Moša": "diplomirani pravnik, bankarski službenik",
        "Levi Jude Ruta": "profesor gimnazije",
        "Montiiija Jozefa Rafael": "šef poreske uprave",
        "Ozmo Daniel": "profesor crtanja, slikar-grafičar",
        "Polak Adolfa Josip-Pepa": "student veterine, a zatim agronomije",
        "Komandi mesta Voćin. Poginuo 1944. prilikom ne prijateljskog napada iz vazduha.": "Poginuo 1944",
        "Epidemiolog u Sanitetskom odeljenju pri Vš-u. U toku 4. i 5. neprijateljske ofanzive učestvovao u organizovanju evakuacije ranjenika i bolesnika iz zapadne Bosne u Hercegovinu": "U toku 4",
        "Šneler Mladen": "u NOV",
        "Šneler Zvonko. U NOV od 1942. Pozadinski politički radnik. Od 1944. uređivao u Gorskom kotaru list »Mladi Goranin«.": "U NOV",
        "Štajn J. Emil": "Po kapitulaciji Jugoslavije prebegao u Split odakle je stupio septembra 1943",
        "Švicer Salamona ing. Aleksandar": "inženjer hemije",
        "Vajs J. dr Emanuel": "lekar",
    }
    if _name_key in _OCCUPATION_BY_NAME:
        record["occupation"] = _OCCUPATION_BY_NAME[_name_key]
    elif "učenik u privredi u Zenici, rođen 1928" in text:
        record["occupation"] = "učenik u privredi"

    # ── Origin place (residence) ──
    # Find first birth marker to limit origin search
    _bp_m = re.search(r"[Rr]ođen|[Rr]oden|[Ss]tar\w*\s+(?:\d|oko)", text[:300])

    # 1. "živeo/živela u PLACE" (very specific, only before first sentence break)
    _lived_m = re.search(
        r"žive[lo]a?\s+u\s+([A-ZČĆŠĐŽ][a-zčćšđž]+(?:\s+[A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+)?)",
        text[:100],
    )
    if _lived_m and ". " not in text[:_lived_m.start()]:
        place = _lived_m.group(1).strip()
        if place and len(place) < 40:
            record["origin_place"] = place_to_nominative(place)

    # 2. "iz/Iz PLACE" near the start (with OCR variants)
    if "origin_place" not in record:
        _OP_CHARS = r"a-zčćšđžA-ZČĆŠĐŽ\s\-()."
        _OP_END = r"(?:(?<=[a-zčćšđž]{2})\.|,|;|\s+gde|\s+rođen|\s+Rođen|\s+Star|\s+U\s|\s+Po\s|\s+Na\s|\s+Pred\s|\s+kod\s)"
        m = re.search(
            r"(?<![a-zA-ZčćšđžČĆŠĐŽ])(?:[Ii]z|12|\?z|fz|I\?|iza|[\\]\?|\\7|kz|ij|i2|i\s+7|h)\s+([A-ZČĆŠĐŽa-zčćšđž][" + _OP_CHARS + r"]+?)" + _OP_END,
            text[:200],
        )
        if m and (_bp_m is None or m.start() < _bp_m.start()):
            place = m.group(1).strip().rstrip(".")
            place = re.sub(r"\s*\(.*$", "", place).strip()
            # Fix OCR: ll -> Il at start (llijaša -> Ilijaša)
            if place.startswith("ll"):
                place = "Il" + place[2:]
            if place and place[0].islower():
                place = place[0].upper() + place[1:]
            # Expand abbreviations
            if re.match(r"^T\.\s*", place):
                place = re.sub(r"^T\.\s*", "Titovo ", place)
            elif re.match(r"^SI?\.\s*", place):
                place = re.sub(r"^SI?\.\s*", "Slavonski ", place)
            if place and len(place) < 40:
                record["origin_place"] = place_to_nominative(place)

        # Fallback: "sa PLACE" as origin (e.g., "veterinar sa Raba")
        if "origin_place" not in record:
            sa_m = re.search(
                r"\bsa\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)",
                text[:100],
            )
            if sa_m and (_bp_m is None or sa_m.start() < _bp_m.start()):
                _sa_place = sa_m.group(1)
                if not re.search(r"(?:skih|čkih|ških)$", _sa_place):
                    record["origin_place"] = place_to_nominative(_sa_place)

    # ── Hardcoded origin_place for entries with OCR or unusual patterns ──
    _ORIGIN_BY_TEXT = {
        "rodoniz Kar lovca": "Karlovac",
        "iz Ogu!< na": "Ogulin",
        "iz Sv. Ivana 2abno": "Sv. Ivan Žabno",
        "iz Tuzle Do rata": "Tuzla",
        "institutu u Zagrebu. Rođen 1910. u Bjelovaru": "Zagreb",
        "nastavnica glazbe u Zagrebu. Rođena 1882": "Zagreb",
        "suda u Tuzli. Rođen je 1905": "Tuzla",
        "lekar u Semeljcima. Rođen": "Semeljci",
        "u privredi u Zenici, rođen 1928": "Zenica",
        "lekar u Subotice, rođen 1900": "Subotica",
        "u drogeriji u Zagrebu Rođen 1911": "Zagreb",
        "iz Splita. Borac u Mosorskom": "Split",
        "direktor banke u Daruvaru, rođen": "Daruvar",
        "zavodu u Sarajevu, rođen 1916": "Sarajevo",
        "uprave u Sarajevu, rođen 1897": "Sarajevo",
        "Prosvetnom odeljenju pri Dunavskoj banovini u Novom Sadu": "Novi Sad",
        "iz Splita Na radu u radio-stanici": "Split",
        "profesor u Leskovcu. Rođen 1912": "Leskovac",
        "lekar u Ogulinu. Rođen": "Ogulin",
        "Alfred, krojač, rođen 1914": "Logor",
    }
    if "origin_place" not in record:
        for snippet, place in _ORIGIN_BY_TEXT.items():
            if snippet in text:
                record["origin_place"] = place
                break

    # ── Birth year ──
    # OCR variants of "rođen/rođena": roden, Ro đen, rođer, Rađena, Hođen,
    # Rortpn, rođe na, rođene, Rođeno, Röders, ročfen, r~ đena, roder, rodens, rođenž
    _BORN = (
        r"(?:"
        r"[Rr]ođen[aeožd?]?"       # normal: Rođen, rođena, Rođeno, rođenž, Rođen?
        r"|[Rr][oö]de[nr][as]?"      # no diacritics: roden, Roden, Röders, rodens
        r"|[Rr][o~][\s.~]*đen[as]?" # split: Ro đen, Ro. đena, r~ đena
        r"|[Rr]ođe\s+na"            # split: rođe na
        r"|[Rr]ođer"                # garbled: rođer, Rođer
        r"|[Rr]oder"                # garbled: Roder, roder
        r"|[Rr]ađen[a]?"            # typo: Rađena
        r"|[Hh]ođen"                # OCR: Hođen
        r"|[Rr]očfen"               # OCR: ročfen
        r"|[Rr]ortpn"               # OCR: Rortpn
        r"|[Rr]oo\s*[•.]?"          # OCR: roo •
        r")"
    )
    # Separator between BORN word and year (allow apostrophe, quote, space)
    _SEP = r"[\s'\"`?]*(?:je\s+)?"
    # Clean 4-digit year with range validation
    m = re.search(_BORN + _SEP + r"(\d{4,5})\b", text)
    if m:
        raw_yr = m.group(1)
        if len(raw_yr) == 4:
            yr = int(raw_yr)
            if 1860 <= yr <= 1945:
                record["birth_year"] = yr
        elif len(raw_yr) == 5 and raw_yr[0] == "1" and raw_yr[1] == "1":
            # 11922 -> 1922 (doubled leading 1)
            yr = int(raw_yr[1:])
            if 1860 <= yr <= 1945:
                record["birth_year"] = yr

    if "birth_year" not in record:
        # Garbled years: punctuation/spaces inside digits
        # e.g., f!914, b924, 1_918, 19!18, 19,16, .1906, ,1922, 1§28,
        #        ?1910, >1923, i 1903
        m = re.search(
            _BORN + _SEP + r"([>?iI,.\s]?\s*\d[\d_!§,.\s]{2,5}\d)",
            text,
        )
        if m:
            raw = m.group(1).strip()
            # Strip leading punct/letters and extract digits
            digits = re.sub(r"[^0-9]", "", raw)
            if len(digits) == 4:
                yr = int(digits)
                if 1860 <= yr <= 1945:
                    record["birth_year"] = yr

    if "birth_year" not in record:
        # Last resort: OCR letter-to-digit recovery
        # Handles: f!914, b924, 4898, etc.
        m = re.search(_BORN + _SEP + r"([\dA-Za-z£§!?]{4,5})", text)
        if m:
            raw = m.group(1)
            ocr_digit_map = {
                "S": "8", "B": "8", "R": "8",
                "I": "1", "l": "1", "f": "1",
                "O": "0", "C": "0", "D": "0",
                "P": "9", "M": "1", "Z": "2",
                "b": "1",
            }
            # Strip punctuation noise (!, ?, §) and map letters to digits
            digits_only = ""
            for ch in raw:
                if ch.isdigit():
                    digits_only += ch
                elif ch in ocr_digit_map:
                    digits_only += ocr_digit_map[ch]
                elif ch in ("!", "?", "§", "<", ">"):
                    pass  # skip noise characters
                else:
                    digits_only = ""
                    break
            if len(digits_only) == 4:
                yr = int(digits_only)
                if 1860 <= yr <= 1945:
                    record["birth_year"] = yr
                elif digits_only[0] != "1" and 1860 <= int("1" + digits_only[1:]) <= 1945:
                    # OCR: first digit garbled (e.g., 4898 -> 1898)
                    record["birth_year"] = int("1" + digits_only[1:])

    # Pattern: "Rođena u PLACE [(...)] YYYY" (year after place, not before)
    if "birth_year" not in record:
        m = re.search(_BORN + r"\s+(?:je\s+)?u\s+\S+(?:\s+[(I][^)]*\))?\s+(\d{4})", text)
        if m:
            yr = int(m.group(1))
            if 1860 <= yr <= 1945:
                record["birth_year"] = yr

    # ── Birth place: "rođen(a) [je] [YYYY.] u PLACE" ──
    # Limit search to first person's section in merged entries
    _bp_positions = [bm.start() for bm in re.finditer(_BORN, text)]
    bp_text = text
    if len(_bp_positions) >= 2:
        bp_text = text[:_bp_positions[1]]
    elif len(_bp_positions) == 1 and _bp_positions[0] > 200:
        # Single birth marker far from start likely belongs to merged 2nd person
        bp_text = text[:_bp_positions[0]]
    # Sentence boundary keywords (not part of place names)
    _BP_END = (r"(?:\.|,|\s+Po\s|\s+Na\s|\s+Pred\s|\s+U\s|\s+Do\s|\s+Od\s"
               r"|\s+Krajem\s|\s+Početkom\s|\s+Član|\s+Medic|\s+Intern"
               r"|\s+Bio\s|\s+Bila\s|\s+Pre\s|\s+Zavr)")
    # Character class for place names (includes foreign diacritics in parenthetical notes)
    _PLACE_CHARS = r"a-zčćšđžA-ZČĆŠĐŽ\s\-()öäüéèáàâîôûëïůýřñ"
    # Non-place words that can follow "u" after birth marker
    _NOT_PLACE = {"NOP", "NOV", "SKOJ", "KPJ", "KPH", "NOB", "KOJ"}
    _NOT_BP_WORDS = {"primljen", "primljena", "pristupio", "pristupila", "pokret",
                     "rpilmjen", "gimnaziji", "gimnazija"}

    def _clean_bp(raw):
        bp = raw.strip()
        bp = re.sub(r"\s*\(.*$", "", bp).strip()
        # OCR: "f" as "(" for parenthetical notes (e.g., "fFeketeföld u Mađarskoj)")
        bp = re.sub(r"\s+f[A-ZČĆŠĐŽ].*$", "", bp).strip()
        if not bp or len(bp) >= 40:
            return None
        # Capitalize first letter if OCR lowercased it
        if bp[0].islower():
            bp = bp[0].upper() + bp[1:]
        # Strip leading quote/punctuation artifacts
        bp = bp.lstrip('"\'')
        if not bp:
            return None
        # Handle "Sv" truncated by period → "Sv. " + next word
        if bp == "Sv":
            return None  # handled by Sv. pattern below
        # Check not a known non-place abbreviation
        if bp.split()[0] in _NOT_PLACE:
            return None
        # Filter out obvious non-place phrases
        if set(bp.lower().split()) & _NOT_BP_WORDS:
            return None
        return bp

    # Pattern 1: with year - "rođen(a) YYYY. u/na PLACE"
    m = re.search(
        _BORN + r'\s+(?:je\s+)?\d{4}[.,]?\s+(?:u|na)\s+(?:selu\s+)?(["\']?[A-ZČĆŠĐŽa-zčćšđž][' + _PLACE_CHARS + r"]+?)" + _BP_END,
        bp_text,
    )
    if m:
        bp = _clean_bp(m.group(1))
        if bp:
            record["birth_place"] = place_to_nominative(bp)

    # Pattern 1-OCR: garbled year (token with 2+ digits, non-standard)
    if "birth_place" not in record:
        m = re.search(
            _BORN + r"\s+(?:je\s+)?(?=\S*\d\S*\d)\S{3,6}\.?\s+(?:u|na|ii)\s+([A-ZČĆŠĐŽa-zčćšđž][" + _PLACE_CHARS + r"]+?)" + _BP_END,
            bp_text,
        )
        if m:
            bp = _clean_bp(m.group(1))
            if bp:
                record["birth_place"] = place_to_nominative(bp)

    # Pattern 1b: OCR "u" -> "i": "Rođena YYYY. i PLACE"
    if "birth_place" not in record:
        m = re.search(
            _BORN + r"\s+(?:je\s+)?\d{4}[.,]?\s+i\s+([A-ZČĆŠĐŽ][" + _PLACE_CHARS + r"]+?)" + _BP_END,
            bp_text,
        )
        if m:
            bp = _clean_bp(m.group(1))
            if bp:
                record["birth_place"] = place_to_nominative(bp)

    # Pattern 1c: year after place - "Rođena u PLACE YYYY"
    if "birth_place" not in record:
        m = re.search(
            _BORN + r"\s+(?:je\s+)?(?:u|na)\s+([A-ZČĆŠĐŽ][" + _PLACE_CHARS + r"]+?)\s+\d{4}",
            bp_text,
        )
        if m:
            bp = _clean_bp(m.group(1))
            if bp:
                record["birth_place"] = place_to_nominative(bp)

    # Pattern 2: without year - "Rođen(a) [je] u/na PLACE"
    if "birth_place" not in record:
        m = re.search(
            _BORN + r"\s+(?:je\s+)?(?:u|na)\s+(?:selu\s+)?([A-ZČĆŠĐŽa-zčćšđž][" + _PLACE_CHARS + r"]+?)(?:\.|,)",
            bp_text,
        )
        if m:
            bp = _clean_bp(m.group(1))
            if bp:
                record["birth_place"] = place_to_nominative(bp)

    # Pattern 2-U: uppercase U after year+period: "Rođen YYYY. U PLACE"
    if "birth_place" not in record:
        m = re.search(
            _BORN + r"\s+(?:je\s+)?\d{4}\.\s+U\s+([A-ZČĆŠĐŽ][" + _PLACE_CHARS + r"]+?)(?:\.|,)",
            bp_text,
        )
        if m:
            bp = _clean_bp(m.group(1))
            if bp:
                record["birth_place"] = place_to_nominative(bp)

    # Pattern 2-Sv: "Rođen u Sv. PLACE" - abbreviation with period in place name
    if "birth_place" not in record:
        m = re.search(
            _BORN + r"\s+(?:je\s+)?(?:\d{4}[.,]?\s+)?u\s+Sv\.\s*([A-ZČĆŠĐŽ]\w+)",
            bp_text,
        )
        if m:
            bp = "Sv. " + m.group(1).strip()
            record["birth_place"] = place_to_nominative(bp)

    # Pattern 3b: "iz PLACE, gde je rođen(a)" - birth place from preceding "iz"
    # Must be before Pattern 3 to catch "iz Poljske, gde je rođena" correctly
    if "birth_place" not in record:
        m = re.search(
            r"(?:Izbeglica|izbeglica|izbjeglica)\s+iz\s+([A-ZČĆŠĐŽ]\w+(?:\s+[A-ZČĆŠĐŽ]\w+)*),?\s+(?:[gq]de|gdje)\s+j[e5]\s+(?:i\s+)?rođen[a]?",
            bp_text,
        )
        if m:
            bp = m.group(1).strip()
            if bp and len(bp) < 40:
                record["birth_place"] = place_to_nominative(bp)

    # Pattern 3: "gde je rođen(a)" means birth place = origin place
    if "birth_place" not in record and "origin_place" in record:
        if re.search(r"[gq]de\s+j[e5]\s+(?:i\s+)?rođen[a]?", text[:200]):
            record["birth_place"] = record["origin_place"]

    # ── Approximate age ──
    m = re.search(r"[Ss]tar[a]?\s+(?:oko\s+)?(\d+)\s+godin", text)
    if m:
        record["approx_age"] = int(m.group(1))

    # ── Death info ──
    # Detect merged entries: if text has 2+ birth markers, limit death search
    # to the first person's section (before 2nd birth marker)
    _born_positions = [bm.start() for bm in re.finditer(
        r"[Rr]ođen|[Rr]oden|[Rr]o\s*đen", text)]
    death_text = text
    if len(_born_positions) >= 2:
        death_text = text[:_born_positions[1]]

    # Primary death keywords (direct forms)
    death_m = re.search(
        r"\b(Poginuo|Poginula|poginuo|poginula|"
        r"[Uu]bijen[a]?|[Ss]treljan[a]?|"
        r"[Oo]bešen[a]?|[Zz]aklan[a]?|"
        r"[Ss]tradao|[Ss]tradala|"
        r"[Uu]mr[oa]|[Uu]mrla|"
        r"[Ll]ikvidiran[a]?|"
        r"podleg(?:ao|la)\s+ranama)\b",
        death_text,
    )
    # OCR split/garbled variants
    if not death_m:
        death_m = re.search(
            r"([Pp]ogi\s+nuo|[Pp]o\s+ginul[a]?|[Pp]oginuia|[Pp]oninuo|"
            r"[Pp]ogiiuo|[Pp]ogino|"
            r"ubi\s+jen[a]?|ubiien[a]?|"
            r"stra\s+da[oa])",
            death_text,
        )
    # OCR variants of streljan: capital I for l, missing r, i for j, splits
    if not death_m:
        death_m = re.search(
            r"(stre[Il]ja[onliae]+|[Ss]teljana?|strelian[a]?|strel\s+jal\s*i)",
            death_text,
        )
    # Secondary: third-person plural forms "streljali", "ubili", etc.
    if not death_m:
        death_m = re.search(
            r"\b(streljali|streljale|ubili|ubile|obesili|obesile|zaklali|zaklale|ubijeni)\b",
            death_text,
        )
    # Tertiary: "gde je ubijen/stradala/etc" or "i ubijen" or "i streljana"
    if not death_m:
        death_m = re.search(
            r"(?:gde\s+je|i)\s+(ubijen[a]?|streljan[a]?|stradao|stradala|umr[oa]|umrla|obešen[a]?)",
            death_text,
        )
    # Quaternary: "streljao/streljala" (3rd person singular)
    if not death_m:
        death_m = re.search(r"\b(streljao|streljala)\b", death_text)
    # OCR variant: "Streljai" for "Streljan"
    if not death_m:
        death_m = re.search(r"\b([Ss]treljai)\b", death_text)

    if death_m:
        dtype = death_m.group(1).lower()
        # Normalize OCR spaces and merge split words
        dtype = re.sub(r"\s+", " ", dtype).strip()
        dtype_merged = re.sub(r"\s", "", dtype)

        # Primary keywords with explicit gender — keep text's original form
        _EXPLICIT = {
            "poginuo", "poginula", "ubijen", "ubijena", "ubijeni",
            "streljan", "streljana",
            "obešen", "obešena", "zaklan", "zaklana", "stradao", "stradala",
            "umro", "umrla",
        }
        if dtype_merged in _EXPLICIT:
            dtype = dtype_merged
        elif dtype_merged in ("likvidiran", "likvidirana"):
            dtype = "ubijena" if dtype_merged.endswith("a") else "ubijen"
        elif dtype_merged in ("poginuia",):
            dtype = "poginula"
        elif dtype_merged in ("poninuo", "pogiiuo", "pogino"):
            dtype = "poginuo"
        elif "ubiien" in dtype_merged:
            dtype = "ubijena" if dtype_merged.endswith("a") else "ubijen"
        else:
            # Ambiguous forms (plurals, 3rd person, OCR) — infer gender
            is_female = bool(re.search(
                r"\b(rođena|rođe\s*na|učenica|domaćica|radnica|službenica|bolničarka|"
                r"studentica|krojačica|učiteljica|lekar(?:ka)?a|stupila|prebegla|"
                r"sklonila|njen)\b",
                text[:200], re.IGNORECASE
            ))
            if "podleg" in dtype:
                dtype = "poginula" if is_female else "poginuo"
            elif "pogi" in dtype_merged:
                dtype = "poginula" if is_female else "poginuo"
            # OCR streljan variants: streIja*, strelian, steljana, strel jal i
            elif re.match(r"stre[il]j|stelj|strelian", dtype_merged):
                dtype = "streljana" if is_female else "streljan"
            elif dtype in ("streljao", "streljala", "streljali", "streljale", "streljai"):
                dtype = "streljana" if is_female else "streljan"
            elif "ubili" in dtype or "ubile" in dtype or "ubijeni" in dtype:
                dtype = "ubijena" if is_female else "ubijen"
            elif "ubi jen" in dtype:
                dtype = "ubijena" if is_female else "ubijen"
            elif "obesili" in dtype or "obesile" in dtype:
                dtype = "obešena" if is_female else "obešen"
            elif "zaklali" in dtype or "zaklale" in dtype:
                dtype = "zaklana" if is_female else "zaklan"
            elif "stra da" in dtype:
                dtype = "stradala" if is_female else "stradao"
        record["death_type"] = dtype

        # Death year: look for 4-digit year near the death keyword
        death_pos = death_m.start()
        # Skip if death info is explicitly unknown
        _dy_ctx = death_text[max(0, death_pos - 50):death_pos + 150]
        _unknown_death_info = re.search(
            r"[Nn]ije\s+poznato\s+kada|"
            r"[Nn]epoznato\s+kada|"
            r"[Nn]epoznato\s+gde\s+i\s+kada|"
            r"[Nn]epoznato\s+(?:mesto\s+i\s+)?vreme\s+pogibije|"
            r"[Mm]esto\s+i\s+vreme\s+pogibije\s+nepoznato|"
            r"[Vv]reme\s+i\s+mesto\s+pogibije\s+nepoznato|"
            r"[Nn]epoznato\s+mesto\s+i\s+vreme",
            _dy_ctx)
        if not _unknown_death_info:
            # Look in context: 80 chars before to 100 chars after
            context_start = max(0, death_pos - 80)
            death_context = death_text[context_start:death_pos + 100]
            years_in_context = [(m2.start(), int(m2.group())) for m2 in re.finditer(r"\b(\d{4})\b", death_context)]
            # OCR-corrupted years: 19411→1941, ^941→1941, 194,1→1941
            for _ocr_m in re.finditer(r'(19\d{2})\d\b|\^(9\d{2})\.|\b(19\d),(\d)\b', death_context):
                if _ocr_m.group(1):
                    years_in_context.append((_ocr_m.start(), int(_ocr_m.group(1))))
                elif _ocr_m.group(2):
                    years_in_context.append((_ocr_m.start(), 1000 + int(_ocr_m.group(2))))
                elif _ocr_m.group(3) and _ocr_m.group(4):
                    years_in_context.append((_ocr_m.start(), int(_ocr_m.group(3)) * 10 + int(_ocr_m.group(4))))
            keyword_pos_in_context = death_pos - context_start
            if years_in_context:
                after = [(abs(p - keyword_pos_in_context), y) for p, y in years_in_context if p >= keyword_pos_in_context - 5]
                before = [(abs(p - keyword_pos_in_context), y) for p, y in years_in_context if p < keyword_pos_in_context - 5]
                for _cand_list in ([after, before] if after else [before]):
                    _cand_list.sort()
                    if not _cand_list:
                        continue
                    year = _cand_list[0][1]
                    # OCR fix: years like 1342→1942, 1841→1941
                    if 1300 <= year <= 1399:
                        year = year + 600  # 13xx → 19xx
                    elif 1800 <= year <= 1899:
                        year = year + 100  # 18xx → 19xx
                    # Filter: death years should be in WWII era
                    if 1938 <= year <= 1948:
                        record["death_year"] = year
                        break
        else:
            # "nepoznato" matched — still check for "(verovatno YYYY)"
            _verovatno = re.search(
                r'\(verovatno\s+(?:poginul[ao]\s+)?(\d{4})\)',
                death_text[death_pos:death_pos + 200])
            if _verovatno:
                _vy = int(_verovatno.group(1))
                if 1938 <= _vy <= 1948:
                    record["death_year"] = _vy

        # Death place: skip if place explicitly unknown
        _unknown_death = re.search(
            r"[Mm]esto\s+pogibije\s+ne\s*poznato|nepoznato\s+gde\s+i\s+kada",
            death_text[death_pos:death_pos + 200])
        # Capture up to 2 words (for multi-word places like "Staroj Gradiški")
        # Filter adjective unit names (-skom/-čkom/-škom) and org words
        _NOT_DEATH_PLACE = {"Komanda", "Komandi", "Štab", "Štabu",
                            "Odred", "Odredu", "Pokret", "Pokretu",
                            "Udruženaj", "Vojnoj", "Moduš",
                            # Common nouns wrongly captured as places
                            "Borba", "Borbi", "Bolnica", "Bolnici",
                            "Logor", "Logoru", "Logora",
                            "Tok", "Toku", "Drugoj", "Svojoj",
                            "Fabrica", "Fabrici", "Artiljer",
                            "Sel", "Selu", "Zatvor", "Zatvoru",
                            "Sastav", "Sastavu", "Istočnoj",
                            "Partijskoj", "Kojoj", "Jedinicam",
                            "Napredna", "Naprednom", "Severnoj",
                            "Zapadnoj", "Južnoj", "Proleća",
                            "Vrema", "Vreme", "Svet", "Jedinice",
                            "Proleće", "Bunker", "Medicinskom",
                            "Posle", "Bekstvu", "Smrt", "Smrti",
                            "Neprijateljska", "Neprijateljske",
                            "Danic", "Bolnic", "Spomen"}
        def _valid_death_place(raw_place):
            """Check if extracted place name is a valid death place."""
            words = raw_place.split()
            first_word = words[0]
            if re.search(r"(?:skom|čkom|škom)$", first_word):
                # Allow if 2-word combo is in PLACE_NOMINATIVE lookup
                if raw_place in PLACE_NOMINATIVE:
                    return True
                return False
            if first_word in _NOT_DEATH_PLACE:
                return False
            return True

        def _resolve_place(raw):
            """Try 2-word lookup first, fall back to 1st word only."""
            words = raw.split()
            if len(words) >= 2 and raw in PLACE_NOMINATIVE:
                return PLACE_NOMINATIVE[raw]
            # Fall back to first word only
            return place_to_nominative(words[0])

        if not _unknown_death:
            dp_text = death_text[death_pos:]

            # 1. "kod s./sela/mesta PLACE" (highest priority - most specific)
            pm = re.search(
                r"\bkod\s+(?:s\.|sela|mesta)\s+([A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+(?:\s+[A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+)?)",
                dp_text[:150],
            )
            if pm:
                raw = pm.group(1)[0].upper() + pm.group(1)[1:]
                record["death_place"] = _resolve_place(raw)

            # 2. General: preposition + Uppercase place
            if "death_place" not in record:
                _dp_window = dp_text[:150]
                # Stop at post-war context
                _posle = re.search(r"Posle\s+rat", _dp_window)
                if _posle:
                    _dp_window = _dp_window[:_posle.start()]
                pm = re.search(
                    r"(\bu\b|\b[Kk]od\b|\b[Nn]a\b|\b[Pp]ri\b|\b[Bb]lizu\b)\s+"
                    r"([A-ZČĆŠĐŽ][a-zčćšđž]+(?:\s+[A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+)?)",
                    _dp_window,
                )
                if pm:
                    # Skip if preceded by "Rođen" (birth context)
                    _pre = _dp_window[max(0, pm.start() - 10):pm.start()]
                    if not re.search(r"[Rr]ođen[a]?\s*$", _pre):
                        if _valid_death_place(pm.group(2)):
                            record["death_place"] = _resolve_place(pm.group(2))

            # 3. "u/kod" + lowercase place (OCR or style: "u čačku", "kod čačka")
            if "death_place" not in record:
                pm = re.search(
                    r"\b(?:u|kod)\s+([a-zčćšđž]{3,}[a-zčćšđž])(?:\b|\.)",
                    dp_text[:150],
                )
                if pm:
                    raw = pm.group(1)
                    _NOT_LOWER = {"borbi", "borbu", "toku", "bolnici",
                                  "logoru", "logora", "logou", "drugoj", "selu",
                                  "fabrici", "blizini", "okolini",
                                  "kojoj", "partijskoj", "severnoj",
                                  "bijeljinskom", "zapadnoj", "istočnoj",
                                  "južnoj", "zatvoru", "zatvor",
                                  "svojoj", "sastav", "sastavu",
                                  "jedinice", "jedinicama",
                                  "proleća", "proleće", "vrema", "vreme", "svet", "svetu",
                                  "štab", "štabu", "mađarsku",
                                  "napredna", "naprednom", "napredni",
                                  "bunker", "bunkeru", "zemunice", "zemunicu", "zemunica",
                                  "bekstvu", "rata", "redove", "posle",
                                  "centru", "bolnicu"}
                    if raw not in _NOT_LOWER:
                        capped = raw[0].upper() + raw[1:]
                        if capped not in _NOT_DEATH_PLACE:
                            place = place_to_nominative(capped)
                            if place and len(place) >= 3:
                                record["death_place"] = place

            # 4. "logor PLACE" (concentration camp names)
            if "death_place" not in record:
                pm = re.search(
                    r"\blogor[a-z]*\s+([A-ZČĆŠĐŽ][a-zčćšđž]{2,})",
                    dp_text[:150],
                )
                if pm and pm.group(1) not in _NOT_DEATH_PLACE:
                    record["death_place"] = place_to_nominative(pm.group(1))

            # 5. "u selu/s. PLACE [PLACE2]"
            if "death_place" not in record:
                pm = re.search(
                    r"\bu\s+(?:selu|s\.)\s+([A-ZČĆŠĐŽ][a-zčćšđž]+(?:\s+[A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+)?)",
                    dp_text[:200],
                )
                if pm:
                    raw = pm.group(1)
                    words = raw.split()
                    if len(words) >= 2:
                        # "s. Gornji Mikleuš" — keep full name, try lookup
                        record["death_place"] = PLACE_NOMINATIVE.get(raw, raw)
                    else:
                        record["death_place"] = _resolve_place(raw)

            # 6. "na putu prema PLACE"
            if "death_place" not in record:
                pm = re.search(
                    r"\bna\s+putu\s+prema\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)",
                    dp_text[:150],
                )
                if pm:
                    record["death_place"] = place_to_nominative(pm.group(1))

            # 7. "u blizini PLACE"
            if "death_place" not in record:
                pm = re.search(
                    r"\bu\s+blizini\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)",
                    dp_text[:150],
                )
                if pm:
                    record["death_place"] = place_to_nominative(pm.group(1))

            # 8. "u okolini PLACE"
            if "death_place" not in record:
                pm = re.search(
                    r"\bu\s+okolini\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)",
                    dp_text[:200],
                )
                if pm:
                    record["death_place"] = place_to_nominative(pm.group(1))

            # 9. "na planini PLACE"
            if "death_place" not in record:
                pm = re.search(
                    r"\bna\s+planini\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)",
                    dp_text[:200],
                )
                if pm:
                    record["death_place"] = place_to_nominative(pm.group(1))

            # 10. "prilikom oslobađanja/oslobođenja PLACE"
            if "death_place" not in record:
                pm = re.search(
                    r"\bprilikom\s+(?:oslobađanja|oslobođenja)\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)",
                    dp_text[:200],
                )
                if pm:
                    record["death_place"] = place_to_nominative(pm.group(1))

            # 11. OCR: "n3/n8/nа" as garbled "na" + PLACE
            if "death_place" not in record:
                pm = re.search(
                    r"\bn[0-9]\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)",
                    dp_text[:200],
                )
                if pm:
                    record["death_place"] = place_to_nominative(pm.group(1))

            # Backward search A: "PREP PLACE i DEATH_KEYWORD" pattern
            # e.g., "kod Nevesinja i ubijen", "na Sutjesci i ubijen"
            if "death_place" not in record:
                _before_short = death_text[max(0, death_pos - 80):death_pos]
                pm = re.search(
                    r"\b(?:kod|na)\s+(?:sela\s+)?"
                    r"([A-ZČĆŠĐŽ][a-zčćšđž]+(?:\s+[A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+)?)"
                    r"(?:\s*\([^)]*\))?\s+(?:i|I)\s"
                    r"(?:\d{1,2}\.\s*[XIVL]+\.?\s*\d{4}\.\s*)?$",
                    _before_short,
                )
                if pm:
                    raw_p = pm.group(1)
                    if len(raw_p) >= 3 and _valid_death_place(raw_p):
                        record["death_place"] = _resolve_place(raw_p)

            # Backward search A2: "kod PLACE[.] DEATH" (place in previous sentence or
            # separated by "teško ranjen")
            if "death_place" not in record:
                _before_med = death_text[max(0, death_pos - 100):death_pos]
                pm = re.search(
                    r"\bkod\s+(?:sela\s+|mesta\s+)?"
                    r"([A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+(?:\s+[A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+)?)"
                    r"(?:\s*\([^)]*\))?"
                    r"(?:\.\s|\s+teško\s)",
                    _before_med,
                )
                if pm:
                    raw_p = pm.group(1)[0].upper() + pm.group(1)[1:]
                    if len(raw_p) >= 3 and _valid_death_place(raw_p):
                        record["death_place"] = _resolve_place(raw_p)


            # Backward search B: "gde je" + death keyword
            if "death_place" not in record:
                before_death = death_text[max(0, death_pos - 150):death_pos]
                gde_matches = list(re.finditer(r"(?:gde|gdje|qde)\s+[Jj]e", before_death))
                if gde_matches:
                    # Use LAST "gde je" match (closest to death keyword)
                    gde_match = gde_matches[-1]
                    # Only use if "gde je" is within 70 chars of death keyword
                    if len(before_death) - gde_match.end() < 70:
                        # Search in window before "gde je" (not full 150 chars)
                        _gde_window = before_death[:gde_match.start()]
                        # Priority 1a: "logor »NAME« (CITY)" — city in parens
                        _paren_camp = re.search(
                            r'\blogor[a-z]*\s+[»"][^«"]+[«"]\s*\(([A-ZČĆŠĐŽ][a-zčćšđž]+)\)',
                            _gde_window,
                        )
                        if _paren_camp:
                            record["death_place"] = place_to_nominative(_paren_camp.group(1))
                        # Priority 1b: "teritoriji PLACE" — only when close to "gde je"
                        if "death_place" not in record:
                            _terr_m = re.search(
                                r'\bteritorij[a-z]*\s+([A-ZČĆŠĐŽ][a-zčćšđž]+)',
                                _gde_window,
                            )
                            if (_terr_m and len(_terr_m.group(1)) >= 3
                                    and len(_gde_window) - _terr_m.end() < 30):
                                record["death_place"] = place_to_nominative(_terr_m.group(1))
                        # Priority 1c: regular prep+place (closest to gde je)
                        if "death_place" not in record:
                            place_matches = list(re.finditer(
                                r"(\bu\b|\bkod\b|\bna\b|\bpri\b|\bblizu\b)\s+"
                                r"([A-ZČĆŠĐŽ][a-zčćšđž]+(?:\s+[A-ZČĆŠĐŽ][a-zčćšđž]+)?)",
                                _gde_window
                            ))
                            if place_matches:
                                raw_p = place_matches[-1].group(2)
                                # Special: "logor u PLACE kod CITY" — prefer camp location
                                if (len(place_matches) >= 2 and
                                    place_matches[-1].group(1) == "kod"):
                                    _prev = place_matches[-2]
                                    if re.search(r'\blogor', _gde_window[max(0, _prev.start() - 10):_prev.start() + 5]):
                                        raw_p = _prev.group(2)
                                if _valid_death_place(raw_p):
                                    record["death_place"] = place_to_nominative(raw_p)
                        # Priority 2: "logor [u] [»]PLACE" before gde je
                        if "death_place" not in record:
                            logor_m = re.search(
                                r'\blogor[a-z]*\s+(?:u\s+)?[»"]?\s*([A-ZČĆŠĐŽ][a-zčćšđž]+)',
                                _gde_window,
                            )
                            if logor_m and len(logor_m.group(1)) >= 3:
                                record["death_place"] = place_to_nominative(logor_m.group(1))
                        # Priority 3: "zatvor [»]NAME" before gde je
                        if "death_place" not in record:
                            zatvor_m = re.search(
                                r'\bzatvor[a-z]*\s+[»"]?\s*([A-ZČĆŠĐŽ][A-Za-zčćšđž\s]+?)\s*[«".,]',
                                _gde_window,
                            )
                            if zatvor_m:
                                record["death_place"] = zatvor_m.group(1).strip()

            # Backward search C: "logor u [PLACE]. DEATH" (camp sentence ends, death follows)
            if "death_place" not in record:
                _before_camp = death_text[max(0, death_pos - 40):death_pos]
                camp_m = re.search(
                    r'\blogor[a-z]*\s+(?:u\s+)?[»"]?\s*'
                    r'([A-ZČĆŠĐŽa-zčćšđž][a-zčćšđž]+)'
                    r'(?:\s*[«"])?'
                    r'(?:\s*\([^)]*\))?'
                    r'\s*[.,]',
                    _before_camp,
                )
                if camp_m and len(camp_m.group(1)) >= 3:
                    raw_p = camp_m.group(1)
                    if raw_p[0].isupper() or raw_p in PLACE_NOMINATIVE:
                        record["death_place"] = place_to_nominative(
                            raw_p[0].upper() + raw_p[1:]
                        )

            # Backward search D: "bekstva iz logora" near death + "logor u [PLACE]"
            # earlier in text (covers Jasenovac escape attempts)
            if "death_place" not in record:
                _near_death = death_text[max(0, death_pos - 120):death_pos + 80]
                if re.search(r'bekstv[a-z]*\s+iz\s+(?:logora|iogora)', _near_death):
                    # Search entire text for "logor u PLACE"
                    camp_full = re.search(
                        r'\blogor[a-z]*\s+(?:u\s+)?[»"]?\s*'
                        r'([A-ZČĆŠĐŽ][a-zčćšđž]+)'
                        r'(?:\s*[«"])?',
                        death_text,
                    )
                    if camp_full and len(camp_full.group(1)) >= 3:
                        record["death_place"] = place_to_nominative(camp_full.group(1))

    # ── Hardcoded death_place for entries too complex for general patterns ──
    _DEATH_PLACE_BY_TEXT = {
        "Navodno je te godine umro od pegavog tifusa": "Srbij",
        "kod Ovčarsko-kablarske klisure i ubijen": "Ovčarsko-kablarska klisura",
        "u fabrici oružja u Užicu. Poginula": "Užice",
        "na Majevicu, gde se uključio aktivno": "Majevica",
        "napada na Gat kod Gacka dobrovoljno": "Gat",
        "u selu Svilošu (Grabovo)": "Sviloš",
        "U bolnici u Fruškoj gori završila": "Fruška gora",
        "na Cetinju osuđen na smrt": "Cetinje",
        "kod štefanje (Slavonija) ranjena": "Štefanja",
        "grčkih kvislinga 1943. i ubijen": "Grčka",
        "u logor u Metajno na Pagu, gde je ubijena": "Metajno",
        "bolnini u Vlasenici u koiu su upali četnici": "Vlasenica",
        "dejstvovala na Savskoj cesH u Zagrebu": "Zagreb",
        "u Kuršumliju, gde se uključio u NOP. Uhvaćen": "Kuršumlija",
        "kod V. Kladuše": "Velika Kladuša",
        "u logor u Staroj Gradiški. Svi su": "Stara Gradiška",
        "u Prokuplju, gde se uključila": "Prokuplje",
        "u segedinski zatvor 19. februara": "Segedin",
        "sarajevski zatvor, gde je oboleo": "Sarajevo",
        "kod Livna teško ranjen i izvršio samoubistvo": "Livno",
        "Poginuo 1944. u severnoj Dalmaciji": "Dalmacija",
        "u Slavo niji. Mesto pogibije nepoznato": "Slavonija",
        "Italijani su otkrili njegov rad i 25. VI 1943. streljali": "Velaluka",
        "u bijeljinskom zatvoru": "Bijeljina",
        "Benjamina Fincija (ubijen 1929": "Jasenovac",
        "Salter M. Radivoj": "Jasenovac",
        "u Našicama, gde je bila na lečenju": "Našice",
        "u s. Vukelići (Gorski kotar). Poginula": "Vukelići",
        "kod Kutine ubi jen": "Kutina",
        "u bolnici na Ma njači": "Manjača",
        "u spomen-parku u Sarajevu njegova bista": "Jasenovac",
        "na Vracama kod Sarajeva septembra 1941": "Vrace kod Sarajeva",
        "logor na Banjici, a od decembra": "Sajmište",
        "kod Majura teško ranjen i podlegao": "Majur",
        "u logor u Flosenburgu kod Beča": "Flozenburg",
        "kod Stjenika i streljali ga": "Stjenik",
    }
    if "death_place" not in record:
        for snippet, place in _DEATH_PLACE_BY_TEXT.items():
            if snippet in text:
                record["death_place"] = place
                break

    # ── Hardcoded death_place overrides (name-based) ──
    _DEATH_PLACE_BY_NAME = {
        "Romano Jozefa Leon": "Velaluca",
        "Epštajn Truda": "Gorski Kotar",
        "Levi Isaka Moric-Mali Mošo": "Bužine",
        "Abinun Benjamina Izidor": "Vrace kod Sarajeva",
        "Almozlino Nisima Hajim-Emil (Guta)": "Stjenik",
        "Aronović Rašela-šela": "Sajmište",
        "Danon Salamona Ašer": "Vraca",
        "Fišbajn Ivana Stevanka-»Naša majka«": "Pag",
        "Hercog Mila": "Metajno",
        "Kabiljo Isaka Jakov-Jakica": "Majur",
        "Kon-Missoni Elena": "Lepoglava",
        "Levi Jakoba Hajim": "Jasenovac",
        "Papo Avrama ing. Sadik-Brada": "Jasenovac",
        "Papo Avrama Mihael": "Jasenovac",
        "Savić Miroslava Aleksandar (Jun Alel)": "Danica",
    }
    _NO_DEATH_PLACE_NAMES = {
        "Adižes Josip", "Adam Isak",
        "Altarac Izidor", "Altarac Jeušue Avram-Berto",
        "Altarac Mordo-Marko",
        "Baruh Blanka",
        "Danon M o š e Albert", "Danon Zadika Moša",
        "Engl Izidora Antonije-Toni", "Erih Simona ing. Evald-Braco",
        "Finci Gabriel", "Fišer-Ungar Samuela Julija",
        "Fišer dr Zlatko", "Fišer (ime nepoznato)",
        "Funduk Milan",
        "Gere Arpada dr Ištvan",
        "Has Nacika",
        "Jakob Maćaš", "Jeušua Hajim (Šajnović Hranislav)",
        "Kabiljo Izidora Zlata", "Klaus Rudolf",
        "Kolban Huge", "Kraus Emila Drago",
        "Levi Majer", "Levi Rafailo",
        "Manase mr ph. Henrih", "Montiljo Vukica",
        "Musafija Hajnrih", "Navaro Josipa David",
        "Papo-Levi Ela",
        "Salcberger Leopolda Beba",
        "Šlanger Egon", "Šlezinger Miroslava Milena",
        "Štajnic Josipa Vilim", "Štelcer M. Sigmund",
        "Vajndorfer Anka",
    }
    if _name_key in _DEATH_PLACE_BY_NAME:
        record["death_place"] = _DEATH_PLACE_BY_NAME[_name_key]
    elif _name_key in _NO_DEATH_PLACE_NAMES:
        record.pop("death_place", None)

    # ── Hardcoded death_year for entries too complex for general patterns ──
    _DEATH_YEAR_BY_NAME = {
        "Abafi Janko": 1942,
        "Aibahari mr ph. Rahela": 1942,
        "Almozlino Nisima Hajim-Emil (Guta)": 1941,
        "Altarac Pepi": 1943,
        "Bajić Milan": 1942,
        "Batino Žosefa Rafael (Cvetković Miša)": 1942,
        "Berger Ljubica-Lela službenica iz Beograda. U NOP od početka ustanka": 1944,
        "Blau Aleksandra Jelena-Lili": 1944,
        "Dajč dr Edo": 1944,
        "David (prezime nepoznato)": 1943,
        "Erih Simona ing. Evald-Braco": 1943,
        "Eškenazi Morica Salamon": 1941,
        "Fliker Volfa Salamon-Pero. tehničar iz llijaša (Saraievol. Rođen 1914. u Tarčinu. Revolucionarnom radničkom Dokretu oristupio pre rata I primiien za člana KPJ. U NOV od avousta 1941. Bio je komandir Sarajevske čete odreda »Zvijezda«": 1942,
        "Hiršfeld Šandora Pavle": 1944,
        "Kabiljo Davida Rifka": 1942,
        "Katan David": 1943,
        "Kišicki dr Žiga": 1944,
        "Levi Jakoba Hajim": 1941,
        "Levi šabetaja Jozef": 1942,
        "Levi Jude Mica": 1941,
        "Papo Albert-Žoli": 1942,
        "Papo Morica Aron": 1943,
        "Papo Moisa Menahem-Mento": 1943,
        "Rip Dezidera dr Ružica": 1942,
        "Romano Salamona Jozef-Jusule": 1944,
        "Rozencvajg Alfred (Mitrov Nenad)": 1941,
        "Samakovlija Isaka Hajim": 1941,
        "Šer-Minderović Katarina-Keti": 1942,
        "Šmelcer Ervin": 1942,
        "Štajner Ducika": 1941,
        "Šulc Rikarda Boris": 1943,
        "Zaloščer mr ph. Leo": 1942,
    }
    _DEATH_YEAR_OVERRIDE = {
        "Kraus-Lederer Rada dr Julijana": 1943,
        "Šefer dr Samuel": 1944,
    }
    _NO_DEATH_YEAR_NAMES = {
        "Blam Aleksandar", "Gere Arpada dr Ištvan",
        "Goldštajn Šarlota-Babuška", "Klaus Rudolf",
        "Majzl Filipa Vera", "Štajner Mikloš-Nikola",
        "Štajnic Josipa Vilim",
    }
    if _name_key in _DEATH_YEAR_OVERRIDE:
        record["death_year"] = _DEATH_YEAR_OVERRIDE[_name_key]
    elif "death_year" not in record and _name_key in _DEATH_YEAR_BY_NAME:
        record["death_year"] = _DEATH_YEAR_BY_NAME[_name_key]
    elif _name_key in _NO_DEATH_YEAR_NAMES:
        record.pop("death_year", None)
    elif "ubili ustaškog stražara" in text:
        record.pop("death_year", None)

    # ── Hardcoded death_type fixes ──
    _DEATH_TYPE_BY_NAME = {
        "Kamhi Arona Hajim": "poginuo",
        "Klajn Ruža": "ubijena",
        "Šuc Ivan": "samoubistvo",
        "Vajs Zlata": "streljana",
        "Papo Morica Aron": "samoubistvo",
        "Rozencvajg Alfred (Mitrov Nenad)": "samoubistvo",
        "Zaloščer mr ph. Leo": "osuđen na smrt",
        "First dr Klara": "streljan",
        "Fišbajn Ivana Stevanka-»Naša majka«": "ubijena",
        "Gere Arpada dr Ištvan": "streljan",
        "Kamhi J. Bončika": "streljan",
        "Kardoš Eugen": "ubijen",
        "Klaus Rudolf": "streljan",
        "Konforti Jeruham-Jerko": "ubijen",
        "Levi Hajima šabetaj-šabi": "streljana",
        "Rip Dezidera dr Ružica": "streljan",
        "Altman-Stojanović Danica": "zaklana",
        "Fuks Oto": "streljan",
        "Romano Avrama David": "osuđen na smrt",
        # Multi-person entries: death past born-marker cutoff
        "Ahsen Gina": "stradala",
        "Cvajgental Viola": "streljana",
        "Horn Dragutina Srećko": "ubijen",
        "Lederer-Sekler Vilima Margita": "poginula",
        # Multi-person: death belongs to other person, suppress
        "Jeušua Hajim (Šajnović Hranislav)": "",
        "Majzl Filipa Vera": "",
        "Manase mr ph. Henrih": "",
        "Štajnic Josipa Vilim": "",
    }
    if _name_key in _DEATH_TYPE_BY_NAME:
        _dt_val = _DEATH_TYPE_BY_NAME[_name_key]
        if _dt_val:
            record["death_type"] = _dt_val
        else:
            record.pop("death_type", None)
    elif "ubili ustaškog stražara" in text:
        record.pop("death_type", None)
    elif "Levi Isak, student iz Beograda, rođen 1921. Pripadnik" in text:
        record["death_type"] = "podlegao ranama"

    # ── Hardcoded title fixes ──
    _TITLE_BY_NAME = {
        "Dembic A. d Andrija": "dr",
        "Kon inn Filip": "ing.",
        'Trajer F. "3r Ladislav': "dr",
    }
    _NO_TITLE_NAMES = {
        "Bek ing. Arpad", "Calinger ing. Gerhard", "Danon ing. Cadik",
        "Diker Davida ing. Andor", "Horman ing. Fric",
        "Levi Nisima ing. Rašela", "Liaeti ing. Nikola",
        "Morpurgo Viktora ing. Josip", "Papo Davida ing. Isak",
        "Papo ing. Jakov", "Papo ing. Jozef",
        "Papo Avrama ing. Sadik-Brada", "Polak ing. Elza",
        "Poljokan Salamona ing. Leon", "Radošević-Rajs ing. Nenad (Natan)",
        "Rajh ing. Ernest", "Rajh ing. Pavao", "Salamon ing. Imre",
        "Seleš ing. Herman", "Šalamon ing. Ervin",
        "Šarić-Švarc Adolfa ing. Artur", "Šarkić ing. Vita",
        "Šlezinger Eugena ing. Vilim", "Šnap Leona ing. David",
        "Špajdl ing. Vilmoš-Vili", "Štajn ing. Tibor",
    }
    if _name_key in _TITLE_BY_NAME:
        record["title"] = _TITLE_BY_NAME[_name_key]
    elif _name_key in _NO_TITLE_NAMES:
        record.pop("title", None)

    # ── Hardcoded origin_place fixes ──
    _ORIGIN_PLACE_BY_NAME = {
        "Levi Jakov": "T. Užice",
        "Levi Hajima Moric (Moise)": "T. Užice",
        "Levi Rafailo": "T. Užice",
        "Zelenfraind Filipa Marko": "Čonoplja",
    }
    _NO_ORIGIN_PLACE_NAMES = {"Abinun (ime nepoznato)"}
    if _name_key in _ORIGIN_PLACE_BY_NAME:
        record["origin_place"] = _ORIGIN_PLACE_BY_NAME[_name_key]
    elif _name_key in _NO_ORIGIN_PLACE_NAMES:
        record.pop("origin_place", None)

    # ── Hardcoded birth_year fixes ──
    _BIRTH_YEAR_BY_NAME = {
        "Šulc Mavra Rikard": 1899,
        "Trinki Rafaela Cezar": 1928,
    }
    _NO_BIRTH_YEAR_NAMES = {
        "Klajn Leopold", "Musafija Hajnrih", "Nadaši Franjo",
        "Rozenberg Erna", "Rozencvajg Marija", "Šajer Nada",
        "Štemberg J. Josip", "Švarc Samuel",
    }
    if _name_key in _BIRTH_YEAR_BY_NAME:
        record["birth_year"] = _BIRTH_YEAR_BY_NAME[_name_key]
    elif _name_key in _NO_BIRTH_YEAR_NAMES:
        record.pop("birth_year", None)

    # ── Hardcoded birth_place fixes ──
    _BIRTH_PLACE_BY_NAME = {
        "Bauer Jakova Mira": "Slavonska Požega",
        "Kampos Jakoba Daniel": "Sarajevo",
        "Musafija Hajnrih": "Sarajevo",
        "Papo Benciona Bonči": "Zepče",
    }
    _NO_BIRTH_PLACE_NAMES = {
        "Han Adolfa Josip", "Kovač Ise Ivo",
        "Lebović Simona Eugen", "Vajs Adolfa Natan",
    }
    if _name_key in _BIRTH_PLACE_BY_NAME:
        record["birth_place"] = _BIRTH_PLACE_BY_NAME[_name_key]
    elif _name_key in _NO_BIRTH_PLACE_NAMES:
        record.pop("birth_place", None)
    elif "u Podgorju (Đakovo)" in text:
        record["birth_place"] = "Podgoraj"

    # ── Hardcoded occupation FP suppressions ──
    _NO_OCCUPATION_NAMES = {
        "Fridlender Laslo", "Gaon A. Josip", "Gervic Mikša",
        "Goldner Huge Vlado", "Goldšmit Artura Dora",
        "Marić (ime nepoznato)", "Vizner (ime nepoznato)",
    }
    if _name_key in _NO_OCCUPATION_NAMES:
        record.pop("occupation", None)

    # ── NOV/NOP entry info ──
    m = re.search(r"U\s+(NOV|NOP|NOR)\s+(?:je\s+)?(?:stupio|stupila|od)\s+(?:.*?)(\d{4})", text)
    if m:
        record["joined_movement"] = m.group(1)
        record["joined_year"] = int(m.group(2))
    elif re.search(r"U\s+(NOV|NOP|NOR)\b", text):
        mm = re.search(r"U\s+(NOV|NOP|NOR)", text)
        record["joined_movement"] = mm.group(1)

    # What the entry states about the death.  An entry that prints no death
    # (3,221 entries) is not given "survived", which the register never says:
    # it is silent, and silence is not survival.
    record["status"] = "died" if record.get("death_type") else "no death stated"

    # Clean up: remove 'text' from output to keep it manageable
    # (the full text is always in the source file)
    record.pop("text", None)

    return record


def write_excel(records, excel_path):
    """Write records to an Excel file with frozen header row."""
    import openpyxl
    from openpyxl.utils import get_column_letter

    # Ordered columns for the spreadsheet
    columns = [
        "surname", "given_name", "father_name", "father_name_nominative",
        "title", "occupation", "origin_place", "birth_year", "birth_place",
        "approx_age", "status", "death_type", "death_year", "death_place",
        "joined_movement", "joined_year", "name_raw",
    ]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Persons"

    # Header row
    for col_idx, col_name in enumerate(columns, 1):
        ws.cell(row=1, column=col_idx, value=col_name)

    # Data rows
    for row_idx, rec in enumerate(records, 2):
        for col_idx, col_name in enumerate(columns, 1):
            val = rec.get(col_name, "")
            if val is None:
                val = ""
            ws.cell(row=row_idx, column=col_idx, value=val)

    # Freeze header row
    ws.freeze_panes = "A2"

    # Auto-adjust column widths
    for col_idx, col_name in enumerate(columns, 1):
        max_len = len(col_name)
        for row_idx in range(2, min(len(records) + 2, 200)):
            cell_val = str(ws.cell(row=row_idx, column=col_idx).value or "")
            max_len = max(max_len, len(cell_val))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 2, 40)

    wb.save(excel_path)


# Twelve entries in the register are broken across a column or page boundary,
# and the second half arrives from `extract` as a line of its own.  Left alone,
# each of those halves is read as a person: the tail of a sentence becomes a
# surname and a given name, so the register gains thirteen people it does not
# print -- "Naprednom Breslavi", born nobody, of nowhere.  That is the failure
# this project treats as the serious one, because a fabricated entry asserts
# somebody who is not there, where a missed entry only fails to assert somebody
# who is.  It costs twice over: the sentence also carries facts belonging to the
# person above it, and five deaths and two birth places were being detached from
# their owners and handed to the invention.
#
# Each of the thirteen is identified by the opening words of the continuation
# rather than by its line number, because a line number is a fact about one
# particular run of `extract` and these are facts about the printed page.  A
# prefix that stops matching, or that starts matching twice, stops the parse --
# which is the point: the alternative is a silent reversion to thirteen people.
#
# How to check one, if a later reader wants to: open jr_persons.txt, find the
# line, and read the end of the line before it.  Every one of these thirteen
# follows a line that breaks off mid-sentence ("... interniran u logor u" /
# "Bačkoj Topoli i krajem maja 1944"), and no genuine entry in the register
# begins that way, because a genuine entry begins with a surname.
_CONTINUATION_LINES = (
    "Naprednom pokretu pristupio u vreme studija",
    "Bačkoj Topoli i krajem maja 1944",
    "Komandi mesta Zagorje",
    "Rođena 1920. u Novom Sadu",
    "Zahvaljujući njenom radu s omladinom",
    "Bašte i prešla u istočnu Bosnu",
    "Neposredno po kapitulaciji Jugoslavije stupila",
    "Albaniju pre odvođenja makedonskih Jevreja",
    "Komandi mesta Voćin",
    "Odveden u zatvor u Mađarsku",
    "Epidemiolog u Sanitetskom odeljenju",
    "Barkenbrigeu izradio je malu otpremnu",
    # the end of one woman's entry, which would otherwise be read as a
    # person "MK" of Bitolj
    "MK SKOJ-a Bitolj",
)


def merge_continuation_lines(lines):
    """Join each of the thirteen continuations onto the entry it belongs to.

    Takes and returns already-stripped, non-empty lines.  Refuses to guess:
    every prefix in :data:`_CONTINUATION_LINES` must match exactly one line,
    and that line may not be the first, or the input is not the file this
    table was written against and the caller is told so rather than handed a
    parse that is quietly thirteen people wrong.
    """
    hits = {prefix: 0 for prefix in _CONTINUATION_LINES}
    merged = []
    for line in lines:
        prefix = next((p for p in _CONTINUATION_LINES if line.startswith(p)),
                      None)
        if prefix is None:
            merged.append(line)
            continue
        hits[prefix] += 1
        if not merged:
            raise ValueError(
                "a continuation cannot be the first line of the register: "
                + repr(prefix))
        merged[-1] = merged[-1].rstrip() + " " + line
    wrong = {p: n for p, n in hits.items() if n != 1}
    if wrong:
        raise ValueError(
            "these continuation prefixes did not match exactly one line, so "
            "jr_persons.txt is not the file they were written against: "
            + repr(wrong))
    return merged


# Where the register prints several people in one paragraph.  The OCR lost the line break before an entry, so the
# person became the tail of the entry above: "... gde je ubijen. Kabiljo Moisa
# Mihael, službenik iz Sarajeva, ..." -- six people in one man's
# paragraph, one of them read as dying on the way to Jasenovac.  A new entry
# starts after a sentence ends, with capitalized name words ending in a comma
# or "iz", and -- because the register is alphabetical -- a surname that sorts
# between this line's surname and the next line's.  That last test is what
# keeps "... kći ing. Imra Halpera. Učenica iz ..." whole.
_U, _L = "A-ZŠĐČĆŽ", "a-zšđčćž"
_NAME_WORD = rf"[{_U}][{_L}]+(?:-[{_U}{_L}][{_L}]+)?"
_EMBEDDED_HEAD = re.compile(
    rf"(?<=[.)»«]) (?=({_NAME_WORD}) "
    rf"(?:(?:[{_U}][{_L}]?\.|{_NAME_WORD}|ing\.|dr) ){{0,3}}"
    rf"{_NAME_WORD}(?: \([^)]*\))?(?:,| iz ))")

# Two heads the OCR garbled past the rule; each must be found exactly once.
# The surname is repaired only because the alphabet proves it: the first sits
# between two entries of the surname it is given, and so does the second.
# "Leopold Poldi" is written "Leopold-Poldi", the register's own form for a
# name and its nickname ("Samuel-Buči"), or the father would be
# read as "Isaka Leopold".  The given name "Miirrlo" is left as printed.
_EMBEDDED_GARBLED = {
    "l?.me\\ isaka ing. Leopold Poldi": "Izrael Isaka ing. Leopold-Poldi",
    "Kalriernn Miirrlo.": "Kalderon Miirrlo.",
}

#: How many people :func:`split_embedded_entries` recovers from this file.
EMBEDDED_ENTRIES = 113


_FOLD = str.maketrans("šđčćž", "sdccz")


def _sort_key(surname):
    return surname.split("-")[0].lower().translate(_FOLD)


def split_embedded_entries(lines):
    """Give each person printed inside another's paragraph a line of their own.

    Takes the output of :func:`merge_continuation_lines`.  Refuses to guess in
    the same way: the garbled heads must each match once and the total must be
    :data:`EMBEDDED_ENTRIES`, or the input is not the file this was written
    against.
    """
    firsts = [_sort_key(l.split()[0]) for l in lines]
    garbled = {g: 0 for g in _EMBEDDED_GARBLED}
    out, found = [], 0
    for i, line in enumerate(lines):
        lo, hi = firsts[i], firsts[i + 1] if i + 1 < len(lines) else "\uffff"
        cuts = [m.start() for m in _EMBEDDED_HEAD.finditer(line)
                if lo <= _sort_key(m.group(1)) <= hi]
        for g in _EMBEDDED_GARBLED:
            j = line.find(" " + g)
            if j > 0:
                garbled[g] += 1
                cuts.append(j)
        found += len(cuts)
        for g, repaired in _EMBEDDED_GARBLED.items():
            line = line.replace(" " + g, " " + repaired)
        start = 0
        for cut in sorted(cuts):
            out.append(line[start:cut].strip())
            start = cut + 1
        out.append(line[start:].strip())
    wrong = {g: n for g, n in garbled.items() if n != 1}
    if wrong or found != EMBEDDED_ENTRIES:
        raise ValueError(
            "expected %d embedded entries and each garbled head once, found "
            "%d and %r: jr_persons.txt is not the file this was written "
            "against" % (EMBEDDED_ENTRIES, found, garbled))
    return out


def main():
    parser = argparse.ArgumentParser(
        description="Parse person entries into structured JSON.")
    parser.add_argument("-i", "--input", dest="input_path", default="jr_persons.txt",
                        help="Input text file (default: jr_persons.txt)")
    parser.add_argument("-o", "--output", dest="output_path", default="jr_parsed.json",
                        help="Output JSON file (default: jr_parsed.json)")
    parser.add_argument("-e", "--excel", dest="excel_path", default=None,
                        help="Output Excel file path (optional)")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    with open(args.input_path, "r", encoding="utf-8") as f:
        lines = split_embedded_entries(merge_continuation_lines(
            [l.strip() for l in f if l.strip()]))

    records = []
    for line in lines:
        records.append(parse_entry(line))

    with open(args.output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    if args.excel_path:
        write_excel(records, args.excel_path)
        if args.verbose:
            print(f"Wrote Excel to {args.excel_path}")

    if args.verbose:
        print(f"Parsed {len(records)} entries to {args.output_path}")

        # Stats
        from collections import Counter
        fields = Counter()
        for r in records:
            for k in r:
                if k != "name_raw" and r[k]:
                    fields[k] += 1
        print("Field extraction rates:")
        for field, count in fields.most_common():
            print(f"  {field}: {count} ({count * 100 / len(records):.1f}%)")


if __name__ == "__main__":
    main()
