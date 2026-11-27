# -*- coding: utf-8 -*-
# ---------------------------------------------------------------------------
# GENERATED FILE - DO NOT EDIT BY HAND.
#
# Serbo-Croatian grammatical-case normalization (oblique -> nominative) for
# personal patronymics and toponyms.
#
# Vendored verbatim from the project's earlier reviewed parser:
#     sha256 : 5d5240b23a56ed68a7b368ae0ddc2b4d48c656a5252c519c9f66e8d99670c100
#     lines  : 596-1152 (inclusive)
#
# The digest identifies the source file; its path is deliberately not recorded
# here.  See linkkit/vendor_scnorm.py.
#
# There is deliberately no date of the copy in this header.  This file is one
# of the files the project's code digest is computed over, and the digest is
# meant to change when and only when something that can affect a number
# changes.  A "copied :" line stamped with date.today() broke that in both
# directions: re-running the generator on any later day rewrote the file --
# render() is compared byte-for-byte against the copy on disk -- and moved
# the digest of the whole package although not one character of the vendored
# logic had changed.  The SHA-256 above identifies the copy exactly, which is
# the part that is checkable; the date was not.
#
# Regenerate / verify with:
#     SCNORM_REFERENCE=/path/to/parse.py python3 -m linkkit.vendor_scnorm
#     SCNORM_REFERENCE=/path/to/parse.py python3 -m linkkit.vendor_scnorm --check
#
# Public API:
#     genitive_to_nominative(word)  -> str   # "Nikole" -> "Nikola"
#     place_to_nominative(place)    -> str   # "Zagreba" -> "Zagreb"
#
# Rationale for vendoring rather than importing by absolute path: the corpus
# build must be reproducible on a machine that does not have the reference
# tree.  The provenance above plus the --check mode keep the copy honest.
# ---------------------------------------------------------------------------

import re

# ── Genitive to nominative ─────────────────────────────────────────

