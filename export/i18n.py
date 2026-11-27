# -*- coding: utf-8 -*-
"""The wording of the two HTML exports, in the four languages they are offered in.

Why this module exists
----------------------
:mod:`export.html_workbook` and :mod:`export.review_tool` write files that get
forwarded.  They are meant to be read by the people who hold the sources and by
the people the sources are about, and most of those people do not read English
first.  A page whose ethics notice -- the part that says what the file does not
claim and what it must not be used for -- is in a language its reader is
guessing at is a page whose ethics notice has not been delivered.

So the chrome of both pages is offered in English, Croatian, German and
Italian.  The four are not a claim about who matters; they are the languages in
which the sources themselves, the historiography around them, and the archives
that hold the documents are actually written.

What is translated and what is not
----------------------------------
Translated: everything this package wrote.  The terms, the verdict wording, the
fixed phrases for what a document says, the column headings, the labels, the
buttons, the counts.

**Not** translated, ever:

* any value read from a source -- a name, a place, a date, a camp, an
  abbreviation, a document title, a citation;
* the labels on the addresses (:mod:`export.sourcelink`), because those name
  the file, the volume and the page of a specific scan and a translated page
  number is a page number a reader cannot check;
* the titles of the ten sources (:data:`analysis.corpus.TITLES`), which are
  the titles the works were published under.

A reader in any of the four languages therefore sees the same evidence in the
same words the archives use, with only the apparatus around it changed.

English governs
---------------
:data:`export.casebook.VERDICTS` -- the English wording -- is authoritative and
is what :mod:`tests.test_vocabulary` checks.  The three translations are a
reading aid.  They have not been reviewed by a native speaker, and both pages
say so, in the language being read, wherever the switch appears.  Where a
translation and the English differ in force, the English is the text.

**The recorded verdict is always the English string.**  A reader working in
Croatian picks from a Croatian drop-down and the file that comes out of the
export button carries ``same person; the sources do not settle it``.  This is
not an oversight: two readers working the same build in two languages have to
produce exports that can be put side by side, and a verdict column in four
languages is a verdict column that cannot be counted.

Symmetry is structural, not checked
-----------------------------------
The two verdicts that prefer one placement over the other are built here from
one template per language plus a source name, rather than written out twice.
:data:`export.casebook.VERDICTS` explains why they have to be word-for-word
identical apart from the name; generating them from a template is what makes
that true by construction in every language, including any added later, instead
of true because a test happened to catch it.
"""

from __future__ import annotations

import json
from typing import Dict, Optional, Sequence, Tuple

from analysis import adjudicate, corpus as corpus_module

from export import casebook, pairbook, pair_workbook, personbook, sourcelink, workbook

#: ``(code, endonym)``.  The name of a language is given in that language,
#: because the reader who needs the switch is the reader who cannot read the
#: label on it.  English is first because it is the authoritative text.
LANGUAGES: Tuple[Tuple[str, str], ...] = (
    ("en", "English"),
    ("hr", "Hrvatski"),
    ("de", "Deutsch"),
    ("it", "Italiano"),
)

#: The language a page opens in, and the language every recorded verdict is
#: written in whatever the reader is reading.
DEFAULT = "en"

CODES: Tuple[str, ...] = tuple(code for code, _name in LANGUAGES)


# --------------------------------------------------------------- the chrome

