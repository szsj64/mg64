"""The books, where they are, what pins them, and who else used them.

``jms_tags`` are the Jasenovac Memorial Site's own abbreviations for the book
(or for the same author's later compilation of the same people), from the
Site's key at https://www.jusp-jasenovac.hr/Default.aspx?sid=6054.
A book the list itself cites is linked and shown like any other,
but is not counted as an independent check of a list record that cites it
(:func:`analysis.verifiability.cited_by_the_list`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class Book:
    id: str
    title: str
    author: str
    year: int
    #: every file the book is read from, as (url, SHA-256)
    files: Tuple[Tuple[str, str], ...]
    script: str                      # "latin" | "cyrillic"
    jms_tags: Tuple[str, ...] = ()
    note: str = ""


BOOKS = {
    "tulekovic": Book(
        "tulekovic",
        "Knjiga iz tišine: ustaški zločin genocida u selu Međeđa, 1941-1945. godine",
        "Tanja Tuleković", 2012,
        (("https://znaci.org/00003/tanja_tulekovic.pdf",
          "6a6afa454bc995f16b65085b9f13325bfb980a526878a0ad00f8b4c459a65a86"),),
        "cyrillic", ("sam-bd",),
        "two lists: the victims of Međeđa as taken from Samardžija, "
        "Bosanskodubičko područje u NOR-u (1984), and the author's own "
        "supplement of 2008; the 'deserted households' lists are heads of "
        "household, not victims, and are not read"),
    "lukic": Book(
        "lukic", "Rat i djeca Kozare", "Dragoje Lukić", 1979,
        (("https://znaci.org/00001/106_7.htm",
          "df7cf0319dd1844ee1956509d0db7644856a5a881a068af6790191d5acc254de"),
         ("https://znaci.org/00001/106_8.htm",
          "a00227fe9de4012f939026bb17b203c179e1b49010d2caa550d134cb47d8bfec")),
        "latin", ("lukic", "dl-kd"),
        "the children of Kozara killed 1941-45 (ch. VI, by municipality and "
        "village, with the book's own count at every heading) and those who fell "
        "as fighters (ch. VII, read as a separate list).  JMS cites the same "
        "author's later compilation of the same children (LUKIĆ, 2000) and his "
        "1973 book (DL-KD), so a JMS record citing either is not checked by it."),
    "dizdarevic": Book(
        "dizdarevic", "Radnički pokret i NOR Dervente (Dokumenti i sjećanja)",
        "Midhat Dizdarević", 1972,
        (("https://znaci.org/00003/827.pdf",
          "687e3a916c1b65ac3bd906f68fc0f2bcc65e31e327512d800e32b261bbc8bf2e"),),
        "latin", ("md-der", "md-rev"),
        "three numbered lists: victims of fascist terror of the Derventa "
        "municipality by local community, its fallen fighters, and its former "
        "political prisoners, internees and deportees -- the last with where "
        "each was held and whether the book says they are living"),
    "baic": Book(
        "baic", "Kotar Vrginmost u NO borbi 1941-1945", "Dušan Baić", 1980,
        (("https://znaci.org/00001/142_60.pdf",
          "fad039c5b6617710fb7313abcce7bdc1f1efcb63a725bdba8fc655dcc53d59c4"),),
        "latin", ("vrg-žj", "vrg-zj"),
        "the victims of the Vrginmost district, village by village"),
    "miljkovic": Book(
        "miljkovic", "Stradanja u Cazinskoj krajini i antifašistička borba (1941-1945)",
        "Dušan D. Miljković", 2011,
        (("https://znaci.org/00003/587.pdf",
          "7a653901baaaa188edc76c484642ba512106c1757776383c8cc73eeda867c8f2"),),
        "latin", (),
        "the Serb civilians and fighters of the Cazin district killed 1941-45, "
        "by village; no death place is printed"),
}