_GENITIVE_TO_NOMINATIVE = {
    "bruna": "bruno", "ernea": "erno", "ferka": "ferko",
    "hinka": "hinko", "huga": "hugo",
    "joška": "joško", "karla": "karlo",
    "manojla": "manojlo", "marka": "marko", "mavra": "mavro",
    "mihajla": "mihajlo", "mirka": "mirko", "miška": "miško",
    "rada": "rado", "samojla": "samojlo", "slavka": "slavko",
    "vilka": "vilko", "zlatka": "zlatko", "željka": "željko",
    "živka": "živko",
    "aleksandra": "aleksandar", "petra": "petar",
    "moisa": "moise", "moisea": "moise", "mojsea": "mojse", "pavla": "pavle",
    "julija": "julije", "mojsija": "mojsije",
    "zaharija": "zaharije", "đulija": "đulije", "zelija": "zelije",
    "daria": "dario", "julia": "julio", "maria": "mario", "silvija": "silvio",
    "alegra": "alegre", "dežea": "deže",
    "lea": "leo", "ota": "oto", "imra": "imre",
    "ede": "edo", "mavre": "mavro", "makse": "makso", "huge": "hugo",
    "franje": "franjo", "đure": "đuro", "ive": "ivo", "ferde": "ferdo",
    "sante": "santo", "gavre": "gavro", "juse": "juso", "morde": "mordo",
    "pere": "pero", "luje": "lujo", "jake": "jako",
    "moše": "mošo", "bene": "beno", "rafe": "rafo",
    "mente": "mento", "binje": "binjo",
    "ješue": "ješua", "jeušue": "jeušua",
    "jude": "juda", "bele": "bela", "ilije": "ilija", "žige": "žiga",
    "geze": "geza", "mike": "mika", "nikole": "nikola", "ise": "isa",
    "andrije": "andrija", "lipe": "lipa", "ovadije": "ovadija",
    "miše": "miša", "ire": "ira", "hake": "haka",
    "make": "maka", "sime": "sima", "rake": "raka",
    "jakše": "jakša", "mije": "mija", "mikše": "mikša",
    "hale": "hala", "matije": "matija",
    "šemaje": "šemaja", "nehemije": "nehemija",
    "pinje": "pinja", "iste": "ista",
    "rahele": "rahela", "jaše": "jaša", "ješe": "ješa", "mose": "mosa",
    # OCR misreads
    "pavia": "pavle",  # OCR for Pavla
    # Borci Sutjeske additions
    "đorđa": "đorđe", "miloša": "miloš", "jovana": "jovan",
    "stanka": "stanko", "dragoljuba": "dragoljub",
    "vojislava": "vojislav", "milana": "milan", "stevana": "stevan",
    "mitra": "mitar", "jablana": "jablan", "todora": "todor",
    "danila": "danilo", "obrada": "obrad", "vasilja": "vasilj",
    "radovana": "radovan", "vladimira": "vladimir",
    "svetislava": "svetislav", "stojana": "stojan", "blagoja": "blagoje",
    "milivoja": "milivoj", "radosava": "radosav", "vučena": "vučen",
    "gliše": "gliša", "šćepana": "šćepan", "ostoje": "ostoja",
    "spasoja": "spasoje", "radoja": "radoje", "batrića": "batrić",
    "živojina": "živojin", "boška": "boško", "gruje": "gruja",
    "save": "sava", "laze": "laza", "miće": "mića",
    "paje": "paja", "triše": "triša", "novaka": "novak",
    "vinka": "vinko", "jove": "jova", "bože": "božo",
    "luke": "luka", "mile": "mile",
    "riste": "rista", "stipe": "stipe",
    "ante": "ante", "mate": "mate", "jure": "jure",
    "frane": "frane", "šime": "šime",
    "ivana": "ivan", "josipa": "josip", "stjepana": "stjepan",
    "mihaila": "mihail", "mihalja": "mihalj",
    "adolfa": "adolf", "alberta": "albert", "samuela": "samuel",
    "jakoba": "jakob", "hermana": "herman", "ernesta": "ernest",
    "franca": "franc", "filipa": "filip", "antona": "anton",
    "martina": "martin", "rudolfa": "rudolf", "edmunda": "edmund",
    "viktora": "viktor", "šimuna": "šimun", "paška": "paško",
    "davida": "david", "abrama": "abram", "isaka": "isak",
    "morica": "moric", "solomona": "solomon", "salamona": "salamon",
    "benjamina": "benjamin", "izraela": "izrael", "rafaila": "rafail",
    "jusufa": "jusuf", "hasana": "hasan", "huseina": "husein",
    "mehmeda": "mehmed", "mustafe": "mustafa", "ibrahima": "ibrahim",
    "ahmeta": "ahmet", "alije": "alija", "avde": "avdo",
    "omera": "omer", "sulejmana": "sulejman", "hamida": "hamid",
    "derviša": "derviš", "redže": "redžo", "murata": "murat",
    "ibra": "ibro", "muje": "mujo", "avdije": "avdija",
    "sulje": "suljo", "huse": "huso", "smaje": "smajo",
    "salamoila": "salamojlo",
    "miljka": "miljko", "miladina": "miladin", "ljubomira": "ljubomir",
    "milorada": "milorad", "dragomira": "dragomir",
    "simeuna": "simeun",
    "radojice": "radojica", "milete": "mileta",
    "anđela": "anđelo", "tripe": "tripo",
    "vlade": "vlado", "vase": "vaso",
    "joze": "jozo", "đoke": "đoko", "pave": "pavo",
    "ivice": "ivica", "tome": "tomo",
    "steve": "stevo", "kaje": "kajo",
    "dušana": "dušan", "milovana": "milovan",
    "dimitrija": "dimitrije", "vasilija": "vasilije",
    "marinke": "marinka", "milke": "milka",
    "boriše": "boriša", "cedomira": "cedomir", "čedomira": "čedomir",
    "velimira": "velimir", "vujadina": "vujadin",
    "krcuna": "krcun", "bogdana": "bogdan", "milutina": "milutin",
    "svetozara": "svetozar", "dragutina": "dragutin",
    "nedeljka": "nedeljko", "prošpera": "prošper",
    "damjana": "damjan", "lazara": "lazar", "borislava": "borislav",
    "branka": "branko", "ratka": "ratko",
}

_VOWELS = set('aeiouAEIOUàèìòù')