#: Every phrase the two pages print that did not come from a source, keyed by a
#: stable identifier and then by language.  Keyed phrase-first rather than
#: language-first so that the four wordings of one sentence are read together:
#: a translation that has drifted from the English is visible on one screen,
#: and a missing one is a hole in a row rather than a name absent from a block
#: three hundred lines away.
#:
#: ``{...}`` placeholders are part of the string and every language must keep
#: them; :mod:`tests.test_i18n` checks that none has been dropped or renamed.
UI: Dict[str, Dict[str, str]] = {

    # ---- shared: identity of the two pages
    "title": {
        "en": "Cases where two compilations differ",
        "hr": "Slučajevi u kojima se dva popisa razlikuju",
        "de": "Fälle, in denen zwei Verzeichnisse voneinander abweichen",
        "it": "Casi in cui due compilazioni divergono",
    },
    "title_review": {
        "en": "Cases where two compilations differ \u2014 review",
        "hr": "Slučajevi u kojima se dva popisa razlikuju \u2014 pregled",
        "de": "Fälle, in denen zwei Verzeichnisse voneinander abweichen "
              "\u2014 Durchsicht",
        "it": "Casi in cui due compilazioni divergono \u2014 esame",
    },
    "subtitle": {
        "en": "neither is endorsed here",
        "hr": "nijedan se ovdje ne podupire",
        "de": "keinem von beiden wird hier zugestimmt",
        "it": "nessuna delle due viene qui avallata",
    },
    "list_side": {
        "en": "Jasenovac Memorial Site list",
        "hr": "Popis Spomen-područja Jasenovac",
        "de": "Liste der Gedenkstätte Jasenovac",
        "it": "Elenco del Memoriale di Jasenovac",
    },
    "register_side": {
        "en": "1964 register of war victims",
        "hr": "Popis žrtava rata iz 1964.",
        "de": "Register der Kriegsopfer von 1964",
        "it": "Registro delle vittime di guerra del 1964",
    },

    # ---- shared: the language and theme controls
    "lang_label": {
        "en": "Language", "hr": "Jezik", "de": "Sprache", "it": "Lingua",
    },
    "theme_label": {
        "en": "Theme", "hr": "Tema", "de": "Darstellung", "it": "Tema",
    },
    "theme_auto": {
        "en": "Auto", "hr": "Auto", "de": "Auto", "it": "Auto",
    },
    "theme_light": {
        "en": "Light", "hr": "Svijetlo", "de": "Hell", "it": "Chiaro",
    },
    "theme_dark": {
        "en": "Dark", "hr": "Tamno", "de": "Dunkel", "it": "Scuro",
    },
    #: Printed beside the switch, in the language being read, on both pages.
    #: It is not a disclaimer bolted on for form: a reader deciding what a
    #: verdict option commits them to is entitled to know that the wording in
    #: front of them is a rendering and where the text they are bound by is.
    "translation_note": {
        "en": "The English wording is the authoritative one. The other three "
              "are a reading aid and have not been checked by a native "
              "speaker; where they differ from the English, the English is "
              "the text. Names, places, dates, references and the titles of the "
              "sources are never translated; a link's label is translated "
              "only in its connecting words, never in the file, volume, page "
              "or title it names; and "
              "a verdict is recorded in English whichever language it was "
              "chosen in, so that two readers working in two languages "
              "produce answers that can be put side by side.",
        "hr": "Engleska je formulacija mjerodavna. Preostale tri su pomoć pri "
              "čitanju i nije ih provjerio izvorni govornik; gdje se "
              "razlikuju od engleske, vrijedi engleska. Imena, mjesta, "
              "datumi, reference i naslovi izvora nikada se ne prevode; u "
              "oznaci poveznice prevode se samo vezne riječi, nikad datoteka, "
              "svezak, stranica ili naslov koji imenuje; a ocjena se bilježi "
              "na engleskom bez obzira na "
              "jezik na kojem je odabrana, kako bi se odgovori dvoje "
              "čitatelja na dva jezika mogli usporediti.",
        "de": "Maßgeblich ist der englische Wortlaut. Die drei übrigen sind "
              "eine Lesehilfe und wurden nicht von Muttersprachlern geprüft; "
              "wo sie vom Englischen abweichen, gilt das Englische. Namen, "
              "Orte, Daten, Nachweise und die Titel der Quellen werden nie "
              "übersetzt; bei der Beschriftung eines Verweises nur die "
              "verbindenden Wörter, nie Datei, Band, Seite oder Titel; und ein "
              "Befund wird unabhängig von der gewählten Sprache auf Englisch "
              "festgehalten, damit die Antworten zweier Bearbeiter in zwei "
              "Sprachen nebeneinandergelegt werden können.",
        "it": "Fa fede la formulazione inglese. Le altre tre sono un ausilio "
              "alla lettura e non sono state controllate da un madrelingua; "
              "dove divergono dall'inglese, vale l'inglese. Nomi, luoghi, "
              "date, riferimenti e titoli delle fonti non vengono mai tradotti; "
              "dell'etichetta di un collegamento si traducono solo le parole "
              "di raccordo, mai il file, il volume, la pagina o il titolo che "
              "nomina; e una conclusione viene "
              "registrata in inglese qualunque sia la lingua in cui è stata "
              "scelta, perché il lavoro di due lettori in due lingue resti "
              "confrontabile.",
    },

    # ---- shared: the terms banner
    #: The one line the banner folds down to.  The banner is four blocks of
    #: terms, the page's account of itself and ten source titles, which on a
    #: laptop is the whole first screen -- so it is closed until asked for, and
    #: this is what stands in its place.  It has to say what is inside it
    #: rather than "help": a reader who does not open it must still know that
    #: this page comes with conditions, or the conditions have been hidden
    #: rather than tidied away.
    "terms_summary": {
        "en": "Before you use this page: the terms, what the page is, and the "
              "sources cited. Click to open.",
        "hr": "Prije korištenja ove stranice: uvjeti, što stranica jest i "
              "navedeni izvori. Kliknite za otvaranje.",
        "de": "Vor der Benutzung dieser Seite: die Bedingungen, was die Seite "
              "ist, und die angeführten Quellen. Zum Öffnen klicken.",
        "it": "Prima di usare questa pagina: le condizioni, che cos'è la "
              "pagina e le fonti citate. Fare clic per aprire.",
    },
    "terms_heading_page": {
        "en": "Before using this page",
        "hr": "Prije korištenja ove stranice",
        "de": "Vor der Benutzung dieser Seite",
        "it": "Prima di usare questa pagina",
    },
    "terms_heading_review": {
        "en": "Before you use this",
        "hr": "Prije nego što se ovime poslužite",
        "de": "Bevor Sie dies benutzen",
        "it": "Prima di servirsene",
    },
    "sources_heading_tags": {
        "en": "What the source tags mean",
        "hr": "Što znače oznake izvora",
        "de": "Was die Quellenkürzel bedeuten",
        "it": "Che cosa significano le sigle delle fonti",
    },
    "sources_heading_cited": {
        "en": "The sources cited",
        "hr": "Navedeni izvori",
        "de": "Die angeführten Quellen",
        "it": "Le fonti citate",
    },
    #: Said once, where the titles are printed, so that a reader does not read
    #: their being in English (or German, or Croatian) as an oversight.
    "titles_untranslated": {
        "en": "Titles are given as the works were published.",
        "hr": "Naslovi se navode onako kako su djela objavljena.",
        "de": "Die Titel stehen so, wie die Werke erschienen sind.",
        "it": "I titoli sono riportati come le opere sono state pubblicate.",
    },

    # ---- shared: cells that say there is nothing to show
    "no_address": {
        "en": "no address published",
        "hr": "nije objavljena adresa",
        "de": "keine Adresse veröffentlicht",
        "it": "nessun indirizzo pubblicato",
    },
    "none": {
        "en": "none", "hr": "nema", "de": "keine", "it": "nessuna",
    },
    "not_stated": {
        "en": "not stated", "hr": "nije navedeno",
        "de": "nicht angegeben", "it": "non indicato",
    },

    # ---- the page: its own explanation of itself
    "about_heading": {
        "en": "About this page",
        "hr": "O ovoj stranici",
        "de": "Über diese Seite",
        "it": "Questa pagina",
    },
    #: The page keeps the language and the theme and nothing else, so it does
    #: not say flatly "It records nothing": a page whose whole argument is that
    #: it sends nowhere cannot afford a sentence about storage that is not
    #: exactly right.
    "about_records_nothing": {
        "en": "This page is for reading. It records nothing about the cases: "
              "to write down what you conclude, use the verdict column of the "
              "workbook generated beside it, or the review tool, both of "
              "which keep what you enter. The only thing it stores in this "
              "browser is which language and which theme you chose.",
        "hr": "Ova je stranica za čitanje. O slučajevima ne bilježi ništa: "
              "svoje zaključke zapišite u stupac ocjene radne tablice koja "
              "se stvara uz nju ili u alatu za pregled, jer oboje čuva ono "
              "što unesete. Jedino što pohranjuje u ovom pregledniku jest "
              "koji ste jezik i koji prikaz odabrali.",
        "de": "Diese Seite ist zum Lesen. Sie hält nichts über die Fälle "
              "fest: was Sie schließen, tragen Sie in die Befundspalte der "
              "danebenerzeugten Arbeitsmappe oder in das Durchsichtwerkzeug "
              "ein, die beide bewahren, was eingegeben wird. In diesem "
              "Browser gespeichert wird allein, welche Sprache und welche "
              "Darstellung Sie gewählt haben.",
        "it": "Questa pagina serve a leggere. Non registra nulla sui casi: "
              "per annotare le proprie conclusioni si usi la colonna della "
              "conclusione nella cartella di lavoro generata accanto, oppure "
              "lo strumento di esame, che conservano entrambi quanto viene "
              "inserito. L'unica cosa che salva in questo browser è la lingua "
              "e il tema scelti.",
    },
    "about_links": {
        "en": "Each reference below is followed by a link that opens the "
              "document it cites. Where the link is shown in gray italics it "
              "opens the source as a whole rather than the entry, because "
              "that source publishes no address for an individual record; the "
              "link's own wording says which of the two it is. A page number "
              "in a link is the page of the scan, which is the number a "
              "document viewer understands, and may differ from the page "
              "number printed on the page.",
        "hr": "Uz svaku referencu niže stoji poveznica koja otvara navedeni "
              "dokument. Ako je poveznica ispisana sivim kurzivom, otvara "
              "izvor u cjelini, a ne pojedinačan zapis, jer taj izvor ne "
              "objavljuje adresu pojedinačnog zapisa; sam tekst poveznice "
              "kaže o čemu je riječ. Broj stranice u poveznici jest stranica "
              "skena, broj koji preglednik dokumenata razumije, i može se "
              "razlikovati od broja otisnutog na stranici.",
        "de": "Auf jeden Nachweis folgt ein Verweis, der das angeführte "
              "Dokument öffnet. Steht der Verweis in grauer Kursive, so "
              "öffnet er die Quelle als ganze und nicht den Eintrag, weil "
              "diese Quelle für den einzelnen Datensatz keine Adresse "
              "veröffentlicht; der Verweis sagt es in seiner eigenen "
              "Beschriftung. Eine Seitenzahl im Verweis ist die Seite des "
              "Scans -- die Zahl, die ein Dokumentbetrachter versteht -- und "
              "kann von der gedruckten Seitenzahl abweichen.",
        "it": "Ogni riferimento qui sotto è seguito da un collegamento che "
              "apre il documento citato. Quando il collegamento è in corsivo "
              "grigio apre la fonte nel suo insieme e non la singola voce, "
              "perché quella fonte non pubblica un indirizzo per il singolo "
              "record; è il testo stesso del collegamento a dire di quale dei "
              "due si tratti. Il numero di pagina in un collegamento è la "
              "pagina della scansione, quella che un lettore di documenti "
              "riconosce, e può differire dal numero stampato sulla pagina.",
    },
    "search_all_columns": {
        "en": "Search every column:",
        "hr": "Pretraži sve stupce:",
        "de": "Alle Spalten durchsuchen:",
        "it": "Cerca in tutte le colonne:",
    },
    "search_all_placeholder": {
        "en": "a name, a place, a year, a signature",
        "hr": "ime, mjesto, godina, signatura",
        "de": "Name, Ort, Jahr, Signatur",
        "it": "un nome, un luogo, un anno, una segnatura",
    },
    # The progress bar (htmlkit.PROGRESS).
    "busy_preparing": {
        "en": "Preparing the data…",
        "hr": "Priprema podataka…",
        "de": "Daten werden vorbereitet…",
        "it": "Preparazione dei dati…",
    },
    "busy_filtering": {
        "en": "Filtering…",
        "hr": "Filtriranje…",
        "de": "Wird gefiltert…",
        "it": "Filtraggio in corso…",
    },
    "busy_working": {
        "en": "Working…",
        "hr": "Obrada…",
        "de": "Wird bearbeitet…",
        "it": "Elaborazione in corso…",
    },
    "count_shown": {
        "en": "{shown} of {total} cases shown",
        "hr": "prikazano {shown} od {total} slučajeva",
        "de": "{shown} von {total} Fällen angezeigt",
        "it": "{shown} casi su {total} mostrati",
    },

    # ---- the pair pages (:mod:`export.pair_page`)
    #: The heading names no source.  The two titles go on the line under it,
    #: untranslated, because they are the titles the works were published
    #: under; a heading that named one of them in four languages would also
    #: have to inflect it in four languages, and inflecting a source's title
    #: is how a page starts sounding as though one side were the subject and
    #: the other the authority.
    "title_pairs": {
        "en": "Every pair one linkage formed",
        "hr": "Svi parovi koje je jedno povezivanje oblikovalo",
        "de": "Alle Paare, die eine Verknüpfung gebildet hat",
        "it": "Tutte le coppie formate da un collegamento",
    },
    "pairs_heading": {
        "en": "Pairs the linkage formed",
        "hr": "Parovi koje je povezivanje oblikovalo",
        "de": "Paare, die die Verknüpfung gebildet hat",
        "it": "Coppie formate dal collegamento",
    },
    "misses_heading": {
        "en": "Pairs not linked (same name and birth year, different father or place of birth)",
        "hr": "Nepovezani parovi (isto ime i godina rođenja, drugi otac ili mjesto rođenja)",
        "de": "Nicht verknüpfte Paare (gleicher Name und Geburtsjahr, anderer Vater oder Geburtsort)",
        "it": "Coppie non collegate (stesso nome e anno di nascita, padre o luogo di nascita diversi)",
    },
    #: The pairs the same linkage forms only when birth
    #: years may differ, read from :mod:`export.variants`' sidecar.  Shown only
    #: when the tolerance selector is set wider than the published setting.
    #: One plain sentence under each table's heading, saying what it is.
    "pairs_desc": {
        "en": "The pairs this linkage formed. This is the published result: every count in the paper comes from this table.",
        "hr": "Parovi koje je ovo povezivanje oblikovalo. To je objavljeni rezultat: svi brojevi u radu dolaze iz ove tablice.",
        "de": "Die Paare, die diese Verknüpfung gebildet hat. Das ist das veröffentlichte Ergebnis: alle Zahlen des Aufsatzes stammen aus dieser Tabelle.",
        "it": "Le coppie formate da questo collegamento. È il risultato pubblicato: ogni conteggio dell'articolo viene da questa tabella.",
    },
    "misses_desc": {
        "en": "Not matches. Records with the same name and birth year that the linkage did not join, because both state a father's name or a place of birth and these differ. They are in no count in the paper; they are shown only on request, so that a reader can check what the rule turned down.",
        "hr": "Nisu podudaranja. Zapisi s istim imenom i godinom rođenja koje povezivanje nije spojilo jer oba navode ime oca ili mjesto rođenja, a ona se razlikuju. Nisu ni u jednom broju u radu; prikazuju se samo na zahtjev, kako bi čitatelj mogao provjeriti što je pravilo odbilo.",
        "de": "Keine Treffer. Einträge mit gleichem Namen und Geburtsjahr, die die Verknüpfung nicht verbunden hat, weil beide einen Vaternamen oder Geburtsort angeben und diese abweichen. Sie stehen in keiner Zahl des Aufsatzes; sie werden nur auf Wunsch gezeigt, damit man prüfen kann, was die Regel abgelehnt hat.",
        "it": "Non sono abbinamenti. Record con lo stesso nome e anno di nascita che il collegamento non ha unito, perché entrambi indicano il nome del padre o il luogo di nascita e questi differiscono. Non sono in alcun conteggio dell'articolo; sono mostrati solo su richiesta, perché si possa verificare che cosa la regola ha scartato.",
    },
    "wider_desc": {
        "en": "Pairs the same linkage forms only if birth years may differ by up to the number of years chosen above. They are not in the paper's counts and appear only when the birth-year tolerance is set wider than ±0.",
        "hr": "Parovi koje isto povezivanje tvori samo ako se godine rođenja smiju razlikovati do broja godina odabranog gore. Nisu u brojevima rada i pojavljuju se samo kad je tolerancija godine rođenja šira od ±0.",
        "de": "Paare, die dieselbe Verknüpfung nur bildet, wenn die Geburtsjahre um bis zu der oben gewählten Zahl von Jahren abweichen dürfen. Sie sind nicht in den Zahlen des Aufsatzes und erscheinen nur, wenn die Toleranz weiter als ±0 eingestellt ist.",
        "it": "Coppie che lo stesso collegamento forma solo se gli anni di nascita possono differire fino al numero di anni scelto sopra. Non sono nei conteggi dell'articolo e compaiono solo quando la tolleranza è più ampia di ±0.",
    },
    "review_desc": {
        "en": "Pairs scored between the two thresholds, neither formed nor declined.",
        "hr": "Parovi ocijenjeni između dvaju pragova, ni oblikovani ni odbijeni.",
        "de": "Paare mit einer Bewertung zwischen den beiden Schwellen, weder gebildet noch abgelehnt.",
        "it": "Coppie con un punteggio fra le due soglie, né formate né rifiutate.",
    },
    "wider_heading": {
        "en": "Pairs formed only at a wider birth-year tolerance (not in the published counts)",
        "hr": "Parovi koji nastaju samo uz širu toleranciju godine rođenja (nisu u objavljenim brojevima)",
        "de": "Paare, die erst bei einer weiteren Toleranz beim Geburtsjahr entstehen (nicht in den veröffentlichten Zahlen)",
        "it": "Coppie formate solo con una tolleranza più ampia sull'anno di nascita (non nei conteggi pubblicati)",
    },
    "wider_none": {
        "en": "No pair forms only at a wider tolerance.",
        "hr": "Nijedan par ne nastaje samo uz širu toleranciju.",
        "de": "Kein Paar entsteht erst bei einer weiteren Toleranz.",
        "it": "Nessuna coppia si forma solo con una tolleranza più ampia.",
    },
    "review_heading": {
        "en": "Pairs held for review",
        "hr": "Parovi zadržani za pregled",
        "de": "Zur Durchsicht zurückgestellte Paare",
        "it": "Coppie trattenute per l'esame",
    },
    #: Said where a linkage formed no pairs at all.  None of the seventeen
    #: does on this build, but a page that raised rather than saying so would
    #: fail on exactly the linkage whose emptiness a reader most needs told.
    "pairs_none": {
        "en": "This linkage formed no pairs.",
        "hr": "Ovo povezivanje nije oblikovalo nijedan par.",
        "de": "Diese Verknüpfung hat kein Paar gebildet.",
        "it": "Questo collegamento non ha formato alcuna coppia.",
    },
    "misses_none": {
        "en": "No pair was declined among records that share the compared "
              "name and the birth year.",
        "hr": "Nijedan par nije odbijen među zapisima koji dijele uspoređeno "
              "ime i godinu rođenja.",
        "de": "Unter Datensätzen mit gleichem verglichenem Namen und "
              "Geburtsjahr wurde kein Paar abgelehnt.",
        "it": "Nessuna coppia è stata rifiutata fra record che condividono il "
              "nome confrontato e l'anno di nascita.",
    },
    "review_none": {
        "en": "No pair on this linkage fell in the review zone.",
        "hr": "Nijedan par u ovom povezivanju nije pao u zonu pregleda.",
        "de": "Kein Paar dieser Verknüpfung fiel in die Durchsichtszone.",
        "it": "Nessuna coppia di questo collegamento è caduta nella zona "
              "d'esame.",
    },
    "count_rows_shown": {
        "en": "{shown} of {total} rows shown",
        "hr": "prikazano {shown} od {total} redaka",
        "de": "{shown} von {total} Zeilen angezeigt",
        "it": "{shown} righe su {total} mostrate",
    },
    #: The three filters over a linkage page's rows.  Each names the column it
    #: narrows, so that a reader can see which column to look at to check what
    #: the filter did; a filter whose effect cannot be read off the table is a
    #: filter that has to be trusted.
    "narrow_death_place": {
        "en": "Death place:",
        "hr": "Mjesto smrti:",
        "de": "Sterbeort:",
        "it": "Luogo del decesso:",
    },
    "narrow_place_any": {
        "en": "every pair, however the two places relate",
        "hr": "svi parovi, kakav god bio odnos dvaju mjesta",
        "de": "alle Paare, wie auch immer die beiden Orte zueinander stehen",
        "it": "tutte le coppie, qualunque sia la relazione fra i due luoghi",
    },
    "narrow_place_differ": {
        "en": "only pairs whose two records name different places",
        "hr": "samo parovi čija dva zapisa imenuju različita mjesta",
        "de": "nur Paare, deren beide Einträge verschiedene Orte nennen",
        "it": "solo le coppie i cui due record indicano luoghi diversi",
    },
    "narrow_birth_year": {
        "en": "Birth year:",
        "hr": "Godina rođenja:",
        "de": "Geburtsjahr:",
        "it": "Anno di nascita:",
    },
    "narrow_year_any": {
        "en": "every pair",
        "hr": "svi parovi",
        "de": "alle Paare",
        "it": "tutte le coppie",
    },
    "narrow_year_stable": {
        "en": "only pairs the linkage also forms at every tolerance up to "
              "five years",
        "hr": "samo parovi koje povezivanje tvori i pri svakoj toleranciji "
              "do pet godina",
        "de": "nur Paare, welche die Verknüpfung auch bei jeder Toleranz bis "
              "fünf Jahre bildet",
        "it": "solo le coppie che il collegamento forma anche a ogni "
              "tolleranza fino a cinque anni",
    },
    "narrow_year_fragile": {
        "en": "only pairs the linkage forms at no other tolerance",
        "hr": "samo parovi koje povezivanje ne tvori ni pri jednoj drugoj "
              "toleranciji",
        "de": "nur Paare, welche die Verknüpfung bei keiner anderen Toleranz "
              "bildet",
        "it": "solo le coppie che il collegamento non forma a nessun'altra "
              "tolleranza",
    },
    "narrow_model": {
        "en": "Probabilistic model:",
        "hr": "Vjerojatnosni model:",
        "de": "Probabilistisches Modell:",
        "it": "Modello probabilistico:",
    },
    "narrow_model_any": {
        "en": "every pair, whatever the model says",
        "hr": "svi parovi, što god model kaže",
        "de": "alle Paare, was das Modell auch sagt",
        "it": "tutte le coppie, qualunque cosa dica il modello",
    },
    "narrow_model_e": {
        "en": "only pairs the model endorses",
        "hr": "samo parovi koje model podupire",
        "de": "nur Paare, die das Modell bestätigt",
        "it": "solo le coppie approvate dal modello",
    },
    "narrow_model_r": {
        "en": "only pairs the model leaves undecided",
        "hr": "samo parovi o kojima model ne odlučuje",
        "de": "nur Paare, über die das Modell nicht entscheidet",
        "it": "solo le coppie che il modello lascia indecise",
    },
    "narrow_model_b": {
        "en": "only pairs the model does not endorse",
        "hr": "samo parovi koje model ne podupire",
        "de": "nur Paare, die das Modell nicht bestätigt",
        "it": "solo le coppie che il modello non approva",
    },
    "narrow_model_none": {
        "en": "only pairs the model did not score",
        "hr": "samo parovi koje model nije ocijenio",
        "de": "nur Paare, die das Modell nicht bewertet hat",
        "it": "solo le coppie che il modello non ha valutato",
    },
    #: Said once under the filters, on the one linkage that has all three.
    "narrow_note": {
        "en": "The last two read a sidecar computed beside this page. They "
              "narrow the pairs shown; neither adds a pair, and neither "
              "settles anything about one.",
        "hr": "Posljednja dva čitaju pomoćnu datoteku izračunatu uz ovu "
              "stranicu. Oni sužavaju prikazane parove; nijedan ne dodaje "
              "par niti išta o njemu presuđuje.",
        "de": "Die letzten beiden lesen eine neben dieser Seite berechnete "
              "Beidatei. Sie schränken die gezeigten Paare ein; keines fügt "
              "ein Paar hinzu, und keines entscheidet etwas über eines.",
        "it": "Gli ultimi due leggono un file accessorio calcolato accanto a "
              "questa pagina. Restringono le coppie mostrate; nessuno "
              "aggiunge una coppia né decide alcunché su di essa.",
    },
    #: Which blanks the rule forgives.  The published rule
    #: forgives a field EITHER record leaves blank; the two stricter ones are
    #: the sensitivity analysis's, read per pair from what each record states
    #: (export.pairbook.blank_rule).  "The list" and "the register" only on the
    #: principal linkage; elsewhere the two source tags, which stay as they are.
    "narrow_blanks": {
        "en": "Blanks forgiven:",
        "hr": "Tolerirana prazna polja:",
        "de": "Tolerierte Leerfelder:",
        "it": "Campi vuoti tollerati:",
    },
    "narrow_blanks_both": {
        "en": "on either side, as published",
        "hr": "na bilo kojoj strani, kao u objavljenom povezivanju",
        "de": "auf beiden Seiten, wie veröffentlicht",
        "it": "da entrambe le parti, come pubblicato",
    },
    "narrow_blanks_list": {
        "en": "only the list's, never the register's",
        "hr": "samo u popisu Spomen-područja, nikad u popisu iz 1964.",
        "de": "nur in der Liste, nie im Register",
        "it": "solo nell'elenco, mai nel registro",
    },
    "narrow_blanks_left": {
        "en": "only {left}'s, never {right}'s",
        "hr": "samo u izvoru {left}, nikad u izvoru {right}",
        "de": "nur in {left}, nie in {right}",
        "it": "solo in {left}, mai in {right}",
    },
    "narrow_blanks_none": {
        "en": "on neither side",
        "hr": "ni na jednoj strani",
        "de": "auf keiner Seite",
        "it": "da nessuna parte",
    },
    "narrow_blanks_note": {
        "en": "A stricter choice shows the pairs its rule would still form, "
              "worked out from what each record states; nothing is linked "
              "again, and the pairs the linkage did not form are left as "
              "they are.",
        "hr": "Stroži izbor prikazuje parove koje bi njegovo pravilo i dalje "
              "oblikovalo, izvedene iz onoga što navodi svaki zapis; ništa se "
              "ne povezuje iznova, a parovi koje povezivanje nije oblikovalo "
              "ostaju kakvi jesu.",
        "de": "Eine strengere Wahl zeigt die Paare, die ihre Regel noch "
              "bilden würde, ermittelt aus dem, was jeder Eintrag angibt; "
              "nichts wird neu verknüpft, und die Paare, die die Verknüpfung "
              "nicht gebildet hat, bleiben, wie sie sind.",
        "it": "Una scelta più severa mostra le coppie che la sua regola "
              "formerebbe ancora, ricavate da ciò che indica ciascun record; "
              "nulla viene ricollegato e le coppie non formate dal "
              "collegamento restano come sono.",
    },
    "narrow_blanks_note_cases": {
        "en": "A stricter choice shows the cases whose pair its rule would "
              "still form, worked out from what each record states; nothing "
              "is linked again.",
        "hr": "Stroži izbor prikazuje slučajeve čiji bi par njegovo pravilo "
              "i dalje oblikovalo, izvedene iz onoga što navodi svaki zapis; "
              "ništa se ne povezuje iznova.",
        "de": "Eine strengere Wahl zeigt die Fälle, deren Paar ihre Regel "
              "noch bilden würde, ermittelt aus dem, was jeder Eintrag angibt; "
              "nichts wird neu verknüpft.",
        "it": "Una scelta più severa mostra i casi la cui coppia la sua "
              "regola formerebbe ancora, ricavati da ciò che indica ciascun "
              "record; nulla viene ricollegato.",
    },
    "narrow_one_sided": {
        "en": "A field only one record states:",
        "hr": "Polje koje navodi samo jedan zapis:",
        "de": "Ein Feld, das nur ein Eintrag angibt:",
        "it": "Un campo indicato da un solo record:",
    },
    "narrow_one_sided_all": {
        "en": "every pair",
        "hr": "svi parovi",
        "de": "alle Paare",
        "it": "tutte le coppie",
    },
    "narrow_one_sided_some": {
        "en": "any field",
        "hr": "bilo koje polje",
        "de": "irgendein Feld",
        "it": "un campo qualsiasi",
    },
    "narrow_one_sided_none": {
        "en": "none: both state the same fields",
        "hr": "nijedno: oba navode ista polja",
        "de": "keines: beide geben dieselben Felder an",
        "it": "nessuno: entrambi indicano gli stessi campi",
    },
    #: The same filter in the review tool, whose labels carry no colon.
    "filter_one_sided": {
        "en": "Only one record states",
        "hr": "Navodi samo jedan zapis",
        "de": "Nur ein Eintrag gibt an",
        "it": "Indicato da un solo record",
    },
    #: A field only one of the two records states, and which record.  The
    #: English is export.pairbook's, which the workbook prints; "{source}" is
    #: a source tag and is never translated.
    "one_sided_list": {
        "en": pairbook.ONE_SIDED_TEXT[pairbook.SIDE_LIST],
        "hr": "{field}: stoji samo u popisu Spomen-područja",
        "de": "{field}: steht nur in der Liste",
        "it": "{field}: compare solo nell'elenco",
    },
    "one_sided_register": {
        "en": pairbook.ONE_SIDED_TEXT[pairbook.SIDE_REGISTER],
        "hr": "{field}: stoji samo u popisu iz 1964.",
        "de": "{field}: steht nur im Register",
        "it": "{field}: compare solo nel registro",
    },
    "one_sided_source": {
        "en": pairbook.ONE_SIDED_TEXT["source"],
        "hr": "{field}: stoji samo u izvoru {source}",
        "de": "{field}: steht nur in {source}",
        "it": "{field}: compare solo in {source}",
    },
    "one_sided_initial": {
        "en": pairbook.ONE_SIDED_TEXT[pairbook.SIDE_INITIAL],
        "hr": "{field}: samo inicijal, pa se ne računa kao potvrda",
        "de": "{field}: nur eine Initiale, daher nicht gewertet",
        "it": "{field}: solo un'iniziale, quindi non considerato",
    },
    #: The "from the relaxed pass" column's only non-empty value.
    "yes": {
        "en": "yes", "hr": "da", "de": "ja", "it": "sì",
    },

    # ---- the overview page (:mod:`export.overview`)
    #: What the page is called, and the one sentence under the title saying
    #: what it holds.  The sentence names the two columns that are not read
    #: from a source, because a reader who takes them for source material
    #: would be reading this study's own arithmetic as evidence.
    "title_overview": {
        "en": "The cases at a glance, and how firmly each one is linked",
        "hr": "Pregled slučajeva i koliko je svaki čvrsto povezan",
        "de": "Die Fälle im Überblick und wie fest jeder verknüpft ist",
        "it": "I casi a colpo d'occhio e quanto saldamente ciascuno è "
              "collegato",
    },
    "overview_note": {
        "en": "One row per case: a person the Jasenovac list places at the "
              "Jasenovac sites and the 1964 register places somewhere else, or "
              "records as having survived. The last two columns are not read "
              "from any source. They are this study asking the same linkage "
              "again under a wider birth-year window, and asking a "
              "probabilistic model what it makes of the pair. Neither settles "
              "which record is right, and nothing here does.",
        "hr": "Jedan redak po slučaju: osoba koju jasenovački popis smješta na "
              "jasenovačke lokalitete, a popis iz 1964. drugdje, ili je bilježi kao "
              "preživjelu. Posljednja dva stupca ne čitaju se ni iz jednog "
              "izvora. To je ovo istraživanje koje isto povezivanje pita "
              "ponovno, uz širi prozor godine rođenja, i koje pita "
              "vjerojatnosni model što misli o paru. Nijedno ne presuđuje "
              "koji je zapis točan, niti to ovdje išta čini.",
        "de": "Eine Zeile je Fall: eine Person, die die Jasenovac-Liste an den "
              "Stätten von Jasenovac verortet und das Register von 1964 anderswo, oder "
              "die es als überlebend verzeichnet. Die letzten beiden Spalten "
              "sind aus keiner Quelle gelesen. Sie sind diese Studie, die "
              "dieselbe Verknüpfung noch einmal mit einem weiteren "
              "Geburtsjahrfenster stellt und ein probabilistisches Modell "
              "fragt, was es von dem Paar hält. Keine von beiden entscheidet, "
              "welcher Eintrag recht hat, und nichts hier tut das.",
        "it": "Una riga per caso: una persona che l'elenco di Jasenovac "
              "colloca nei siti di Jasenovac e che il registro del 1964 "
              "colloca altrove, o registra come sopravvissuta. Le ultime due "
              "colonne non sono lette da alcuna fonte. Sono questo studio che "
              "ripropone lo stesso collegamento con una finestra più ampia "
              "sull'anno di nascita e che chiede a un modello probabilistico "
              "che cosa pensi della coppia. Nessuna delle due decide quale "
              "record abbia ragione, e nulla qui lo fa.",
    },
    #: The two columns the sidecar fills, and the sentence a cell carries
    #: when the sidecar has nothing for that pair.
    "col_tolerances": {
        "en": "also formed at",
        "hr": "tvori se i pri",
        "de": "gebildet auch bei",
        "it": "formata anche a",
    },
    "col_model": {
        "en": "what the model made of it",
        "hr": "što je model o tome zaključio",
        "de": "was das Modell davon hielt",
        "it": "che cosa ne ha fatto il modello",
    },
    "tolerances_unknown": {
        "en": "not computed",
        "hr": "nije izračunato",
        "de": "nicht berechnet",
        "it": "non calcolato",
    },
    #: The model's four answers as a cell rather than as a filter option.
    "fs_endorsed": {
        "en": "endorsed",
        "hr": "poduprt",
        "de": "bestätigt",
        "it": "approvata",
    },
    "fs_review": {
        "en": "left undecided",
        "hr": "ostavljen neodlučenim",
        "de": "unentschieden gelassen",
        "it": "lasciata indecisa",
    },
    "fs_below": {
        "en": "not endorsed",
        "hr": "nije poduprt",
        "de": "nicht bestätigt",
        "it": "non approvata",
    },
    "fs_unscored": {
        "en": "not scored",
        "hr": "nije ocijenjen",
        "de": "nicht bewertet",
        "it": "non valutata",
    },
    #: The overview's third filter, over the identification label a case
    #: carries.  Its options are the labels themselves, which the page already
    #: translates, so only the two wordings here are new.
    "narrow_identification": {
        "en": "How securely identified:",
        "hr": "Koliko sigurno identificirano:",
        "de": "Wie sicher identifiziert:",
        "it": "Quanto sicura l'identificazione:",
    },
    "narrow_identification_any": {
        "en": "every case, however securely identified",
        "hr": "svi slučajevi, kako god sigurno identificirani",
        "de": "alle Fälle, wie sicher auch immer identifiziert",
        "it": "tutti i casi, comunque sicura l'identificazione",
    },
    #: The number in the first column, which opens the same case in the
    #: review tool beside this file.  Said once under the filters, because a
    #: link that opens nothing when the folder holds no review tool should
    #: say so before it is clicked rather than after.
    "overview_review_link": {
        "en": "Each case number opens that case in the review tool, if one "
              "was written into this folder.",
        "hr": "Svaki broj slučaja otvara taj slučaj u alatu za pregled, ako "
              "je zapisan u ovu mapu.",
        "de": "Jede Fallnummer öffnet den Fall im Prüfwerkzeug, sofern eines "
              "in diesen Ordner geschrieben wurde.",
        "it": "Ogni numero di caso apre quel caso nello strumento di "
              "revisione, se ne è stato scritto uno in questa cartella.",
    },
    #: The two marks :func:`export.htmlkit.sources_html` puts beside the two
    #: sources a pair page compares.  "First" and "second" describe where the
    #: columns are, which is the order the linkage names them in and nothing
    #: more; no wording here makes one of them the reference.
    "source_shown_first": {
        "en": "shown first on this page",
        "hr": "na ovoj stranici prikazan prvi",
        "de": "auf dieser Seite als erste gezeigt",
        "it": "mostrata per prima in questa pagina",
    },
    "source_shown_second": {
        "en": "shown second on this page",
        "hr": "na ovoj stranici prikazan drugi",
        "de": "auf dieser Seite als zweite gezeigt",
        "it": "mostrata per seconda in questa pagina",
    },

    # ---- the person browser (:mod:`export.person_browser`)
    "title_people": {
        "en": "What this study holds about each person it can name",
        "hr": "Što ovo istraživanje drži o svakoj osobi koju može imenovati",
        "de": "Was diese Studie zu jeder Person hält, die sie nennen kann",
        "it": "Che cosa lo studio conserva su ciascuna persona che può nominare",
    },
    "title_people_index": {
        "en": "Every page of the person browser",
        "hr": "Sve stranice preglednika osoba",
        "de": "Alle Seiten des Personenverzeichnisses",
        "it": "Tutte le pagine del repertorio delle persone",
    },
    #: The three things that can be known about why nothing else names a
    #: person.  All three are statements about the corpus; none of them says a
    #: source was wrong to be silent, and none of them is about the person.
    "alone_nothing_else": {
        "en": "nothing else in this study carries this name",
        "hr": "ništa drugo u ovom istraživanju ne nosi ovo ime",
        "de": "nichts sonst in dieser Studie trägt diesen Namen",
        "it": "nient'altro in questo studio porta questo nome",
    },
    "alone_no_year": {
        "en": "{count} more carry this name and state no birth year",
        "hr": "još ih {count} nosi ovo ime i ne navodi godinu rođenja",
        "de": "{count} weitere tragen diesen Namen ohne Geburtsjahr",
        "it": "altri {count} portano questo nome senza indicare l'anno di "
              "nascita",
    },
    "alone_other_year": {
        "en": "{count} more carry this name with another birth year",
        "hr": "još ih {count} nosi ovo ime uz drugu godinu rođenja",
        "de": "{count} weitere tragen diesen Namen mit anderem Geburtsjahr",
        "it": "altri {count} portano questo nome con un altro anno di nascita",
    },
    #: The contents page's own four columns.
    "shard_names": {
        "en": "names beginning", "hr": "imena koja počinju",
        "de": "Namen beginnend mit", "it": "nomi che iniziano con",
    },
    #: The first and last compared name in one file, as a printed index gives
    #: them.  A crowded beginning runs to several files, and this is how a
    #: reader tells one from another.
    "shard_covers": {
        "en": "covering", "hr": "obuhvaća", "de": "umfasst", "it": "comprende",
    },
    "shard_people": {
        "en": "people", "hr": "osoba", "de": "Personen", "it": "persone",
    },
    "shard_records": {
        "en": "records", "hr": "zapisa", "de": "Datensätze", "it": "record",
    },

    # ---- the review tool: toolbar
    "terms_button": {
        "en": "Terms &amp; help", "hr": "Uvjeti i pomoć",
        "de": "Bedingungen &amp; Hilfe", "it": "Condizioni e aiuto",
    },
    "filter_show": {
        "en": "Show", "hr": "Prikaži", "de": "Anzeigen", "it": "Mostra",
    },
    "filter_all": {
        "en": "all cases", "hr": "sve slučajeve",
        "de": "alle Fälle", "it": "tutti i casi",
    },
    "filter_open": {
        "en": "not yet answered", "hr": "još neodgovorene",
        "de": "noch nicht beantwortet", "it": "non ancora risolti",
    },
    "filter_done": {
        "en": "answered", "hr": "odgovorene",
        "de": "beantwortet", "it": "risolti",
    },
    "filter_identification": {
        "en": "Identification", "hr": "Identifikacija",
        "de": "Identifizierung", "it": "Identificazione",
    },
    "filter_any": {
        "en": "any", "hr": "bilo koja", "de": "beliebig", "it": "qualsiasi",
    },
    "filter_search": {
        "en": "Search", "hr": "Pretraga", "de": "Suche", "it": "Ricerca",
    },
    "filter_search_placeholder": {
        "en": "name or place", "hr": "ime ili mjesto",
        "de": "Name oder Ort", "it": "nome o luogo",
    },
    # -- the view toggle.  The table's own column headings are not here: they
    # are COLUMN_HEADINGS, the workbook's, reused so that a reader moving
    # between the spreadsheet and the page meets one set of names, and so that
    # a column cannot be renamed in one place and not the other.
    "view_label": {
        "en": "View", "hr": "Prikaz", "de": "Ansicht", "it": "Vista",
    },
    "view_cases": {
        "en": "One case at a time",
        "hr": "Jedan slučaj odjednom",
        "de": "Ein Fall nach dem anderen",
        "it": "Un caso alla volta",
    },
    "view_table": {
        "en": "All cases as a table",
        "hr": "Svi slučajevi kao tablica",
        "de": "Alle Fälle als Tabelle",
        "it": "Tutti i casi come tabella",
    },
    "back_to_table": {
        "en": "Back to the table",
        "hr": "Natrag na tablicu",
        "de": "Zurück zur Tabelle",
        "it": "Torna alla tabella",
    },
    "open_this_case": {
        "en": "Open this case",
        "hr": "Otvori ovaj slučaj",
        "de": "Diesen Fall öffnen",
        "it": "Apri questo caso",
    },
    "filter_evidence": {
        "en": "only cases an independent source names",
        "hr": "samo slučajeve koje imenuje neovisni izvor",
        "de": "nur Fälle, die eine unabhängige Quelle nennt",
        "it": "solo i casi nominati da una fonte indipendente",
    },
    "counts": {
        "en": "<b>{shown}</b> shown of {total} &middot; "
              "<b>{answered}</b> answered",
        "hr": "prikazano <b>{shown}</b> od {total} &middot; "
              "odgovoreno <b>{answered}</b>",
        "de": "<b>{shown}</b> von {total} angezeigt &middot; "
              "<b>{answered}</b> beantwortet",
        "it": "<b>{shown}</b> mostrati su {total} &middot; "
              "<b>{answered}</b> risolti",
    },

    # ---- the review tool: one case
    "case_number": {
        "en": "Case {n}", "hr": "Slučaj {n}",
        "de": "Fall {n}", "it": "Caso {n}",
    },
    "tag_via_alternative": {
        "en": "matched via a reading the list flags as contested: {fields}",
        "hr": "povezano preko čitanja koje popis označava kao sporno: "
              "{fields}",
        "de": "verknüpft über eine Lesart, die die Liste als strittig "
              "kennzeichnet: {fields}",
        "it": "collegato tramite una lettura che l'elenco segnala come "
              "controversa: {fields}",
    },
    "tag_no_evidence": {
        "en": "no independent source names this person",
        "hr": "nijedan neovisni izvor ne imenuje ovu osobu",
        "de": "keine unabhängige Quelle nennt diese Person",
        "it": "nessuna fonte indipendente nomina questa persona",
    },
    "person_father": {
        "en": "father {value}", "hr": "otac {value}",
        "de": "Vater {value}", "it": "padre {value}",
    },
    "person_born": {
        "en": "born {value}", "hr": "rođ. {value}",
        "de": "geb. {value}", "it": "nato/a {value}",
    },
    "contested_heading": {
        "en": "What the Jasenovac list's own sources say",
        "hr": "Što kažu vlastiti izvori jasenovačkog popisa",
        "de": "Was die eigenen Quellen der Jasenovac-Liste sagen",
        "it": "Che cosa dicono le fonti dell'elenco di Jasenovac",
    },
    "contested_none": {
        "en": "The list records no disagreement among its sources for this "
              "entry.",
        "hr": "Za ovaj zapis popis ne bilježi neslaganje među svojim "
              "izvorima.",
        "de": "Für diesen Eintrag verzeichnet die Liste keine Uneinigkeit "
              "unter ihren Quellen.",
        "it": "Per questa voce l'elenco non registra disaccordo tra le "
              "proprie fonti.",
    },
    "rests_on": {
        "en": "Entry rests on: {value}",
        "hr": "Zapis se oslanja na: {value}",
        "de": "Der Eintrag stützt sich auf: {value}",
        "it": "La voce si fonda su: {value}",
    },
    "independent_heading": {
        "en": "Independent sources", "hr": "Neovisni izvori",
        "de": "Unabhängige Quellen", "it": "Fonti indipendenti",
    },
    "independent_none": {
        "en": "None of the other sources in the corpus names this person in a "
              "way the linkage could match. That is a statement about the "
              "corpus, not about the person.",
        "hr": "Nijedan drugi izvor u korpusu ne imenuje ovu osobu tako da bi "
              "je povezivanje moglo prepoznati. To govori o korpusu, a ne o "
              "osobi.",
        "de": "Keine der übrigen Quellen des Korpus nennt diese Person so, "
              "dass die Verknüpfung sie hätte finden können. Das ist eine "
              "Aussage über das Korpus, nicht über die Person.",
        "it": "Nessuna delle altre fonti del corpus nomina questa persona in "
              "modo che il collegamento potesse riconoscerla. È "
              "un'affermazione sul corpus, non sulla persona.",
    },
    "agreed_on": {
        "en": "[agreed on {fields}]", "hr": "[podudara se: {fields}]",
        "de": "[übereinstimmend: {fields}]", "it": "[concorda: {fields}]",
    },
    "name_only": {
        "en": "[name only]", "hr": "[samo ime]",
        "de": "[nur der Name]", "it": "[solo il nome]",
    },

    # ---- the review tool: the answer
    "notes_placeholder": {
        "en": "What did the sources show? (your own words)",
        "hr": "Što su izvori pokazali? (vlastitim riječima)",
        "de": "Was haben die Quellen ergeben? (in eigenen Worten)",
        "it": "Che cosa hanno mostrato le fonti? (parole proprie)",
    },
    "answer_hint": {
        "en": "This records what you found in the sources cited above. It is "
              "not a mark awarded to either list.",
        "hr": "Ovime se bilježi što ste našli u gore navedenim izvorima. To "
              "nije ocjena dodijeljena jednom od popisa.",
        "de": "Festgehalten wird, was Sie in den oben angeführten Quellen "
              "gefunden haben. Es ist keine Note für eine der beiden Listen.",
        "it": "Qui si registra ciò che si è trovato nelle fonti citate sopra. "
              "Non è un voto assegnato a uno dei due elenchi.",
    },
    "store_warn": {
        "en": "This browser is not storing answers; export before closing.",
        "hr": "Ovaj preglednik ne pohranjuje odgovore; izvezite ih prije "
              "zatvaranja.",
        "de": "Dieser Browser speichert keine Antworten; vor dem Schließen "
              "exportieren.",
        "it": "Questo browser non salva le risposte; esportarle prima di "
              "chiudere.",
    },

    # ---- the review tool: navigation and footer
    "prev": {
        "en": "&larr; Previous", "hr": "&larr; Prethodni",
        "de": "&larr; Zurück", "it": "&larr; Precedente",
    },
    "next": {
        "en": "Next &rarr;", "hr": "Sljedeći &rarr;",
        "de": "Weiter &rarr;", "it": "Successivo &rarr;",
    },
    "where": {
        "en": "{i} of {n}", "hr": "{i} od {n}",
        "de": "{i} von {n}", "it": "{i} di {n}",
    },
    "no_match": {
        "en": "No case matches these filters.",
        "hr": "Nijedan slučaj ne odgovara ovim filtrima.",
        "de": "Kein Fall entspricht diesen Filtern.",
        "it": "Nessun caso corrisponde a questi filtri.",
    },
    "keys_move": {
        "en": "move", "hr": "kretanje", "de": "blättern", "it": "scorrere",
    },
    "keys_next_open": {
        "en": "next unanswered", "hr": "sljedeći neodgovoreni",
        "de": "nächster unbeantworteter", "it": "prossimo non risolto",
    },
    "keys_terms": {
        "en": "terms", "hr": "uvjeti", "de": "Bedingungen", "it": "condizioni",
    },
    "import": {
        "en": "Import", "hr": "Uvezi", "de": "Importieren", "it": "Importa",
    },
    "export_csv": {
        "en": "Export CSV", "hr": "Izvezi CSV",
        "de": "CSV exportieren", "it": "Esporta CSV",
    },
    "export_json": {
        "en": "Export JSON", "hr": "Izvezi JSON",
        "de": "JSON exportieren", "it": "Esporta JSON",
    },
    "no_verdicts_yet": {
        "en": "No verdicts recorded yet.",
        "hr": "Još nije zabilježena nijedna ocjena.",
        "de": "Noch keine Befunde festgehalten.",
        "it": "Nessuna conclusione ancora registrata.",
    },
    "not_a_verdicts_file": {
        "en": "Not a verdicts file.",
        "hr": "Ovo nije datoteka s ocjenama.",
        "de": "Keine Befunddatei.",
        "it": "Non è un file di conclusioni.",
    },
    "verdicts_loaded": {
        "en": "{n} verdicts loaded.", "hr": "Učitano ocjena: {n}.",
        "de": "{n} Befunde geladen.", "it": "Conclusioni caricate: {n}.",
    },
    # Verdicts are keyed by the pair's record ids; an
    # imported row naming a pair this page lacks is reported, not applied.
    "verdicts_not_matched": {
        "en": "{n} name a pair this page does not contain and were not applied.",
        "hr": "Ocjena za par kojeg na ovoj stranici nema: {n}; nisu primijenjene.",
        "de": "{n} betreffen ein Paar, das diese Seite nicht enthält, und wurden nicht übernommen.",
        "it": "Conclusioni per una coppia che questa pagina non contiene: {n}; non applicate.",
    },
    "verdicts_migrated": {
        "en": "{n} verdicts saved by an earlier version of this page were attached by case number. That is right only if the page has not been rebuilt since they were entered; they are marked in the exported file until you change them.",
        "hr": "Ocjene spremljene u ranijoj inačici ove stranice ({n}) pridružene su po broju slučaja. To je točno samo ako stranica od njihova unosa nije ponovno izrađena; u izvezenoj datoteci označene su dok ih ne promijenite.",
        "de": "{n} Befunde aus einer früheren Fassung dieser Seite wurden über die Fallnummer zugeordnet. Das stimmt nur, wenn die Seite seit ihrer Eingabe nicht neu erstellt wurde; in der exportierten Datei sind sie markiert, bis Sie sie ändern.",
        "it": "{n} conclusioni salvate da una versione precedente di questa pagina sono state collegate per numero di caso. Ciò è corretto solo se la pagina non è stata rigenerata dopo il loro inserimento; nel file esportato restano contrassegnate finché non le si modifica.",
    },

    # ---- the review tool: the terms sheet
    "working_heading": {
        "en": "Working through it", "hr": "Kako se radi",
        "de": "Wie man vorgeht", "it": "Come si procede",
    },
    "working_text": {
        "en": "One case at a time. Read both statements, follow both "
              "references, read whatever independent source the case names, "
              "and then answer. Arrow keys move; <b>n</b> jumps to the next "
              "unanswered case; the answer is kept in this browser only, and "
              "the export buttons write a file to your own disk.",
        "hr": "Jedan po jedan slučaj. Pročitajte obje tvrdnje, slijedite obje "
              "reference, pročitajte neovisni izvor ako ga slučaj imenuje, pa "
              "tek onda odgovorite. Strelice pomiču prikaz; <b>n</b> skače na "
              "sljedeći neodgovoreni slučaj; odgovor ostaje samo u ovom "
              "pregledniku, a gumbi za izvoz zapisuju datoteku na vaš disk.",
        "de": "Ein Fall nach dem anderen. Lesen Sie beide Aussagen, gehen Sie "
              "beiden Nachweisen nach, lesen Sie die unabhängige Quelle, "
              "sofern der Fall eine nennt, und antworten Sie erst dann. Die "
              "Pfeiltasten blättern; <b>n</b> springt zum nächsten "
              "unbeantworteten Fall; die Antwort bleibt allein in diesem "
              "Browser, und die Exportschaltflächen schreiben eine Datei auf "
              "Ihre eigene Festplatte.",
        "it": "Un caso alla volta. Si leggano entrambe le affermazioni, si "
              "seguano entrambi i riferimenti, si legga la fonte indipendente "
              "se il caso ne nomina una, e solo allora si risponda. Le frecce "
              "scorrono; <b>n</b> salta al prossimo caso non risolto; la "
              "risposta resta soltanto in questo browser, e i pulsanti di "
              "esportazione scrivono un file sul disco dell'utente.",
    },
    "read_button": {
        "en": "I have read this", "hr": "Pročitao/la sam ovo",
        "de": "Ich habe dies gelesen", "it": "Ho letto",
    },

    # ---- the scan viewers (:mod:`export.pdfview`)
    #: Said once at the top of every viewer, in all four languages at once.
    #: A reader arriving from a link has landed on a transcription and not on
    #: the scan, and is entitled to be told so before reading a word of it.
    "viewer_intro": {
        "en": "This page transcribes the pages of this scan that the exported "
              "files cite. Every page and every line has an address of its "
              "own, so a reference can be followed to the line it was read "
              "from, and the cited line is marked where the citation named "
              "one.",
        "hr": "Ova stranica donosi prijepis onih stranica ovoga skena na koje "
              "se izvezene datoteke pozivaju. Svaka stranica i svaki redak "
              "imaju vlastitu adresu, pa se referenca može slijediti do retka "
              "iz kojega je pročitana, a navedeni je redak označen ondje gdje "
              "ga je referenca imenovala.",
        "de": "Diese Seite gibt diejenigen Seiten des Digitalisats wieder, auf "
              "die die ausgegebenen Dateien verweisen. Jede Seite und jede "
              "Zeile hat eine eigene Adresse, sodass ein Nachweis bis zu der "
              "Zeile verfolgt werden kann, aus der er gelesen wurde; die "
              "angeführte Zeile ist hervorgehoben, wo der Nachweis eine "
              "genannt hat.",
        "it": "Questa pagina trascrive le pagine di questa scansione a cui "
              "rimandano i file esportati. Ogni pagina e ogni riga hanno un "
              "indirizzo proprio, cosicché un riferimento possa essere "
              "seguito fino alla riga da cui è stato letto, e la riga citata "
              "è evidenziata dove il riferimento ne ha indicata una.",
    },
    #: The rule the whole module is built on, said to the reader rather than
    #: only to the programmer.  See :mod:`export.pdfview`: the text shown is
    #: the extraction the study itself read, never a better one made for
    #: display, because a reader has to be able to tell a misreading from a
    #: mistake in the record, and because a second extraction is a second
    #: thing that can disagree with the paper.
    "viewer_ocr": {
        "en": "The text is the reading the pipeline itself worked from, not a "
              "fresh one made for display. Where the scan was misread it is "
              "misread here too, so that a mistake in the reading can be told "
              "from a mistake in the record. The scan is what counts, and the "
              "links open it.",
        "hr": "Tekst je ono očitanje iz kojega je i sama obrada radila, a ne "
              "novo, napravljeno za prikaz. Gdje je sken pogrešno pročitan, "
              "pogrešno je pročitan i ovdje, kako bi se pogreška u čitanju "
              "mogla razlikovati od pogreške u zapisu. Mjerodavan je sken, a "
              "poveznice ga otvaraju.",
        "de": "Der Text ist die Lesung, mit der die Verarbeitung selbst "
              "gearbeitet hat, und keine eigens für die Anzeige angefertigte. "
              "Wo das Digitalisat falsch gelesen wurde, steht es auch hier "
              "falsch, damit sich ein Lesefehler von einem Fehler im Eintrag "
              "unterscheiden lässt. Maßgeblich ist das Digitalisat, und die "
              "Verweise öffnen es.",
        "it": "Il testo è la lettura da cui la procedura stessa ha lavorato, "
              "non una nuova fatta per la visualizzazione. Dove la scansione "
              "è stata letta male, è letta male anche qui, perché un errore "
              "di lettura si possa distinguere da un errore nel record. Fa "
              "fede la scansione, e i collegamenti la aprono.",
    },
    #: Printed on the two worklists, beside the publisher's address, where the
    #: build holds the page and can show it.  Not an alternative to that
    #: address and not offered as one: it says *here*, meaning in this folder,
    #: because the thing it opens is a transcription that was made locally and
    #: the document of record is still the one at the other link.
    "read_here": {
        "en": "read the page here",
        "hr": "pročitajte stranicu ovdje",
        "de": "die Seite hier lesen",
        "it": "leggere qui la pagina",
    },
    "whole_scan": {
        "en": "Open the whole scan at the publisher",
        "hr": "Otvorite cijeli sken kod izdavača",
        "de": "Das ganze Digitalisat beim Herausgeber öffnen",
        "it": "Aprire l'intera scansione presso l'editore",
    },
    "open_scan_here": {
        "en": "Open the scan at this page",
        "hr": "Otvorite sken na ovoj stranici",
        "de": "Das Digitalisat auf dieser Seite öffnen",
        "it": "Aprire la scansione a questa pagina",
    },
    "show_facsimile": {
        "en": "Show the scanned page",
        "hr": "Prikaži skeniranu stranicu",
        "de": "Digitalisat der Seite anzeigen",
        "it": "Mostra la pagina scansionata",
    },
    "hide_facsimile": {
        "en": "Hide the scanned page",
        "hr": "Sakrij skeniranu stranicu",
        "de": "Digitalisat der Seite ausblenden",
        "it": "Nascondi la pagina scansionata",
    },
    #: Printed before the number, which is the number of the page *in the
    #: scan* and not the number printed on the paper.  The two differ by the
    #: unnumbered leaves at the front, and a reader typing one into a PDF
    #: viewer needs to know which of the two they have.
    "scan_page": {
        "en": "Scan page", "hr": "Stranica skena",
        "de": "Digitalisatseite", "it": "Pagina della scansione",
    },
    "jump_to_page": {
        "en": "Go to scan page", "hr": "Idi na stranicu skena",
        "de": "Zu Digitalisatseite", "it": "Vai alla pagina della scansione",
    },
    "go": {
        "en": "Go", "hr": "Idi", "de": "Los", "it": "Vai",
    },
    #: The highlight switch.  Offered rather than decided because the two ways
    #: of showing a line fail at opposite things: a marker that stays is the
    #: only one a reader can still see after scrolling, and a flash that fades
    #: is the only one that does not leave the page looking annotated.
    "mark_label": {
        "en": "Cited line", "hr": "Navedeni redak",
        "de": "Angeführte Zeile", "it": "Riga citata",
    },
    "mark_both": {
        "en": "marked and flashed", "hr": "označeno i s bljeskom",
        "de": "markiert und aufblinkend", "it": "evidenziata e lampeggiante",
    },
    "mark_marker": {
        "en": "marker only", "hr": "samo oznaka",
        "de": "nur Markierung", "it": "solo evidenziazione",
    },
    "mark_flash": {
        "en": "flash only", "hr": "samo bljesak",
        "de": "nur Aufblinken", "it": "solo lampeggio",
    },

    # ---- the agreement page: every pair of the ten sources against each
    # other.  The one page in the package that names nobody, so its chrome
    # has no verdict, no placement and no citation in it -- only counts,
    # percentages, and the word for a percentage the analysis left undefined.
    "title_agreement": {
        "en": "Do the sources agree with each other?",
        "hr": "Slažu li se izvori među sobom?",
        "de": "Stimmen die Quellen untereinander überein?",
        "it": "Le fonti concordano tra loro?",
    },
    #: The page's account of itself.  It says what the comparison is over --
    #: people, not links -- because the rest of this package compares pairs a
    #: linkage made, and a reader arriving from one of those pages would
    #: otherwise read this table as more of the same.
    "agreement_note": {
        "en": "One row per pair of the fifteen sources. A person counts here when "
              "two sources name them under the same name and the same stated "
              "birth year; a record without a birth year takes no part, and a "
              "source that rarely gives one barely appears. Where both "
              "sources then name a place of death, the row says how often the "
              "two places are the same, under each of three readings of "
              "\u201cthe same place\u201d, and how often chance alone would "
              "have made them the same. No column says which source is right. "
              "A source that differs from the others may be the one that is "
              "right, and several of these compilations were made from "
              "documents the others never saw.",
        "hr": "Jedan redak po paru od petnaest izvora. Osoba se ovdje ubraja kad "
              "je dva izvora navode pod istim imenom i istom navedenom "
              "godinom rođenja; zapis bez godine rođenja ne ulazi u "
              "usporedbu, a izvor koji je rijetko navodi gotovo se i ne "
              "pojavljuje. Ako oba izvora navode i mjesto smrti, redak "
              "pokazuje koliko su često ta dva mjesta ista, prema svakom od "
              "tri čitanja \u201eistoga mjesta\u201c, i koliko bi ih često "
              "sam slučaj učinio istima. Nijedan stupac ne kaže koji je izvor "
              "točan. Izvor koji se razlikuje od ostalih može biti onaj koji "
              "je u pravu, a nekoliko je ovih popisa sastavljeno iz dokumenata "
              "koje ostali nikada nisu vidjeli.",
        "de": "Eine Zeile je Paar der fünfzehn Quellen. Eine Person zählt hier, "
              "wenn zwei Quellen sie unter demselben Namen und demselben "
              "angegebenen Geburtsjahr nennen; ein Eintrag ohne Geburtsjahr "
              "nimmt nicht teil, und eine Quelle, die selten eines angibt, "
              "erscheint kaum. Nennen dann beide Quellen einen Sterbeort, so "
              "sagt die Zeile, wie oft die beiden Orte derselbe sind \u2014 "
              "nach jeder der drei Lesarten von \u201edemselben Ort\u201c "
              "\u2014 und wie oft der Zufall allein sie zu demselben gemacht "
              "hätte. Keine Spalte sagt, welche Quelle recht hat. Eine Quelle, "
              "die von den anderen abweicht, kann die zutreffende sein, und "
              "mehrere dieser Verzeichnisse entstanden aus Dokumenten, welche "
              "die anderen nie gesehen haben.",
        "it": "Una riga per ciascuna coppia delle quindici fonti. Una persona "
              "conta qui quando due fonti la nominano con lo stesso nome e lo "
              "stesso anno di nascita indicato; un record senza anno di "
              "nascita non partecipa, e una fonte che lo indica raramente "
              "compare a fatica. Se entrambe le fonti indicano poi un luogo "
              "di morte, la riga dice quanto spesso i due luoghi sono lo "
              "stesso, secondo ciascuna delle tre letture di \u201clo stesso "
              "luogo\u201d, e quanto spesso il solo caso li avrebbe resi "
              "uguali. Nessuna colonna dice quale fonte abbia ragione. Una "
              "fonte che si discosta dalle altre può essere quella nel giusto, "
              "e diverse di queste compilazioni furono fatte su documenti che "
              "le altre non hanno mai visto.",
    },
    #: Why the table is worth having at all: most of these pairs have no
    #: linkage behind them, so the comparison is the only thing that puts the
    #: two sources side by side.
    "agreement_unlinked": {
        "en": "This study configures a linkage for only some of these pairs: "
              "each source against the two principal lists, and those two "
              "against each other. For {unlinked} of the {total} pairs below "
              "there is no linkage at all, and this comparison \u2014 which "
              "identifies a person rather than a pair of records \u2014 is the "
              "only place the two sources meet.",
        "hr": "Ovo istraživanje uspostavlja povezivanje samo za dio ovih "
              "parova: svaki izvor prema dvama glavnim popisima i ta dva "
              "međusobno. Za {unlinked} od {total} parova u nastavku "
              "povezivanja nema, pa je ova usporedba \u2014 koja identificira "
              "osobu, a ne par zapisa \u2014 jedino mjesto na kojem se ta dva "
              "izvora susreću.",
        "de": "Diese Studie richtet nur für einen Teil dieser Paare eine "
              "Verknüpfung ein: jede Quelle gegen die beiden Hauptlisten und "
              "diese beiden gegeneinander. Für {unlinked} der {total} Paare "
              "unten gibt es überhaupt keine Verknüpfung, und dieser Vergleich "
              "\u2014 der eine Person und nicht ein Paar von Einträgen "
              "bestimmt \u2014 ist die einzige Stelle, an der die beiden "
              "Quellen zusammentreffen.",
        "it": "Questo studio configura un collegamento solo per una parte di "
              "queste coppie: ciascuna fonte contro i due elenchi principali, "
              "e questi due l\u2019uno contro l\u2019altro. Per {unlinked} "
              "delle {total} coppie qui sotto non esiste alcun collegamento, e "
              "questo confronto \u2014 che identifica una persona e non una "
              "coppia di record \u2014 è l\u2019unico luogo in cui le due "
              "fonti si incontrano.",
    },
    #: The denominators, and the instruction to read them.  The floor is
    #: passed in rather than spelled into the four wordings, so that changing
    #: :data:`export.agreement_page.SMALL` changes all four at once.
    "agreement_small": {
        "en": "Read every percentage beside the count next to it. Of the "
              "{total} pairs, {nothing} have no place of death to compare at "
              "all, and a further {small} have fewer than {floor} "
              "comparisons. A rate over twenty comparisons and a rate over "
              "forty thousand are not the same kind of statement, and this "
              "table prints both rather than choose for the reader.",
        "hr": "Svaki postotak čitajte zajedno s brojem uz njega. Od {total} "
              "parova, {nothing} nema nijedno mjesto smrti za usporedbu, a "
              "njih još {small} ima manje od {floor} usporedbi. Stopa nad "
              "dvadeset usporedbi i stopa nad četrdeset tisuća nisu ista vrsta "
              "tvrdnje, a ova tablica ispisuje obje umjesto da bira umjesto "
              "čitatelja.",
        "de": "Jeder Prozentsatz ist mit der Zahl daneben zu lesen. Von den "
              "{total} Paaren haben {nothing} überhaupt keinen Sterbeort zum "
              "Vergleich, und weitere {small} haben weniger als {floor} "
              "Vergleiche. Eine Rate über zwanzig Vergleichen und eine Rate "
              "über vierzigtausend sind nicht dieselbe Art von Aussage, und "
              "diese Tabelle druckt beide, statt für die Leserin zu wählen.",
        "it": "Ogni percentuale va letta accanto al numero che le sta a "
              "fianco. Delle {total} coppie, {nothing} non hanno alcun luogo "
              "di morte da confrontare, e altre {small} hanno meno di {floor} "
              "confronti. Un tasso su venti confronti e un tasso su "
              "quarantamila non sono lo stesso tipo di affermazione, e questa "
              "tabella stampa entrambi invece di scegliere per chi legge.",
    },
    #: The pairs with no row.  Named, because a table of forty-two rows over
    #: ten sources drops three pairs, and a reader counting them would find
    #: the table short with no explanation anywhere on the page.
    #: Phrased with the count in brackets rather than as the subject of the
    #: sentence.  Three of these four languages inflect a noun after a
    #: numeral, so "{count} pairs" would need a plural rule per language to
    #: stay grammatical when the build changes; and the count has to be a
    #: placeholder, because a spelled-out "three" would go on reading three
    #: while the list beside it grew to four.
    "agreement_absent": {
        "en": "Pairs with no row below ({count}), because no person is named "
              "by both sources under the same name and birth year: {pairs}. "
              "That is silence, not agreement.",
        "hr": "Parovi bez retka u nastavku ({count}), jer nijednu osobu oba "
              "izvora ne navode pod istim imenom i godinom rođenja: {pairs}. "
              "To je šutnja, a ne slaganje.",
        "de": "Paare ohne Zeile unten ({count}), weil keine Person von beiden "
              "Quellen unter demselben Namen und Geburtsjahr genannt wird: "
              "{pairs}. Das ist Schweigen, nicht Übereinstimmung.",
        "it": "Coppie senza riga qui sotto ({count}), perché nessuna persona "
              "è nominata da entrambe le fonti con lo stesso nome e anno di "
              "nascita: {pairs}. Questo è silenzio, non accordo.",
    },
    "agreement_sources_heading": {
        "en": "What each source brings to the comparison",
        "hr": "Što svaki izvor unosi u usporedbu",
        "de": "Was jede Quelle in den Vergleich einbringt",
        "it": "Che cosa ciascuna fonte porta al confronto",
    },
    "agreement_pairs_heading": {
        "en": "Every pair of the fifteen sources",
        "hr": "Svaki par od petnaest izvora",
        "de": "Jedes Paar der fünfzehn Quellen",
        "it": "Ogni coppia delle quindici fonti",
    },
    "agreement_summary_heading": {
        "en": "The two aggregates, and what each is counted over",
        "hr": "Dva zbirna prikaza i ono nad čime se svaki računa",
        "de": "Die beiden Gesamtwerte und worüber jeder gezählt ist",
        "it": "I due aggregati, e su che cosa ciascuno è calcolato",
    },
    #: For a figure the analysis leaves undefined -- nothing to compare, or
    #: chance alone giving complete agreement.  Never printed as a zero: a
    #: pair that had nothing to compare and a pair that agreed about nothing
    #: are different findings.
    "agreement_not_computed": {
        "en": "not computed", "hr": "nije izračunato",
        "de": "nicht berechnet", "it": "non calcolato",
    },
    #: The negative of :data:`yes`, for the "linked by this study" column.
    "agreement_not_linked": {
        "en": "no", "hr": "ne", "de": "nein", "it": "no",
    },
    "narrow_linkage": {
        "en": "Linkage:", "hr": "Povezivanje:",
        "de": "Verknüpfung:", "it": "Collegamento:",
    },
    "narrow_linkage_any": {
        "en": "any pair", "hr": "svaki par",
        "de": "jedes Paar", "it": "qualsiasi coppia",
    },
    "narrow_linkage_yes": {
        "en": "linked by this study", "hr": "povezano u ovom istraživanju",
        "de": "von dieser Studie verknüpft",
        "it": "collegate da questo studio",
    },
    "narrow_linkage_no": {
        "en": "not linked", "hr": "nije povezano",
        "de": "nicht verknüpft", "it": "non collegate",
    },
    "narrow_comparisons": {
        "en": "Place comparisons:", "hr": "Usporedbe mjesta:",
        "de": "Ortsvergleiche:", "it": "Confronti di luogo:",
    },
    "narrow_comparisons_any": {
        "en": "any number", "hr": "bilo koliko",
        "de": "beliebig viele", "it": "in qualsiasi numero",
    },
    "narrow_comparisons_some": {
        "en": "at least one", "hr": "najmanje jedna",
        "de": "mindestens einer", "it": "almeno uno",
    },
    "narrow_comparisons_none": {
        "en": "none at all", "hr": "nijedna",
        "de": "überhaupt keiner", "it": "nessuno",
    },

    # ---- the agreement page: the pair table's headings
    "agr_col_pair": {
        "en": "Pair", "hr": "Par", "de": "Paar", "it": "Coppia",
    },
    "agr_col_linked": {
        "en": "Linked by this study", "hr": "Povezano u ovom istraživanju",
        "de": "Von dieser Studie verknüpft",
        "it": "Collegate da questo studio",
    },
    "agr_col_both": {
        "en": "People both name", "hr": "Osobe koje navode oba",
        "de": "Von beiden genannte Personen",
        "it": "Persone nominate da entrambe",
    },
    "agr_col_place_comparable": {
        "en": "Places comparable", "hr": "Mjesta koja se mogu usporediti",
        "de": "Vergleichbare Orte", "it": "Luoghi confrontabili",
    },
    "agr_col_place_agree": {
        "en": "Places agreeing", "hr": "Mjesta koja se podudaraju",
        "de": "Übereinstimmende Orte", "it": "Luoghi concordanti",
    },
    #: The headline reading: two of the Jasenovac sites are not a
    #: disagreement about whether it was a death at the Jasenovac sites.
    "agr_col_place_pct": {
        "en": "Agreement, Jasenovac sites", "hr": "Podudaranje, jasenovački lokaliteti",
        "de": "Übereinstimmung, Stätten von Jasenovac",
        "it": "Concordanza, siti di Jasenovac",
    },
    #: The second reading: spelling and granularity allowed for, so that
    #: "Sanski Most" and "Umci, Sanski Most" are one place.
    "agr_col_locality_pct": {
        "en": "Agreement, locality", "hr": "Podudaranje, naselje",
        "de": "Übereinstimmung, Ortschaft", "it": "Concordanza, località",
    },
    #: The strictest reading the corpus allows: case and diacritics set aside
    #: and nothing else.
    "agr_col_folded_pct": {
        "en": "Agreement, exact string", "hr": "Podudaranje, točan zapis",
        "de": "Übereinstimmung, genaue Schreibung",
        "it": "Concordanza, stringa esatta",
    },
    "agr_col_chance": {
        "en": "Expected by chance", "hr": "Očekivano slučajem",
        "de": "Zufällig zu erwarten", "it": "Atteso per caso",
    },
    "agr_col_kappa": {
        "en": "Kappa", "hr": "Kappa", "de": "Kappa", "it": "Kappa",
    },
    "agr_col_fate_comparable": {
        "en": "Fates comparable", "hr": "Sudbine koje se mogu usporediti",
        "de": "Vergleichbare Schicksale", "it": "Destini confrontabili",
    },
    "agr_col_fate_agree": {
        "en": "Fates agreeing", "hr": "Sudbine koje se podudaraju",
        "de": "Übereinstimmende Schicksale", "it": "Destini concordanti",
    },
    "agr_col_fate_pct": {
        "en": "Agreement, fate", "hr": "Podudaranje, sudbina",
        "de": "Übereinstimmung, Schicksal", "it": "Concordanza, destino",
    },

    # ---- the agreement page: the two small tables' headings
    "agr_col_source": {
        "en": "Source", "hr": "Izvor", "de": "Quelle", "it": "Fonte",
    },
    "agr_col_records": {
        "en": "Records", "hr": "Zapisi", "de": "Einträge", "it": "Record",
    },
    "agr_col_usable": {
        "en": "Records that can take part",
        "hr": "Zapisi koji mogu ući u usporedbu",
        "de": "Einträge, die teilnehmen können",
        "it": "Record che possono partecipare",
    },
    "agr_col_usable_pct": {
        "en": "Share that can", "hr": "Njihov udio",
        "de": "Anteil davon", "it": "Quota relativa",
    },
    "agr_col_scope": {
        "en": "Counted over", "hr": "Računano nad",
        "de": "Gezählt über", "it": "Calcolato su",
    },
    "agr_col_comparisons": {
        "en": "Comparisons", "hr": "Usporedbe",
        "de": "Vergleiche", "it": "Confronti",
    },
    "agr_col_agreement": {
        "en": "Agreement", "hr": "Podudaranje",
        "de": "Übereinstimmung", "it": "Concordanza",
    },
    #: The four aggregate rows.  The unit is in the label because the first
    #: two count a person once for every pair of sources naming them and the
    #: last two count each person once: a reader who took the four for one
    #: series would subtract two numbers that are not on the same denominator.
    "agr_scope_pooled_place": {
        "en": "Place of death \u2014 summed over every pair of sources",
        "hr": "Mjesto smrti \u2014 zbrojeno po svim parovima izvora",
        "de": "Sterbeort \u2014 summiert über alle Quellenpaare",
        "it": "Luogo di morte \u2014 sommato su tutte le coppie di fonti",
    },
    "agr_scope_pooled_fate": {
        "en": "Fate \u2014 summed over every pair of sources",
        "hr": "Sudbina \u2014 zbrojeno po svim parovima izvora",
        "de": "Schicksal \u2014 summiert über alle Quellenpaare",
        "it": "Destino \u2014 sommato su tutte le coppie di fonti",
    },
    "agr_scope_rest_place": {
        "en": "Place of death \u2014 once per person, the two principal "
              "lists set aside",
        "hr": "Mjesto smrti \u2014 jednom po osobi, bez dvaju glavnih popisa",
        "de": "Sterbeort \u2014 einmal je Person, die beiden Hauptlisten "
              "beiseite",
        "it": "Luogo di morte \u2014 una volta per persona, esclusi i due "
              "elenchi principali",
    },
    "agr_scope_rest_fate": {
        "en": "Fate \u2014 once per person, the two principal lists set "
              "aside",
        "hr": "Sudbina \u2014 jednom po osobi, bez dvaju glavnih popisa",
        "de": "Schicksal \u2014 einmal je Person, die beiden Hauptlisten "
              "beiseite",
        "it": "Destino \u2014 una volta per persona, esclusi i due elenchi "
              "principali",
    },
    # ---- the table pages' frame: column groups, paging,
    # coloring, the two views, export.  English is authoritative.
    'grid_show': {
        'en': 'Show:',
        'hr': 'Prikaži:',
        'de': 'Anzeigen:',
        'it': 'Mostra:',
    },
    'grid_group_match': {
        'en': 'Match details',
        'hr': 'Pojedinosti povezivanja',
        'de': 'Angaben zur Verknüpfung',
        'it': 'Dettagli del collegamento',
    },
    'grid_group_record': {
        'en': 'Record: {source}',
        'hr': 'Zapis: {source}',
        'de': 'Eintrag: {source}',
        'it': 'Voce: {source}',
    },
    'grid_group_list': {
        'en': 'Jasenovac list record',
        'hr': 'Zapis s jasenovačkog popisa',
        'de': 'Eintrag der Jasenovac-Liste',
        'it': "Voce dell'elenco di Jasenovac",
    },
    'grid_group_register': {
        'en': '1964 register record',
        'hr': 'Zapis iz popisa 1964.',
        'de': 'Eintrag des Verzeichnisses von 1964',
        'it': 'Voce del registro del 1964',
    },
    'grid_group_statements': {
        'en': 'Statements',
        'hr': 'Navodi',
        'de': 'Angaben',
        'it': 'Dichiarazioni',
    },
    'grid_group_refs': {
        'en': 'References & links',
        'hr': 'Izvori i poveznice',
        'de': 'Belege und Links',
        'it': 'Riferimenti e link',
    },
    'grid_group_ids': {
        'en': 'Identifiers',
        'hr': 'Oznake',
        'de': 'Kennungen',
        'it': 'Identificativi',
    },
    'grid_group_listsources': {
        'en': "The list's own sources",
        'hr': 'Izvori samog popisa',
        'de': 'Die Quellen der Liste',
        'it': "Le fonti dell'elenco",
    },
    'grid_group_evidence': {
        'en': 'Independent records',
        'hr': 'Neovisni zapisi',
        'de': 'Unabhängige Einträge',
        'it': 'Voci indipendenti',
    },
    'grid_columns': {
        'en': 'Columns',
        'hr': 'Stupci',
        'de': 'Spalten',
        'it': 'Colonne',
    },
    'grid_show_all': {
        'en': 'Show every column',
        'hr': 'Prikaži sve stupce',
        'de': 'Alle Spalten zeigen',
        'it': 'Mostra tutte le colonne',
    },
    'grid_clear': {
        'en': 'Clear filters',
        'hr': 'Očisti filtre',
        'de': 'Filter zurücksetzen',
        'it': 'Azzera i filtri',
    },
    'grid_search': {
        'en': 'Search',
        'hr': 'Pretraga',
        'de': 'Suche',
        'it': 'Cerca',
    },
    'grid_goto': {
        'en': 'Go to #',
        'hr': 'Idi na br.',
        'de': 'Gehe zu Nr.',
        'it': 'Vai al n.',
    },
    'grid_goto_button': {
        'en': 'Go',
        'hr': 'Idi',
        'de': 'Los',
        'it': 'Vai',
    },
    'grid_goto_hidden': {
        'en': 'Row {n} exists but the current filters hide it.',
        'hr': 'Redak {n} postoji, ali ga trenutačni filtri skrivaju.',
        'de': 'Zeile {n} gibt es, aber die aktuellen Filter blenden sie aus.',
        'it': 'La riga {n} esiste ma i filtri attuali la nascondono.',
    },
    'grid_goto_absent': {
        'en': 'There is no row {n} on this page.',
        'hr': 'Na ovoj stranici nema retka {n}.',
        'de': 'Auf dieser Seite gibt es keine Zeile {n}.',
        'it': "In questa pagina non c'è la riga {n}.",
    },
    'grid_rows_all': {
        'en': 'all',
        'hr': 'sve',
        'de': 'alle',
        'it': 'tutte',
    },
    'grid_earlier_rows': {
        'en': 'Show the {n} rows before these ({left} earlier in all)',
        'hr': 'Prikaži {n} redaka prije ovih (ukupno {left} ranijih)',
        'de': 'Die {n} Zeilen davor zeigen (insgesamt {left} frühere)',
        'it': 'Mostra le {n} righe precedenti (in tutto {left} precedenti)',
    },
    'grid_more_rows': {
        'en': '{shown} of {total} rows drawn; more appear as you scroll down',
        'hr': 'Prikazano {shown} od {total} redaka; ostali se pojavljuju dok se pomičete prema dolje',
        'de': '{shown} von {total} Zeilen angezeigt; weitere erscheinen beim Herunterscrollen',
        'it': '{shown} di {total} righe mostrate; le altre compaiono scorrendo verso il basso',
    },
    'grid_rows_per_page': {
        'en': 'Rows per page',
        'hr': 'Redaka po stranici',
        'de': 'Zeilen pro Seite',
        'it': 'Righe per pagina',
    },
    'grid_page_of': {
        'en': 'Page {page} of {pages}',
        'hr': 'Stranica {page} od {pages}',
        'de': 'Seite {page} von {pages}',
        'it': 'Pagina {page} di {pages}',
    },
    'grid_rows_range': {
        'en': 'rows {from}–{to} of {total}',
        'hr': 'retci {from}–{to} od {total}',
        'de': 'Zeilen {from}–{to} von {total}',
        'it': 'righe {from}–{to} di {total}',
    },
    'grid_first': {
        'en': 'First page',
        'hr': 'Prva stranica',
        'de': 'Erste Seite',
        'it': 'Prima pagina',
    },
    'grid_prev': {
        'en': 'Previous page',
        'hr': 'Prethodna stranica',
        'de': 'Vorige Seite',
        'it': 'Pagina precedente',
    },
    'grid_next': {
        'en': 'Next page',
        'hr': 'Sljedeća stranica',
        'de': 'Nächste Seite',
        'it': 'Pagina successiva',
    },
    'grid_last': {
        'en': 'Last page',
        'hr': 'Zadnja stranica',
        'de': 'Letzte Seite',
        'it': 'Ultima pagina',
    },
    'grid_tint': {
        'en': 'Color:',
        'hr': 'Boja:',
        'de': 'Färbung:',
        'it': 'Colore:',
    },
    'grid_tint_off': {
        'en': 'no coloring',
        'hr': 'bez bojenja',
        'de': 'keine Färbung',
        'it': 'nessuna colorazione',
    },
    'grid_tint_death': {
        'en': 'the two death places',
        'hr': 'dva mjesta smrti',
        'de': 'die beiden Sterbeorte',
        'it': 'i due luoghi di morte',
    },
    'grid_tint_all': {
        'en': 'every compared field',
        'hr': 'svako uspoređeno polje',
        'de': 'jedes verglichene Feld',
        'it': 'ogni campo confrontato',
    },
    'grid_legend_same': {
        'en': 'the two records read alike',
        'hr': 'dva zapisa glase jednako',
        'de': 'beide Einträge lauten gleich',
        'it': 'le due voci si leggono uguali',
    },
    'grid_legend_differ': {
        'en': 'the two records read differently',
        'hr': 'dva zapisa glase različito',
        'de': 'beide Einträge lauten verschieden',
        'it': 'le due voci si leggono diversamente',
    },
    'grid_legend_note': {
        'en': 'Compared as printed, capitals and accents ignored; the death place as the relation column reads it. A color says only whether the two texts read alike, never which one to believe.',
        'hr': 'Uspoređeno kako je otisnuto, bez obzira na velika slova i dijakritike; mjesto smrti onako kako ga čita stupac o odnosu. Boja kaže samo glase li dva teksta jednako, nikad kojem vjerovati.',
        'de': 'Verglichen wie gedruckt, ohne Groß- und Kleinschreibung und Akzente; der Sterbeort so, wie ihn die Spalte zur Beziehung liest. Eine Farbe sagt nur, ob die beiden Texte gleich lauten, nie, welchem zu glauben ist.',
        'it': 'Confrontati come stampati, ignorando maiuscole e accenti; il luogo di morte come lo legge la colonna della relazione. Un colore dice solo se i due testi si leggono uguali, mai a quale credere.',
    },
    'grid_filter_placeholder': {
        'en': 'filter',
        'hr': 'filtar',
        'de': 'Filter',
        'it': 'filtro',
    },
    'grid_filter_help': {
        'en': 'Shows rows whose cell contains this text (capitals and accents ignored). For numbers: 1900-1910, >1900, <1910. =text matches the whole cell.',
        'hr': 'Prikazuje retke čija ćelija sadrži ovaj tekst (bez obzira na velika slova i dijakritike). Za brojeve: 1900-1910, >1900, <1910. =tekst traži cijelu ćeliju.',
        'de': 'Zeigt Zeilen, deren Zelle diesen Text enthält (ohne Groß- und Kleinschreibung und Akzente). Für Zahlen: 1900-1910, >1900, <1910. =Text sucht die ganze Zelle.',
        'it': 'Mostra le righe la cui cella contiene questo testo (ignorando maiuscole e accenti). Per i numeri: 1900-1910, >1900, <1910. =testo cerca la cella intera.',
    },
    'grid_view': {
        'en': 'View:',
        'hr': 'Prikaz:',
        'de': 'Ansicht:',
        'it': 'Vista:',
    },
    'grid_view_table': {
        'en': 'Table',
        'hr': 'Tablica',
        'de': 'Tabelle',
        'it': 'Tabella',
    },
    'grid_view_compare': {
        'en': 'Compare',
        'hr': 'Usporedba',
        'de': 'Vergleich',
        'it': 'Confronto',
    },
    'grid_nothing': {
        'en': 'No row passes the current filters.',
        'hr': 'Nijedan redak ne prolazi trenutačne filtre.',
        'de': 'Keine Zeile passt zu den aktuellen Filtern.',
        'it': 'Nessuna riga supera i filtri attuali.',
    },
    'grid_shown_total': {
        'en': '{shown} of {total} shown',
        'hr': 'prikazano {shown} od {total}',
        'de': '{shown} von {total} angezeigt',
        'it': '{shown} di {total} mostrate',
    },
    # A linkage page holds the pairs the linkage formed *and* the ones it
    # declined, and a headline count adding the two together ("2,484 of
    # 73,522 shown") would sit over a table saying "of 50,301 rows".  Where a
    # page has more than one table with rows, the headline says how its total
    # divides.
    'grid_shown_split': {
        'en': '{shown} of {total} rows shown: {parts}',
        'hr': 'prikazano {shown} od {total} redaka: {parts}',
        'de': '{shown} von {total} Zeilen angezeigt: {parts}',
        'it': '{shown} righe su {total} mostrate: {parts}',
    },
    'grid_part': {
        'en': '{label} {shown} of {total}',
        'hr': '{label} {shown} od {total}',
        'de': '{label} {shown} von {total}',
        'it': '{label} {shown} su {total}',
    },
    # The headline leads with the pairs the linkage formed -- the published
    # result -- and names the other tables only as "also shown".  A total over
    # all tables would add formed pairs to declined ones, which counts nothing.
    'grid_headline_main': {
        'en': '{shown} pairs formed (of {total})',
        'hr': '{shown} oblikovanih parova (od {total})',
        'de': '{shown} gebildete Paare (von {total})',
        'it': '{shown} coppie formate (su {total})',
    },
    # At a wider tolerance the count
    # leads with the sum, and says what it sums.
    'grid_headline_sum': {
        'en': '{sum} pairs formed at ±{n} (of {total}): {published} published + {added} added at ±{n}',
        'hr': '{sum} parova nastalih uz ±{n} (od {total}): {published} objavljenih + {added} dodanih uz ±{n}',
        'de': '{sum} bei ±{n} gebildete Paare (von {total}): {published} veröffentlichte + {added} bei ±{n} hinzugekommene',
        'it': '{sum} coppie formate a ±{n} (su {total}): {published} pubblicate + {added} aggiunte a ±{n}',
    },
    'grid_year_gap': {
        'en': 'The two birth years are {n} apart; this pair forms only at a tolerance of ±{n} or wider.',
        'hr': 'Dvije godine rođenja razlikuju se za {n}; ovaj par nastaje tek uz toleranciju ±{n} ili širu.',
        'de': 'Die beiden Geburtsjahre liegen {n} auseinander; dieses Paar entsteht erst bei einer Toleranz von ±{n} oder mehr.',
        'it': "I due anni di nascita distano {n}; questa coppia si forma solo con una tolleranza di ±{n} o più ampia.",
    },
    'grid_show_declined': {
        'en': 'Also show the pairs not linked: same name and birth year, but a different father or place of birth (not matches; in no count in the paper)',
        'hr': 'Prikaži i nepovezane parove: isto ime i godina rođenja, ali drugi otac ili mjesto rođenja (nisu podudaranja; nisu ni u jednom broju u radu)',
        'de': 'Auch die nicht verknüpften Paare zeigen: gleicher Name und Geburtsjahr, aber anderer Vater oder Geburtsort (keine Treffer; in keiner Zahl des Aufsatzes)',
        'it': "Mostra anche le coppie non collegate: stesso nome e anno di nascita, ma padre o luogo di nascita diversi (non abbinamenti; in nessun conteggio dell'articolo)",
    },
    'grid_headline_also': {
        'en': 'also shown: {parts}',
        'hr': 'prikazano i: {parts}',
        'de': 'außerdem angezeigt: {parts}',
        'it': 'mostrate anche: {parts}',
    },
    'grid_part_short': {
        'en': '{shown} {label}',
        'hr': '{shown} {label}',
        'de': '{shown} {label}',
        'it': '{shown} {label}',
    },
    'grid_part_wider': {
        'en': 'pairs formed only at a wider birth-year tolerance',
        'hr': 'parova nastalih samo uz širu toleranciju godine rođenja',
        'de': 'Paare, die erst bei weiterer Geburtsjahr-Toleranz entstehen',
        'it': "coppie formate solo con una tolleranza più ampia sull'anno di nascita",
    },
    'grid_part_pairs': {
        'en': 'pairs formed',
        'hr': 'oblikovani parovi',
        'de': 'gebildete Paare',
        'it': 'coppie formate',
    },
    'grid_part_misses': {
        'en': 'pairs not linked (same name and birth year, different father or place of birth)',
        'hr': 'nepovezanih parova (isto ime i godina rođenja, drugi otac ili mjesto rođenja)',
        'de': 'nicht verknüpfte Paare (gleicher Name und Geburtsjahr, anderer Vater oder Geburtsort)',
        'it': 'coppie non collegate (stesso nome e anno di nascita, padre o luogo di nascita diversi)',
    },
    'grid_part_review': {
        'en': 'pairs held for review',
        'hr': 'parova zadržanih za pregled',
        'de': 'zur Durchsicht zurückgestellte Paare',
        'it': "coppie trattenute per l'esame",
    },
    'grid_table_column': {
        'en': 'table',
        'hr': 'tablica',
        'de': 'Tabelle',
        'it': 'tabella',
    },
    'grid_export_xlsx': {
        'en': 'Export Excel',
        'hr': 'Izvezi Excel',
        'de': 'Excel exportieren',
        'it': 'Esporta Excel',
    },
    'grid_export_note': {
        'en': 'Exports every row the filters leave, in the columns shown.',
        'hr': 'Izvozi sve retke koje filtri ostave, u prikazanim stupcima.',
        'de': 'Exportiert alle Zeilen, die die Filter übrig lassen, in den angezeigten Spalten.',
        'it': 'Esporta tutte le righe lasciate dai filtri, nelle colonne mostrate.',
    },
    'grid_side_list': {
        'en': 'Jasenovac list',
        'hr': 'Jasenovački popis',
        'de': 'Jasenovac-Liste',
        'it': 'Elenco di Jasenovac',
    },
    'grid_side_register': {
        'en': '1964 register',
        'hr': 'Popis 1964.',
        'de': 'Verzeichnis 1964',
        'it': 'Registro 1964',
    },
    'grid_about': {
        'en': 'About this table',
        'hr': 'O ovoj tablici',
        'de': 'Über diese Tabelle',
        'it': 'Informazioni sulla tabella',
    },
    'grid_tolerance': {
        'en': 'Birth-year tolerance:',
        'hr': 'Tolerancija godine rođenja:',
        'de': 'Toleranz beim Geburtsjahr:',
        'it': "Tolleranza sull'anno di nascita:",
    },
    'grid_tolerance_base': {
        'en': '±0 — every pair as published',
        'hr': '±0 — svi parovi kako su objavljeni',
        'de': '±0 — alle Paare wie veröffentlicht',
        'it': '±0 — tutte le coppie come pubblicate',
    },
    'grid_tolerance_n': {
        'en': '±{n} — every pair formed when birth years may differ by up to {n}',
        'hr': '±{n} — svi parovi koji nastaju kad se godine rođenja smiju razlikovati do {n}',
        'de': '±{n} — alle Paare, die entstehen, wenn die Geburtsjahre um bis zu {n} abweichen dürfen',
        'it': "±{n} — tutte le coppie formate quando gli anni di nascita possono differire fino a {n}",
    },
    'grid_tolerance_note': {
        'en': 'The same linkage run again with a wider birth-year window. No published pair is lost; the pairs it adds appear in a table of their own and are not in the paper\'s counts.',
        'hr': 'Isto povezivanje ponovljeno sa širim prozorom godine rođenja. Nijedan objavljeni par se ne gubi; parovi koje dodaje pojavljuju se u zasebnoj tablici i nisu u brojevima rada.',
        'de': 'Dieselbe Verknüpfung noch einmal mit einem weiteren Geburtsjahrfenster. Kein veröffentlichtes Paar geht verloren; die hinzukommenden Paare stehen in einer eigenen Tabelle und sind nicht in den Zahlen des Aufsatzes.',
        'it': "Lo stesso collegamento ripetuto con una finestra più ampia sull'anno di nascita. Nessuna coppia pubblicata si perde; le coppie aggiunte compaiono in una tabella a parte e non sono nei conteggi dell'articolo.",
    },
    'narrow_corroboration': {
        'en': 'Fields both state and agree on:',
        'hr': 'Polja koja oba navode i u kojima se slažu:',
        'de': 'Felder, die beide angeben und in denen sie übereinstimmen:',
        'it': 'Campi che entrambe indicano e su cui concordano:',
    },
    'grid_cor_any': {
        'en': 'any',
        'hr': 'bilo koja',
        'de': 'beliebig',
        'it': 'qualsiasi',
    },
    'grid_cor_n0': {
        'en': 'the name only',
        'hr': 'samo ime',
        'de': 'nur der Name',
        'it': 'solo il nome',
    },
    'grid_cor_n1': {
        'en': 'one field besides the name',
        'hr': 'jedno polje uz ime',
        'de': 'ein Feld neben dem Namen',
        'it': 'un campo oltre al nome',
    },
    'grid_cor_n2': {
        'en': 'two fields besides the name',
        'hr': 'dva polja uz ime',
        'de': 'zwei Felder neben dem Namen',
        'it': 'due campi oltre al nome',
    },
    'grid_cor_n3': {
        'en': 'three fields besides the name',
        'hr': 'tri polja uz ime',
        'de': 'drei Felder neben dem Namen',
        'it': 'tre campi oltre al nome',
    },
    'narrow_formed': {
        'en': 'How formed:',
        'hr': 'Kako je par nastao:',
        'de': 'Wie gebildet:',
        'it': 'Come formata:',
    },
    'grid_how_any': {
        'en': 'any way',
        'hr': 'na bilo koji način',
        'de': 'auf jede Weise',
        'it': 'in qualsiasi modo',
    },
    'grid_how_v': {
        'en': 'via a contested reading',
        'hr': 'preko spornog čitanja',
        'de': 'über eine umstrittene Lesart',
        'it': 'tramite una lettura contestata',
    },
    'grid_how_p': {
        'en': 'through one part of a double name',
        'hr': 'preko jednog dijela dvostrukog imena',
        'de': 'über einen Teil eines Doppelnamens',
        'it': 'tramite una parte di un nome doppio',
    },
    'grid_how_x': {
        'en': 'from the relaxed pass',
        'hr': 'iz opuštenog prolaza',
        'de': 'aus dem gelockerten Durchgang',
        'it': 'dal passaggio allentato',
    },
    'grid_how_none': {
        'en': 'none of these',
        'hr': 'ništa od toga',
        'de': 'nichts davon',
        'it': 'nessuno di questi',
    },
    'busy_exporting': {
        'en': 'Writing the file…',
        'hr': 'Zapisivanje datoteke…',
        'de': 'Datei wird geschrieben…',
        'it': 'Scrittura del file…',
    },
    'grid_home': {
        'en': 'All exports',
        'hr': 'Svi izvozi',
        'de': 'Alle Exporte',
        'it': 'Tutte le esportazioni',
    },
    'cases_heading': {
        'en': 'The cases',
        'hr': 'Slučajevi',
        'de': 'Die Fälle',
        'it': 'I casi',
    },
    'cases_none': {
        'en': 'No case is in this build.',
        'hr': 'U ovoj izradi nema slučajeva.',
        'de': 'In diesem Build gibt es keinen Fall.',
        'it': "In questa build non c'è alcun caso.",
    },
    'people_col_file': {
        'en': 'File',
        'hr': 'Datoteka',
        'de': 'Datei',
        'it': 'File',
    },
    'people_col_range': {
        'en': 'From – to',
        'hr': 'Od – do',
        'de': 'Von – bis',
        'it': 'Da – a',
    },
    'people_col_letter': {
        'en': 'Letter',
        'hr': 'Slovo',
        'de': 'Buchstabe',
        'it': 'Lettera',
    },
    'people_index_intro': {
        'en': "Each row opens one file of up to 2,000 records, and shows the first and last person in it by their name as a source printed it. The files run in the study's comparison order: the parts of a name put in alphabetical order, capitals and accents ignored, and a few letters merged (J and Y are filed under I, Z and Ž under S, Č and Ć under C, Đ under D, W under V), so a name is found where the comparison puts it. Searching by a name works whatever its spelling.",
        'hr': 'Svaki redak otvara jednu datoteku s najviše 2.000 zapisa i pokazuje prvu i zadnju osobu u njoj imenom kako ga je izvor otisnuo. Datoteke slijede poredak usporedbe u studiji: dijelovi imena poredani abecedno, bez obzira na velika slova i dijakritike, a nekoliko je slova spojeno (J i Y svrstani su pod I, Z i Ž pod S, Č i Ć pod C, Đ pod D, W pod V), pa se ime nalazi ondje gdje ga usporedba stavlja. Pretraga po imenu radi bez obzira na pravopis.',
        'de': 'Jede Zeile öffnet eine Datei mit höchstens 2.000 Einträgen und zeigt die erste und die letzte Person darin mit dem Namen, wie eine Quelle ihn druckte. Die Dateien folgen der Vergleichsreihenfolge der Studie: die Namensteile alphabetisch geordnet, ohne Groß- und Kleinschreibung und Akzente, und einige Buchstaben zusammengelegt (J und Y unter I, Z und Ž unter S, Č und Ć unter C, Đ unter D, W unter V); ein Name steht also dort, wo der Vergleich ihn einordnet. Die Suche nach einem Namen funktioniert unabhängig von der Schreibweise.',
        'it': "Ogni riga apre un file di al massimo 2.000 voci e mostra la prima e l'ultima persona che contiene, con il nome come una fonte lo ha stampato. I file seguono l'ordine di confronto dello studio: le parti del nome in ordine alfabetico, ignorando maiuscole e accenti, e alcune lettere unite (J e Y sotto I, Z e Ž sotto S, Č e Ć sotto C, Đ sotto D, W sotto V), così un nome si trova dove il confronto lo colloca. La ricerca per nome funziona qualunque sia la grafia.",
    },
    'people_index_symbols': {
        'en': 'Names beginning with a symbol or digit (usually a misread letter in the source)',
        'hr': 'Imena koja počinju znakom ili brojkom (obično pogrešno pročitano slovo u izvoru)',
        'de': 'Namen, die mit einem Zeichen oder einer Ziffer beginnen (meist ein falsch gelesener Buchstabe in der Quelle)',
        'it': 'Nomi che iniziano con un simbolo o una cifra (di solito una lettera letta male nella fonte)',
    },
    'people_index_letters': {
        'en': 'Names by letter',
        'hr': 'Imena po slovima',
        'de': 'Namen nach Buchstaben',
        'it': 'Nomi per lettera',
    },
    'people_index_jump': {
        'en': 'Jump to:',
        'hr': 'Skoči na:',
        'de': 'Springe zu:',
        'it': 'Vai a:',
    },
    'people_index_symbols_short': {
        'en': 'symbols',
        'hr': 'znakovi',
        'de': 'Zeichen',
        'it': 'simboli',
    },
    'sp_title': {
        'en': 'Two sources side by side',
        'hr': 'Dva izvora jedan uz drugi',
        'de': 'Zwei Quellen nebeneinander',
        'it': 'Due fonti a confronto',
    },
    'sp_subtitle': {
        'en': 'choose any two of the fifteen sources',
        'hr': 'odaberite bilo koja dva od petnaest izvora',
        'de': 'beliebige zwei der fünfzehn Quellen wählen',
        'it': 'scegliete due qualsiasi delle quindici fonti',
    },
    'sp_source_1': {
        'en': 'Source 1',
        'hr': 'Izvor 1',
        'de': 'Quelle 1',
        'it': 'Fonte 1',
    },
    'sp_source_2': {
        'en': 'Source 2',
        'hr': 'Izvor 2',
        'de': 'Quelle 2',
        'it': 'Fonte 2',
    },
    'sp_swap': {
        'en': 'Swap the two sources',
        'hr': 'Zamijeni izvore',
        'de': 'Quellen tauschen',
        'it': 'Scambia le fonti',
    },
    'sp_group_first': {
        'en': 'Record: source 1',
        'hr': 'Zapis: izvor 1',
        'de': 'Eintrag: Quelle 1',
        'it': 'Voce: fonte 1',
    },
    'sp_group_second': {
        'en': 'Record: source 2',
        'hr': 'Zapis: izvor 2',
        'de': 'Eintrag: Quelle 2',
        'it': 'Voce: fonte 2',
    },
    'sp_col_example': {
        'en': 'example',
        'hr': 'primjer',
        'de': 'Beispiel',
        'it': 'esempio',
    },
    'sp_col_rests': {
        'en': 'fields both state besides the name',
        'hr': 'polja uz ime koja oba navode',
        'de': 'Felder neben dem Namen, die beide angeben',
        'it': 'campi oltre al nome indicati da entrambe',
    },
    'sp_examples_label': {
        'en': 'Example pairs:',
        'hr': 'Primjeri parova:',
        'de': 'Beispielpaare:',
        'it': 'Coppie di esempio:',
    },
    'sp_examples_all': {
        'en': 'all shown examples',
        'hr': 'svi prikazani primjeri',
        'de': 'alle gezeigten Beispiele',
        'it': 'tutti gli esempi mostrati',
    },
    'sp_examples_differ': {
        'en': 'only those whose death places differ',
        'hr': 'samo oni čija se mjesta smrti razlikuju',
        'de': 'nur die mit verschiedenen Sterbeorten',
        'it': 'solo quelli con luoghi di morte diversi',
    },
    'sp_examples_same': {
        'en': 'only those whose death places do not differ',
        'hr': 'samo oni čija se mjesta smrti ne razlikuju',
        'de': 'nur die ohne verschiedene Sterbeorte',
        'it': 'solo quelli con luoghi di morte non diversi',
    },
    'sp_examples_heading': {
        'en': 'Example pairs (up to 40 per pair of sources, those whose death places differ first)',
        'hr': 'Primjeri parova (do 40 po paru izvora, najprije oni čija se mjesta smrti razlikuju)',
        'de': 'Beispielpaare (bis zu 40 je Quellenpaar, zuerst die mit verschiedenen Sterbeorten)',
        'it': 'Coppie di esempio (fino a 40 per coppia di fonti, prima quelle con luoghi di morte diversi)',
    },
    'sp_examples_none': {
        'en': 'No pair of sources has an example pair.',
        'hr': 'Nijedan par izvora nema primjer.',
        'de': 'Kein Quellenpaar hat ein Beispiel.',
        'it': 'Nessuna coppia di fonti ha un esempio.',
    },
    'sp_places_heading': {
        'en': 'Where the two disagree: the places named most often',
        'hr': 'Gdje se razlikuju: najčešće navedena mjesta',
        'de': 'Wo die beiden abweichen: die am häufigsten genannten Orte',
        'it': 'Dove le due divergono: i luoghi nominati più spesso',
    },
    'sp_places_note': {
        'en': "Over the firm pairs (agreeing on a field besides the name), tallied by the analysis's own reading: the Jasenovac sites count as one place, and a place counts once per pair whose two death places differ. The rate is of the pairs naming the place that compare a place at all.",
        'hr': 'Na čvrstim parovima (slažu se u polju uz ime), prebrojano čitanjem same analize: jasenovačka mjesta broje se kao jedno mjesto, a mjesto se broji jednom po paru čija se dva mjesta smrti razlikuju. Udio je od parova koji navode mjesto i uopće uspoređuju mjesto.',
        'de': 'Über die festen Paare (Übereinstimmung in einem Feld neben dem Namen), gezählt nach der Lesart der Analyse selbst: die Jasenovac-Orte zählen als ein Ort, und ein Ort zählt einmal je Paar mit verschiedenen Sterbeorten. Der Anteil bezieht sich auf die Paare, die den Ort nennen und überhaupt einen Ort vergleichen.',
        'it': "Sulle coppie solide (concordi su un campo oltre al nome), contate secondo la lettura dell'analisi: i siti di Jasenovac contano come un solo luogo, e un luogo conta una volta per coppia con luoghi di morte diversi. La quota è sulle coppie che nominano il luogo e confrontano un luogo.",
    },
    'sp_th_place': {
        'en': 'place',
        'hr': 'mjesto',
        'de': 'Ort',
        'it': 'luogo',
    },
    'sp_th_differ': {
        'en': 'pairs that differ',
        'hr': 'parovi koji se razlikuju',
        'de': 'abweichende Paare',
        'it': 'coppie diverse',
    },
    'sp_th_compared': {
        'en': 'pairs naming it',
        'hr': 'parovi koji ga navode',
        'de': 'Paare, die ihn nennen',
        'it': 'coppie che lo nominano',
    },
    'sp_th_rate': {
        'en': 'dispute rate',
        'hr': 'udio razlika',
        'de': 'Abweichungsanteil',
        'it': 'quota di divergenza',
    },
    'sp_th_rests': {
        'en': 'what the pairs rest on besides the name',
        'hr': 'na čemu parovi počivaju uz ime',
        'de': 'worauf die Paare neben dem Namen beruhen',
        'it': 'su cosa si basano le coppie oltre al nome',
    },
    'sp_th_pairs': {
        'en': 'pairs',
        'hr': 'parovi',
        'de': 'Paare',
        'it': 'coppie',
    },
    'sp_name_only': {
        'en': 'the name only',
        'hr': 'samo ime',
        'de': 'nur der Name',
        'it': 'solo il nome',
    },
    'sp_no_places': {
        'en': 'No firm pair of these two sources names different places of death.',
        'hr': 'Nijedan čvrsti par ovih izvora ne navodi različita mjesta smrti.',
        'de': 'Kein festes Paar dieser beiden Quellen nennt verschiedene Sterbeorte.',
        'it': 'Nessuna coppia solida di queste fonti nomina luoghi di morte diversi.',
    },
    'sp_same_source': {
        'en': 'Choose two different sources.',
        'hr': 'Odaberite dva različita izvora.',
        'de': 'Wählen Sie zwei verschiedene Quellen.',
        'it': 'Scegliete due fonti diverse.',
    },
    'sp_not_built': {
        'en': 'This pair of sources is not in this build of the page.',
        'hr': 'Ovaj par izvora nije u ovoj izradi stranice.',
        'de': 'Dieses Quellenpaar ist nicht in diesem Build der Seite.',
        'it': 'Questa coppia di fonti non è in questa build della pagina.',
    },
    'sp_card_pairs': {
        'en': 'linked pairs',
        'hr': 'povezani parovi',
        'de': 'verknüpfte Paare',
        'it': 'coppie collegate',
    },
    'sp_formed_linkage': {
        'en': 'as the configured linkage formed them',
        'hr': 'kako ih je tvorilo konfigurirano povezivanje',
        'de': 'wie die konfigurierte Verknüpfung sie bildete',
        'it': 'come le ha formate il collegamento configurato',
    },
    'sp_formed_here': {
        'en': 'formed by the analysis under its cross-reference rule; no pair file',
        'hr': 'tvorila ih je analiza po pravilu unakrsne provjere; bez datoteke parova',
        'de': 'von der Analyse nach ihrer Querverweisregel gebildet; keine Paardatei',
        'it': "formate dall'analisi con la sua regola di riscontro; nessun file di coppie",
    },
    'sp_card_firm': {
        'en': 'firm pairs',
        'hr': 'čvrsti parovi',
        'de': 'feste Paare',
        'it': 'coppie solide',
    },
    'sp_card_firm_note': {
        'en': 'agreeing on a field besides the name',
        'hr': 'slažu se u polju uz ime',
        'de': 'übereinstimmend in einem Feld neben dem Namen',
        'it': 'concordi su un campo oltre al nome',
    },
    'sp_card_places_differ': {
        'en': 'firm pairs whose death places differ',
        'hr': 'čvrsti parovi s različitim mjestom smrti',
        'de': 'feste Paare mit verschiedenen Sterbeorten',
        'it': 'coppie solide con luoghi di morte diversi',
    },
    'sp_card_fates_differ': {
        'en': 'firm pairs whose fates differ',
        'hr': 'čvrsti parovi s različitom sudbinom',
        'de': 'feste Paare mit verschiedenem Schicksal',
        'it': 'coppie solide con destini diversi',
    },
    'sp_card_all_places_differ': {
        'en': 'all pairs whose death places differ',
        'hr': 'svi parovi s različitim mjestom smrti',
        'de': 'alle Paare mit verschiedenen Sterbeorten',
        'it': 'tutte le coppie con luoghi di morte diversi',
    },
    'sp_card_of': {
        'en': 'of {n} that compare one ({pct})',
        'hr': 'od {n} koji ga uspoređuju ({pct})',
        'de': 'von {n}, die einen vergleichen ({pct})',
        'it': 'su {n} che ne confrontano uno ({pct})',
    },
    'sp_card_distinct': {
        'en': 'distinct records linked (1 / 2)',
        'hr': 'različiti povezani zapisi (1 / 2)',
        'de': 'verschiedene verknüpfte Einträge (1 / 2)',
        'it': 'voci distinte collegate (1 / 2)',
    },
    # The two numbers are put in the order of the two drop-downs (source 1,
    # then source 2), not in the linkage's own orientation, which for every
    # "X__jms" linkage would put source 2 first.
    'sp_card_distinct_note': {
        'en': 'by the configured linkage: records of source 1 / of source 2',
        'hr': 'u konfiguriranom povezivanju: zapisi izvora 1 / izvora 2',
        'de': 'in der konfigurierten Verknüpfung: Einträge aus Quelle 1 / aus Quelle 2',
        'it': 'nel collegamento configurato: voci della fonte 1 / della fonte 2',
    },
    'sp_card_via': {
        'en': 'pairs via a contested reading',
        'hr': 'parovi preko spornog čitanja',
        'de': 'Paare über eine umstrittene Lesart',
        'it': 'coppie tramite una lettura contestata',
    },
    'sp_card_via_note': {
        'en': 'of the configured linkage',
        'hr': 'u konfiguriranom povezivanju',
        'de': 'der konfigurierten Verknüpfung',
        'it': 'del collegamento configurato',
    },
    'sp_card_part': {
        'en': 'pairs through one part of a double name',
        'hr': 'parovi preko dijela dvostrukog imena',
        'de': 'Paare über einen Teil eines Doppelnamens',
        'it': 'coppie tramite una parte di un nome doppio',
    },
    'sp_link_full': {
        'en': 'Every pair of this linkage, with its filters',
        'hr': 'Svi parovi ovog povezivanja, s filtrima',
        'de': 'Alle Paare dieser Verknüpfung, mit Filtern',
        'it': 'Tutte le coppie di questo collegamento, con i filtri',
    },
    'sp_no_full_page': {
        'en': 'This pair of sources is not one of the 27 configured linkages, so there is no full page for it; this overview is all there is.',
        'hr': 'Ovaj par izvora nije jedno od 27 konfiguriranih povezivanja, pa za njega nema cijele stranice; ovaj pregled je sve.',
        'de': 'Dieses Quellenpaar ist keine der 27 konfigurierten Verknüpfungen; es gibt keine vollständige Seite, nur diese Übersicht.',
        'it': "Questa coppia di fonti non è uno dei 27 collegamenti configurati, quindi non ha una pagina completa; c'è solo questa panoramica.",
    },
    'sp_link_source': {
        'en': 'Browse {source}',
        'hr': 'Pregledaj {source}',
        'de': '{source} durchsuchen',
        'it': 'Sfoglia {source}',
    },
    'sp_link_agreement': {
        'en': 'How far the sources agree',
        'hr': 'Koliko se izvori slažu',
        'de': 'Wie weit die Quellen übereinstimmen',
        'it': 'Quanto concordano le fonti',
    },
    'busy_sorting': {
        'en': 'Sorting…',
        'hr': 'Razvrstavanje…',
        'de': 'Wird sortiert…',
        'it': 'Ordinamento…',
    },
}


