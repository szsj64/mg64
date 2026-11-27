# -*- coding: utf-8 -*-
"""
Place name case conversion tables and functions for Serbian.
Maps genitive and locative forms to nominative for place names
found in J. Romano's SPISAK UČESNIKA U NOR.

Serbian cases for place names:
  - Genitive (from "iz X"): Beograda, Subotice, Novog Sada
  - Locative (from "u X"): Beogradu, Subotici, Novom Sadu
  - Nominative (base form): Beograd, Subotica, Novi Sad
"""

# ── Lookup table: oblique form → nominative ──
# Organized by pattern. Covers all forms appearing >= 2 times in the dataset.

PLACE_NOMINATIVE = {
    # ============================================================
    # GENITIVE FORMS (from "iz X")
    # ============================================================

    # --- Masculine: genitive -a → remove -a ---
    "Beograda": "Beograd",
    "Zagreba": "Zagreb",
    "Osijeka": "Osijek",
    "Splita": "Split",
    "Bitolja": "Bitolj",
    "Mostara": "Mostar",
    "Zemuna": "Zemun",
    "Sombora": "Sombor",
    "Bjelovara": "Bjelovar",
    "Daruvara": "Daruvar",
    "Travnika": "Travnik",
    "Dubrovnika": "Dubrovnik",
    "Sušaka": "Sušak",
    "Petrovgrada": "Petrovgrad",
    "Vukovara": "Vukovar",
    "Varaždina": "Varaždin",
    "Šibenika": "Šibenik",
    "Ludbrega": "Ludbreg",
    "Bihaća": "Bihać",
    "Ogulina": "Ogulin",
    "Prijedora": "Prijedor",
    "Vrbasa": "Vrbas",
    "Zvornika": "Zvornik",
    "Doboja": "Doboj",
    "Maribora": "Maribor",
    "Kraljeva": "Kraljevo",  # neuter -o
    "Bezdana": "Bezdan",
    "Iloka": "Ilok",
    "Visokog": "Visoko",  # neuter adjective-noun
    "Štipa": "Štip",
    "Cazina": "Cazin",
    "Jajca": "Jajce",
    "Tutina": "Tutin",
    "Valjeva": "Valjevo",  # neuter -o
    "Segedina": "Segedin",
    "Zadra": "Zadar",  # fleeting a
    "Zrenjanina": "Zrenjanin",
    "Srbobrana": "Srbobran",
    "Prnjavora": "Prnjavor",
    "Konjica": "Konjic",
    "Krupnja": "Krupanj",  # fleeting a
    "Vrbovskog": "Vrbovsko",  # neuter adjective-noun
    "Tešnja": "Tešanj",  # fleeting a
    "Dalja": "Dalj",
    "Pirota": "Pirot",
    "Šapca": "Šabac",  # fleeting a + consonant change
    "Niša": "Niš",
    "Siska": "Sisak",  # fleeting a
    "Ivanićgrada": "Ivanićgrad",

    # --- Masculine with fleeting vowel: -ca/-ca → -ac ---
    "Karlovca": "Karlovac",
    "Čakovca": "Čakovec",
    "Pakraca": "Pakrac",
    "Leskovca": "Leskovac",
    "Kragujevca": "Kragujevac",
    "Vršca": "Vršac",
    "Aleksinca": "Aleksinac",
    "Požarevca": "Požarevac",
    "Samobora": "Samobor",

    # --- Neuter -o: genitive -a → nominative -o ---
    "Sarajeva": "Sarajevo",
    "Đakova": "Đakovo",
    "Pančeva": "Pančevo",
    "Olova": "Olovo",
    "Smedereva": "Smederevo",
    "Svetozareva": "Svetozarevo",
    "Svetozarevu": "Svetozarevo",
    "Bugojna": "Bugojno",
    "Goražda": "Goražde",  # neuter -e
    "Miokovićeva": "Miokovićevo",
    "Bosiljeva": "Bosiljevo",
    "Kutjeva": "Kutjevo",

    # --- Neuter -e: genitive -a → nominative -e ---
    "Skoplja": "Skoplje",
    "Užica": "Užice",
    "Brčkog": "Brčko",  # neuter adjective-noun

    # --- Neuter -e: genitive -a → nominative -šte/-šće ---
    "Belišća": "Belišće",
    "Zavidovića": "Zavidovići",  # actually plural

    # --- Feminine: genitive -e → nominative -a ---
    "Subotice": "Subotica",
    "Zenice": "Zenica",
    "Tuzle": "Tuzla",
    "Banjaluke": "Banjaluka",
    "Bijeljine": "Bijeljina",
    "Prištine": "Priština",
    "Virovitice": "Virovitica",
    "Sente": "Senta",
    "Koprivnice": "Koprivnica",
    "Kikinde": "Kikinda",
    "Lendave": "Lendava",
    "Makarske": "Makarska",
    "Dervente": "Derventa",
    "Rogatice": "Rogatica",
    "Debeljače": "Debeljača",
    "Kutine": "Kutina",
    "Popovače": "Popovača",
    "Orahovice": "Orahovica",
    "Dubrave": "Dubrava",
    "Gračanice": "Gračanica",
    "Krapine": "Krapina",
    "Novske": "Novska",
    "Vlasenice": "Vlasenica",
    "Rume": "Ruma",
    "Rijeke": "Rijeka",
    "Pitomače": "Pitomača",
    "Srnetice": "Srnetica",
    "Pecke": "Pecka",
    "Ljubljane": "Ljubljana",
    "Budimpešte": "Budimpešta",
    "Crikvenice": "Crikvenica",
    "Garešnice": "Garešnica",
    "Opatije": "Opatija",
    "Pregrade": "Pregrada",
    "Kuršumlije": "Kuršumlija",
    "Loznice": "Loznica",
    "Srebrenice": "Srebrenica",
    "Srpske Crnje": "Srpska Crnja",

    # --- Feminine: genitive -e for foreign/country names ---
    "Italije": "Italija",
    "Mađarske": "Mađarska",
    "Austrije": "Austrija",
    "Poljske": "Poljska",
    "Španije": "Španija",

    # --- Plural: genitive plural → nominative plural ---
    "Vinkovaca": "Vinkovci",
    "Križevaca": "Križevci",
    "Feričanaca": "Feričanci",
    "Đurđenovaca": "Đurđenovci",
    "Badovinaca": "Badovinci",
    "Našica": "Našice",
    "Senteša": "Senteš",

    # --- Genitive of -ce/-šće plurals ---
    "Žepča": "Žepče",

    # --- Multi-word genitive ---
    "Novog Sada": "Novi Sad",
    "Slavonskog Broda": "Slavonski Brod",
    "Sremske Mitrovice": "Sremska Mitrovica",
    "Bačke Topole": "Bačka Topola",
    "Murske Sobote": "Murska Sobota",
    "Slavonske Požege": "Slavonska Požega",
    "Podravske Slatine": "Podravska Slatina",
    "Bačke Palanke": "Bačka Palanka",
    "Sanskog Mosta": "Sanski Most",
    "Nove Gradiške": "Nova Gradiška",
    "Novog Pazara": "Novi Pazar",
    "Gornjeg Milanovca": "Gornji Milanovac",
    "Stare Pazove": "Stara Pazova",
    "Sremskih Karlovaca": "Sremski Karlovci",
    "Bačkog Petrovog Sela": "Bačko Petrovo Selo",
    "Bačkog Petrovog sela": "Bačko Petrovo Selo",
    "Donjeg Vakufa": "Donji Vakuf",
    "Bosanske Gradiške": "Bosanska Gradiška",
    "Dugog sela": "Dugo Selo",
    "Novog Gradaca": "Novi Gradac",
    "Donjeg Miholjca": "Donji Miholjac",
    "Vojnog Križa": "Vojni Križ",
    "Bosanskog Broda": "Bosanski Brod",
    "Bosanskog Novog": "Bosanski Novi",
    "Bosanske Dubice": "Bosanska Dubica",
    "Herceg Novog": "Herceg Novi",
    "Han Krama": "Han Kram",
    "Bijelog Polja": "Bijelo Polje",
    "Grubišnog Polja": "Grubišno Polje",
    "Kotor Varoši": "Kotor Varoš",
    "Donje Stubice": "Donja Stubica",
    "Srpske Kapele": "Srpska Kapela",
    "Stare Moravice": "Stara Moravica",
    "Stare Kanjiže": "Stara Kanjiža",
    "Nove Bukovice": "Nova Bukovica",
    "Nove Kanjiže": "Nova Kanjiža",
    "Duge Rese": "Duga Resa",
    "Starog Topolja": "Staro Topolje",
    "Bačke": "Bačka",
    "Nove Gradiške": "Nova Gradiška",

    # --- OCR variants of common genitives ---
    "Sara jeva": "Sarajevo",
    "Sa rajeva": "Sarajevo",
    "Saraieva": "Sarajevo",
    "Sarajera": "Sarajevo",
    "Saraje va": "Sarajevo",
    "Za greba": "Zagreb",
    "Zaqreba": "Zagreb",
    "Zagerba": "Zagreb",
    "Zagieba": "Zagreb",
    "Zagre ba": "Zagreb",
    "Zagroba": "Zagreb",
    "Zaq reba": "Zagreb",
    "Beogada": "Beograd",
    "Beogiada": "Beograd",
    "Beonrada": "Beograd",
    "Bitolia": "Bitolj",
    "Bitulja": "Bitolj",
    "Btiolja": "Bitolj",
    "Bihača": "Bihać",
    "Biieljine": "Bijeljina",
    "Siavonskog Broda": "Slavonski Brod",
    "Slavonksog Broda": "Slavonski Brod",
    "Slavonskoq Broda": "Slavonski Brod",
    "Sremske Mi trovice": "Sremska Mitrovica",
    "Sremske Mitrovlce": "Sremska Mitrovica",
    "Kar lovca": "Karlovac",
    "Novog Sa da": "Novi Sad",
    "Petrovgra da": "Petrovgrad",
    "Viroviti ce": "Virovitica",
    "Virovitce": "Virovitica",
    "Prije dora": "Prijedor",
    "Kruševlce": "Kruševac",
    "Subo tice": "Subotica",
    "Šioenika": "Šibenik",
    "Zenize": "Zenica",
    "Donjeq Vakufa": "Donji Vakuf",
    "Bosanske rGadiške": "Bosanska Gradiška",
    "Bugoj na": "Bugojno",
    "Petrovgrada fZrenjanin)": "Petrovgrad",
    "Beograda član SKOJ-a": "Beograd",

    # ============================================================
    # LOCATIVE FORMS (from "u X" / "na X")
    # ============================================================

    # --- Masculine/neuter -u → remove -u ---
    "Sarajevu": "Sarajevo",
    "Zagrebu": "Zagreb",
    "Beogradu": "Beograd",
    "Osijeku": "Osijek",
    "Travniku": "Travnik",
    "Mostaru": "Mostar",
    "Zemunu": "Zemun",
    "Nišu": "Niš",
    "Đakovu": "Đakovo",
    "Doboju": "Doboj",
    "Beču": "Beč",
    "Bihaću": "Bihać",
    "Bjelovaru": "Bjelovar",
    "Ogulinu": "Ogulin",
    "Zvorniku": "Zvornik",
    "Tešnju": "Tešanj",
    "Pečuhu": "Pečuh",
    "Vukovaru": "Vukovar",
    "Varaždinu": "Varaždin",
    "Petrovgradu": "Petrovgrad",
    "Višegradu": "Višegrad",
    "Daruvaru": "Daruvar",
    "Olovu": "Olovo",
    "Bugojnu": "Bugojno",
    "Segedinu": "Segedin",
    "Sisku": "Sisak",
    "Šapcu": "Šabac",
    "Pančevu": "Pančevo",
    "Voćinu": "Voćin",
    "Pakracu": "Pakrac",
    "Vršcu": "Vršac",
    "Bitolju": "Bitolj",
    "Požarevcu": "Požarevac",
    "Pirotu": "Pirot",
    "Prijedoru": "Prijedor",
    "Trstu": "Trst",
    "Pragu": "Prag",
    "Solunu": "Solun",
    "Temerinu": "Temerin",
    "Lavovu": "Lavov",
    "Minhenu": "Minhen",
    "Berlinu": "Berlin",
    "Lajpcigu": "Lajpcig",
    "Dalju": "Dalj",
    "Jajcu": "Jajce",
    "Skoplju": "Skoplje",
    "Belišću": "Belišće",
    "Splitu": "Split",
    "Ludbregu": "Ludbreg",
    "Kladnju": "Kladanj",
    "Štipu": "Štip",
    "Zepču": "Zepče",
    "Krnjaku": "Krnjak",
    "Čantaviru": "Čantavir",
    "Tarčinu": "Tarčin",
    "Sigetvaru": "Sigetvar",
    "Bezdanu": "Bezdan",
    "Dubrovniku": "Dubrovnik",
    "Maradiku": "Maradik",
    "Apatinu": "Apatin",
    "Kaću": "Kać",
    "Iloku": "Ilok",
    "Gacku": "Gacko",
    "Brnu": "Brno",
    "Bajmoku": "Bajmok",
    "Lačarku": "Lačarak",
    "Hroznetinu": "Hroznetin",
    "Valpovu": "Valpovo",
    "Kovinu": "Kovin",
    "Radomsku": "Radomsko",
    "Jazovu": "Jazovo",
    "Iharošu": "Iharoš",
    "Karlovcu": "Karlovac",
    "Leskovcu": "Leskovac",
    "Kragujevcu": "Kragujevac",
    "Gradištu": "Gradište",
    "Gracu": "Grac",
    "Kupinovu": "Kupinovo",
    "Hrastinu": "Hrastin",
    "Kukujevcima": "Kukujevci",
    "Vinkovcima": "Vinkovci",
    "Križevcima": "Križevci",
    "Loborgradu": "Loborgrad",
    "Irigu": "Irig",
    "Kuzminu": "Kuzmin",
    "Srbobranu": "Srbobran",
    "Čepinu": "Čepin",
    "Dobrovcu": "Dobrovac",
    "Grabovcu": "Grabovac",
    "Đulovcu": "Đulovac",
    "Tovarniku": "Tovarnik",
    "Đurđenovcu": "Đurđenovac",
    "Petrovaradinu": "Petrovaradin",
    "Bokinu": "Bokin",
    "Virju": "Virje",
    "Rohovu": "Rohov",
    "Filipovu": "Filipovo",
    "Ripnju": "Ripanj",
    "Samboru": "Sambor",
    "Tupaju": "Tupaj",
    "Ivancu": "Ivanec",
    "Beherovu": "Beherov",
    "Rahovu": "Rahovo",
    "Ogu linu": "Ogulin",
    "Bukureštu": "Bukurešt",
    "Tarnovu": "Tarnovo",
    "Tarnopolu": "Tarnopol",
    "Ukrajinu": "Ukrajina",
    "Trnovu": "Trnovo",
    "Jadovnu": "Jadovno",
    "Jugoslaviju": "Jugoslavija",
    "Dalmaciju": "Dalmacija",
    "Makedoniju": "Makedonija",
    "Mađarsku": "Mađarska",
    "Rumuniju": "Rumunija",
    "Albaniju": "Albanija",
    "Sloveniju": "Slovenija",
    "Španiju": "Španija",

    # --- Feminine locative -i → -a ---
    "Budimpešti": "Budimpešta",
    "Subotici": "Subotica",
    "Banjaluci": "Banjaluka",
    "Bijeljini": "Bijeljina",
    "Zenici": "Zenica",
    "Koprivnici": "Koprivnica",
    "Tuzli": "Tuzla",
    "Gračanici": "Gračanica",
    "Kikindi": "Kikinda",
    "Virovitici": "Virovitica",
    "Orahovici": "Orahovica",
    "Prištini": "Priština",
    "Rumi": "Ruma",
    "Senti": "Senta",
    "Sofiji": "Sofija",
    "Rijeci": "Rijeka",
    "Derventi": "Derventa",
    "Fojnici": "Fojnica",
    "Dupnici": "Dupnica",
    "Kutini": "Kutina",
    "Rogatici": "Rogatica",
    "Dardi": "Darda",
    "Vlasenici": "Vlasenica",
    "Popovači": "Popovača",
    "Kovačici": "Kovačica",
    "Crikvenici": "Crikvenica",
    "Bedekovčini": "Bedekovčina",
    "Rigi": "Riga",
    "Odesi": "Odesa",
    "Modriči": "Modriča",
    "Glini": "Glina",
    "Jagodini": "Jagodina",
    "Županjli": "Županja",
    "Županji": "Županja",
    "Garešnici": "Garešnica",
    "Lepavini": "Lepavina",
    "Gradini": "Gradina",
    "Jablanici": "Jablanica",
    "Babinoj Gredi": "Babina Greda",
    "Baji": "Baja",

    # --- Locative -ci from -ac (fleeting vowel) ---
    # Banjaluci already covered above (feminine)

    # --- Adjective locative -om → various ---
    "Visokom": "Visoko",
    "Brčkom": "Brčko",
    "Gackom": "Gacko",
    "Ljubuškom": "Ljubuški",
    "Topuskom": "Topusko",

    # --- Multi-word locative ---
    "Slavonskom Brodu": "Slavonski Brod",
    "Slavonskoj Požegi": "Slavonska Požega",
    "Novom Sadu": "Novi Sad",
    "Novom Bečeju": "Novi Bečej",
    "Novom Pazaru": "Novi Pazar",
    "Novom Vrbasu": "Novi Vrbas",
    "Novom Kneževcu": "Novi Knežévac",
    "Novoj Gradiški": "Nova Gradiška",
    "Novoj Kapeli": "Nova Kapela",
    "Podravskoj Slatini": "Podravska Slatina",
    "Bačkoj Topoli": "Bačka Topola",
    "Bačkoj Palanci": "Bačka Palanka",
    "Staroj Pazovi": "Stara Pazova",
    "Grubišnom Polju": "Grubišno Polje",
    "Brezovom Polju": "Brezovo Polje",
    "Donjem Miholjcu": "Donji Miholjac",
    "Sanskom Mostu": "Sanski Most",
    "Velikom Bečkereku": "Veliki Bečkerek",
    "Velikoj Kikindi": "Velika Kikinda",
    "Velikoj Gorici": "Velika Gorica",
    "Herceg Novom": "Herceg Novi",
    "Banjoj Luci": "Banjaluka",
    "Banja Luci": "Banjaluka",
    "Banioj Luci": "Banjaluka",
    "Banja luci": "Banjaluka",
    "Bosanskom Petrovcu": "Bosanski Petrovac",
    "Bosanskom Petrovom Selu": "Bosansko Petrovo Selo",
    "Bosanskoj Dubici": "Bosanska Dubica",
    "Bosanskoj Gradiški": "Bosanska Gradiška",
    "Bosanskom Šamcu": "Bosanski Šamac",
    "Bosanskom šamcu": "Bosanski Šamac",
    "Starom Bečeju": "Stari Bečej",
    "Starom Gradu": "Stari Grad",
    "Starom Majdanu": "Stari Majdan",
    "Starom Petrovom Selu": "Staro Petrovo Selo",
    "Bačkom Monoštru": "Bački Monoštir",
    "Bačkom Petrovcu": "Bački Petrovac",
    "Bačkom Petrovom Selu": "Bačko Petrovo Selo",
    "Dobrom Polju": "Dobro Polje",
    "Hrvatskoj Kostajnici": "Hrvatska Kostajnica",
    "Podravskim Sesvetama": "Podravske Sesvete",
    "Slavonskog Broda": "Slavonski Brod",
    "Frankfurtu na Majni": "Frankfurt na Majni",
    "Vrgin Mostu": "Vrgin Most",
    "Veli kom Mostu": "Veliki Most",

    # --- Country/region locative ---
    "Mađarskoj": "Mađarska",
    "Poljskoj": "Poljska",
    "Češkoj": "Češka",
    "Rumuniji": "Rumunija",
    "Nemačkoj": "Nemačka",
    "Ukrajini": "Ukrajina",
    "MađarsKOj": "Mađarska",

    # --- OCR locative variants ---
    "Beograau": "Beograd",
    "Apatlnu": "Apatin",
    "Mtikačevu": "Mukačevo",
    "Vi sokom": "Visoko",
    "Bu dimpešti": "Budimpešta",
    "Ogu linu": "Ogulin",
    "Šem peteru": "Šempeter",
    "Ba čincima": "Bačinci",
    "Na šicama": "Našice",
    "Garešnicl": "Garešnica",
    "Dupnicl": "Dupnica",
    "KraOini": "Krajina",
    "Bečkereku": "Bečkerek",
    "Tarvniku": "Travnik",
    "Sv. Križu": "Sv. Križ",
    "Frkovcima": "Frkovci",
    "Palama": "Pale",
    "llijašu": "Ilijaš",
    "Ilijašu": "Ilijaš",
    "Prnjavoru": "Prnjavor",
    "Černovicama": "Černovice",
    "Čenstohovu": "Čenstohov",
    "Staroj Kanjiži": "Stara Kanjiža",
    "Feketefelde": "Feketefeld",
    "Ubu": "Ub",
    "Čeistohovu": "Čenstohov",
    "Čakovcu": "Čakovec",
    "Velikom Bukovcu": "Veliki Bukovec",
    "Kraquievcu": "Kragujevac",
    "Trnava": "Trnava",

    # --- Locative -ima/-ama (plural locative) ---
    "Zavidovićima": "Zavidovići",
    "Našicama": "Našice",
    "Vukosavcima": "Vukosavci",
    "Šekovićima": "Šekovići",
    "Pazarićima": "Pazarići",
    "Okučanima": "Okučani",
    "Ponikvama": "Ponikve",
    "Brđanima": "Brđani",
    "Hrkanovcima": "Hrkanovci",
    "Budrovcima": "Budrovci",
    "Golubincima": "Golubinci",
    "Gospođincima": "Gospođinci",
    "Grgurevcima": "Grgurevci",
    "Hadžićima": "Hadžići",
    "Komletincima": "Komletinci",
    "Košicama": "Košice",
    "Loparima": "Lopari",
    "Petrovcima": "Petrovci",
    "Rešetarima": "Rešetari",
    "Sakulama": "Sakule",
    "Sušinama": "Sušine",
    "Vracama": "Vrace",
    "Sikirevcima": "Sikirevci",
    "Velikim Bastajima": "Veliki Bastaji",
    "Dodošima": "Dodoši",
    "Đeletovcima": "Đeletovci",

    # --- Death place corrections ---
    "Jasenovc": "Jasenovac",
    "Treblinki": "Treblinka",
    "Jadovn": "Jadovno",
    "Lepoglav": "Lepoglava",
    "Trnov": "Trnovo",
    "Sarajev": "Sarajevo",
    "Užic": "Užice",
    "Jugoslavij": "Jugoslavija",
    "Makedonij": "Makedonija",
    "Dalmacij": "Dalmacija",
    "Virj": "Virje",
    "Kerestinc": "Kerestinec",
    "Mliništ": "Mlinište",
    "Šeković": "Šekovići",
    "Čurev": "Čurevo",
    "Rogov": "Rogovo",
    "Ukrajin": "Ukrajina",
    "Venčan": "Venčane",
    "Livan": "Livno",
    "Bugojan": "Bugojno",
    "Nevesinaj": "Nevesinje",
    "Cetinj": "Cetinje",
    "Žumberk": "Žumberak",
    "Mađarsk": "Mađarska",
    "Gacak": "Gacko",
    "Pokret": "Pokret",
    "Banjic": "Banjica",
    "Banjicl": "Banjica",
    "Banjlca": "Banjica",
    "Istri": "Istra",

    # --- Neuter -je/-lj: genitive -ja → nominative -je/-lj ---
    "Trebinja": "Trebinje",
    "Vrapča": "Vrapče",
    "Virja": "Virje",
    "Sutjesca": "Sutjeska",
    "Mrkopalja": "Mrkopalj",

    # --- OCR capitalization fixes ---
    "VIšegrada": "Višegrad",
    "VIšegrad": "Višegrad",

    # --- Additional nominative conversions ---
    "Mliništa": "Mlinište",
    "Mliništu": "Mlinište",
    "Mlinišat": "Mlinište",  # wrong algorithmic output
    "Sutjesci": "Sutjeska",
    "Sutjesca": "Sutjeska",  # wrong algorithmic output
    "Venčanima": "Venčane",
    "Venčan": "Venčane",     # wrong algorithmic output

    # --- Wrong algorithmic outputs: -ja → -aj should be -nj/-nje/-lj/-lje ---
    "Barij": "Bari",
    "Trebnaj": "Trebnje",
    "Prenaj": "Prenj",
    "Kaknaj": "Kakanj",
    "Prokuplaj": "Prokuplje",
    "Prijepolaj": "Prijepolje",
    "Primešlaj": "Primešlje",
    "Obrežaj": "Obrežje",
    "Kristinopolaj": "Kristinopolj",
    "Sotvelaj": "Sotvelj",
    "Sombathelaj": "Sombathelj",
    "Graberaj": "Graberje",
    "Bečhelaj": "Bečhelj",
    "Rovinaj": "Rovinj",
    "Janaj": "Janja",
    "Bubnaj": "Bubanj",
    "Ostružanaj": "Ostružanje",
    "Slunaj": "Slunj",
    "Nevesinaj": "Nevesinje",
    "Sinaj": "Sinj",
    "Kladnaj": "Kladanj",
    "Lazaropolaj": "Lazaropolje",
    "Potravlaj": "Potravlje",
    "Kalaj": "Kalj",
    "Podgoraj": "Podgorje",
    "Posušaj": "Posušje",
    "Čonoplaj": "Čonoplja",
    "Čonoplja": "Čonoplje",
    "Žablaj": "Žabalj",
    "Bilaj": "Bilje",
    "Cetinaj": "Cetinje",
    "Pazarišat": "Pazarište",

    # --- Wrong algorithmic: fleeting vowel errors ---
    "Kostešat": "Kostešt",
    "Pšemisal": "Pšemisl",
    "Kenigsdoraf": "Kenigsdorf",
    "Dvinsak": "Dvinsk",
    "Novytarag": "Novytarg",
    "Sieradaz": "Sieradz",
    "Hamburag": "Hamburg",
    "Egenberag": "Egenberg",
    "Rimpolunag": "Rimpolung",
    "Klagenfurat": "Klagenfurt",
    "Zagvozad": "Zagvozd",
    "Tarnopolj": "Tarnopol",
    "Vučitran": "Vučitrn",

    # --- Wrong algorithmic: neuter -o/-e endings ---
    "Smederev": "Smederevo",
    "Bogojev": "Bogojevo",
    "Vučev": "Vučevo",
    "Lepoglav": "Lepoglava",
    "Kovan": "Kovno",
    "Rogatic": "Rogatica",
    "Modrič": "Modriča",
    "Bileć": "Bileća",
    "Zepač": "Zepče",
    "Vučja": "Vučje",
    "Sesveta": "Sesvete",
    "Podruta": "Podrute",
    "Feltra": "Feltre",
    "Soroka": "Soroki",
    "Šurovica": "Šurovice",
    "Goražda": "Goražde",
    "Rudin": "Rudine",
    "Kravarsak": "Kravarsko",

    # --- Multi-word fixes ---
    "Novi Mesat": "Novo Mesto",
    "Mikelsak": "Mikelska",
    "Gornjem Milanovac": "Gornji Milanovac",
    "Gornjem Crnač": "Gornji Crnač",
    "Velikoj": "Velika",
    "Makarskoj": "Makarska",
    "Grčkoj": "Grčka",
    "Nemačak": "Nemačka",
    "Bosansak Dubic": "Bosanska Dubica",
    "Totovi sel": "Totovo Selo",
    "Veliko Lišća": "Veliko Lišće",

    # --- OCR garbled place names ---
    "Kruševlce": "Kruševica",
    "Mllnlšat": "Mlinište",
    "Vlasenlca": "Vlasenica",
    "Banjlca": "Banjica",
    "Sutiesca": "Sutjeska",
    "Ljubešcica": "Ljubešćica",
    "Maia Koprivnica": "Mala Koprivnica",
    "Daha": "Dahau",
    "Treblinka": "Treblinka",  # already nominative, prevent wrong conversion
    "Treblinku": "Treblinka",
    "Treblinke": "Treblinka",
    "Adi": "Ada",
    "Pal": "Pale",
    "Rogo": "Rogoj",
    "Miš": "Miša",
    "Velaluca": "Velaluka",
    "Focsana": "Focsani",
    "Klatovya-": "Klatovy",
    "Čurag": "Čurg",
    "Nerodi": "Nerodim",
    # "Grgureci": "Grgurevci",  # now fixed at source (Grgurevcima → Grgurevci)
    "Popuže": "Popuže",     # already nominative (neuter plural)
    "Belimići": "Belimići", # already nominative (plural)
    "Tumori": "Tumori",     # already nominative
    "Stojčinovci": "Stojčinovci",  # already nominative
    "Gostuša": "Gostuša",   # already nominative (feminine)
    "Rudina": "Rudine",     # genitive plural → nom plural
    "Jabuka": "Jabuka",     # already nominative

    # --- Plurals -i: genitive -a → nominative -i ---
    "Borovčan": "Borovčani",
    "Turova": "Turovi",
    "Žunova": "Žunovi",
    "Vidojevica": "Vidojevici",
    "Ljubića": "Ljubići",
    "Belimića": "Belimići",
    "Stojčinovca": "Stojčinovci",

    # --- Other oblique → nominative ---
    "Vracaran": "Vrace kod Sarajeva",
    "Vracarna": "Vrace kod Sarajeva",
    "Ratkovic": "Ratkovica",
    "Gračanic": "Gračanica",
    "Gostuš": "Gostuša",
    "Bojanić": "Bojanić",   # keep as-is (not Bojanića vis - context dependent)
    "Velalucl": "Vela Luka",
    "Somborskom": "Sombor",  # adjective form
    "Rakovom": "Rakov Potok",  # partial
    "Tumora": "Tumori",
    "Bedekovčina IKrapina)": "Bedekovčina",
    "Rio de Zaneir": "Rio de Zaneiro",
    "Rio de Žaneir": "Rio de Žaneiro",

    # --- Genitive -eta → nominative -e (neuter) ---
    "Turbeta": "Turbe",

    # --- Consonant cluster: genitive -sta → nominative -st ---
    "Trsta": "Trst",

    # --- Plural: genitive -ića → nominative -ići ---
    "Šekovića": "Šekovići",

    # --- Abbreviations expanded ---
    "Titovo Užica": "Titovo Užice",
    "Titovo Uzica": "Titovo Užice",
    "T. Užica": "T. Užice",
    "Slavonski Broda": "Slavonski Brod",

    # --- Forms already in nominative or special ---
    "Subotica": "Subotica",
    "Ade": "Ada",
    "Foče": "Foča",
    "Cabune": "Cabuna",
    "Budanice": "Budanica",

    # --- Death place nominative conversions ---
    "Vrace": "Vrace",  # keep as-is (GT uses this form in 3 entries)
    "Čavlovic": "Čavlovica",
    "Mazlina": "Mazline",
    "Bačug": "Bačuga",
    "Tahujića": "Tahujići",
    "Bužina": "Bužina",  # identity — GT uses this form
    "Bužine": "Bužina",
    "Tolića": "Tolići",
    "Valjev": "Valjevo",
    "Prekaja": "Prekaje",
    "Belčišat": "Belčišta",
    "Pržića": "Pržići",
    "Prešljenic": "Prešljenica",
    "Petrovića": "Petrović",
    "Petrovići": "Petrovići",  # identity (nominative plural)
    "Vrbovca": "Vrbovci",
    "Velaluke": "Velaluka",
    "Vrsat": "Vrsta",

    # --- Multi-word death places (oblique → nominative) ---
    "Bojanića visu": "Bojanića vis",
    "Fruškoj gori": "Fruška Gora",
    "Fruškoj": "Fruška Gora",
    "Crnom vrhu": "Crni Vrh",
    "Bosutskim šumama": "Bosutske šume",
    "Bosutskim": "Bosutske šume",
    "Boračkim jezerima": "Boračka jezera",
    "Boračkim": "Boračka jezera",
    "Vrbničke reke": "Vrbnička reka",
    "Vrbničke": "Vrbnička reka",
    "Reliberskoj dolini": "Reliberska Dolina",
    "Reliberskoj": "Reliberska Dolina",
    "Skopskoj Crnoj": "Skopska Crna Gora",
    "Bijeljinskom": "Bijeljina",
    "Borska": "Borski Rudnik",
    "Han Pogledu": "Han Pogled",
    "Crnoj Gori": "Crna Gora",
    "Sent Jerneja": "Sent Jernej",
    "Vodenoj Glavi": "Vodena Glava",
    "Vracama": "Vrace",
    "Velike Ivanče": "Velika Ivanča",
    "Belog Broda": "Beli Brod",
    "Han Brijega": "Han Brijeg",
    "Gornjeg Dobića": "Gornji Dobić",
    "Iline Grede": "Ilina Greda",
    "Belog Manastira": "Beli Manastir",
    "Velike Kladuše": "Velika Kladuša",
    "Murskoj Soboti": "Murska Sobota",
    "Velike Barne": "Velika Barna",
    "Dobrog Dola": "Dobri Dol",
    "Sremskoj Mitrovici": "Sremska Mitrovica",
    "Donjeg Crnca": "Donji Crnac",
    "Banijskog Jabukovca": "Banijski Jabukovac",
    "Donje Trnave": "Donja Trnava",
    "Mačkovom Selu": "Mačkovo Selo",
    "Drežničke Gradine": "Drežnička Gradina",
    "Malog Izvora": "Mali Izvor",
    "Male Ljubne": "Mala Ljubna",
    "Staroj Gradiški": "Stara Gradiška",
    "Gornjem Crnaču": "Gornji Crnač",
    # Identity entries (already nominative in text)
    "Žute Lokve": "Žute Lokve",
    "Modro Polje": "Modro Polje",
    "Bijela Voda": "Bijela Voda",
    "Donje Kusanje": "Donje Kusanje",

    # --- OCR-split death place names ---
    "Jase": "Jasenovac",
    "Stara Gra": "Stara Gradiška",
    "Zaje": "Zaječar",
    "Mačkovi Sel": "Mačkovo Selo",
    "Donaj": "Donja Trnava",

    "Marjanovića Dola": "Marjanovića Dol",
    "Zablaće": "Zablaće",  # identity (neuter nominative)
    "Velaluku": "Velaluka",
    "Bergen Belsenu": "Bergen Belsen",
    # --- Death place misc ---
    "Danica": "Danica",  # camp name (identity)
    "Sajmište": "Sajmište",  # camp name (identity)
    "Sajmišta": "Sajmište",
    "Sajmištu": "Sajmište",
    "Kompolja": "Kompolje",
    "Vodnja": "Vodnje",
    "Zemunic": "Zemunica",
    "Velaluci": "Velaluka",
    "Kaj makčalanu": "Kajmakčalan",
    "Nadgradin": "Nadgradina",
    "Kadara": "Kadara",  # GT uses this form (identity)
    # Adjective+geographic term forms
    "Glamočkom polju": "Glamočko polje",
    "Iriškom Vencu": "Iriški Venac",
    "Ovčarsko-kablarskoj": "Ovčarsko-kablarska klisura",
    # Place names where algorithmic fallback gives wrong result
    "Ljubotići": "Ljubotići",
    "Vukelići": "Vukelići",
    "Duvna": "Duvno",
    "Štefanje": "Štefanja",
    "Našicama": "Našice",
    "Kutine": "Kutina",
    "Ovčarsko-kablarske": "Ovčarsko-kablarska klisura",
    "Gorskom kotaru": "Gorski kotar",
    "Gorskog kotara": "Gorski kotar",
    "Koprivnica": "Koprivnica",  # identity — prevent algorithmic fallback from stripping -a
    "Flosenburgu": "Flozenburg",
    "Manjači": "Manjača",
}