_NOM_E_NAMES = {
    'ante', 'mate', 'jure', 'bude', 'duje', 'frane',
    'stipe', 'šime', 'lovre', 'vice', 'dane',
    'jere', 'pane', 'mane', 'tode', 'kleme', 'bare', 'vaske', 'stojče',
    'imre', 'pavle', 'andre', 'jandre',
    'đorđe', 'vasilije', 'blagoje', 'nikodije', 'georgije', 'prokopije',
    'tanasije', 'janićije', 'milentije', 'mojsije', 'aksentije',
    'vaskrsije', 'atanasije', 'miloje', 'dimitrije', 'đorđije', 'spasoje',
    'mile',
}

_NOM_A_FOREIGN = {
    'ilija', 'andrija', 'julija', 'kadrija', 'avdija',
    'nikola', 'mileta', 'ostoja', 'aleksa', 'luka', 'mika', 'života',
    'mališa', 'abdula', 'radeta', 'radoica', 'radojica', 'mustafa',
    'ivica',
}

_NOM_O_BASES = {
    'ant', 'ars', 'baj', 'bartul', 'bož', 'can', 'drag', 'dur',
    'gavr', 'hajr', 'ibr', 'jevt', 'jok', 'jov', 'krst', 'laz',
    'mat', 'mil', 'mir', 'mić', 'mom', 'neš', 'nik', 'paj', 'pant',
    'pejč', 'per', 'rak', 'ram', 'rist', 'rok', 'sav', 'sejd', 'sim',
    'stev', 'tom', 'triv', 'vas', 'vuk', 'đur', 'šak', 'špir',
    'danil', 'dobril', 'gavril', 'mihail', 'mihajil', 'mijail',
    'momčil', 'rafail', 'samuil',
    'boj', 'iv', 'grg', 'joz', 'đok', 'pav',
    'mij', 'jos', 'blaž', 'franj', 'ljub', 'jeft', 'vlad', 'ned',
    'čed', 'miš', 'sulj', 'cvij', 'muj', 'gliš', 'meh', 'spas',
    'hus', 'avd', 'glig', 'velj', 'smaj', 'voj', 'prok', 'kaj',
    'teš', 'mih', 'koj', 'bor', 'franc', 'lek', 'gruj', 'ćir',
    'moš', 'has', 'ted', 'svet', 'trip', 'dik', 'jak', 'vid',
    'maks', 'dak', 'muh', 'bariš', 'sant', 'još', 'is',
    'stan', 'dom', 'mark', 'stank', 'slav', 'marin',
    'august', 'srećk', 'abram', 'stoj', 'mart',
    'maksimilijan', 'ank',
}


def genitive_to_nominative(gen):
    """Convert a genitive father name to nominative."""
    if not gen:
        return gen
    if len(gen) <= 2:
        return gen
    if gen.endswith('.') and len(gen) <= 3:
        return gen

    lower = gen.lower()

    if lower in _GENITIVE_TO_NOMINATIVE:
        nom = _GENITIVE_TO_NOMINATIVE[lower]
        if gen[0].isupper():
            return nom[0].upper() + nom[1:]
        return nom

    if gen.endswith('a') and len(gen) > 3:
        if lower in _NOM_A_FOREIGN:
            return gen
        base = gen[:-1]
        base_lower = base.lower()
        if base_lower in _NOM_O_BASES:
            return base + 'o'
        if len(base) >= 2 and base[-1] not in _VOWELS and base[-2] not in _VOWELS:
            last = base[-1].lower()
            penult = base[-2].lower()
            if last == 'k':
                return base + 'o'
            if last == 'l':
                return base + 'o'
            if last == 'r' and penult in ('t', 'd'):
                return base[:-1] + 'a' + base[-1]
            if last == 'đ':
                return base + 'e'
            return base
        if len(base) >= 2 and base[-1].lower() == 'j' and base[-2].lower() in ('o', 'i'):
            return base + 'e'
        return base

    if gen.endswith('e') and len(gen) > 3:
        if lower in _NOM_E_NAMES:
            return gen
        if lower.endswith('ije'):
            return gen[:-1] + 'a'
        base = gen[:-1]
        e_base = base.lower()
        if e_base in _NOM_O_BASES:
            return base + 'o'
        if len(base) >= 2 and base[-1] not in _VOWELS and base[-2] not in _VOWELS:
            last = base[-1].lower()
            if last == 'k':
                return base + 'o'
            if last == 'l':
                return base + 'o'
        return base + 'a'

    return gen


# ── Field extraction ─────────────────────────────────────────────

_BORN = r'(?:[Rr]ođen[aeo]?|[Rr]oden[a]?|[Rr]o\s*đen[a]?|ro\s+đen[a]?)'