# ------------------------------------------------------------- the verdicts

#: The sentence both placement verdicts are made of, one per language.  See
#: the module docstring: written once so that the two options cannot come to
#: differ in anything but the name of the source.
PLACEMENT_TEMPLATE: Dict[str, str] = {
    "en": "same person; I find {source}'s placement better supported",
    "hr": "ista osoba; smatram da je bolje potkrijepljeno mjesto koje navodi "
          "{source}",
    "de": "dieselbe Person; die Ortsangabe {source} ist meines Erachtens "
          "besser belegt",
    "it": "stessa persona; ritengo meglio documentata l'indicazione del luogo "
          "{source}",
}

#: The name of each source in whatever grammatical form its language's
#: :data:`PLACEMENT_TEMPLATE` needs -- English possessive, German genitive,
#: Italian with the fused preposition.  Kept beside the template rather than
#: derived from :data:`UI`, because the nominative form the side headings use
#: is the wrong form in two of the four languages and a page that guessed at
#: the inflection would produce a drop-down in broken Croatian and German.
PLACEMENT_SOURCE: Dict[str, Dict[str, str]] = {
    "en": {"list": "the Jasenovac list", "register": "the 1964 register"},
    "hr": {"list": "jasenovački popis", "register": "registar iz 1964."},
    "de": {"list": "der Jasenovac-Liste", "register": "des Registers von 1964"},
    "it": {"list": "dell'elenco di Jasenovac",
           "register": "del registro del 1964"},
}

