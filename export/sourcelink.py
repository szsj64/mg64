# -*- coding: utf-8 -*-
"""Where on the open web a cited record can actually be looked at.

    python3 -m export.sourcelink            # print one worked link per source

:mod:`export.casebook` gives every side of every case a *citation* -- a volume,
a page, an archival signature.  That is what a historian needs and it is what a
footnote is made of.  It is not, however, something a reader can act on in the
ten seconds they are willing to spend, and a reference that is not followed is
a reference that did nothing.  This module turns each citation into an address:
the scan the register was read from, opened at the page the entry is printed
on; the lexicon article; the document volume.

Three rules govern what may be returned here.

**Only addresses the acquisition layer itself used.**  Every base URL below is
imported from the module that downloaded the file, never retyped.  If the
Museum of Genocide Victims moves its scans again, the download and the citation
move together, and a link in an exported file cannot come to point somewhere
the study never read.

**A page number is the scan's, not the printed folio's.**  The two differ, and
by a lot: Miletić's first volume prints pages 47 to 567 across 575 scanned
ones.  What is appended below is always the index of the image in the PDF,
which is the number a viewer understands, and every message this module
produces says "scan page" rather than "page" so that a reader comparing it with
the citation beside it is not left to wonder which is meant.

**An inexact link says so.**  Four of the ten sources publish no address for
an individual entry, and one roster of a fifth is served as HTML rather than as
a paginated scan.  For those, the link goes to the source as a whole and
:attr:`Link.exact` is ``False``; the exporters print a different sentence for
the two cases.  Sending a reader to a search page while implying it is the
record would be the same failure as a citation without a page.

On ``#page=``
-------------
The fragment appended to a PDF address is an Adobe open parameter, honored by
Chrome, Firefox, Edge, Safari's preview and Acrobat.  It is a request to the
viewer and not part of the file: a viewer that ignores it opens the document at
page one, which is exactly what a reader would have got without it.  Nothing
here depends on it working.
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from typing import Dict, Optional, Sequence, Tuple

#: The three acquisition modules that hold addresses and no download machinery,
#: so they can be imported here without dragging ``requests`` into the export
#: layer.  The four cross-reference downloaders do import it, and are imported
#: lazily inside the four functions that need them: writing a workbook should
#: not require the library that fetches from the network, and a reader with a
#: bare Python is entitled to open one.
from acquire import books, jms as jms_acquire, mg64 as mg64_acquire

Record = Dict[str, object]


#: What an address opens, as a template per language -- the FRAME words only.
#: The arguments are never translated: a file name, a volume number, a page
#: number, the title of a roster or a lexicon are the source's, and a reader
#: must be able to check them against the archive in any language.  The
#: English template is the canonical wording: :attr:`Link.opens` is built from
#: it here and nowhere else, and that string is what every workbook prints and
#: what a reader quotes.  The pages that switch language render the same key
#: and arguments in the reader's language (:func:`label`), so the two can never
#: drift apart.  Frame words are translated, proper nouns and citations never.
LABELS: Dict[str, Dict[str, str]] = {
    "mg64_page": {
        "en": "the Museum of Genocide Victims' PDF of {file}, page {page}",
        "hr": "PDF datoteke {file} Muzeja žrtava genocida, stranica {page}",
        "de": "das PDF {file} des Museums der Genozidopfer, Seite {page}",
        "it": "il PDF {file} del Museo delle vittime del genocidio, pagina {page}",
    },
    "mg64_page_column": {
        "en": "the Museum of Genocide Victims' PDF of {file}, page {page}, {column} column",
        "hr": "PDF datoteke {file} Muzeja žrtava genocida, stranica {page}, {column} stupac",
        "de": "das PDF {file} des Museums der Genozidopfer, Seite {page}, {column} Spalte",
        "it": "il PDF {file} del Museo delle vittime del genocidio, pagina {page}, colonna {column}",
    },
    "mg64_volume": {
        "en": "the Museum of Genocide Victims' PDF of {file}, the whole file",
        "hr": "PDF datoteke {file} Muzeja žrtava genocida, cijela datoteka",
        "de": "das PDF {file} des Museums der Genozidopfer, die ganze Datei",
        "it": "il PDF {file} del Museo delle vittime del genocidio, l'intero file",
    },
    "miletic_page": {
        "en": "znaci.org's scan of Miletić, volume {volume}, scan page {page}",
        "hr": "sken Miletića na znaci.org, svezak {volume}, stranica skena {page}",
        "de": "der Scan von Miletić auf znaci.org, Band {volume}, Scanseite {page}",
        "it": "la scansione di Miletić su znaci.org, volume {volume}, pagina della scansione {page}",
    },
    "miletic_volume": {
        "en": "znaci.org's scan of Miletić, volume {volume}, the volume",
        "hr": "sken Miletića na znaci.org, svezak {volume}, cijeli svezak",
        "de": "der Scan von Miletić auf znaci.org, Band {volume}, der ganze Band",
        "it": "la scansione di Miletić su znaci.org, volume {volume}, l'intero volume",
    },
    "znaci_page": {
        "en": "znaci.org's scan of {title}, scan page {page}",
        "hr": "sken djela {title} na znaci.org, stranica skena {page}",
        "de": "der Scan von {title} auf znaci.org, Scanseite {page}",
        "it": "la scansione di {title} su znaci.org, pagina della scansione {page}",
    },
    "znaci_search": {
        "en": "znaci.org's copy of {title}, which must then be searched by name",
        "hr": "primjerak djela {title} na znaci.org, u kojem zatim treba tražiti po imenu",
        "de": "die Kopie von {title} auf znaci.org, die dann nach dem Namen durchsucht werden muss",
        "it": "la copia di {title} su znaci.org, in cui poi occorre cercare per nome",
    },
    "lexicon": {
        "en": "the {lexicon} article",
        "hr": "članak u leksikonu {lexicon}",
        "de": "der Artikel im {lexicon}",
        "it": "la voce del {lexicon}",
    },
    "jms_person": {
        "en": "the entry for this person",
        "hr": "zapis o ovoj osobi",
        "de": "der Eintrag zu dieser Person",
        "it": "la scheda di questa persona",
    },
    "jms_list": {
        "en": "the list itself, which must then be searched by the keys in the citation",
        "hr": "sam popis, u kojem zatim treba tražiti po ključevima iz citata",
        "de": "die Liste selbst, die dann nach den Angaben im Zitat durchsucht werden muss",
        "it": "l'elenco stesso, in cui poi occorre cercare con i dati della citazione",
    },
    "romano": {
        "en": "znaci.org's scan of Romano, which must then be searched by name",
        "hr": "sken Romana na znaci.org, u kojem zatim treba tražiti po imenu",
        "de": "der Scan von Romano auf znaci.org, der dann nach dem Namen durchsucht werden muss",
        "it": "la scansione di Romano su znaci.org, in cui poi occorre cercare per nome",
    },
    "cendo": {
        "en": "the register as its publisher issues it, which must then be searched by name",
        "hr": "registar kako ga izdaje njegov izdavač, u kojem zatim treba tražiti po imenu",
        "de": "das Register, wie sein Herausgeber es veröffentlicht, das dann nach dem Namen durchsucht werden muss",
        "it": "il registro come lo pubblica il suo editore, in cui poi occorre cercare per nome",
    },
    "pizzuti": {
        "en": "the database's own search form",
        "hr": "vlastiti obrazac za pretraživanje baze",
        "de": "das Suchformular der Datenbank selbst",
        "it": "il modulo di ricerca della banca dati",
    },
    "auschwitz": {
        "en": "the published transcription of the death books",
        "hr": "objavljeni prijepis knjiga umrlih",
        "de": "die veröffentlichte Abschrift der Sterbebücher",
        "it": "la trascrizione pubblicata dei registri dei morti",
    },
}

#: The one argument that is a frame word rather than a source's own: which
#: column of a two-column register page.  Translated through this table, and
#: only this argument.
COLUMN_WORDS: Dict[str, Dict[str, str]] = {
    "left": {"en": "left", "hr": "lijevi", "de": "linke", "it": "sinistra"},
    "right": {"en": "right", "hr": "desni", "de": "rechte", "it": "destra"},
}


def label(key: str, args: Sequence[Tuple[str, str]], lang: str = "en") -> str:
    """The label ``key`` in ``lang``, with ``args`` substituted untranslated.

    A ``column`` argument is the exception, rendered through
    :data:`COLUMN_WORDS`, because "left" and "right" are this package's words
    about the page, not the source's.  A value that is not in that table is
    kept as it is.
    """
    values = dict(args)
    if "column" in values:
        values["column"] = COLUMN_WORDS.get(values["column"], {}).get(
            lang, values["column"])
    return LABELS[key][lang].format(**values)


def _link(url: str, key: str, exact: bool, **kw) -> "Link":
    """A :class:`Link` whose ``opens`` is the English rendering of ``key``."""
    args = tuple(sorted((k, str(v)) for k, v in kw.pop("args", {}).items()))
    return Link(url, label(key, args), exact=exact,
                label_key=key, label_args=args, **kw)


@dataclass(frozen=True)
class Link:
    """One address, and an honest description of what it opens."""

    #: The address itself, including any ``#page=`` fragment.
    url: str
    #: What the reader will be looking at, as a phrase that can be printed
    #: after the citation: "the Museum's PDF, page 412".  Never empty.  (The
    #: register's PDFs are born-digital -- Arial text printed to PDF, no page
    #: images -- so they are called PDFs, not scans; the Miletić and znaci.org
    #: volumes are scans.)
    opens: str
    #: True when the address lands on this record or on the article about this
    #: person; False when it lands on the source and the reader must then search
    #: it.  The exporters phrase the two differently and must be able to.
    exact: bool
    #: The key of the scan this address opens, as :mod:`export.pagetext` names
    #: it -- ``miletic-II``, ``mg64-BiH`` -- or empty where the address is not
    #: a page of a scan at all.  Set here rather than worked out again by the
    #: viewer, because the two builders below are the only code that knows
    #: which volume or component a record came from, and a second place that
    #: guessed at it could guess differently.
    scan: str = ""
    #: The scan page, as a string of digits, or empty.  The same number that
    #: went into ``#page=``; kept separately so that a caller wanting the page
    #: does not have to take the URL apart to get it back.
    page: str = ""
    #: True when the address opens a page **about this person and nobody else**
    #: -- the Memorial Site's entry, a lexicon article.  A narrower claim than
    #: ``exact``, which is also true of a scan page: that page is the right page
    #: and lands where the citation says, but it prints two hundred other names
    #: beside this one.  The distinction is what lets an interface put the link
    #: on the person's *name*, which promises "this is them", instead of only on
    #: a column that says in words what it opens.  Never true where the address
    #: is inexact.
    person: bool = False
    #: The key of :data:`LABELS` that ``opens`` was rendered from, and the
    #: arguments it was rendered with, for a page that shows the label in
    #: another language.  Empty only for a Link built by hand elsewhere.
    label_key: str = ""
    label_args: Tuple[Tuple[str, str], ...] = ()


#: The published lexicon article addresses.  Both lexicons are keyed in the
#: build by the identifier the article is published under -- a numeric slug for
#: the *Hrvatski biografski leksikon*, a WordPress post id for the *Židovski
#: biografski leksikon* -- which is carried as ``extra["page"]`` by
#: :mod:`sources.lexicon` and is the only thing needed to address the article.
#:
#: ``zbl.lzmk.hr`` has been refusing connections since at least August 2026.
#: The address below is still the right one -- it is where the institute
#: publishes the article, and the outage is the institute's to end -- so no
#: archive mirror is substituted for it here.  A link into web.archive.org
#: would outlive the outage and go on sending readers to a 2018 crawl of a site
#: that had come back.
_LEXICON_URL = {
    "hbl": "https://hbl.lzmk.hr/clanak/{page}",
    "zbl": "https://zbl.lzmk.hr/?p={page}",
}

#: Miletić's three volumes by the volume number the records carry, so that a
#: record saying "vol. II" can be resolved to the scan it was read from.  Built
#: from :data:`acquire.books.BOOKS` rather than written out, because that is
#: where the addresses and the digests live.
_MILETIC_BY_VOLUME = {book.volume: book for book in books.BOOKS.values()}


def _at_page(url: str, page: object) -> str:
    """``url`` opened at a scan page, when the page is a usable number.

    A blank or non-numeric page yields the plain address.  The register's page
    column comes from a PDF extraction and the roster's from a parse, and
    neither is worth trusting into a URL without asking.
    """
    text = str(page or "").strip()
    return f"{url}#page={text}" if text.isdigit() else url


def _mg64(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    """The register: the republic's scan, opened at the page the entry is on.

    ``extra["file"]`` is the file the entry was extracted from -- ``Hrv.pdf``,
    ``Voj.pdf`` -- and its stem is the component name the Museum publishes it
    under.  The address is the Museum's current one; the site was reorganized
    in 2024 and :mod:`acquire.mg64` keeps both, but a reader following a link
    today wants the location that answers today.
    """
    component = os.path.splitext(str(extra.get("file", "")).strip())[0]
    if not component:
        return None
    page = str(extra.get("page", "")).strip()
    column = str(extra.get("column", "")).strip()
    key = ("mg64_page_column" if page and column
           else "mg64_page" if page else "mg64_volume")
    return _link(_at_page(mg64_acquire.url_for(component), page), key,
                 exact=bool(page), scan=f"mg64-{component}", page=page,
                 args={"file": component, "page": page, "column": column}
                 if column else {"file": component, "page": page})


def _miletic(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    """A wartime document, in the volume that reproduces it.

    The roster parse records both the printed page and the page of the scan it
    was read from; the second is what a viewer can act on and the first is what
    the citation already prints, so the two together let a reader check that
    they have landed where the citation said.
    """
    book = _MILETIC_BY_VOLUME.get(str(extra.get("volume", "")).strip())
    if book is None:
        return None
    page = str(extra.get("pdf_page", "")).strip()
    return _link(_at_page(book.pdf_url, page),
                 "miletic_page" if page else "miletic_volume",
                 exact=bool(page), scan=f"miletic-{book.volume}", page=page,
                 args={"volume": book.volume, "page": page})


def _znaci_part(roster, page: object):
    """Which file of a multi-part roster a global page falls in, and its page.

    :mod:`acquire.znaci.extract` numbers a roster's pages straight through its
    parts, because a roster is one book however many files znaci.org serves it
    as; an address, however, has to name the file.  The offsets are summed from
    the page counts pinned in :mod:`acquire.znaci.rosters`, not read back from
    the build, so that this function answers the same way in a build assembled
    from prepared tables as in one that downloaded the scans.

    Returns ``(None, "")`` for the roster served as HTML, which has no pinned
    page count and therefore no page to open at, and for a page outside the
    book -- an off-by-one is better surfaced as a link to the whole book than
    as a confident address for a page that is not there.
    """
    number = str(page or "").strip()
    if not number.isdigit():
        return None, ""
    wanted = int(number)
    first = 1
    for part in roster.parts:
        if part.pages_pdf is None:
            return None, ""
        if first <= wanted < first + part.pages_pdf:
            return part, str(wanted - first + 1)
        first += part.pages_pdf
    return None, ""


def _znaci(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    """One roster entry, in the scan of the book that prints it.

    ``scan`` is deliberately left empty even for the exact links.  It names a
    document :mod:`export.pagetext` can show the pages of, and that module
    holds Miletić's volumes and the register only; claiming a key it does not
    have would make :func:`export.pdfview._address` offer a viewer page that
    does not exist.  The address itself is unaffected -- the reader is sent to
    znaci.org's own scan at the right page either way.
    """
    from acquire.znaci import rosters as roster_registry

    roster = roster_registry.ROSTERS.get(str(extra.get("roster", "")).strip())
    if roster is None:
        return None
    part, page = _znaci_part(roster, extra.get("pdf_page"))
    if part is None:
        # The book, but not the leaf: one roster is served as HTML and has no
        # pages to open at, and a page the arithmetic could not place must not
        # be guessed at.
        return _link(roster.landing_url or roster.parts[0].url,
                     "znaci_search", exact=False, args={"title": roster.title})
    return _link(_at_page(part.url, page), "znaci_page", exact=True, page=page,
                 args={"title": roster.title, "page": page})


def _booklist(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    """One of the five local memorial books, at the scan page the row was
    read from.  Lukić is served as HTML, with no pages to open at: the reader
    is sent to the chapter and must search it by name.  A book in two files
    (Lukić again) is linked at the first."""
    from acquire.booklists.registry import BOOKS as BOOKLISTS
    book = BOOKLISTS.get(str(rec.get("source", "")))
    if book is None:
        return None
    url = book.files[0][0]
    page = str(extra.get("page", "") or "").strip()
    if not page.isdigit() or not url.endswith(".pdf"):
        return _link(url, "znaci_search", exact=False, args={"title": book.title})
    return _link(_at_page(url, page), "znaci_page", exact=True, page=page,
                 args={"title": book.title, "page": page})


def _lexicon(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    """The lexicon article itself, which is a page per person."""
    template = _LEXICON_URL[str(rec.get("source", ""))]
    page = str(extra.get("page", "")).strip()
    if not page:
        return None
    return _link(template.format(page=page), "lexicon", exact=True,
                 person=True, args={"lexicon": extra.get("lexicon", "lexicon")})


def _jms(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    """The Memorial Site list.

    Exact when the build captured the address of the person's own page, which
    is what :mod:`acquire.jms` follows the database's redirect to obtain.  A
    build assembled from pages held elsewhere will not have it, and then the
    link goes to the database's entry for the list and the citation beside it
    carries the keys to search it by.
    """
    link = str(rec.get("link", "")).strip()
    if link:
        return _link(link, "jms_person", exact=True, person=True)
    return _link(
        jms_acquire.SOURCE_URL.format(source_id=jms_acquire.SOURCE_ID),
        "jms_list", exact=False)


def _romano(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    from acquire.crossref.romano import download as romano
    return _link(romano.PDF_URL, "romano", exact=False)


def _cendo(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    from acquire.crossref.svob import download as svob
    return _link(svob.PDF_URL, "cendo", exact=False)


def _pizzuti(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    from acquire.crossref.pizzuti import download as pizzuti
    return _link(pizzuti.BASE_URL, "pizzuti", exact=False)


def _auschwitz(rec: Record, extra: Dict[str, object]) -> Optional[Link]:
    from acquire.crossref.auschwitz import get_table as auschwitz
    return _link(auschwitz.ROOT_URL, "auschwitz", exact=False)


#: One builder per source.  A source absent from this mapping simply has no
#: link, which is a defensible state and not an error: it means nobody has
#: published the thing the record was read from at an address we know.
BUILDERS = {
    "jms": _jms,
    "mg64": _mg64,
    "miletic": _miletic,
    "znaci": _znaci,
    "romano": _romano,
    "cendo": _cendo,
    "pizzuti": _pizzuti,
    "auschwitz": _auschwitz,
    "hbl": _lexicon,
    "zbl": _lexicon,
    "tulekovic": _booklist,
    "lukic": _booklist,
    "dizdarevic": _booklist,
    "baic": _booklist,
    "miljkovic": _booklist,
}


def link_for(rec: Record) -> Optional[Link]:
    """Where the document behind one record can be looked at, or ``None``."""
    builder = BUILDERS.get(str(rec.get("source", "")))
    if builder is None:
        return None
    extra: Dict[str, object] = rec.get("extra", {}) or {}   # type: ignore[assignment]
    return builder(rec, extra)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Print one worked link per source, from the build.

    A link that is wrong is worse than no link, and the failure mode is silent:
    a plausible address that opens the wrong page. This command exists so that
    all ten can be checked by eye against the citation beside them in one
    screenful, which is the only check that catches an off-by-one.
    """
    from analysis import corpus as corpus_module
    from analysis.paths import Paths
    from export import casebook

    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    args = ap.parse_args(argv)

    corpus = corpus_module.Corpus(Paths(args.build))
    for source in corpus_module.ALL_SOURCES:
        records = corpus.get(source)
        print(f"\n{source}  ({len(records):,} records)")
        if not records:
            continue
        rec = records[0]
        link = link_for(rec)
        print(f"  cited as  {casebook.citation(rec)}")
        if link is None:
            print("  no address published for this source")
            continue
        print(f"  opens     {link.opens}"
              f"{'' if link.exact else '  [not the record itself]'}")
        print(f"  at        {link.url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