_NATIONALITIES = {
    'srbin', 'srpkinja', 'hrvat', 'hrvatica', 'musliman', 'muslimanka',
    'crnogorac', 'crnogorka', 'jugosloven', 'jugoslovenka',
    'jevrejin', 'jevrejka', 'slovenac', 'slovenka',
    'makedonac', 'makedonka', 'šiptar', 'šiptarka',
    'čeh', 'čehinja', 'mađar', 'mađarica',
    'rus', 'ruskinja', 'italijan', 'italijanka',
    'nemac', 'nemica', 'poljak', 'poljakinja',
    'rusin', 'rusinka', 'slovak', 'slovakinja',
    'ukrajinac', 'ukrajinka', 'bugarin', 'bugarka',
}


def _clean_birth_place(bp):
    """Clean birth place: truncate at ALL CAPS words (merged entry artifacts)."""
    if not bp:
        return bp
    # If birth place contains an ALL-CAPS word (3+ chars), truncate before it
    words = bp.split()
    cleaned = []
    for w in words:
        alpha = [c for c in w if c.isalpha()]
        if len(alpha) >= 3 and all(c.isupper() for c in alpha):
            break
        # Also check for mid-word case change (e.g., "BosanSTOJANOVIĆ")
        m = re.search(r'[a-zčćšđž][A-ZČĆŠĐŽ]{2,}', w)
        if m:
            w = w[:m.start() + 1]
            cleaned.append(w)
            break
        cleaned.append(w)
    result = ' '.join(cleaned).strip().rstrip(',.')
    return result if result else bp


def strip_narrative_tail(text):
    """Strip diary/narrative excerpts merged at the end of person entries."""
    # Pattern: date like "11. jun 1943. -" signals start of diary entry
    m = re.search(r'\.\s+\d{1,2}\.\s+(?:jan|feb|mart|april|maj|jun|jul|avg|sep|okt|nov|dec)\w*\s+\d{4}\.\s*-\s+', text, re.IGNORECASE)
    if m and m.start() > 50:
        return text[:m.start() + 1].strip()
    return text


_DEATH_VERB = (
    r'(?:[Pp]oginuo?l?a?|[Uu]mr[ola]a?|[Uu]bijen[a]?|[Uu]bili'
    r'|[Ss]treljan[a]?|[Ss]trijeljan[a]?|[Ss]treljali'
    r'|[Oo]bešen[a]?|[Nn]estao?l?a?)'
)

_MONTHS_PAT = (
    r'(?:januar[aiu]?|februar[aiu]?|mart[aiu]?|april[aiu]?|maj[au]?'
    r'|jun[aiu]?|jul[aiu]?|avgust[aiu]?'
    r'|septemb(?:ar|ra|ru|rom)?|oktob(?:ar|ra|ru|rom)?'
    r'|novemb(?:ar|ra|ru|rom)?|decemb(?:ar|ra|ru|rom)?)'
)

# ── Place name nominative conversion ──────────────────────────────