#: The four verdicts that name no source, in the order
#: :data:`export.casebook.VERDICTS` puts them: index 0, 1, 4 and 5.  The two
#: that do name one are generated.
_PLAIN_VERDICTS: Dict[str, Tuple[str, str, str, str]] = {
    "en": ("not yet examined",
           "the two records are not the same person",
           "same person; the sources do not settle it",
           "cannot be examined without further archival work"),
    "hr": ("još nije razmotreno",
           "dva zapisa ne odnose se na istu osobu",
           "ista osoba; izvori to ne razrješuju",
           "ne može se razmotriti bez daljnjeg arhivskog rada"),
    "de": ("noch nicht untersucht",
           "die beiden Einträge betreffen nicht dieselbe Person",
           "dieselbe Person; die Quellen entscheiden es nicht",
           "ohne weitere Archivarbeit nicht zu untersuchen"),
    "it": ("non ancora esaminato",
           "i due record non riguardano la stessa persona",
           "stessa persona; le fonti non lo risolvono",
           "non esaminabile senza ulteriori ricerche d'archivio"),
}


#: The labeled sample's question (``crosschecks.sample``): only
#: whether the two records are one person, not which placement is better
#: supported.  Position is shared with the English, as for :func:`verdicts`.
#: "not yet examined" and the negative are the existing translations above;
#: the positive mirrors the negative's wording; "cannot be told from these two
#: records" is NEW in hr/de/it and has not yet been checked by a native reader.
IDENTITY_VERDICTS: Dict[str, Tuple[str, str, str, str]] = {
    "en": ("not yet examined",
           "the two records are the same person",
           "the two records are not the same person",
           "cannot be told from these two records"),
    "hr": ("još nije razmotreno",
           "dva zapisa odnose se na istu osobu",
           "dva zapisa ne odnose se na istu osobu",
           "iz ova dva zapisa to se ne može utvrditi"),
    "de": ("noch nicht untersucht",
           "die beiden Einträge betreffen dieselbe Person",
           "die beiden Einträge betreffen nicht dieselbe Person",
           "aus diesen beiden Einträgen nicht zu entscheiden"),
    "it": ("non ancora esaminato",
           "i due record riguardano la stessa persona",
           "i due record non riguardano la stessa persona",
           "non si può stabilire da questi due record"),
}


