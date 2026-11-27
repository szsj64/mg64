#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import json

# Italian -> English key translations
KEY_TRANSLATIONS = {
    "recid": "record_id",
    "Cognome": "surname",
    "Nome": "given_name",
    "M/F": "sex",
    "Paternità": "father_name",
    "Maternità": "mother_name",
    "Luogo di nascita": "birth_place",
    "Nazione o Nazionalità": "nationality",
    "Data di nascita": "birth_date",
    "Godina rođenja": "birth_year",
    "Familiari": "family_members",
    "In Italia a": "location_in_italy",
    "In Italia da": "origin_before_italy",
    "Ultima località o campo di internamento": "last_internment_location",
    "Provincia": "province",
    "Percorso di internamento": "internment_path",
    "Deportato/Esito": "deported_outcome",
    "Dopo la fuga e/o la liberazione a": "post_liberation",
    "Fonti": "sources",
}

# Italian nationality/country -> Croatian translations
NATIONALITY_TO_CROATIAN = {
    "Apolide": "Apatrid",
    "Apolide (ex jugoslavo)": "Apatrid (bivši Jugoslaven)",
    "Apolide (ex tedesco)": "Apatrid (bivši Nijemac)",
    "Apolide (ex austriaco)": "Apatrid (bivši Austrijanac)",
    "Apolide (ex polacco)": "Apatrid (bivši Poljak)",
    "Apolide (ex rumeno)": "Apatrid (bivši Rumunj)",
    "Apolide (ex russo)": "Apatrid (bivši Rus)",
    "Apolide (ex ungherese)": "Apatrid (bivši Mađar)",
    "Apolide (ex cecoslovacco)": "Apatrid (bivši Čehoslovak)",
    "Anglo-libico": "Anglo-libijski",
    "Anglo-libica": "Anglo-libijska",
    "Argentino": "Argentinac",
    "Argentina": "Argentinka",
    "Austriaco": "Austrijanac",
    "Austriaca": "Austrijanka",
    "Belga": "Belgijanac/Belgijanka",
    "Brasiliano": "Brazilac",
    "Brasiliana": "Brazilka",
    "Britannico": "Britanac",
    "Britannica": "Britanka",
    "Bulgaro": "Bugarin",
    "Bulgara": "Bugarka",
    "Cecoslovacco": "Čehoslovak",
    "Cecoslovacca": "Čehoslovakinja",
    "Cileno": "Čileanac",
    "Cilena": "Čileanka",
    "Cinese": "Kinez/Kineskinja",
    "Colombiano": "Kolumbijac",
    "Colombiana": "Kolumbijka",
    "Croato": "Hrvat",
    "Croata": "Hrvatica",
    "Cubano": "Kubanac",
    "Cubana": "Kubanka",
    "Danese": "Danac/Dankinja",
    "Egiziano": "Egipčanin",
    "Egiziana": "Egipčanka",
    "Estone": "Estonac/Estonka",
    "Finlandese": "Finac/Finka",
    "Francese": "Francuz/Francuskinja",
    "Greco": "Grk",
    "Greca": "Grkinja",
    "Inglese": "Englez/Engleskinja",
    "Iracheno": "Iračanin",
    "Irachena": "Iračanka",
    "Iraniano": "Iranac",
    "Iraniana": "Iranka",
    "Italiano": "Talijan",
    "Italiana": "Talijanka",
    "Jugoslavo": "Jugoslaven",
    "Jugoslava": "Jugoslavenka",
    "Lettone": "Letonac/Letonka",
    "Libanese": "Libanonac/Libanonka",
    "Lituano": "Litvanac",
    "Lituana": "Litvanka",
    "Lussemburghese": "Luksemburžanin/Luksemburžanka",
    "Marocchino": "Marokanac",
    "Marocchina": "Marokanka",
    "Messicano": "Meksikanac",
    "Messicana": "Meksikanka",
    "Norvegese": "Norvežanin/Norvežanka",
    "Olandese": "Nizozemac/Nizozemka",
    "Ottomano": "Osmanac",
    "Ottomana": "Osmanka",
    "Palestinese": "Palestinac/Palestinka",
    "Polacco": "Poljak",
    "Polacca": "Poljakinja",
    "Portoghese": "Portugalac/Portugalka",
    "Romeno": "Rumunj",
    "Romena": "Rumunjka",
    "Rumeno": "Rumunj",
    "Rumena": "Rumunjka",
    "Russo": "Rus",
    "Russa": "Ruskinja",
    "Serbo": "Srbin",
    "Serba": "Srpkinja",
    "Siriano": "Sirijac",
    "Siriana": "Sirijka",
    "Slovacco": "Slovak",
    "Slovacca": "Slovakinja",
    "Spagnolo": "Španjolac",
    "Spagnola": "Španjolka",
    "Statunitense": "Amerikanac/Amerikanka",
    "Sudafricano": "Južnoafrikanac",
    "Sudafricana": "Južnoafrikanka",
    "Svedese": "Šveđanin/Šveđanka",
    "Svizzero": "Švicarac",
    "Svizzera": "Švicarka",
    "Tedesco": "Nijemac",
    "Tedesca": "Njemica",
    "Tunisino": "Tunižanin",
    "Tunisina": "Tunižanka",
    "Turco": "Turčin",
    "Turca": "Turkinja",
    "Ucraino": "Ukrajinac",
    "Ucraina": "Ukrajinka",
    "Ungherese": "Mađar/Mađarica",
    "Uruguayano": "Urugvajac",
    "Uruguayana": "Urugvajka",
}