# Multi-word place names: oblique → nominative
_PLACE_NOM_MULTI = {
    'istočnoj bosni': 'Istočna Bosna',
    'gornjim barama': 'Gornje Bare',
    'donjim barama': 'Donje Bare',
    'čokove luke': 'Čokova Luka',
    'cokove luke': 'Čokova Luka',
    'popovog mosta': 'Popov Most',
    'bijelog polja': 'Bijelo Polje',
    'crnoj gori': 'Crna Gora',
    'sremskom frontu': 'Sremski front',
    'nove varoši': 'Nova Varoš',
    'novoj varoši': 'Nova Varoš',
    'pivskoj planini': 'Pivska planina',
    'pivskoj Planini': 'Pivska planina',
    'novom sadu': 'Novi Sad',
    'banja luci': 'Banja Luka',
    'banja luke': 'Banja Luka',
    'banja luku': 'Banja Luka',
    'han pijeska': 'Han Pijesak',
    'šćepan polja': 'Šćepan Polje',
    'sćepan polju': 'Šćepan Polje',
    'šćepan polju': 'Šćepan Polje',
    'mrkonjić grada': 'Mrkonjić Grad',
    'slavonske požege': 'Slavonska Požega',
    'bijelom polju': 'Bijelo Polje',
    'gornjeg vakufa': 'Gornji Vakuf',
    'širokog brijega': 'Široki Brijeg',
    'bačkoj palanci': 'Bačka Palanka',
    'lučkih koliba': 'Lučke Kolibe',
    'dragoš sedla': 'Dragoš Sedlo',
    'dragoš sedlu, povrh sutjeske': 'Dragoš Sedlo, povrh Sutjeske',
    'bosanskog petrovca': 'Bosanski Petrovac',
    'herceg novog': 'Herceg Novi',
    'bajine bašte': 'Bajina Bašta',
    'pivskog manastira': 'Pivski manastir',
    'donjih bara': 'Donje Bare',
    'stružinskom brdu': 'Stružinsko Brdo',
    'banatskom velikom selu': 'Banatsko Veliko Selo',
    # Descriptive + place
    'kanjonu pive': 'kanjon Pive',
    'kanjonu hrčavke': 'kanjon Hrčavke',
    'kanjonu tare': 'kanjon Tare',
    'kanjonu sutjeske': 'kanjon Sutjeske',
    'planini sinjavini': 'planina Sinjavina',
    'planini romaniji': 'planina Romanija',
    'planini jahorini': 'planina Jahorina',
    'planini zlatibor': 'planina Zlatibor',
    'planini maglić': 'planina Maglić',
    'planini ozren': 'planina Ozren',
    'pruzi sarajevo-višegrad': 'pruga Sarajevo-Višegrad',
    'pruzi sarajevo': 'pruga Sarajevo',
    'komunikaciji sarajevo-višegrad': 'komunikacija Sarajevo-Višegrad',
    'reci komarnici': 'reka Komarnica',
    'reci ćehotini': 'reka Ćehotina',
    'ostrvu šolti': 'ostrvo Šolta',
    'izvornom rejonu pive': 'izvorni rejon Pive',
    'brdu ozren povrh tjentišta': 'brdo Ozren povrh Tjentišta',
    'brdu mala košuta': 'brdo Mala Košuta',
    'brdu hranjen, goražde': 'brdo Hranjen, Goražde',
    'zečjem brdu, južno od foče': 'Zečje Brdo, južno od Foče',
    'zlatnom boru, jugoistočno od foče': 'Zlatni Bor, jugoistočno od Foče',
    'kosi bavan, zelengora': 'kosa Bavan, Zelengora',
    'barama povrh sutjeske': 'Bare povrh Sutjeske',
    'krvavim brdima, južno od mratinja': 'Krvava Brda, južno od Mratinja',
    # Comma-separated (place, municipality)
    'mrežicama, miljevina': 'Mrežice, Miljevina',
    'caparda, zvornik': 'Caparde, Zvornik',
    'mliništa, mrkonjić grad': 'Mlinište, Mrkonjić Grad',
    'mliništu, mrkonjić grad': 'Mlinište, Mrkonjić Grad',
    'brljeva, južno od mratinja': 'Brljevo, južno od Mratinja',
    'lijeve rijeke, kolašin': 'Lijeva Rijeka, Kolašin',
    'ciste velike, imotski': 'Cista Velika, Imotski',
    'ciste vele, imotski': 'Cista Velika, Imotski',
    'šahovića, bijelo polje': 'Šahovići, Bijelo Polje',
    'čelebića, foča': 'Čelebići, Foča',
    'mateševa, kolašin': 'Mateševo, Kolašin',
    'metaljke, čajniče': 'Metaljka, Čajniče',
    'donjoj trnovi, ugljevik': 'Donja Trnova, Ugljevik',
    'rataj, miljevina': 'Rataji, Miljevina',
    'sokolovića, sokolac': 'Sokolovići, Sokolac',
    'požarnice, tuzla': 'Požarnica, Tuzla',
    'zavajita, čelebić': 'Zavajit, Čelebić',
    'živinica, tuzla': 'Živinice, Tuzla',
    'grahova, nikšić': 'Grahovo, Nikšić',
    'širokog brijega, mostar': 'Široki Brijeg, Mostar',
    'vrbovca, zagreb': 'Vrbovec, Zagreb',
    'jeleč, miljevina': 'Jeleč, Miljevina',
    'šujica, duvno': 'Šujica, Duvno',
    'šuica, duvno': 'Šujica, Duvno',
    'gradac, pljevlja': 'Gradac, Pljevlja',
    'koliba javorak, južno od mratinja': 'koliba Javorak, južno od Mratinja',
    'zaseoku mrežice, miljevina': 'zaseok Mrežice, Miljevina',
    # Non-place values to pass through unchanged
    'nemačkom logoru aušvic': 'logor Aušvic',
    'sastavu centralne bolnice': 'Centralna bolnica',
    'saobraćajnoj nesreći': 'saobraćajna nesreća',
    'avionskoj nesreći': 'avionska nesreća',
    'rodnom mestu': 'rodno mesto',
    'sutjesci kao bolesnik': 'Sutjeska',
    'sutjesci kao ranjenik': 'Sutjeska',
    'sutjesci ju': 'Sutjeska',
    'le to': None,  # OCR garbage
}