def verdicts(lang: str) -> Tuple[str, ...]:
    """The verdict vocabulary in ``lang``, in :data:`casebook.VERDICTS` order.

    Position is meaningful and shared with the English: the page records
    ``VERDICTS[i]`` when the reader picks option *i*, so a translation that
    reordered the options would silently record a different answer from the
    one that was chosen.
    """
    plain = _PLAIN_VERDICTS[lang]
    template = PLACEMENT_TEMPLATE[lang]
    source = PLACEMENT_SOURCE[lang]
    return (plain[0], plain[1],
            template.format(source=source["list"]),
            template.format(source=source["register"]),
            plain[2], plain[3])


# ------------------------------------------- what a document says, per language

#: :data:`export.casebook.NEUTRAL_PHRASES` in the other three languages.  The
#: ``{place}`` is an appositive after a colon in all four rather than an object
#: inside the sentence, which is not a stylistic choice: a place name inserted
#: into a Croatian or German clause would have to be declined, the names come
#: from the sources exactly as printed, and a page that declined them would be
#: altering a value read from a source in order to make its own sentence read
#: well.
NEUTRAL_PHRASES: Dict[str, Dict[str, str]] = {
    "en": dict(casebook.NEUTRAL_PHRASES),
    "hr": {
        "camp": "imenuje mjesto među jasenovačkim lokalitetima: {place}",
        "elsewhere": "imenuje drugo mjesto smrti: {place}",
        "survived": "bilježi da je osoba preživjela",
        "silent": "ne imenuje mjesto smrti",
        "list_camp": "smrt smješta na mjesto: {place}",
        "list_camp_unnamed": "smrt smješta na jasenovačke lokalitete",
        "list_camp_marked": " (popis označava da se o ovoj vrijednosti "
                            "njegovi izvori ne slažu)",
    },
    "de": {
        "camp": "nennt einen Ort unter den Stätten von Jasenovac: "
                "{place}",
        "elsewhere": "nennt einen anderen Sterbeort: {place}",
        "survived": "hält fest, dass die Person überlebt hat",
        "silent": "nennt keinen Sterbeort",
        "list_camp": "verortet den Tod an: {place}",
        "list_camp_unnamed": "verortet den Tod an den Stätten von Jasenovac",
        "list_camp_marked": " (die Liste kennzeichnet diesen Wert als einen, "
                            "über den ihre Quellen uneins sind)",
    },
    "it": {
        "camp": "indica un luogo fra i siti di Jasenovac: {place}",
        "elsewhere": "indica un altro luogo di morte: {place}",
        "survived": "registra che la persona è sopravvissuta",
        "silent": "non indica alcun luogo di morte",
        "list_camp": "colloca la morte a: {place}",
        "list_camp_unnamed": "colloca la morte nei siti di Jasenovac",
        "list_camp_marked": " (l'elenco segnala questo valore come uno su cui "
                            "le sue fonti non concordano)",
    },
}