# ── Also handle genitive forms that are same as other fields ──
# Some birth_place values are in genitive (from alternate patterns)
# These are covered by the same table above.


def place_to_nominative(oblique):
    """Convert any oblique case place name to nominative.
    Checks lookup table first, then falls back to algorithmic conversion."""
    if not oblique:
        return oblique

    oblique = oblique.strip()

    # Direct lookup
    if oblique in PLACE_NOMINATIVE:
        return PLACE_NOMINATIVE[oblique]

    # Try case-insensitive match for OCR variants
    for key, val in PLACE_NOMINATIVE.items():
        if key.lower() == oblique.lower():
            return val

    # Algorithmic fallback, then re-check lookup for wrong algorithmic results
    result = _algorithmic_place_to_nom(oblique)
    if result in PLACE_NOMINATIVE:
        return PLACE_NOMINATIVE[result]
    return result


def _algorithmic_place_to_nom(place):
    """Algorithmic fallback for place name case conversion."""
    if not place or len(place) <= 2:
        return place

    # Multi-word: try converting each word
    words = place.split()
    if len(words) > 1:
        return ' '.join(_convert_single_word(w, i, len(words)) for i, w in enumerate(words))

    return _convert_single_word(place, 0, 1)


def _convert_single_word(word, position, total_words):
    """Convert a single word from oblique case to nominative."""
    if not word or len(word) <= 2:
        return word

    # Adjective forms (typically first word in multi-word names)
    if position < total_words - 1 or (total_words == 1 and len(word) > 4):
        # -og/-eg → -i (masculine adjective genitive)
        if word.endswith('og') and len(word) > 3:
            return word[:-2] + 'i'
        if word.endswith('eg') and len(word) > 3:
            return word[:-2] + 'i'
        # -om → -i (masculine adjective locative) — but careful with neuter nouns
        if word.endswith('om') and len(word) > 3 and position < total_words - 1:
            return word[:-2] + 'i'
        # -oj → -a (feminine adjective locative/genitive)
        if word.endswith('oj') and len(word) > 3 and position < total_words - 1:
            return word[:-2] + 'a'
        # -ke → -ka (feminine adjective genitive)
        if word.endswith('ke') and len(word) > 3 and position < total_words - 1:
            return word[:-1] + 'a'
        # -ske → -ska
        if word.endswith('ske') and position < total_words - 1:
            return word[:-1] + 'a'
        # -ih → -i (genitive plural adjective)
        if word.endswith('ih') and len(word) > 3 and position < total_words - 1:
            return word[:-1]
        # -im → -i (locative plural adjective)
        if word.endswith('im') and len(word) > 3 and position < total_words - 1:
            return word[:-1]

    # Noun forms (last word, or single word)

    # -ima/-ama endings (plural locative)
    if word.endswith('ima') and len(word) > 5:
        return word[:-3] + 'i'
    if word.endswith('ama') and len(word) > 5:
        return word[:-3] + 'e'

    # -e ending → -a (feminine genitive)
    if word.endswith('e') and len(word) > 3:
        return word[:-1] + 'a'

    # -i ending → -a (feminine locative)
    if word.endswith('i') and len(word) > 3:
        return word[:-1] + 'a'

    # -u ending (locative)
    if word.endswith('u') and len(word) > 3:
        base = word[:-1]
        vowels = set('aeiouAEIOU')
        # If base ends in consonant cluster, might need fleeting vowel
        if len(base) >= 2 and base[-1] not in vowels and base[-2] not in vowels:
            return base[:-1] + 'a' + base[-1]
        return base

    # -a ending (genitive)
    if word.endswith('a') and len(word) > 3:
        base = word[:-1]
        vowels = set('aeiouAEIOU')
        # Neuter -evo/-ovo: add -o
        if base.endswith('ev') or base.endswith('ov'):
            return base + 'o'
        # Neuter -lj: could be -lje (Skoplje) or just -lj (Bitolj) — keep as is
        # Consonant cluster: fleeting vowel
        if len(base) >= 2 and base[-1] not in vowels and base[-2] not in vowels:
            return base[:-1] + 'a' + base[-1]
        return base

    return word