# Italian sex -> Croatian
SEX_TO_CROATIAN = {
    "M": "M",
    "F": "Ž",
}

# Deportation/outcome -> Croatian
DEPORTED_OUTCOME_TO_CROATIAN = {
    "Sì Sopravvissuto": "Da Preživio",
    "Sì Sopravvissuta": "Da Preživjela",
    "Sì Non sopravvissuto": "Da Nije preživio",
    "Sì Non sopravvissuta": "Da Nije preživjela",
    "No": "Ne",
    "Sì": "Da",
    "Sopravvissuto": "Preživio",
    "Sopravvissuta": "Preživjela",
    "Non sopravvissuto": "Nije preživio",
    "Non sopravvissuta": "Nije preživjela",
}


def translate_nationality(value):
    if not value:
        return value
    v = value.strip()
    if v in NATIONALITY_TO_CROATIAN:
        return NATIONALITY_TO_CROATIAN[v]
    lower_map = {k.lower(): v for k, v in NATIONALITY_TO_CROATIAN.items()}
    if v.lower() in lower_map:
        return lower_map[v.lower()]
    return value


def translate_deported_outcome(value):
    if not value:
        return value
    v = value.strip()
    if v in DEPORTED_OUTCOME_TO_CROATIAN:
        return DEPORTED_OUTCOME_TO_CROATIAN[v]
    for it_val, hr_val in DEPORTED_OUTCOME_TO_CROATIAN.items():
        if it_val.lower() == v.lower():
            return hr_val
    return value


def translate_sex(value):
    if not value:
        return value
    v = value.strip()
    return SEX_TO_CROATIAN.get(v, value)


def translate_record(record):
    translated = {}
    for it_key, en_key in KEY_TRANSLATIONS.items():
        value = record.get(it_key, "")
        if en_key == "nationality":
            value = translate_nationality(value)
        elif en_key == "sex":
            value = translate_sex(value)
        elif en_key == "deported_outcome":
            value = translate_deported_outcome(value)
        translated[en_key] = value
    return translated


def main():
    parser = argparse.ArgumentParser(description="Translate ap.json keys to English and values to Croatian.")
    parser.add_argument("-i", "--input", required=True, help="Input JSON file (ap.json).")
    parser.add_argument("-o", "--output", required=True, help="Output JSON file (ap_hr.json).")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output.")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)

    translated = [translate_record(r) for r in data]

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(translated, f, indent=2, ensure_ascii=False)

    if args.verbose:
        print(f"Translated {len(translated)} records to {args.output}")


if __name__ == "__main__":
    main()