# --------------------------------------------------- labels and field names

#: :data:`analysis.adjudicate.LABEL_TEXT` in the other three languages.  The
#: English is taken from that module rather than copied, so that a change to
#: how securely a pair is described reaches this table as a missing key -- and
#: :mod:`tests.test_i18n` fails -- instead of as a page quietly showing the old
#: wording in three languages and the new one in English.
LABEL_TEXT: Dict[str, Dict[str, str]] = {
    "en": dict(adjudicate.LABEL_TEXT),
    "hr": {
        "three_corroborating_fields":
            "podudaraju se ime oca, godina rođenja i mjesto rođenja",
        "two_corroborating_fields": "podudaraju se dva od tri podatka",
        "one_corroborating_field": "podudara se jedan od tri podatka",
        "name_only_but_the_name_is_unique":
            "samo ime; ime se u svakom popisu pojavljuje jednom",
        "name_only_and_the_name_is_shared": "samo ime; ime dijeli više osoba",
    },
    "de": {
        "three_corroborating_fields":
            "Vatersname, Geburtsjahr und Geburtsort stimmen überein",
        "two_corroborating_fields": "zwei der drei Angaben stimmen überein",
        "one_corroborating_field": "eine der drei Angaben stimmt überein",
        "name_only_but_the_name_is_unique":
            "nur der Name; der Name kommt in jeder Liste einmal vor",
        "name_only_and_the_name_is_shared":
            "nur der Name; den Namen tragen mehrere",
    },
    "it": {
        "three_corroborating_fields":
            "concordano nome del padre, anno di nascita e luogo di nascita",
        "two_corroborating_fields": "concordano due dei tre dati",
        "one_corroborating_field": "concorda uno dei tre dati",
        "name_only_but_the_name_is_unique":
            "solo il nome; il nome compare una volta in ciascun elenco",
        "name_only_and_the_name_is_shared": "solo il nome; il nome è condiviso",
    },
}

#: The names of the three fields that can corroborate a link, as both pages
#: print them in lists.  The keys are the field names the linkage itself uses;
#: the English is the same string with its underscores opened out, which is
#: what :func:`export.workbook.flatten` writes into the sheet.
FIELD_NAMES: Dict[str, Dict[str, str]] = {
    "en": {"father_name": "father name",
           "birth_year": "birth year",
           "birth_place": "birth place"},
    "hr": {"father_name": "ime oca",
           "birth_year": "godina rođenja",
           "birth_place": "mjesto rođenja"},
    "de": {"father_name": "Vatersname",
           "birth_year": "Geburtsjahr",
           "birth_place": "Geburtsort"},
    "it": {"father_name": "nome del padre",
           "birth_year": "anno di nascita",
           "birth_place": "luogo di nascita"},
}


# ------------------------------------------------------------ the columns

#: The page's column headings.  Keyed by the same key
#: :data:`export.workbook.COLUMNS` uses, so that a column added to the sheet
#: arrives here as a missing key rather than as an untranslated heading.  The
#: English is read from that table rather than repeated.
COLUMN_HEADINGS: Dict[str, Dict[str, str]] = {
    "en": {key: heading for key, heading, _floor in workbook.COLUMNS},
    "hr": {
        "number": "slučaj",
        "identification": "koliko sigurno identificirano",
        "corroborating": "što se osim imena podudara",
        "via_alternative": "povezano preko spornog čitanja",
        "list_name": "ime (jasenovački popis)",
        "list_father": "otac",
        "list_birth_year": "rođ.",
        "list_birth_place": "mjesto rođenja",
        "list_statement": "što navodi jasenovački popis",
        "list_citation": "referenca",
        "list_link": "otvori",
        "list_contested": "čitanja oko kojih se izvori popisa ne slažu",
        "list_contributing": "popisi na kojima zapis počiva",
        "list_id": "oznaka zapisa (popis)",
        "register_name": "ime (popis iz 1964.)",
        "register_father": "otac",
        "register_birth_year": "rođ.",
        "register_birth_place": "mjesto rođenja",
        "register_statement": "što navodi popis iz 1964.",
        "register_citation": "referenca",
        "register_link": "otvori",
        "register_id": "oznaka zapisa (popis iz 1964.)",
        "evidence_count": "neovisnih zapisa",
        "evidence_sources": "neovisni izvori",
        "evidence_statements": "što navode neovisni izvori",
        "evidence_citations": "reference za njih",
        "evidence_links": "gdje ih otvoriti",
        "verdict": "ocjena (za vas da ispunite)",
        "notes": "bilješke",
    },
    "de": {
        "number": "Fall",
        "identification": "wie sicher identifiziert",
        "corroborating": "was außer dem Namen übereinstimmt",
        "via_alternative": "über eine strittige Lesart verknüpft",
        "list_name": "Name (Jasenovac-Liste)",
        "list_father": "Vater",
        "list_birth_year": "geb.",
        "list_birth_place": "Geburtsort",
        "list_statement": "was die Jasenovac-Liste angibt",
        "list_citation": "Nachweis",
        "list_link": "öffnen",
        "list_contested": "Lesarten, über die die Quellen der Liste uneins "
                          "sind",
        "list_contributing": "Verzeichnisse, auf die der Eintrag sich stützt",
        "list_id": "Datensatzkennung (Liste)",
        "register_name": "Name (Register 1964)",
        "register_father": "Vater",
        "register_birth_year": "geb.",
        "register_birth_place": "Geburtsort",
        "register_statement": "was das Register von 1964 angibt",
        "register_citation": "Nachweis",
        "register_link": "öffnen",
        "register_id": "Datensatzkennung (Register)",
        "evidence_count": "unabhängige Datensätze",
        "evidence_sources": "unabhängige Quellen",
        "evidence_statements": "was die unabhängigen Quellen angeben",
        "evidence_citations": "Nachweise dafür",
        "evidence_links": "wo diese zu öffnen sind",
        "verdict": "Befund (von Ihnen einzutragen)",
        "notes": "Anmerkungen",
    },
    "it": {
        "number": "caso",
        "identification": "quanto sicura l'identificazione",
        "corroborating": "che cosa concorda oltre al nome",
        "via_alternative": "collegato tramite una lettura controversa",
        "list_name": "nome (elenco di Jasenovac)",
        "list_father": "padre",
        "list_birth_year": "nato/a",
        "list_birth_place": "luogo di nascita",
        "list_statement": "che cosa indica l'elenco di Jasenovac",
        "list_citation": "riferimento",
        "list_link": "apri",
        "list_contested": "letture su cui le fonti dell'elenco non concordano",
        "list_contributing": "compilazioni su cui la voce si fonda",
        "list_id": "identificativo (elenco)",
        "register_name": "nome (registro 1964)",
        "register_father": "padre",
        "register_birth_year": "nato/a",
        "register_birth_place": "luogo di nascita",
        "register_statement": "che cosa indica il registro del 1964",
        "register_citation": "riferimento",
        "register_link": "apri",
        "register_id": "identificativo (registro)",
        "evidence_count": "record indipendenti",
        "evidence_sources": "fonti indipendenti",
        "evidence_statements": "che cosa indicano le fonti indipendenti",
        "evidence_citations": "riferimenti relativi",
        "evidence_links": "dove aprirli",
        "verdict": "conclusione (da compilare)",
        "notes": "note",
    },
}


# ------------------------------------------------------------ the pair pages

#: The pair pages' column headings, keyed by the keys
#: :data:`export.pair_workbook.PAIR_COLUMNS` and
#: :data:`export.pair_workbook.LEFT_COLUMNS` use.  The two tables share no key,
#: so one mapping serves both; the English is read from them rather than
#: repeated, so a column added to the workbook arrives here as a missing key.
#:
#: The side headings are the bare noun only.  The page appends the source tag
#: to each -- "name (jms)" -- exactly as the workbook does, because a source
#: abbreviation is not this package's to translate.
PAIR_COLUMN_HEADINGS: Dict[str, Dict[str, str]] = {
    "en": {key: heading
           for key, heading, _width in (pair_workbook.PAIR_COLUMNS
                                        + pair_workbook.LEFT_COLUMNS)},
    "hr": {
        "number": "redak",
        "death_place_relation": "u kakvom su odnosu dva mjesta smrti",
        "corroborating": "polja koja navode oba zapisa",
        "not_weighed": "polja koja navodi samo jedan",
        "via_alternative": "povezano preko spornog čitanja",
        "method": "način povezivanja",
        "score": "rezultat",
        "relaxed": "iz ublaženog prolaza",
        "name_part": "povezano preko jednog dijela dvostrukog imena",
        "name": "ime",
        "father": "otac",
        "birth_year": "rođ.",
        "birth_place": "mjesto rođenja",
        "death_place": "mjesto smrti kako je otisnuto",
        "death_place_kind": "na jasenovačkim lokalitetima?",
        "statement": "što navodi o smrti",
        "citation": "referenca",
        "link": "otvori",
        "record_id": "oznaka zapisa",
    },
    "de": {
        "number": "Zeile",
        "death_place_relation": "in welchem Verhältnis die beiden Sterbeorte "
                                "stehen",
        "corroborating": "Felder, die beide Datensätze angeben",
        "not_weighed": "Felder, die nur einer angibt",
        "via_alternative": "über eine strittige Lesart verknüpft",
        "method": "Art der Verknüpfung",
        "score": "Bewertung",
        "relaxed": "aus dem gelockerten Durchgang",
        "name_part": "über einen Teil eines Doppelnamens verknüpft",
        "name": "Name",
        "father": "Vater",
        "birth_year": "geb.",
        "birth_place": "Geburtsort",
        "death_place": "Sterbeort wie gedruckt",
        "death_place_kind": "an den Stätten von Jasenovac?",
        "statement": "was er zum Tod angibt",
        "citation": "Nachweis",
        "link": "öffnen",
        "record_id": "Datensatzkennung",
    },
    "it": {
        "number": "riga",
        "death_place_relation": "in che rapporto stanno i due luoghi di morte",
        "corroborating": "campi indicati da entrambi i record",
        "not_weighed": "campi indicati da uno solo",
        "via_alternative": "collegato tramite una lettura controversa",
        "method": "modo del collegamento",
        "score": "punteggio",
        "relaxed": "dalla passata allentata",
        "name_part": "collegato tramite una parte di un nome doppio",
        "name": "nome",
        "father": "padre",
        "birth_year": "nato/a",
        "birth_place": "luogo di nascita",
        "death_place": "luogo di morte come stampato",
        "death_place_kind": "nei siti di Jasenovac?",
        "statement": "che cosa indica sulla morte",
        "citation": "riferimento",
        "link": "apri",
        "record_id": "identificativo",
    },
}

#: The six death-place relations, phrase and explanation, parallel to
#: :data:`export.pairbook.RELATIONS` entry for entry.  The phrase is what a
#: cell shows; the explanation is what the notice above the table gives.
#:
#: These are the hardest strings in this file to translate honestly, because
#: every one of them is deliberately a statement about two *texts* and not
#: about a person, and the mixed case deliberately says "one ... and the
#: other" rather than naming a side.  Both properties are preserved in all
#: four languages, and :mod:`tests.test_i18n` checks that no translation
#: names a source or reaches for a word meaning "contradiction".
PAIR_RELATIONS: Dict[str, Tuple[Tuple[str, str], ...]] = {
    "en": pairbook.RELATIONS,
    "hr": (
        ("oba navode jasenovačke lokalitete",
         "Oba zapisa navode mjesto među jasenovačkim lokalitetima. Ne "
         "mora biti isto: lokaliteti su bili jedan sklop i dva izvora koja "
         "navode dvije od njih nisu u neskladu."),
        ("oba navode isto mjesto izvan jasenovačkih lokaliteta",
         "Oba zapisa navode mjesto smrti izvan jasenovačkih lokaliteta, a dva su "
         "naziva spojiva prema usporedbi kojom se povezivanje služi."),
        ("navode različita mjesta izvan jasenovačkih lokaliteta",
         "Oba zapisa navode mjesto smrti izvan jasenovačkih lokaliteta, a dva "
         "naziva nisu spojiva. To je razlika između dvaju tekstova."),
        ("jedan navodi jasenovačke lokalitete, a drugi mjesto izvan njih",
         "Jedan zapis smješta smrt na jasenovačke lokalitete, a drugi navodi mjesto "
         "izvan njih. Koji je koji vidi se u dva stupca pokraj ovoga; ovaj "
         "stupac to ne ponavlja jer je odnos simetričan i čitatelj vidi obje "
         "strane."),
        ("jedan navodi mjesto, a drugi ne navodi nijedno",
         "Jedan zapis navodi mjesto smrti, a drugi nijedno. Zapis koji ne "
         "navodi nijedno nije smrt nigdje smjestio, što nije ni slaganje ni "
         "razlika."),
        ("nijedan ne navodi mjesto",
         "Nijedan zapis ne navodi mjesto smrti. Jedan ili oba i dalje mogu "
         "bilježiti preživljavanje ili način smrti; vidi dva stupca s "
         "tvrdnjama."),
    ),
    "de": (
        ("beide nennen die Stätten von Jasenovac",
         "Beide Datensätze nennen einen Ort unter den Stätten von "
         "Jasenovac. Es muss nicht derselbe sein: die Stätten waren ein "
         "Verbund, und zwei Quellen, die zwei davon nennen, "
         "widersprechen einander nicht."),
        ("beide nennen denselben Ort außerhalb der Stätten von Jasenovac",
         "Beide Datensätze nennen einen Sterbeort außerhalb der "
         "Stätten von Jasenovac, und die beiden Namen sind nach dem Vergleich, den die "
         "Verknüpfung verwendet, vereinbar."),
        ("sie nennen verschiedene Orte außerhalb der Stätten von Jasenovac",
         "Beide Datensätze nennen einen Sterbeort außerhalb der "
         "Stätten von Jasenovac, und die beiden Namen sind nicht vereinbar. Das ist "
         "ein Unterschied zwischen zwei Texten."),
        ("einer nennt die Stätten von Jasenovac und der andere einen Ort außerhalb",
         "Ein Datensatz verortet den Tod an den Stätten von Jasenovac, der andere nennt "
         "einen Ort außerhalb. Welcher welcher ist, steht in den beiden "
         "Spalten daneben; diese Spalte wiederholt es nicht, weil das "
         "Verhältnis symmetrisch ist und der Leser beide Seiten sieht."),
        ("einer nennt einen Ort und der andere keinen",
         "Ein Datensatz nennt einen Sterbeort, der andere keinen. Ein "
         "Datensatz ohne Ortsangabe hat den Tod nirgends verortet, was weder "
         "Übereinstimmung noch Unterschied ist."),
        ("keiner nennt einen Ort",
         "Kein Datensatz nennt einen Sterbeort. Einer oder beide können "
         "dennoch ein Überleben oder eine Todesart verzeichnen; siehe die "
         "beiden Aussagespalten."),
    ),
    "it": (
        ("entrambi indicano i siti di Jasenovac",
         "Entrambi i record indicano un luogo fra i siti di "
         "Jasenovac. Non deve essere lo stesso: i siti erano un unico "
         "complesso e due fonti che ne indicano due non sono in "
         "disaccordo."),
        ("entrambi indicano lo stesso luogo fuori dai siti di Jasenovac",
         "Entrambi i record indicano un luogo di morte fuori dai siti di "
         "Jasenovac, e i due nomi sono compatibili secondo il confronto che il "
         "collegamento adopera."),
        ("indicano luoghi diversi fuori dai siti di Jasenovac",
         "Entrambi i record indicano un luogo di morte fuori dai siti di "
         "Jasenovac e i due nomi non sono compatibili. È una differenza fra due "
         "testi."),
        ("uno indica i siti di Jasenovac e l'altro un luogo fuori da essi",
         "Un record colloca la morte nei siti di Jasenovac e l'altro "
         "indica un luogo fuori da essi. Quale sia quale si vede nelle due "
         "colonne accanto a questa; questa colonna non lo ripete, perché il "
         "rapporto è simmetrico e il lettore vede entrambi i lati."),
        ("uno indica un luogo e l'altro no",
         "Un record indica un luogo di morte e l'altro nessuno. Un record che "
         "non ne indica nessuno non ha collocato la morte da nessuna parte, "
         "il che non è né accordo né differenza."),
        ("nessuno dei due indica un luogo",
         "Nessuno dei due record indica un luogo di morte. Uno o entrambi "
         "possono comunque registrare una sopravvivenza o un modo di morte; "
         "si vedano le due colonne delle affermazioni."),
    ),
}

#: The three answers the "at the Jasenovac sites?" column gives, keyed by
#: :func:`linkkit.campplace.classify_place`'s own tokens.  The English is
#: :data:`export.pair_workbook.PLACE_KIND_TEXT` itself, so the sheet and the
#: page cannot drift apart.
PLACE_KIND: Dict[str, Dict[str, str]] = {
    "en": pair_workbook.PLACE_KIND_TEXT,
    "hr": {"camp": "da", "elsewhere": "ne",
           "none": "mjesto nije navedeno"},
    "de": {"camp": "ja", "elsewhere": "nein",
           "none": "kein Ort genannt"},
    "it": {"camp": "sì", "elsewhere": "no",
           "none": "nessun luogo indicato"},
}

#: The thousands separator each language groups a count with.  Three of the
#: four write 65530 as "65.530", and a page that showed a German reader
#: "65,530" would be showing them something that reads as a decimal.  Only the
#: separator differs between them, so one character each is the whole table.
GROUPING: Dict[str, str] = {"en": ",", "hr": ".", "de": ".", "it": "."}

