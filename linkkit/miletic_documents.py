# -*- coding: utf-8 -*-
"""What each Miletić document says about the people it names, as a whole.

A roster line states what it prints.  The document it stands in states more,
and states it of everyone on it: that the person was alive on the day an order
sent them to a camp, a receipt took them in, a workshop listed them, an
exchange freed them or a release order let them go; or, in a post-war list,
nothing of the kind.  Until 2026-09-27 the pipeline read only the lines.  This
table records, document by document and read by a person, three facts the
lines cannot:

``date``
    the document's own date, from its header ("Zagreb dne 14. srpnja 1944."),
    ISO where the day is printed, the year alone where only the year is.
``alive``
    whether the document attests that the people it names were ALIVE on that
    date.  True for wartime orders, receipts, transfers, camp rosters, the
    postcard list, exchange and release lists, the infirmary book and the daily
    reports.  False for the post-war lists, for lists of the killed, for
    inquiries about whereabouts (which assert only that someone was looked
    for), and for the two registers whose rows carry their own fates, where a
    single date would contradict the rows.  An attestation of life on a date is
    evidence that a stated death before that date is contested -- a
    disagreement to hand to the reader, never a correction.
``post_war``
    True for the eighteen appendices of volume III -- post-war, village-by-
    village lists of the killed -- and for the 1946 exhumation report.  A
    record from them is kept, linked and shown, but is not counted as an
    independent check of the Jasenovac list: that list was compiled partly from
    post-war local lists of exactly this kind (decided with the author,
    2026-09-27).
``village``
    the one village a document is about, in the nominative, where its title
    says so ("lica iz sela Paučja" -> Paučje).  Recorded, not applied: a
    residence is not a birth place (see the note on ``origin_place`` in
    :mod:`sources.miletic`), and whether it may stand in for one is the
    author's decision.

Keys are (volume, document key).  A document absent from the table has none
of these facts recorded, which is the state every document was in before.
"""

from __future__ import annotations

from typing import Dict, NamedTuple, Optional, Tuple


class Document(NamedTuple):
    date: str                  # "1944-07-14" or "1942"; "" where none is printed
    alive: bool
    post_war: bool = False
    village: Optional[str] = None
    note: str = ""