# Single-word explicit lookup for irregular/common forms
_PLACE_NOM_SINGLE = {
    # Irregular neuter genitive (epenthetic vowel)
    'pljevalja': 'Pljevlja',
    # Neuter -o stems (genitive -a → nominative -o)
    'livna': 'Livno', 'livnu': 'Livno',
    'bugojnа': 'Bugojno', 'bugojnu': 'Bugojno', 'bugоjna': 'Bugojno',
    'duvna': 'Duvno', 'duvnu': 'Duvno',
    'gacka': 'Gacko', 'gacku': 'Gacko',
    'jajca': 'Jajce', 'jajcu': 'Jajce',
    'goražda': 'Goražde', 'goraždu': 'Goražde',
    'kupresa': 'Kupres',
    # Masculine with fleeting "a"
    'balinovca': 'Balinovac',
    'sokolca': 'Sokolac',
    'mojkovca': 'Mojkovac',
    'siska': 'Sisak',
    'kragujevca': 'Kragujevac',
    'čačka': 'Čačak',
    'pelješca': 'Pelješac',
    'kruševca': 'Kruševac',
    'govza': 'Govza',  # village name (feminine -a nominative)
    # Plurale tantum (nominative = plural)
    'pljevljima': 'Pljevlja', 'pljevlji': 'Pljevlja',
    # Feminine nominative -a (prevent stripping)
    'bileća': 'Bileća', 'bileću': 'Bileća',
    'jabuka': 'Jabuka',
    'prača': 'Prača',
    'sunja': 'Sunja',
    # Neuter -o (irregular genitive)
    'bugojna': 'Bugojno', 'bugojnu': 'Bugojno',
    # Genitive truncation fixes
    'zadra': 'Zadar', 'zadru': 'Zadar',
    'zenice': 'Zenica', 'zenicu': 'Zenica',
    # OCR variants
    'suhe': 'Suha',
    'suhc': 'Suha',
    'eoče': 'Foča',
}