#: The two sections of a pair page's notice that name the linkage and its two
#: sources, in the three languages :func:`export.pair_workbook.terms_for`
#: writes the English of.  Paragraph for paragraph and medium for medium: the
#: keys are named after the paragraphs of that function, and a paragraph added
#: there without one here is a test failure rather than a page that is in
#: English in the middle of a Croatian notice.
#:
#: The templates take ``{name}``, ``{left}``, ``{right}``, ``{links}`` and
#: ``{misses}``; the two counts arrive already grouped by :func:`group`.
PAIR_TERMS: Dict[str, Dict[str, str]] = {
    "hr": {
        "what_it_is_1":
            "Po jedan redak za svaki par zapisa koji je povezivanje {name} "
            "oblikovalo između izvora {left} i {right}: njih {links}. Svaki "
            "redak donosi oba zapisa jedan uz drugi, ono što svaki navodi o "
            "smrti, referencu za svaki i adresu koja ga otvara.",
        "what_it_is_2_sheet":
            "Drugi list donosi {misses} parova koje povezivanje NIJE "
            "oblikovalo, među zapisima koji dijele uspoređeno ime i godinu "
            "rođenja. Ovdje su zato što se datoteka koja pokazuje samo ono "
            "što se podudarilo ne može upotrijebiti za provjeru povezivanja, "
            "a upravo je to svrha njegova objavljivanja. Redak na tom listu "
            "nije propušteno podudaranje; to je par koji je pravilo odbilo, a "
            "u ovoj su građi dvije osobe s istim imenom mnogo češće nego "
            "jedna.",
        "what_it_is_2_page":
            "Druga tablica niže donosi {misses} parova koje povezivanje NIJE "
            "oblikovalo, među zapisima koji dijele uspoređeno ime i godinu "
            "rođenja. Ovdje su zato što se datoteka koja pokazuje samo ono "
            "što se podudarilo ne može upotrijebiti za provjeru povezivanja, "
            "a upravo je to svrha njegova objavljivanja. Redak u toj tablici "
            "nije propušteno podudaranje; to je par koji je pravilo odbilo, a "
            "u ovoj su građi dvije osobe s istim imenom mnogo češće nego "
            "jedna.",
        "what_it_is_3":
            "Dva su izvora prikazana redoslijedom kojim ih povezivanje "
            "imenuje i s istovjetnim stupcima. Nijedna strana nije referentna "
            "niti je ona koja se provjerava.",
        "what_it_is_4_page":
            "Svaka je adresa na ovoj stranici poveznica, uključujući stranice "
            "pojedinih osoba kod izvora koji ih objavljuju. Radna knjiga uz "
            "ovu stranicu to ne može uvijek ponuditi: list može držati 65.530 "
            "poveznica, a najveća povezivanja imaju više parova nego što "
            "to dopušta, pa su njihove adrese ondje ispisane kao obični tekst.",
        "what_it_is_4_plain":
            "Adrese na listu s parovima obični su tekst, a ne poveznice na "
            "koje se može kliknuti. List može držati 65.530 poveznica, a ovo "
            "povezivanje ima više parova nego što to dopušta; nijedna adresa "
            "nije izostavljena ni skraćena. HTML stranica napisana uz ovu "
            "datoteku nema takvo ograničenje i svaka je adresa na njoj "
            "poveznica.",
        "how_to_use_1_sheet":
            "Pročitajte oba zapisa. Slijedite obje reference. Zatim upišite "
            "što ste ustanovili u stupac ocjene, a zašto u bilješke pokraj "
            "njega.",
        "how_to_use_1_page":
            "Pročitajte oba zapisa. Slijedite obje reference. Ova stranica ne "
            "bilježi ništa što zaključite: da to zapišete, poslužite se "
            "stupcem ocjene u radnoj knjizi napisanoj uz nju.",
        "how_to_use_2_sheet":
            "Stupac ocjene u generiranoj je datoteci prazan i ovaj ga softver "
            "nikada ne ispunjava. Ponuđene formulacije opisuju što je "
            "čitatelj zaključio iz izvora; nijedna od njih nije ocjena "
            "dodijeljena jednom od izvora.",
        "how_to_use_2_page":
            "Ova stranica ne nudi stupac ocjene. Mogao bi biti samo okvir "
            "koji zaboravlja što je u nj upisano čim se datoteka zatvori, a "
            "stranica koja poziva na prosudbu koju ne može sačuvati gora je "
            "od one koja za nju otvoreno ne pita.",
        "how_to_use_3":
            "'Polja koja navode oba zapisa' kažu što se osim imena moralo "
            "podudarati da bi dva zapisa uopće bila povezana. Paru čije je "
            "jedino podudaranje ime ne treba vjerovati, pa je uključen i "
            "označen, a ne prešutno izostavljen. 'Polja koja navodi samo "
            "jedan' kažu što usporedba nije mogla odvagnuti, a to nije isto "
            "što i ono što je odvagnula i našla različitim.",
        "how_to_use_4":
            "Stupac o mjestu smrti kaže u kakvom su odnosu dva otisnuta "
            "mjesta, jednim od šest izraza određenih niže. To je tvrdnja o "
            "dvama tekstovima. Ne kaže da je ijedno od tih mjesta ono gdje je "
            "osoba umrla i nijedan izraz u njemu ne imenuje stranu u koju "
            "treba sumnjati.",
        "relations_heading": "Šest odnosa među mjestima smrti",
    },
    "de": {
        "what_it_is_1":
            "Eine Zeile für jedes Datensatzpaar, das die Verknüpfung {name} "
            "zwischen {left} und {right} gebildet hat: {links} an der Zahl. "
            "Jede Zeile zeigt beide Datensätze nebeneinander, was jeder zum "
            "Tod angibt, den Nachweis für jeden und eine Adresse, die ihn "
            "öffnet.",
        "what_it_is_2_sheet":
            "Ein zweites Blatt gibt {misses} Paare, die die Verknüpfung NICHT "
            "gebildet hat, unter Datensätzen mit gleichem verglichenem Namen "
            "und Geburtsjahr. Sie stehen hier, weil eine Datei, die nur das "
            "Übereinstimmende zeigt, sich nicht zur Prüfung der Verknüpfung "
            "verwenden lässt -- und genau dazu wird sie veröffentlicht. Eine "
            "Zeile auf jenem Blatt ist keine verpasste Übereinstimmung; sie "
            "ist ein Paar, das die Regel abgelehnt hat, und in diesem "
            "Material sind zwei Personen gleichen Namens weit häufiger als "
            "eine.",
        "what_it_is_2_page":
            "Eine zweite Tabelle weiter unten gibt {misses} Paare, die die "
            "Verknüpfung NICHT gebildet hat, unter Datensätzen mit gleichem "
            "verglichenem Namen und Geburtsjahr. Sie stehen hier, weil eine "
            "Datei, die nur das Übereinstimmende zeigt, sich nicht zur "
            "Prüfung der Verknüpfung verwenden lässt -- und genau dazu wird "
            "sie veröffentlicht. Eine Zeile in jener Tabelle ist keine "
            "verpasste Übereinstimmung; sie ist ein Paar, das die Regel "
            "abgelehnt hat, und in diesem Material sind zwei Personen "
            "gleichen Namens weit häufiger als eine.",
        "what_it_is_3":
            "Die beiden Quellen stehen in der Reihenfolge, in der die "
            "Verknüpfung sie nennt, und mit identischen Spalten. Keine Seite "
            "ist die Referenz und keine ist die geprüfte.",
        "what_it_is_4_page":
            "Jede Adresse auf dieser Seite ist ein Link, auch die "
            "Personenseiten der Quellen, die solche veröffentlichen. Die "
            "Arbeitsmappe neben dieser Seite kann das nicht immer bieten: ein "
            "Arbeitsblatt fasst 65.530 Hyperlinks, und die grössten "
            "Verknüpfungen haben mehr Paare, als das zulässt, sodass ihre "
            "Adressen dort als einfacher Text stehen.",
        "what_it_is_4_plain":
            "Die Adressen auf dem Paarblatt sind einfacher Text und keine "
            "anklickbaren Links. Ein Arbeitsblatt fasst 65.530 Hyperlinks, "
            "und diese Verknüpfung hat mehr Paare, als das zulässt; keine "
            "Adresse wurde weggelassen oder gekürzt. Die HTML-Seite neben "
            "dieser Datei kennt diese Grenze nicht, und jede Adresse auf ihr "
            "ist ein Link.",
        "how_to_use_1_sheet":
            "Lesen Sie beide Datensätze. Gehen Sie beiden Nachweisen nach. "
            "Tragen Sie dann als Befund ein, was Sie gefunden haben, und "
            "daneben in den Anmerkungen, warum.",
        "how_to_use_1_page":
            "Lesen Sie beide Datensätze. Gehen Sie beiden Nachweisen nach. "
            "Diese Seite hält nichts fest, was Sie schliessen: um es "
            "aufzuschreiben, benutzen Sie die Befundspalte der Arbeitsmappe "
            "daneben.",
        "how_to_use_2_sheet":
            "Der Befund ist in der erzeugten Datei leer, und diese Software "
            "trägt dort niemals etwas ein. Die angebotenen Formulierungen "
            "beschreiben, was ein Leser aus den Quellen geschlossen hat; "
            "keine davon ist eine Note für eine der Quellen.",
        "how_to_use_2_page":
            "Diese Seite bietet keine Befundspalte. Sie könnte nur ein Feld "
            "sein, das beim Schliessen der Datei vergisst, was hineingeschrieben "
            "wurde, und eine Seite, die zu einem Urteil auffordert, das sie "
            "nicht bewahren kann, ist schlechter als eine, die offen nicht "
            "danach fragt.",
        "how_to_use_3":
            "'Felder, die beide Datensätze angeben' nennt, was außer dem "
            "Namen übereinstimmen musste, damit die beiden überhaupt "
            "verknüpft wurden. Einem Paar, dessen einzige Übereinstimmung der "
            "Name ist, ist zu misstrauen, und es ist aufgenommen und "
            "gekennzeichnet statt stillschweigend weggelassen. 'Felder, die "
            "nur einer angibt' nennt, was der Abgleich nicht gewichten "
            "konnte, was etwas anderes ist als das, was er gewichtet und als "
            "abweichend befunden hat.",
        "how_to_use_4":
            "Die Sterbeortspalte sagt, in welchem Verhältnis die beiden "
            "gedruckten Orte zueinander stehen, in einer von sechs unten "
            "bestimmten Formulierungen. Es ist eine Aussage über zwei Texte. "
            "Sie sagt nicht, dass einer der Orte der Sterbeort war, und keine "
            "der Formulierungen nennt eine Seite als die zu bezweifelnde.",
        "relations_heading": "Die sechs Verhältnisse der Sterbeorte",
    },
    "it": {
        "what_it_is_1":
            "Una riga per ogni coppia di record che il collegamento {name} ha "
            "formato fra {left} e {right}: {links} in tutto. Ogni riga "
            "riporta i due record affiancati, che cosa ciascuno indica sulla "
            "morte, il riferimento per ciascuno e un indirizzo che lo apre.",
        "what_it_is_2_sheet":
            "Un secondo foglio riporta {misses} coppie che il collegamento "
            "NON ha formato, fra record che condividono il nome confrontato e "
            "l'anno di nascita. Sono qui perché un file che mostri soltanto "
            "ciò che ha combaciato non può servire a verificare il "
            "collegamento, che è lo scopo per cui viene pubblicato. Una riga "
            "di quel foglio non è una corrispondenza mancata; è una coppia "
            "che la regola ha rifiutato, e in questo materiale due persone "
            "con lo stesso nome sono assai più frequenti di una sola.",
        "what_it_is_2_page":
            "Una seconda tabella più sotto riporta {misses} coppie che il "
            "collegamento NON ha formato, fra record che condividono il nome "
            "confrontato e l'anno di nascita. Sono qui perché un file che "
            "mostri soltanto ciò che ha combaciato non può servire a "
            "verificare il collegamento, che è lo scopo per cui viene "
            "pubblicato. Una riga di quella tabella non è una corrispondenza "
            "mancata; è una coppia che la regola ha rifiutato, e in questo "
            "materiale due persone con lo stesso nome sono assai più "
            "frequenti di una sola.",
        "what_it_is_3":
            "Le due fonti sono mostrate nell'ordine in cui il collegamento le "
            "nomina e con colonne identiche. Nessuno dei due lati è il "
            "riferimento e nessuno è quello sottoposto a verifica.",
        "what_it_is_4_page":
            "Ogni indirizzo di questa pagina è un collegamento, comprese le "
            "pagine delle singole persone presso le fonti che le pubblicano. "
            "La cartella di lavoro accanto a questa pagina non può sempre "
            "offrirlo: un foglio può contenere 65.530 collegamenti "
            "ipertestuali, e i collegamenti più grandi hanno più coppie "
            "di quante ne consenta, sicché lì i loro indirizzi sono scritti "
            "come testo semplice.",
        "what_it_is_4_plain":
            "Gli indirizzi del foglio delle coppie sono testo semplice e non "
            "collegamenti su cui si possa fare clic. Un foglio può contenere "
            "65.530 collegamenti ipertestuali e questo collegamento ha più "
            "coppie di quante ne consenta; nessun indirizzo è stato tolto o "
            "abbreviato. La pagina HTML scritta accanto a questo file non ha "
            "tale limite e ogni indirizzo su di essa è un collegamento.",
        "how_to_use_1_sheet":
            "Si leggano i due record. Si seguano entrambi i riferimenti. Poi "
            "si annoti come conclusione ciò che si è trovato, e nelle note "
            "accanto il perché.",
        "how_to_use_1_page":
            "Si leggano i due record. Si seguano entrambi i riferimenti. "
            "Questa pagina non registra nulla di ciò che si conclude: per "
            "metterlo per iscritto si usi la colonna della conclusione nella "
            "cartella di lavoro scritta accanto ad essa.",
        "how_to_use_2_sheet":
            "La conclusione è vuota nel file così come generato e questo "
            "software non la compila mai. Le formulazioni offerte descrivono "
            "ciò che un lettore ha concluso dalle fonti; nessuna di esse è un "
            "voto assegnato a una delle fonti.",
        "how_to_use_2_page":
            "Questa pagina non offre alcuna colonna della conclusione. "
            "Potrebbe essere soltanto una casella che dimentica ciò che vi è "
            "stato scritto appena il file viene chiuso, e una pagina che "
            "invita a un giudizio che non può conservare è peggiore di una "
            "che apertamente non lo chiede.",
        "how_to_use_3":
            "'Campi indicati da entrambi i record' dice che cosa, oltre al "
            "nome, doveva concordare perché i due fossero collegati. Una "
            "coppia il cui unico accordo è il nome è da mettere in dubbio, ed "
            "è inclusa e segnalata anziché tolta in silenzio. 'Campi indicati "
            "da uno solo' dice che cosa il confronto non ha potuto pesare, il "
            "che è altra cosa da ciò che ha pesato trovandolo difforme.",
        "how_to_use_4":
            "La colonna del luogo di morte dice in che rapporto stanno fra "
            "loro i due luoghi stampati, con una di sei formule definite più "
            "sotto. È un'affermazione su due testi. Non dice che uno dei due "
            "luoghi sia quello in cui la persona è morta, e nessuna formula "
            "vi nomina un lato come quello da mettere in dubbio.",
        "relations_heading": "I sei rapporti fra i luoghi di morte",
    },
}


# ------------------------------------------------------- the person browser

#: The person browser's own four column headings.  Its other ten are a single
#: record's fields and are :data:`PAIR_COLUMN_HEADINGS`' own, read from there
#: rather than repeated: the browser shows one record where a pair page shows
#: two, and a browser that named a record's birth place differently from the
#: page beside it would be two vocabularies for one thing.
PERSON_COLUMN_HEADINGS: Dict[str, Dict[str, str]] = {
    "en": {
        "person": "person",
        "named_by": "named by",
        "under_this_name": "what else the study holds under this name",
        "source": "source",
    },
    "hr": {
        "person": "osoba",
        "named_by": "imenuju",
        "under_this_name": "što još istraživanje drži pod ovim imenom",
        "source": "izvor",
    },
    "de": {
        "person": "Person",
        "named_by": "genannt von",
        "under_this_name": "was die Studie sonst unter diesem Namen hält",
        "source": "Quelle",
    },
    "it": {
        "person": "persona",
        "named_by": "nominata da",
        "under_this_name": "che altro contiene lo studio sotto questo nome",
        "source": "fonte",
    },
}

#: The three sections of a browser page's notice that are the browser's own,
#: in the three languages :func:`export.personbook.terms_for` writes the
#: English of.  Keyed by the paragraph they stand for, exactly as
#: :data:`PAIR_TERMS` is, and checked against it the same way.
#:
#: The templates take ``{here}``, ``{alone_here}``, ``{total}`` and
#: ``{alone_total}``; every count arrives already grouped by :func:`group`.
PERSON_TERMS: Dict[str, Dict[str, str]] = {
    "hr": {
        "what_it_is_1":
            "Po jedan redak za svaki zapis koji ovo istraživanje drži o svakoj "
            "od {here} osoba na ovoj stranici. Osoba je uspoređeno ime i "
            "navedena godina rođenja, a svaki izvor koji ju imenuje ima svoj "
            "redak, istim redoslijedom na svakoj stranici ovog preglednika.",
        "what_it_is_2":
            "Uspoređeno ime normalizirani je oblik: to je ono što je "
            "povezivanje usporedilo, a ne ono što je ijedan izvor otisnuo. "
            "Ono što je pojedini izvor otisnuo stoji u njegovu vlastitom "
            "retku.",
        "what_it_is_3":
            "Zapis koji ne navodi godinu rođenja ne može se svrstati pod "
            "osobu i ovdje nema retka. Posljednji ih stupac broji, da budu "
            "vidljivi umjesto prešutno odsutni.",
        "identity_1":
            "Adresa osobe najmanja je oznaka zapisa među zapisima koji ju "
            "imenuju i stoji u prvom stupcu. Oznake zapisa pripadaju samim "
            "izvorima i ne mijenjaju se od izgradnje do izgradnje, što broj "
            "koji bi dodijelio ovaj softver ne bi mogao jamčiti.",
        "identity_2":
            "U kojoj se datoteci osoba nalazi ovisi o tome koliko je njezino "
            "ime učestalo, a sljedeća izgradnja može datoteku razdijeliti ili "
            "spojiti. Osobu potražite pretraživanjem ili po adresi, a naziv "
            "datoteke nemojte zapisivati.",
        "identity_3":
            "Osobe se ne spajaju preko svojih poveznica. Slijeđenje poveznice "
            "za poveznicom spaja ljude koji nisu jedna osoba -- jedan je "
            "takav lanac okupio 136 različitih muškaraca imenom Milan Popović "
            "-- pa ih ovaj preglednik ne slijedi nijednu, a dvije osobe na "
            "istoj stranici ne dijele ništa osim početnih slova imena.",
        "how_to_use_1":
            "Čitajte retke jedne osobe zajedno. Ondje gdje dva izvora navode "
            "različito, prikazane su obje tvrdnje, istim redoslijedom kao i "
            "posvuda drugdje, i nijedna nije označena kao ona u koju treba "
            "sumnjati. Ovo istraživanje nijedan izvor ne drži referentnim.",
        "how_to_use_2":
            "Ova stranica ne bilježi ništa što zaključite: da to zapišete, "
            "poslužite se stupcem ocjene u radnim knjigama napisanima uz nju.",
        "how_to_use_3":
            "Da osobu imenuje samo jedan izvor ovdje je uobičajen slučaj: "
            "{alone_total} od {total} osoba u istraživanju, a {alone_here} od "
            "{here} na ovoj stranici. Posljednji stupac kaže što još "
            "istraživanje drži pod tim imenom, a to je sve što se može znati "
            "o tome zašto ju ništa drugo ne imenuje.",
        "identity_heading": "Kako se osoba ovdje određuje",
    },
    "de": {
        "what_it_is_1":
            "Eine Zeile für jeden Datensatz, den diese Studie zu jeder der "
            "{here} Personen auf dieser Seite hält. Eine Person ist ein "
            "verglichener Name und ein angegebenes Geburtsjahr; jede Quelle, "
            "die sie nennt, hat eine Zeile, in derselben Reihenfolge auf "
            "jeder Seite dieses Verzeichnisses.",
        "what_it_is_2":
            "Der verglichene Name ist eine normalisierte Form: er ist das, "
            "was die Verknüpfung verglichen hat, und nicht das, was eine "
            "Quelle gedruckt hat. Was die einzelne Quelle gedruckt hat, steht "
            "in ihrer eigenen Zeile.",
        "what_it_is_3":
            "Ein Datensatz ohne angegebenes Geburtsjahr lässt sich keiner "
            "Person zuordnen und hat hier keine Zeile. Die letzte Spalte "
            "zählt sie, damit sie sichtbar sind und nicht stillschweigend "
            "fehlen.",
        "identity_1":
            "Die Adresse einer Person ist die kleinste Datensatzkennung unter "
            "den Datensätzen, die sie nennen; sie steht in der ersten Spalte. "
            "Datensatzkennungen gehören den Quellen selbst und ändern sich "
            "von Durchlauf zu Durchlauf nicht -- eine von dieser Software "
            "vergebene Nummer täte es.",
        "identity_2":
            "In welcher Datei eine Person steht, hängt davon ab, wie häufig "
            "ihr Name ist, und der nächste Durchlauf kann eine Datei teilen "
            "oder zusammenlegen. Suchen Sie eine Person über das Suchfeld "
            "oder über ihre Adresse und notieren Sie nicht den Dateinamen.",
        "identity_3":
            "Personen werden nicht über ihre Verknüpfungen zusammengeführt. "
            "Verknüpfung um Verknüpfung zu folgen führt Menschen zusammen, "
            "die nicht eine Person sind -- eine solche Kette versammelte 136 "
            "verschiedene Männer namens Milan Popović --, deshalb folgt "
            "dieses Verzeichnis keiner von ihnen, und zwei Personen auf einer "
            "Seite teilen nichts als den Namensanfang.",
        "how_to_use_1":
            "Lesen Sie die Zeilen einer Person zusammen. Wo zwei Quellen "
            "Verschiedenes angeben, stehen beide Aussagen da, in derselben "
            "Reihenfolge wie überall sonst, und keine ist als die "
            "zweifelhafte gekennzeichnet. Diese Studie hält keine ihrer "
            "Quellen für die maßgebliche.",
        "how_to_use_2":
            "Diese Seite hält nichts fest, was Sie schliessen: um das "
            "aufzuschreiben, nutzen Sie die Urteilsspalte der Arbeitsmappen, "
            "die daneben geschrieben werden.",
        "how_to_use_3":
            "Von nur einer Quelle genannt zu werden ist hier der Regelfall: "
            "{alone_total} der {total} Personen der Studie und {alone_here} "
            "der {here} auf dieser Seite. Die letzte Spalte sagt, was die "
            "Studie sonst unter diesem Namen hält, und das ist alles, was "
            "sich darüber wissen lässt, warum sie sonst niemand nennt.",
        "identity_heading": "Wie eine Person hier bestimmt wird",
    },
    "it": {
        "what_it_is_1":
            "Una riga per ogni record che questo studio conserva su ciascuna "
            "delle {here} persone di questa pagina. Una persona è un nome "
            "confrontato e un anno di nascita indicato; ogni fonte che la "
            "nomina ha una riga, nello stesso ordine in ogni pagina di questo "
            "repertorio.",
        "what_it_is_2":
            "Il nome confrontato è una forma normalizzata: è ciò che il "
            "collegamento ha confrontato, non ciò che una fonte ha stampato. "
            "Ciò che ciascuna fonte ha stampato sta nella riga di quella "
            "fonte.",
        "what_it_is_3":
            "Un record che non indica l'anno di nascita non può essere "
            "collocato sotto una persona e qui non ha riga. L'ultima colonna "
            "li conta, perché siano visibili anziché tacitamente assenti.",
        "identity_1":
            "L'indirizzo di una persona è il più piccolo identificativo fra i "
            "record che la nominano, riportato nella prima colonna. Gli "
            "identificativi appartengono alle fonti stesse e non cambiano da "
            "una elaborazione all'altra, mentre un numero assegnato da questo "
            "software cambierebbe.",
        "identity_2":
            "In quale file si trovi una persona dipende da quanto è affollato "
            "il suo nome, e la prossima elaborazione può dividere o unire un "
            "file. Cercate una persona con la casella di ricerca o per "
            "indirizzo, e non annotate il nome del file.",
        "identity_3":
            "Le persone non vengono unite attraverso i loro collegamenti. "
            "Seguire un collegamento dopo l'altro unisce persone che non sono "
            "una sola -- una catena simile ha radunato 136 uomini diversi di "
            "nome Milan Popović -- perciò questo repertorio non ne segue "
            "nessuno, e due persone nella stessa pagina non condividono altro "
            "che l'inizio del nome.",
        "how_to_use_1":
            "Leggete insieme le righe di una persona. Dove due fonti indicano "
            "cose diverse sono mostrate entrambe le affermazioni, nello "
            "stesso ordine di ogni altra pagina, e nessuna è segnalata come "
            "quella da mettere in dubbio. Questo studio non considera nessuna "
            "fonte come quella di riferimento.",
        "how_to_use_2":
            "Questa pagina non registra nulla di ciò che concludete: per "
            "annotarlo, usate la colonna del giudizio delle cartelle di "
            "lavoro scritte accanto.",
        "how_to_use_3":
            "Essere nominati da una sola fonte è qui il caso ordinario: "
            "{alone_total} delle {total} persone dello studio e {alone_here} "
            "delle {here} di questa pagina. L'ultima colonna dice che altro "
            "lo studio conserva sotto quel nome, ed è quanto si può sapere "
            "sul perché nient'altro le nomini.",
        "identity_heading": "Come qui si determina una persona",
    },
}


# --------------------------------------------------------------- the terms