DOCUMENTS: Dict[Tuple[str, str], Document] = {
    # ---- volume I -----------------------------------------------------------
    ("I", "main-007"): Document("1941-07-24", True, note="decision to send 20 Jews and 30 Serbs to Gospić"),
    ("I", "main-012"): Document("1941-07-29", True, note="transport of 40 Jews to Gospić being prepared"),
    ("I", "main-032"): Document("1941-11-18", True, note="171 persons sent to Jasenovac"),
    ("I", "main-048"): Document("1941", False, note="register of 1,189 prisoners whose rows carry their own deaths and dates"),
    ("I", "main-076"): Document("1942-03-28", True, note="86 Jews sent to Jasenovac and Stara Gradiška"),
    ("I", "main-077"): Document("1942-03-31", True, note="60 political prisoners sent to Jasenovac"),
    ("I", "main-081"): Document("1942-04-09", True, note="553 prisoners who wrote postcards from Stara Gradiška"),
    ("I", "main-090"): Document("1942-04-15", True, note="covering act for 56 persons sent to a camp"),
    ("I", "main-091"): Document("1942-04-15", True, note="persons who remained in Jasenovac and Stara Gradiška"),
    ("I", "main-103"): Document("1942-05-28", True, note="69 Roma from around Zagreb sent to a camp"),
    ("I", "main-105"): Document("1942-06-04", True, note="receipt for 47 persons taken into a camp"),
    ("I", "main-106"): Document("1942-06-04", True, note="receipt for 54 persons taken into a camp"),
    ("I", "main-123"): Document("1942-06-19", True, note="decision to send 12 persons to a camp"),
    ("I", "main-138"): Document("1942-07-04", True, note="persons from Brčko now in Jasenovac"),
    ("I", "main-139"): Document("1942-07-06", True, note="request to send 24 persons to Stara Gradiška"),
    ("I", "main-143"): Document("1942-07-08", True, note="persons located in Jasenovac"),
    ("I", "main-145"): Document("1942-07-08", False, note="persons whose whereabouts are asked for: an inquiry, not an attestation"),
    ("I", "main-148"): Document("1942-07-14", True, note="17 persons sent to Jasenovac"),
    ("I", "main-149"): Document("1942-07-17", False, note="asks WHETHER 29 persons are still in Jasenovac: an inquiry"),
    ("I", "main-157"): Document("1941-10-17", True, note="prisoners of the Crna kuća prison designated for a camp"),
    ("I", "main-158"): Document("1942-08-04", True, note="request to lodge 60 Jews in a camp"),
    ("I", "main-159"): Document("1942-08-04", True, note="13 persons sent to a camp"),
    ("I", "main-164"): Document("1942-08-07", True, note="twenty persons sent to a camp"),
    ("I", "main-180"): Document("1942-09-11", True, note="order to send 24 persons to Jasenovac - Stara Gradiška"),
    ("I", "main-184"): Document("1942-09-18", True, note="30 NOP members offered in exchange"),
    ("I", "main-188"): Document("1942-09-20", True, note="lists of 1,008 persons sent to Jasenovac"),
    ("I", "main-190"): Document("1942-09-28", True, note="persons sent to Jasenovac and Stara Gradiška"),
    ("I", "main-199"): Document("1942-10-08", True, note="Jews of Gradačac sent to a camp"),
    ("I", "main-203"): Document("1942-10-13", True, note="order to send 19 persons to a camp"),
    ("I", "main-210"): Document("1942-11-04", True, note="order to send 51 persons to a camp"),
    ("I", "main-221"): Document("1942-11-28", True, note="decisions requested for 14 persons sent to a camp"),
    ("I", "main-223"): Document("1942-12-04", True, note="order to send 19 Serbs to a camp"),
    ("I", "main-224"): Document("1942-12-13", True, note="decisions requested for 25 persons sent to Stara Gradiška"),
    ("I", "main-231"): Document("1942", True, note="194 Serbs sent to Stara Gradiška"),
    # ---- volume II ----------------------------------------------------------
    ("II", "main-245"): Document("1943-02-24", True, note="13 members of Partisan families to be sent to a camp"),
    ("II", "main-277"): Document("1943-09-16", True, note="persons from Srem located in various camps"),
    ("II", "main-293"): Document("1943-10-05", True, note="negotiations on an exchange of prisoners"),
    ("II", "main-295"): Document("1943-10-11", True, note="authorization to exchange five prisoners"),
    ("II", "main-298"): Document("1943-11-23", True, note="17 persons sent to Jasenovac"),
    ("II", "main-309"): Document("1944-01-21", True, note="50 prisoners listed for exchange"),
    ("II", "main-319"): Document("1944-03-16", True, note="Partisans and sympathizers to be exchanged"),
    ("II", "main-326"): Document("1944-04-27", True, note="report that the exchange at Pisarovina took place"),
    ("II", "main-329"): Document("1944-06-02", True, note="50 women sent from Stara Gradiška to Jasenovac"),
    ("II", "main-341"): Document("", True, note="10 prisoners taken for work at Mlaka (undated)"),
    ("II", "main-351"): Document("1944", True, note="99 women sent from Stara Gradiška"),
    ("II", "main-356"): Document("1944", False, note="parcel-office register whose rows carry their own fates, some added after the war"),
    # ---- volume III ---------------------------------------------------------
    ("III", "main-007"): Document("1941-07-12", True, note="eight Serbs on the first transport from Sarajevo to Gospić"),
    ("III", "main-009"): Document("1941-08-02", True, note="14 persons sent to Gospić"),
    ("III", "main-021"): Document("1941-11-04", True, note="299 Roma of the Rajlovac municipality for Jasenovac"),
    ("III", "main-026"): Document("1941-11-03", True, note="proposal to send 15 persons to Jasenovac"),
    ("III", "main-035"): Document("1941", False, note="Jewish prisoners 'who were in Jasenovac in 1941': a retrospective list"),
    ("III", "main-037"): Document("1942-02-12", True, note="order to send 17 Jews to Jasenovac - Stara Gradiška"),
    ("III", "main-060"): Document("1942-05-09", True, note="58 German Jewish emigrants proposed for Jasenovac"),
    ("III", "main-069"): Document("1942-06-30", True, note="26 persons proposed for a camp"),
    ("III", "main-070"): Document("1942-06-30", True, note="workshop roster of 113 tailors"),
    ("III", "main-076"): Document("1942-07-28", True, note="180 Jews proposed for a camp"),
    ("III", "main-077"): Document("1943-04-25", True, note="92 persons from Prijedor sent to a camp"),
    ("III", "main-082"): Document("1942-08-07", True, note="20 persons proposed for a camp"),
    ("III", "main-083"): Document("1942-08-08", True, note="27 persons proposed for a camp"),
    ("III", "main-090"): Document("1942", True, note="workshop roster of 80 tailors"),
    ("III", "main-092"): Document("1942-09-20", True, note="workshop roster of 42 tailors"),
    ("III", "main-096"): Document("1942", True, note="workshop roster of 121 tailors"),
    ("III", "main-097"): Document("1942-10-01", True, note="workshop roster of 139 tailors"),
    ("III", "main-100"): Document("1942-10-13", True, note="arrival of 20 persons at Stara Gradiška"),
    ("III", "main-102"): Document("1942-10-17", True, note="order to send 18 persons to a camp"),
    ("III", "main-103"): Document("1942-10-20", True, note="22 Partisans sent to a camp"),
    ("III", "main-105"): Document("1942-11-03", True, note="29 Serbs from villages near Slavonski Brod proposed for a camp"),
    ("III", "main-113"): Document("1942-12-01", True, note="workshop roster of 191 tailors"),
    ("III", "main-120"): Document("1942", True, note="roster of 49 in the tailoring workshop"),
    ("III", "main-121"): Document("1942", True, note="roster of 56 in workshop II"),
    ("III", "main-122"): Document("1942", True, note="roster of 53 prisoners"),
    ("III", "main-123"): Document("1942", True, note="roster of 29 prisoners"),
    ("III", "main-124"): Document("1942", True, note="incomplete roster, serials 81 to 104"),
    ("III", "main-125"): Document("1942", True, note="roster of 29 prisoners"),
    ("III", "main-126"): Document("1942", True, note="roster of 22 prisoners"),
    ("III", "main-127"): Document("1942", True, note="roster of 22 prisoners"),
    ("III", "main-128"): Document("1942", True, note="roster of 50 prisoners"),
    ("III", "main-145"): Document("1943-06-01", True, note="workshop roster of 181 tailors"),
    ("III", "main-146"): Document("1943-06-09", True, note="women moved from Stara Gradiška to Jasenovac"),
    ("III", "main-147"): Document("1943-06-23", True, note="ten women moved from Stara Gradiška to Jasenovac"),
    ("III", "main-154"): Document("1943", True, note="dental infirmary day-book of Stara Gradiška"),
    ("III", "main-156"): Document("1943-07-30", True, note="communists and sympathizers listed for exchange"),
    ("III", "main-157"): Document("1943-07-30", True, note="communists and sympathizers listed for exchange"),
    ("III", "main-158"): Document("1943-08-01", True, note="workshop roster of 132 tailors"),
    ("III", "main-191"): Document("1944", True, note="women whose sentence was about to expire"),
    ("III", "main-192"): Document("1944", True, note="women whose sentence had expired"),
    ("III", "main-193"): Document("1944-06", True, note="daily reports on the women, June 1944"),
    ("III", "main-196"): Document("1944-07-14", True, note="order releasing 170 persons for Pavelić's birthday"),
    ("III", "main-197"): Document("1944-07", True, note="daily reports on the women, July 1944"),
    ("III", "main-203"): Document("1944-08", True, note="daily reports on the women, August 1944"),
    ("III", "main-206"): Document("1944-10", True, note="daily reports on the women, October 1944"),
    ("III", "main-211"): Document("1944-11", True, note="daily reports on the women, November 1944"),
    ("III", "main-247"): Document("1941-11-11", True, note="freemasons held in Jasenovac - Stara Gradiška"),
    ("III", "main-248"): Document("1946-04-23", False, post_war=True, note="1946 commission report on an exhumation of the killed"),
    # the appendices: post-war lists of the killed, village by village
    ("III", "prilog-001"): Document("", False, True, "Kukunjevci", "prisoners of Kukunjevci killed"),
    ("III", "prilog-002"): Document("", False, True, None, "Jews taken to Jasenovac-Sajmište"),
    ("III", "prilog-003"): Document("", False, True, None, "Jews killed at Jadovno"),
    ("III", "prilog-005"): Document("", False, True, "Čenkovo", "families of Čenkovo who disappeared"),
    ("III", "prilog-006"): Document("", False, True, "Paučje", "persons of Paučje killed"),
    ("III", "prilog-009"): Document("", False, True, None, "Slovenes killed"),
    ("III", "prilog-010"): Document("", False, True, None, "persons of the Derventa municipality killed"),
    ("III", "prilog-011"): Document("", False, True, None, "Jews and Roma of the Vinkovci area killed"),
    ("III", "prilog-012"): Document("", False, True, None, "persons of the Daruvar municipality killed"),
    ("III", "prilog-013"): Document("", False, True, None, "persons of six villages near Ruma taken away"),
    ("III", "prilog-014"): Document("", False, True, None, "persons of Ruma killed (a town)"),
    ("III", "prilog-015"): Document("", False, True, "Jamena", "Roma of Jamena taken away"),
    ("III", "prilog-016"): Document("", False, True, "Adaševci", "persons of Adaševci taken away"),
    ("III", "prilog-017"): Document("", False, True, "Jamena", "persons of Jamena driven away"),
}


def document(volume: str, key: str) -> Optional[Document]:
    return DOCUMENTS.get((volume, key))


def alive_year(volume: str, key: str) -> Optional[int]:
    """The year the document attests its people alive in, or None."""
    d = DOCUMENTS.get((volume, key))
    if d is None or not d.alive or not d.date:
        return None
    return int(d.date[:4])


def is_post_war(volume: str, key: str) -> bool:
    d = DOCUMENTS.get((volume, key))
    return bool(d and d.post_war)