def _place_word_to_nom(word):
    """Convert a single place-name word from oblique case to nominative."""
    if not word or len(word) <= 2:
        return word

    lower = word.lower()
    _vowels_set = set('aeiou')

    # Explicit lookup
    if lower in _PLACE_NOM_SINGLE:
        nom = _PLACE_NOM_SINGLE[lower]
        return nom[0].upper() + nom[1:] if word[0].isupper() else nom

    # ── Plural locative endings ──
    # -ićima / -ačima / -icama → strip -ma
    if lower.endswith('ima') and len(word) > 5:
        return word[:-2]  # strip -ma → nominative plural

    # -ama → feminine plural: strip -ama, add -e
    if lower.endswith('ama') and len(word) > 5:
        return word[:-3] + 'e'

    # ── Locative feminine (-i ending) ──
    if lower.endswith('i') and len(word) > 3:
        stem = word[:-1]
        stem_lower = stem.lower()

        # Palatalization reversals (locative of -ka/-ga stems)
        # Only when consonant precedes c/z (Sutjesci→Sutjeska)
        # NOT when vowel precedes (Majevici→Majevica, from -ica stem)
        if (stem_lower.endswith('c')
                and len(stem_lower) >= 2
                and stem_lower[-2] not in 'aeiouić'
                and not stem_lower.endswith(('ić', 'ać', 'oć', 'eć', 'uć'))):
            return stem[:-1] + 'ka'
        if (stem_lower.endswith('z')
                and len(stem_lower) >= 2
                and stem_lower[-2] not in 'aeiou'):
            return stem[:-1] + 'ga'

        # Regular: -Ci → -Ca (č→ča, š→ša, ž→ža, đ→đa, and all others)
        return stem + 'a'

    # ── Locative masculine/neuter (-u ending) ──
    if lower.endswith('u') and len(word) > 3:
        stem = word[:-1]
        stem_lower = stem.lower()

        # Neuter -evo/-ovo stems: Vučevu → Vučevo
        if stem_lower.endswith(('ev', 'ov')):
            return stem + 'o'

        # Neuter soft-consonant stems: -lju → -lje, -nju → -nje
        if stem_lower.endswith(('lj', 'nj')):
            return stem + 'e'

        # Neuter št stem: Tjentištu → Tjentište
        if stem_lower.endswith('št'):
            return stem + 'e'

        # Neuter -ič/-ic stems: Užicu → Užice, Čajniču → Čajniče
        if stem_lower.endswith(('ič', 'ic')):
            return stem + 'e'

        # Consonant cluster → fleeting "a": Sisku→Sisak, Čačku→Čačak
        if (len(stem) >= 3
                and stem[-1].isalpha() and stem[-2].isalpha()
                and stem[-1].lower() not in _vowels_set
                and stem[-2].lower() not in _vowels_set):
            return stem[:-1] + 'a' + stem[-1]

        # Masculine: just strip -u (Beogradu → Beograd)
        return stem

    # ── Genitive masculine/neuter (-a ending) ──
    if lower.endswith('a') and len(word) > 3:
        stem = word[:-1]
        stem_lower = stem.lower()

        # Neuter -evo/-ovo stems: Valjeva→Valjevo, Sarajeva→Sarajevo
        if stem_lower.endswith(('ev', 'ov')):
            return stem + 'o'

        # Handle nj/lj digraphs (check char BEFORE the digraph)
        if stem_lower.endswith(('nj', 'lj')) and len(stem) >= 3:
            if stem_lower[-3] in _vowels_set:
                return stem + 'e'  # neuter: Mratinj→Mratinje, Prijepolj→Prijepolje
            else:
                return stem[:-2] + 'a' + stem[-2:]  # fleeting a: Kladnj→Kladanj

        # Handle št ending → neuter
        if stem_lower.endswith(('šт', 'št')):
            return stem + 'e'

        # Neuter -ič/-ic stems (genitive -iča/-ica → nominative -iče/-ice)
        if stem_lower.endswith(('ič', 'ic')) and len(stem) >= 3:
            return stem + 'e'

        # Other consonant cluster at end → fleeting "a"
        if (len(stem) >= 3
                and stem[-1].isalpha() and stem[-2].isalpha()
                and stem[-1].lower() not in _vowels_set
                and stem[-2].lower() not in _vowels_set):
            return stem[:-1] + 'a' + stem[-1]

        # Masculine: strip -a (Travnika → Travnik)
        return stem

    # ── Genitive feminine (-e ending) ──
    if lower.endswith('e') and len(word) > 3:
        return word[:-1] + 'a'

    # ── Adjective endings ──
    if lower.endswith('oj') and len(word) > 4:
        return word[:-2] + 'a'  # feminine: Istočnoj → Istočna
    if lower.endswith('og') and len(word) > 4:
        return word[:-2] + 'o'  # default to neuter: Bijelog → Bijelo
    if lower.endswith('om') and len(word) > 4:
        # Could be masc or neuter; leave as-is unless in lookup
        return word[:-2]  # strip -om: Sremskom → Sremsk... not great
    if lower.endswith('im') and len(word) > 4:
        return word[:-2] + 'e'  # plural: Gornjim → Gornje

    return word


def place_to_nominative(place):
    """Convert a place name from oblique case (locative/genitive) to nominative."""
    if not place:
        return place

    lower = place.lower()

    # Multi-word lookup (exact match)
    if lower in _PLACE_NOM_MULTI:
        return _PLACE_NOM_MULTI[lower]

    # Handle comma-separated: "Place, Municipality"
    if ', ' in place:
        parts = place.split(', ', 1)
        first_nom = place_to_nominative(parts[0])
        if first_nom:
            return first_nom + ', ' + parts[1]
        return place

    # Single word
    words = place.split()
    if len(words) == 1:
        return _place_word_to_nom(words[0])

    # Multi-word not in lookup: convert each word
    return ' '.join(_place_word_to_nom(w) for w in words)