#: :data:`export.casebook.TERMS` in the other three languages, section for
#: section and paragraph for paragraph.  This is the part of both pages that
#: most needs translating: it is the notice that says the file is not a
#: correction to a victim list, that some of the people named in it may be
#: alive, and what the reader may and may not do with it.  A notice like that
#: delivered only in English is a notice delivered to the wrong half of the
#: people it concerns.
#:
#: The structure is checked against the English rather than trusted:
#: :mod:`tests.test_i18n` requires the same number of sections and the same
#: number of paragraphs in each, so a section dropped in translation is a test
#: failure and not a quietly shorter notice.
TERMS: Dict[str, Tuple[Tuple[str, Tuple[str, ...]], ...]] = {
    "en": casebook.TERMS,
    "hr": (
        ("Što je ova datoteka", (
            "Po jedan zapis za svaku osobu koju dva popisa opisuju "
            "različito: popis pojedinačnih žrtava Spomen-područja Jasenovac "
            "smješta smrt na jasenovačke lokalitete, a jugoslavenski popis "
            "žrtava rata iz 1964. imenuje drugo mjesto ili bilježi da je "
            "osoba preživjela.",
            "Svaki zapis donosi obje tvrdnje, referencu za svaku, te ono što "
            "o istoj osobi kaže neovisni izvor -- ratni dokument, "
            "internacijski spis, upis smrti, leksikonski članak, matica "
            "vjerske zajednice -- zajedno s njegovom referencom.",
        )),
        ("Što ova datoteka ne tvrdi", (
            "Ne tvrdi da je ijedan od dvaju popisa u krivu. Ne tvrdi da se "
            "smrt nije dogodila, da osoba nije bila u logoru, niti da je "
            "ijedna brojka o broju žrtava previsoka ili preniska. Ništa od "
            "toga ne slijedi iz toga što se dva dokumenta razlikuju, i ništa "
            "u postupku koji je stvorio ovu datoteku to ne izračunava.",
            "Razlika između dvaju zapisa sama je za sebe svjedočanstvo o tome "
            "kako su zapisi nastali. Svjedočanstvom o osobi postaje tek "
            "nakon što netko pročita izvore navedene uz nju.",
        )),
        ("Kako se njome služiti", (
            "Pročitajte obje tvrdnje. Slijedite obje reference. Pročitajte "
            "neovisni izvor koji slučaj imenuje, ako ga imenuje. Zatim "
            "zabilježite što ste našli kao ocjenu, a zašto u bilješku uz nju.",
            "U datoteci kakva se stvara ocjena je prazna i ništa je u ovom "
            "programu nikada ne popunjava. Ponuđene formulacije opisuju što "
            "je čitatelj zaključio iz izvora; nijedna od njih nije ocjena "
            "dodijeljena jednom od popisa.",
            "'Koliko sigurno identificirano' kaže koliko se toga, osim "
            "imena, moralo podudarati da bi dva zapisa uopće bila povezana. "
            "Slučajevima označenima 'samo ime' treba najmanje vjerovati: u "
            "popisu od 657.101 osobe zajedničko južnoslavensko ime češće je "
            "podudarnost nego osoba. Uključeni su i označeni, a ne prešutno "
            "izostavljeni.",
            "Ono što kažu vlastiti izvori jasenovačkog popisa jest polje "
            "'Izvor:' tog popisa, razdvojeno na dvoje. Popis navodi popise "
            "iz kojih je crpio kraticama, a gdje se oni razlikuju od njegova "
            "glavnog zapisa, njihova čitanja ispisuje iza zvjezdice; ta se "
            "čitanja ovdje prikazuju odvojeno od popisa koji su tek navedeni. "
            "Kratice se donose onako kako ih popis ispisuje, jer ih nijedna "
            "objavljena tablica ne razrješuje. Zapis koji je već sporan među "
            "vlastitim izvorima popisa onaj je kod kojega razlika s popisom "
            "iz 1964. najmanje iznenađuje.",
        )),
        ("Za što se ne smije upotrijebiti", (
            "Ovo su zapisi o ubijenim ljudima. Zapis u ovoj datoteci nije "
            "ispravak popisa žrtava i ne smije se tako navoditi, ni skupno "
            "ni pojedinačno. Osobito, broj zapisa u ovoj datoteci nije broj "
            "pogrešnih zapisa i nije svjedočanstvo o razmjeru zločina.",
            "Sastavljači obaju popisa radili su s onim što je od dokaza "
            "preostalo, u različito vrijeme i s različitom svrhom, velikim "
            "dijelom prema sjećanju rodbine desetljećima nakon događaja. To "
            "što se dva takva popisa razilaze oko mjesta smrti očekivano je i "
            "govori o dokumentarnoj građi, a ne o ljudima u njoj.",
            "Neki ovdje imenovani ljudi nisu mrtvi. Popis iz 1964. bilježio "
            "je i preživjele, a najmlađi među njima bili su djeca na kraju "
            "rata. Ondje gdje se zapis tiče osobe koja je možda živa ili "
            "njezina srodnika, propisi o zaštiti podataka nadležni za "
            "čitatelja primjenjuju se u cijelosti, a ova datoteka ne daje "
            "nikakvo dopuštenje koje bi ih nadjačalo: nemojte objaviti zapis, "
            "nemojte na temelju njega pristupiti osobi i postupajte s onim "
            "što o njoj kaže kao sa svakom drugom neprovjerenom tvrdnjom o "
            "živoj osobi.",
        )),
        ("Podrijetlo", (
            "Stvoreno izvoznim slojem ovog repozitorija iz lokalne izgradnje. "
            "Programski kod, uključujući sve što je stvorilo ove zapise i "
            "formulaciju svake rečenice u njima, objavljen je; podaci nisu, "
            "jer prava na popisima koji su u podlozi pripadaju njihovim "
            "sastavljačima, a ljudi imenovani u njima ni na što nisu "
            "pristali.",
        )),
    ),
    "de": (
        ("Was diese Datei ist", (
            "Ein Eintrag für jede Person, die zwei Verzeichnisse "
            "unterschiedlich beschreiben: die Liste der einzelnen Opfer der "
            "Gedenkstätte Jasenovac verortet den Tod an den Stätten von "
            "Jasenovac, und das jugoslawische Register der Kriegsopfer von "
            "1964 nennt einen anderen Ort oder hält ein Überleben fest.",
            "Jeder Eintrag gibt beide Aussagen, den Nachweis für jede, und "
            "was eine unabhängige Quelle -- ein Kriegsdokument, eine "
            "Internierungsakte, eine Sterbeeintragung, ein Lexikonartikel, "
            "ein Gemeinderegister -- über dieselbe Person sagt, mit ihrem "
            "Nachweis.",
        )),
        ("Was diese Datei nicht sagt", (
            "Sie sagt nicht, dass eines der beiden Verzeichnisse im Unrecht "
            "sei. Sie sagt nicht, dass ein Tod nicht stattgefunden habe, dass "
            "eine Person nicht im Lager gewesen sei, oder dass irgendeine "
            "Opferzahl zu hoch oder zu niedrig sei. Nichts davon folgt "
            "daraus, dass zwei Dokumente voneinander abweichen, und nichts in "
            "dem Verfahren, das diese Datei erzeugt hat, berechnet es.",
            "Ein Unterschied zwischen zwei Einträgen ist für sich genommen "
            "ein Zeugnis darüber, wie die Einträge entstanden sind. Zu einem "
            "Zeugnis über einen Menschen wird er erst, wenn jemand die "
            "daneben angeführten Quellen liest.",
        )),
        ("Wie sie zu benutzen ist", (
            "Lesen Sie beide Aussagen. Gehen Sie beiden Nachweisen nach. "
            "Lesen Sie die unabhängige Quelle, sofern der Fall eine nennt. "
            "Halten Sie dann als Befund fest, was Sie gefunden haben, und in "
            "der Anmerkung daneben, warum.",
            "In der erzeugten Datei ist der Befund leer, und nichts an dieser "
            "Software trägt ihn je ein. Die angebotenen Formulierungen "
            "beschreiben, was ein Bearbeiter aus den Quellen geschlossen hat; "
            "keine von ihnen ist eine Note für eine der beiden Listen.",
            "'Wie sicher identifiziert' sagt, wie viel außer dem Namen "
            "übereinstimmen musste, damit die beiden Einträge überhaupt "
            "verknüpft wurden. Den mit 'nur der Name' bezeichneten Fällen ist "
            "am wenigsten zu trauen: in einem Register von 657.101 Menschen "
            "ist ein geteilter südslawischer Name öfter ein Zufall als eine "
            "Person. Sie sind aufgenommen und bezeichnet, statt stillschweigend "
            "weggelassen zu werden.",
            "Was die eigenen Quellen der Jasenovac-Liste sagen, ist das Feld "
            "'Quelle:' jener Liste, in zwei Teile zerlegt. Sie führt die "
            "Verzeichnisse, aus denen sie schöpft, in Kürzeln an, und wo "
            "diese von ihrem Haupteintrag abweichen, druckt sie deren "
            "Lesarten hinter einem Sternchen; diese Lesarten werden hier "
            "getrennt von den bloss angeführten Verzeichnissen gezeigt. Die "
            "Kürzel stehen so, wie die Liste sie druckt, weil keine "
            "veröffentlichte Tabelle sie auflöst. Ein Eintrag, der unter den "
            "eigenen Quellen der Liste bereits strittig ist, ist derjenige, "
            "bei dem eine Abweichung vom Register von 1964 am wenigsten "
            "überrascht.",
        )),
        ("Wofür sie nicht benutzt werden darf", (
            "Dies sind Einträge über ermordete Menschen. Ein Eintrag in "
            "dieser Datei ist keine Berichtigung einer Opferliste und darf "
            "nicht als eine solche angeführt werden, weder in der Summe noch "
            "einzeln. Insbesondere ist die Zahl der Einträge in dieser Datei "
            "keine Zahl fehlerhafter Einträge und kein Zeugnis über das "
            "Ausmaß des Verbrechens.",
            "Die Verfasser beider Listen arbeiteten mit dem, was an "
            "Zeugnissen überlebt hatte, zu verschiedenen Zeiten und mit "
            "verschiedenen Zwecken, vieles davon aus der Erinnerung von "
            "Angehörigen Jahrzehnte nach den Ereignissen. Dass zwei solche "
            "Verzeichnisse über einen Sterbeort auseinandergehen, ist zu "
            "erwarten und ist eine Aussage über die Überlieferung, nicht über "
            "die Menschen in ihr.",
            "Einige der hier genannten Menschen sind nicht tot. Das Register "
            "von 1964 verzeichnete Überlebende ebenso wie Opfer, und die "
            "jüngsten unter ihnen waren bei Kriegsende Kinder. Wo ein Eintrag "
            "eine möglicherweise lebende Person oder deren Angehörige "
            "betrifft, gilt das Datenschutzrecht am Ort des Lesers in vollem "
            "Umfang, und diese Datei erteilt keine Erlaubnis, die sich "
            "darüber hinwegsetzte: veröffentlichen Sie den Eintrag nicht, "
            "treten Sie auf seiner Grundlage nicht an die Person heran, und "
            "behandeln Sie, was er über sie sagt, wie jede andere ungeprüfte "
            "Aussage über einen lebenden Menschen.",
        )),
        ("Herkunft", (
            "Erzeugt von der Exportschicht dieses Repositoriums aus einem "
            "lokalen Durchlauf. Der Code, samt allem, was diese Einträge und "
            "die Formulierung jedes Satzes in ihnen hervorgebracht hat, ist "
            "veröffentlicht; die Daten sind es nicht, weil die Rechte an den "
            "zugrunde liegenden Listen ihren Verfassern gehören und die darin "
            "genannten Menschen in nichts eingewilligt haben.",
        )),
    ),
    "it": (
        ("Che cos'è questo file", (
            "Una voce per ogni persona che due compilazioni descrivono in "
            "modo diverso: l'elenco delle vittime individuali del Memoriale "
            "di Jasenovac colloca la morte nei siti di "
            "Jasenovac, mentre il registro jugoslavo delle vittime di guerra "
            "del 1964 indica un altro luogo o registra una sopravvivenza.",
            "Ogni voce riporta entrambe le affermazioni, il riferimento di "
            "ciascuna, e quanto una fonte indipendente -- un documento del "
            "tempo di guerra, un fascicolo di internamento, una registrazione "
            "di morte, una voce di lessico, un registro di comunità -- dice "
            "della stessa persona, con il suo riferimento.",
        )),
        ("Che cosa questo file non dice", (
            "Non dice che una delle due compilazioni sia in errore. Non dice "
            "che una morte non sia avvenuta, che una persona non sia stata "
            "nel campo, né che una qualsiasi cifra sul numero delle vittime "
            "sia troppo alta o troppo bassa. Nulla di ciò discende dal fatto "
            "che due documenti divergano, e nulla nella procedura che ha "
            "prodotto questo file lo calcola.",
            "Una differenza fra due record è, di per sé, una testimonianza su "
            "come i record sono stati compilati. Diventa una testimonianza su "
            "una persona solo dopo che qualcuno ha letto le fonti citate "
            "accanto.",
        )),
        ("Come usarlo", (
            "Si leggano entrambe le affermazioni. Si seguano entrambi i "
            "riferimenti. Si legga la fonte indipendente che il caso nomina, "
            "se ne nomina una. Poi si registri come conclusione ciò che si è "
            "trovato, e nelle note accanto il perché.",
            "Nel file così come viene generato la conclusione è vuota e nulla "
            "in questo software la compila mai. Le formulazioni offerte "
            "descrivono ciò che un lettore ha concluso dalle fonti; nessuna "
            "di esse è un voto assegnato a uno degli elenchi.",
            "'Quanto sicura l'identificazione' dice quanto doveva concordare, "
            "oltre al nome, perché i due record venissero collegati. I casi "
            "contrassegnati 'solo il nome' sono quelli di cui diffidare "
            "maggiormente: in un registro di 657.101 persone un nome "
            "sudslavo condiviso è più spesso una coincidenza che una persona. "
            "Sono inclusi e contrassegnati, anziché scartati in silenzio.",
            "Ciò che dicono le fonti dell'elenco di Jasenovac è il campo "
            "'Fonte:' di quell'elenco, diviso in due. Esso cita per sigla le "
            "compilazioni da cui attinge, e dove queste divergono dalla voce "
            "principale ne stampa le letture dopo un asterisco; tali letture "
            "sono qui mostrate separatamente dalle compilazioni soltanto "
            "citate. Le sigle sono riportate come l'elenco le stampa, perché "
            "nessuna tavola pubblicata le scioglie. Una voce già controversa "
            "fra le fonti dell'elenco stesso è quella in cui una differenza "
            "con il registro del 1964 sorprende di meno.",
        )),
        ("A che cosa non deve servire", (
            "Questi sono record di persone che sono state uccise. Una voce di "
            "questo file non è una correzione a un elenco di vittime e non "
            "deve essere citata come tale, né in aggregato né singolarmente. "
            "In particolare, il numero delle voci di questo file non è un "
            "numero di voci errate, e non è una testimonianza sulla "
            "dimensione del crimine.",
            "I compilatori di entrambi gli elenchi hanno lavorato su ciò che "
            "delle testimonianze è sopravvissuto, in tempi diversi e con "
            "scopi diversi, in buona parte sulla memoria dei familiari a "
            "decenni dai fatti. Che due compilazioni simili divergano su un "
            "luogo di morte è atteso, ed è un'affermazione sulla "
            "documentazione, non sulle persone che vi compaiono.",
            "Alcune delle persone qui nominate non sono morte. Il registro "
            "del 1964 registrò i sopravvissuti oltre alle vittime, e i più "
            "giovani fra loro erano bambini alla fine della guerra. Dove una "
            "voce riguarda una persona che può essere in vita, o un suo "
            "familiare, la normativa sulla protezione dei dati della "
            "giurisdizione del lettore vi si applica per intero e questo file "
            "non concede alcun permesso che vi deroghi: non si pubblichi la "
            "voce, non si contatti la persona sulla sua base, e si tratti ciò "
            "che essa dice di lei come qualunque altra affermazione non "
            "verificata su una persona vivente.",
        )),
        ("Provenienza", (
            "Generato dal livello di esportazione di questo repository a "
            "partire da un'elaborazione locale. Il codice, compreso tutto "
            "ciò che ha prodotto queste voci e la formulazione di ogni frase "
            "che contengono, è pubblicato; i dati no, perché i diritti sugli "
            "elenchi sottostanti appartengono ai loro compilatori e le "
            "persone che vi sono nominate non hanno acconsentito a nulla.",
        )),
    ),
}


# --------------------------------------------------------------- accessors

def t(key: str, lang: str = DEFAULT) -> str:
    """One chrome phrase.

    Raises rather than falling back to English on a missing key or language.
    A silent fallback is how a page ends up half-translated without anyone
    noticing, and a page that is half-translated in its ethics notice is worse
    than one that is honestly in English throughout.
    """
    try:
        return UI[key][lang]
    except KeyError:
        raise KeyError(f"no {lang!r} wording for {key!r}") from None


def bundle(lang: str) -> Dict[str, object]:
    """Everything one language needs, as a JSON-serializable mapping.

    Both pages embed all four bundles and switch between them in the browser,
    rather than being written once per language.  One file that can be read in
    four languages is one file to forward; four files are four files to keep in
    step, and the one a reader was sent is the one they will use.
    """
    return {
        "ui": {key: wordings[lang] for key, wordings in UI.items()},
        "verdicts": list(verdicts(lang)),
        "phrases": NEUTRAL_PHRASES[lang],
        "labels": LABEL_TEXT[lang],
        "fields": FIELD_NAMES[lang],
        "columns": COLUMN_HEADINGS[lang],
        # The pair pages' three vocabularies.  Every page carries all four
        # bundles whole, so the case page carries these too and pays a couple
        # of kilobytes for them; two bundle shapes would be two things to keep
        # in step, and a page that switched language and found half a
        # vocabulary missing is the failure this file exists to prevent.
        "pair_columns": PAIR_COLUMN_HEADINGS[lang],
        "relations": relations(lang),
        "place_kind": PLACE_KIND[lang],
        # The browser's four headings of its own.  Its other ten are the pair
        # columns above, which is why they are not repeated here.
        "person_columns": PERSON_COLUMN_HEADINGS[lang],
        # What an address opens, frame words only; the arguments (file names,
        # volumes, pages, titles) are carried on each link untranslated.
        "links": {key: t[lang] for key, t in sourcelink.LABELS.items()},
        "link_columns": {w: t[lang] for w, t in sourcelink.COLUMN_WORDS.items()},
    }


def bundles() -> Dict[str, Dict[str, object]]:
    """All four, keyed by code."""
    return {code: bundle(code) for code in CODES}


def payload(verdict_texts: Optional[Dict[str, Tuple[str, ...]]] = None) -> str:
    """All four bundles as a JSON literal safe to inline in a ``<script>``.

    Two of the phrases carry ``<b>`` markup -- the counts and the paragraph on
    how to work through the cases -- so the literal contains ``</b>``, and a
    ``</`` inside an inlined script ends the block early wherever the parser
    finds it, regardless of what the JSON thinks it is quoting.  The same
    escape is applied to the case payload in :mod:`export.review_tool`; it is
    done here as well rather than left to each caller, because the caller that
    forgets it produces a page that fails to load at all and does so only once
    somebody adds markup to a phrase that had none.
    """
    data = bundles()
    if verdict_texts is not None:
        # a page asking a different question carries its own verdict list in
        # every language, so that option i shows the translation of VERDICTS[i]
        for code, bundle_ in data.items():
            bundle_["verdicts"] = list(verdict_texts[code])
    return json.dumps(data, ensure_ascii=False,
                      separators=(",", ":"), sort_keys=True
                      ).replace("</", "<\\/")


def sections_html(sections, escape) -> str:
    """Headed paragraphs as ``<h3>``/``<p>``, in whatever language they are in.

    Lives here rather than in :mod:`export.htmlkit` only because
    :func:`terms_html` needs it and this is the lower of the two modules;
    htmlkit re-exports it for the pages that write notices of their own.
    """
    parts = []
    for heading, paragraphs in sections:
        parts.append(f"<h3>{escape(heading)}</h3>")
        parts.extend(f"<p>{escape(text)}</p>" for text in paragraphs)
    return "\n".join(parts)


def relations(lang: str = DEFAULT) -> Dict[str, str]:
    """The six death-place phrases in ``lang``, keyed by the English phrase.

    The English is what a page writes into ``data-rel`` on the cell, because
    it is what :func:`export.pairbook.relation` returns and the page must be
    readable as itself with the script switched off.
    """
    return {english: PAIR_RELATIONS[lang][index][0]
            for index, (english, _explanation)
            in enumerate(PAIR_RELATIONS[DEFAULT])}


def group(value: int, lang: str = DEFAULT) -> str:
    """A count with the thousands separator ``lang`` groups numbers with."""
    return f"{value:,}".replace(",", GROUPING[lang])


def pair_terms(name: str, links: int, misses: int,
               addresses_are_plain: bool, medium: str = "sheet",
               lang: str = DEFAULT) -> Tuple[Tuple[str, Tuple[str, ...]], ...]:
    """One linkage's notice, in ``lang``, for a sheet or for a page.

    English is :func:`export.pair_workbook.terms_for` itself rather than a
    copy of it, so the sheet's wording and the page's cannot drift; the other
    three are assembled here from :data:`PAIR_TERMS` in the same order, with
    the three sections that name no source taken from :data:`TERMS` by the
    position their headings hold in the English.

    Looking those three up by position rather than by heading is safe only
    because :mod:`tests.test_i18n` already requires every language's terms to
    match the English section for section; the position is checked against the
    English heading here so that a reordering of the English is an error and
    not a silently rearranged notice.
    """
    english = pair_workbook.terms_for(name, links, misses,
                                      addresses_are_plain, medium)
    if lang == DEFAULT:
        return english

    # Which sections of TERMS the English notice reused, by the headings it
    # used to find them.  A heading that is no longer in TERMS raises here.
    headings = [heading for heading, _paragraphs in TERMS[DEFAULT]]
    shared = {heading: TERMS[lang][headings.index(heading)][1]
              for heading, _paragraphs in english
              if heading in headings}

    words = PAIR_TERMS[lang]
    left_source, right_source = name.split("__")
    titles = {key: source_title(key) for key in corpus_module.TITLES}
    filled = {"name": name,
              "left": titles[left_source], "right": titles[right_source],
              "links": group(links, lang), "misses": group(misses, lang)}
    page = medium == "page"
    suffix = "page" if page else "sheet"

    what_it_is = [words["what_it_is_1"].format(**filled),
                  words[f"what_it_is_2_{suffix}"].format(**filled),
                  words["what_it_is_3"]]
    if page:
        what_it_is.append(words["what_it_is_4_page"])
    elif addresses_are_plain:
        what_it_is.append(words["what_it_is_4_plain"])

    how_to_use = (words[f"how_to_use_1_{suffix}"],
                  words[f"how_to_use_2_{suffix}"],
                  words["how_to_use_3"],
                  words["how_to_use_4"])

    relations = tuple(f"{value}: {explanation}"
                      for value, explanation in PAIR_RELATIONS[lang])

    # The three sections rewritten for this pair, keyed by the English heading
    # they carry.  Everything else in the notice is one of the shared ones.
    rewritten = {
        TERMS[DEFAULT][0][0]: (TERMS[lang][0][0], tuple(what_it_is)),
        TERMS[DEFAULT][2][0]: (TERMS[lang][2][0], how_to_use),
        pair_workbook.RELATIONS_HEADING: (words["relations_heading"],
                                          relations),
    }
    # Walked in the English's own section order, so that a section added there
    # without a translation here raises rather than dropping out of the notice.
    out = []
    for heading, _paragraphs in english:
        if heading in rewritten:
            out.append(rewritten[heading])
        else:
            out.append((TERMS[lang][headings.index(heading)][0],
                        shared[heading]))
    return tuple(out)


def person_terms(people_here: int, alone_here: int, people_total: int,
                 alone_total: int, lang: str = DEFAULT) \
        -> Tuple[Tuple[str, Tuple[str, ...]], ...]:
    """One browser page's notice, in ``lang``.

    Built exactly as :func:`pair_terms` is, and for the same reason: English
    is :func:`export.personbook.terms_for` itself rather than a copy, so that
    a paragraph edited there reaches the English page and this function at
    once, and a section added there without a translation here raises instead
    of dropping out of the notice.
    """
    english = personbook.terms_for(people_here, alone_here, people_total,
                                   alone_total)
    if lang == DEFAULT:
        return english

    headings = [heading for heading, _paragraphs in TERMS[DEFAULT]]
    shared = {heading: TERMS[lang][headings.index(heading)][1]
              for heading, _paragraphs in english
              if heading in headings}

    words = PERSON_TERMS[lang]
    filled = {"here": group(people_here, lang),
              "alone_here": group(alone_here, lang),
              "total": group(people_total, lang),
              "alone_total": group(alone_total, lang)}
    rewritten = {
        TERMS[DEFAULT][0][0]: (TERMS[lang][0][0], tuple(
            words[f"what_it_is_{n}"].format(**filled) for n in (1, 2, 3))),
        personbook.IDENTITY_HEADING: (words["identity_heading"], tuple(
            words[f"identity_{n}"] for n in (1, 2, 3))),
        TERMS[DEFAULT][2][0]: (TERMS[lang][2][0], tuple(
            words[f"how_to_use_{n}"].format(**filled) for n in (1, 2, 3))),
    }
    out = []
    for heading, _paragraphs in english:
        if heading in rewritten:
            out.append(rewritten[heading])
        else:
            out.append((TERMS[lang][headings.index(heading)][0],
                        shared[heading]))
    return tuple(out)


def terms_html(lang: str, escape) -> str:
    """The terms as ``<h3>``/``<p>`` blocks, in ``lang``.

    ``escape`` is passed in rather than imported so that this serves both
    pages, which escape with the same function but reach it by different
    names, and so that no caller can accidentally get an unescaped variant.
    """
    return sections_html(TERMS[lang], escape)


#: The three theme choices, in the order they are offered.  "As the system"
#: comes first and is the default, because a reader who has told their
#: operating system which they prefer has already answered this question.
THEMES: Tuple[Tuple[str, str], ...] = (
    ("auto", "theme_auto"), ("light", "theme_light"), ("dark", "theme_dark"))


def controls(escape, lang: str = DEFAULT) -> str:
    """The language switch and the theme switch, as one HTML fragment.

    Both pages offer the same two choices under the same element ids, and the
    script in each reads them by those ids; a second hand-written copy is a
    second thing to keep in step.

    The theme names carry ``data-i18n`` and so follow the language.  The
    language names deliberately do not: a language is named in its own
    language wherever it is offered, so that a reader who cannot read the
    page's current language can still find their own in the list.
    """
    languages = "".join(
        '<option value="%s"%s>%s</option>'
        % (code, " selected" if code == lang else "", escape(name))
        for code, name in LANGUAGES)
    return ('<label for="lang" data-i18n="lang_label">%s</label> '
            '<select id="lang">%s</select>'
            % (escape(t("lang_label", lang)), languages)
            + theme_switch(escape, lang))


#: The switch's order on screen.  :data:`THEMES` keeps the order the old
#: drop-down offered, which other code reads; this is only the display.
SWITCH_ORDER: Tuple[str, ...] = ("light", "auto", "dark")


def theme_switch(escape, lang: str = DEFAULT) -> str:
    """Light | Auto | Dark: three radio buttons drawn as one segmented control.

    One component on every page (a drop-down would look unlike every other
    control).  The element keeps the id
    ``theme`` the page scripts read; the script after it gives the element a
    ``value`` that reads and sets the checked radio, so a script written for
    the drop-down works unchanged (:data:`export.htmlkit.HEAD_SCRIPT`).  The
    names follow the language like the rest of the chrome.  ``Auto`` follows
    the operating system's light or dark setting.
    """
    names = dict(THEMES)
    radios = "".join(
        '<label><input type="radio" name="jrl-theme" value="%s"%s>'
        '<span data-i18n="%s">%s</span></label>'
        % (value, " checked" if value == "auto" else "", names[value],
           escape(t(names[value], lang)))
        for value in SWITCH_ORDER)
    return ('<span class="jrl-seg-wrap"><span class="jrl-seg-name" '
            'id="theme-name" data-i18n="theme_label">%s</span>'
            '<span id="theme" class="jrl-seg" role="radiogroup" '
            'aria-labelledby="theme-name">%s</span></span>'
            '<script>window.JRL_THEME && window.JRL_THEME.bind('
            'document.getElementById("theme"));</script>'
            % (escape(t("theme_label", lang)), radios))


def source_title(name: str) -> str:
    """A source's title as :data:`analysis.corpus.TITLES` gives it, for a
    page or a sheet rather than for LaTeX: the paper's ``--`` is an en dash
    (``1941--1945`` would otherwise print as such on the pages)."""
    return corpus_module.TITLES.get(name, name).replace("--", "\u2013")


def field_list(fields: Sequence[str], lang: str) -> str:
    """Field names as one comma-separated phrase, translated where known.

    A name this table does not have is printed with its underscores opened
    out, which is what the sheet does: an untranslated field name is a small
    infelicity, and dropping the field would be a missing fact.
    """
    return ", ".join(FIELD_NAMES[lang].get(f, f.replace("_", " "))
                     for f in fields)
