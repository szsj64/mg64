# -*- coding: utf-8 -*-
"""Registry of the znaci.org name rosters this package rebuilds from the web.

This is the same kind of file as :mod:`acquire.books`, and it exists for the
same reason: a rebuild should either reproduce the corpus this study used or
say loudly that it did not.  Every entry below names a published book, the
URLs its scan is served under, and a SHA-256, byte count and page count for
each of those files that were obtained by fetching them, not by trusting a
catalog.  Nothing is pinned here that has not been downloaded and hashed.

WHAT THESE ROSTERS ARE
----------------------
Biblioteka Znaci (znaci.org) is a volunteer digital library of Yugoslav
Second World War literature.  Among the several thousand titles it serves are
unit monographs and district memorial books that print, usually as an
appendix, a nominal list: every fighter of a brigade, or every inhabitant of a
district killed in the war.  Forty-six such lists are registered here, holding
roughly 160,000 person entries between them.

They are not all the same kind of document, and the difference decides what a
link to one of them may be taken to mean.  :attr:`Roster.kind` records it:

``combat``
    A unit's own roll -- its members, its fallen, or both.  A person named in
    such a list died, or served, as a combatant.  A match between a brigade
    roster and a camp register is therefore not a corroboration of a camp
    death; it is the combat-deaths question that :mod:`analysis.combat_deaths`
    already treats, and the two must not be pooled.  Thirty-eight of the
    forty-six are of this kind.
``victim``
    A register of civilians killed outside combat, compiled by locality.  Four
    are of this kind.
``mixed``
    A volume that prints both, under separate headings, in the same covers.
    Four are of this kind, and for those the heading a name was found under is
    part of the record: the distinction is the book's own, and dropping it
    would manufacture an ambiguity the page does not have.

WHAT IS DEPOSITED HERE AND WHAT IS NOT
--------------------------------------
Nothing under ``BUILD`` is distributed with this package.  The scans belong to
their publishers and the records derived from them name identifiable people;
what is published is the code that reconstructs them from public URLs.

THE FOUR EXCLUSIONS
-------------------
Four holdings of the independent extraction are deliberately absent, and
:data:`EXCLUDED` records each one with its reason.  Briefly: znaci.org ids
510, 512 and 513 are Miletić's three Jasenovac volumes, which this project
parses for itself in :mod:`acquire.miletic`, and znaci.org 191_4 is Romano,
which :mod:`sources.romano` already loads.  Reading either of them twice would
put the same book on both sides of a linkage and count its agreement with
itself as evidence.

PROVENANCE OF THE METADATA
--------------------------
Author and title come from the book's own znaci.org landing page where it has
one, and from the scan's title page where it does not; eleven of the Slovene
volumes are served without a landing page at their id.  ``predecessor_records``
is how many records an earlier, separate pass over the same file produced.  It
is recorded as a sanity check with a known provenance, not as a target: this
package's own parse is the number that counts, and where the two disagree the
disagreement is the finding.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

#: Repository root: this file is ``<root>/code/acquire/znaci/rosters.py``.
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
BUILD = os.environ.get("JRL_BUILD", os.path.join(ROOT, "build"))


@dataclass(frozen=True)
class Part:
    """One file as znaci.org serves it.

    Several of these books are split into per-chapter or per-district files
    rather than served whole, so a roster is a sequence of parts and not a
    single PDF.  The pins are facts about one particular digital copy;
    ``pages_pdf`` is absent for the one source served as HTML.
    """

    url: str
    sha256: str
    size_bytes: int
    pages_pdf: Optional[int] = None
    #: The book's own name for this part, where it prints one.
    label: Optional[str] = None

    @property
    def filename(self) -> str:
        """Basename on znaci.org, which is unique across the whole site and is
        therefore usable as a cache key without a per-roster subdirectory."""
        return self.url.rsplit("/", 1)[1]

    @property
    def path(self) -> str:
        return os.path.join(BUILD, "pdf", self.filename)


@dataclass(frozen=True)
class Roster:
    id: str                     # the independent extraction's slug, kept so that
                                # its outputs remain citable against this one
    kind: str                   # "combat" | "victim" | "mixed"; see the module
                                # docstring, which explains why it matters
    script: str                 # "latin" | "cyrillic" | "slovene"
    title: str                  # of the printed book
    parts: tuple                # of Part, in the order the book is served
    predecessor_records: int
    author: Optional[str] = None        # None where the book is a collective work
    landing_url: Optional[str] = None   # znaci.org page carrying the contents
    notes: str = ""

    @property
    def size_bytes(self) -> int:
        return sum(p.size_bytes for p in self.parts)

    @property
    def pages_pdf(self) -> Optional[int]:
        """Total page count, or None if any part is not a PDF."""
        if any(p.pages_pdf is None for p in self.parts):
            return None
        return sum(p.pages_pdf for p in self.parts)

    @property
    def citation(self) -> str:
        return f"{self.author}, {self.title}" if self.author else self.title


#: Registered rosters, keyed by :attr:`Roster.id`.
ROSTERS: Dict[str, Roster] = {}

#: Holdings of the independent extraction that are deliberately NOT registered.
#: Each maps its znaci.org id to the reason, because an exclusion that is not
#: written down looks like an oversight and invites someone to "fix" it.
EXCLUDED: Dict[str, str] = {
    "510": "Miletić, Koncentracioni logor Jasenovac, knj. I -- parsed by "
           "acquire.miletic as knjiga1. Registering it here as well would put "
           "the same edition on both sides of a linkage.",
    "512": "Miletić, knj. III, including its 23,661-entry REGISTAR LIČNIH "
           "IMENA. The register is used, but as a parse-recall instrument in "
           "analysis.validate_parse rather than as a source: it prints names "
           "and printed-page numbers and nothing else, so it can corroborate "
           "no link, and acquire.miletic.register builds it already.",
    "513": "Miletić, knj. II -- parsed by acquire.miletic as knjiga2. This is "
           "the volume whose scan is missing a leaf before Br. 356, so the copy "
           "acquire.books pins is the one whose defect is documented; a second "
           "unpinned fetch of the same file would not be.",
    "191_4": "Romano, Jevreji Jugoslavije 1941-1945 -- loaded by "
             "sources.romano. The independent extraction's own parse of it is "
             "retained outside this repository as an independent second "
             "reading, which is what makes it useful; folding it in would "
             "destroy exactly that independence.",
}


def _add(r: Roster) -> Roster:
    if r.id in ROSTERS:
        raise ValueError(f"duplicate roster id {r.id!r}")
    ROSTERS[r.id] = r
    return r


def get(rid: str) -> Roster:
    try:
        return ROSTERS[rid]
    except KeyError:
        if rid in EXCLUDED:
            raise KeyError(f"{rid} is deliberately excluded: {EXCLUDED[rid]}")
        raise KeyError(f"unknown roster {rid!r}") from None


def all_rosters() -> List[Roster]:
    return [ROSTERS[k] for k in sorted(ROSTERS)]


def by_kind(kind: str) -> List[Roster]:
    return [r for r in all_rosters() if r.kind == kind]


def resolve(ids) -> List[Roster]:
    """`ids` may be empty/None (= all), a single id, or an iterable of ids."""
    if not ids:
        return all_rosters()
    if isinstance(ids, str):
        ids = [ids]
    return [get(i) for i in ids]


# --------------------------------------------------------------------------
# COMBAT -- 38 rosters.
# A unit's own roll: its members, its fallen, or both. A
# person named here served or died as a combatant, so a link between
# one of these and a camp register is the combat-deaths question and
# not a corroborated camp death. See analysis.combat_deaths, and do
# not pool the two.
# --------------------------------------------------------------------------

_add(Roster(
    id='108_21',
    kind='combat',
    script='latin',
    author='Mirko Novović and Stevan Petković',
    title='Prva dalmatinska proleterska brigada',
    landing_url='https://znaci.org/00001/108.htm',
    predecessor_records=2164,
    parts=(
        Part(
            url='https://znaci.org/00001/108_21.pdf',
            sha256='7d933411bf3ff8f967b00bba79742089bae15c04e0981ccf4cc9a902a971e210',
            size_bytes=2120898,
            pages_pdf=123,
        ),
    ),
    notes=("Numbered roster of the fallen; the book's own heading states "
           '2,229.'),
))

_add(Roster(
    id='133_15',
    kind='combat',
    script='latin',
    author='Milorad Gončin',
    title='Druga krajiška udarna brigada',
    landing_url='https://znaci.org/00001/133.htm',
    predecessor_records=1566,
    parts=(
        Part(
            url='https://znaci.org/00001/133_15.pdf',
            sha256='9713682adb458939424f943cd53f0f3982c4d54f5ca343304d9994232578328b',
            size_bytes=983665,
            pages_pdf=70,
        ),
    ),
))

_add(Roster(
    id='137_34',
    kind='combat',
    script='latin',
    author='Jovo Popović',
    title='Prva lička proleterska brigada “Marko Orešković”',
    landing_url='https://znaci.org/00001/137.htm',
    predecessor_records=9851,
    parts=(
        Part(
            url='https://znaci.org/00001/137_34.pdf',
            sha256='f8a141f5a20d442027a23029dfc32531cd92ab26d5496dd68b86a73c41716664',
            size_bytes=2482953,
            pages_pdf=366,
        ),
    ),
    notes=('The reference extraction cataloged this file as a Cyrillic '
           'register of civilian victims of Chetnik terror. It is neither. '
           'Its first page reads “Spisak boraca Prve proleterske brigade '
           '»Marko Orešković Krntija«”, it is set in Latin, and the roster '
           "is of the brigade's own fighters, 10,148 names by the compiler's "
           'own count. The landing page agrees. Corrected here because the '
           'kind of list decides how a match to it may be read, and 9,851 '
           'records is the third largest holding in this set.'),
))

_add(Roster(
    id='140_14',
    kind='combat',
    script='cyrillic',
    author='Rudi Petovar and Savo Trikić',
    title='Šesta proleterska istočnobosanska brigada',
    landing_url='https://znaci.org/00001/140.htm',
    predecessor_records=235,
    parts=(
        Part(
            url='https://znaci.org/00001/140_14.pdf',
            sha256='953893e1c357675ae58eb58f7f799977fb9bc6161f53ac8c3661e9485987cecd',
            size_bytes=255801,
            pages_pdf=29,
        ),
    ),
    notes='A supplementary list of the fallen, thirty pages.',
))

_add(Roster(
    id='148',
    kind='combat',
    script='cyrillic',
    author='Blažo Janković',
    title='Četvrta proleterska crnogorska brigada',
    landing_url='https://znaci.org/00001/148.htm',
    predecessor_records=2091,
    parts=(
        Part(
            url='https://znaci.org/00001/148.pdf',
            sha256='9ad98fa731073b8bd1ad2effd5f29ddcb59df79f3e1aa4f8a043867218884316',
            size_bytes=11963753,
            pages_pdf=656,
        ),
    ),
))

_add(Roster(
    id='160_110',
    kind='combat',
    script='latin',
    author='Đorđe Orlović',
    title='Druga lička proleterska brigada',
    landing_url='https://znaci.org/00001/160.htm',
    predecessor_records=8896,
    parts=(
        Part(
            url='https://znaci.org/00001/110_7.pdf',
            sha256='fa559c96d7ee89910830d5375c05697ef0e84a1415fe16732c322b5617f9569e',
            size_bytes=1161382,
            pages_pdf=133,
        ),
        Part(
            url='https://znaci.org/00001/110_8.pdf',
            sha256='879cf530b8756ddad97f00a18e77eecf70d22d308b8de4f2e7087cd49f1a7934',
            size_bytes=1878277,
            pages_pdf=193,
        ),
        Part(
            url='https://znaci.org/00001/160_21.pdf',
            sha256='d00a6a4b9dc53a94ccb6dc79de9ba95613e80f52c8ff422f5f82d58dbe57984c',
            size_bytes=626133,
            pages_pdf=56,
        ),
    ),
    notes=('Three files from two different books: one part of the brigade '
           'monograph and two of a separate title. Casualties and survivors '
           'together.'),
))

_add(Roster(
    id='163_10',
    kind='combat',
    script='latin',
    author='Ljubo Borojević, D. Samardžija and R. Bašić',
    title='Peta kozaračka brigada',
    landing_url='https://znaci.org/00001/163.htm',
    predecessor_records=1020,
    parts=(
        Part(
            url='https://znaci.org/00001/163_10.pdf',
            sha256='148a8eb1e2e8ee9038722b8a10de13d771ad56dbeb9d29f9b7c7b48ce2ea07ad',
            size_bytes=428156,
            pages_pdf=53,
        ),
    ),
    notes='Alphabetical roster of the fallen plus a supplement.',
))

_add(Roster(
    id='164_14',
    kind='combat',
    script='latin',
    author='Žarko Vidović',
    title='Treća proleterska brigada',
    landing_url='https://znaci.org/00001/164.htm',
    predecessor_records=892,
    parts=(
        Part(
            url='https://znaci.org/00001/164_14.pdf',
            sha256='347425c213e13e3f28bdd6f2d0c568fb3139955482e8986288223c5629074b0b',
            size_bytes=424162,
            pages_pdf=72,
        ),
    ),
))

_add(Roster(
    id='183_15',
    kind='combat',
    script='latin',
    author='Mišo Leković',
    title='Ofanziva proleterskih brigada u leto 1942',
    landing_url='https://znaci.org/00001/183.htm',
    predecessor_records=352,
    parts=(
        Part(
            url='https://znaci.org/00001/183_15.pdf',
            sha256='096b7e7b25bab9ca75fe641c555847b49a0755c57729e5c7777be1e1dda661b8',
            size_bytes=193544,
            pages_pdf=14,
        ),
    ),
    notes=("Those killed in the western Bosnian offensive; an operation's "
           "casualties rather than one unit's roll."),
))

_add(Roster(
    id='186_2',
    kind='combat',
    script='cyrillic',
    title='Sedma krajiška brigada: sjećanja boraca i spisak boraca brigade, knj. 2',
    landing_url='https://znaci.org/00001/186.htm',
    predecessor_records=4119,
    parts=(
        Part(
            url='https://znaci.org/00001/186_2.pdf',
            sha256='003cb30203a0b240445291b922f2bf172888e300bbb4bcf6da8de8b93cc86635',
            size_bytes=1916596,
            pages_pdf=229,
        ),
    ),
    notes=('Only 186_2 is a roster. 186_1 is the memoir volume and is not '
           'fetched.'),
))

_add(Roster(
    id='1pb',
    kind='combat',
    script='cyrillic',
    title='Prva proleterska brigada, knj. 4: spisak boraca',
    landing_url='https://znaci.org/00001/97.htm',
    predecessor_records=14201,
    parts=(
        Part(
            url='https://znaci.org/00001/97_1.pdf',
            sha256='bf49bf8b1a2c75b8ce38fa534ddbb24f81663b127de064d4698c906c1724f02f',
            size_bytes=1925447,
            pages_pdf=309,
        ),
        Part(
            url='https://znaci.org/00001/97_2.pdf',
            sha256='b30e03333ea79c9b0e618e7c53c8d458d94daaa50a7dc6629a8d66425c4c1695',
            size_bytes=2049163,
            pages_pdf=355,
        ),
        Part(
            url='https://znaci.org/00001/97_3.pdf',
            sha256='75d902d74ea538646731dbbc92ae548fb78f2185d060d9d1eec5997aef25cbda',
            size_bytes=2303480,
            pages_pdf=400,
        ),
        Part(
            url='https://znaci.org/00001/97_4.pdf',
            sha256='4a05d0da117de7f8975caa3be548db492069db34a77ab83dc12ca08b73974834',
            size_bytes=112049,
            pages_pdf=7,
        ),
    ),
    notes=('Carries a hand-labeled ground truth in the independent extraction, '
           'which makes it one of the two rosters whose field extraction can '
           'be scored.'),
))

_add(Roster(
    id='205_3',
    kind='combat',
    script='cyrillic',
    title='Treća proleterska sandžačka brigada: sećanja boraca, knj. 2',
    landing_url='https://znaci.org/00001/205.htm',
    predecessor_records=895,
    parts=(
        Part(
            url='https://znaci.org/00001/205_3.pdf',
            sha256='615e95927f5c86872fdc3be37cd8ea697936de8f44b1fad311418d117341652d',
            size_bytes=568757,
            pages_pdf=71,
        ),
    ),
))

_add(Roster(
    id='206_3',
    kind='combat',
    script='cyrillic',
    title='Treća proleterska sandžačka brigada: sećanja boraca, knj. 3',
    landing_url='https://znaci.org/00001/206.htm',
    predecessor_records=1354,
    parts=(
        Part(
            url='https://znaci.org/00001/206_3.pdf',
            sha256='3dcfac9fdb1e6090fcb8ab5d3e34c276dc407e02439fda8d7becd18ee2d461a5',
            size_bytes=824521,
            pages_pdf=112,
        ),
    ),
    notes='The fallen, numbered by battalion.',
))

_add(Roster(
    id='287',
    kind='combat',
    script='cyrillic',
    title='Četvrta proleterska: zbornik sjećanja, knj. 2',
    landing_url='https://znaci.org/00001/287.htm',
    predecessor_records=1011,
    parts=(
        Part(
            url='https://znaci.org/00001/287.pdf',
            sha256='0748259d3b0b5d2af65b13d444e2d1ad0f3938fef9534a30d6015a3284b36fc3',
            size_bytes=12459673,
            pages_pdf=609,
        ),
    ),
    notes=('A tabular roster set across facing pages, which is a layout no '
           'other file here uses.'),
))

_add(Roster(
    id='31',
    kind='combat',
    script='latin',
    title='Treća krajiška brigada: sjećanja boraca',
    landing_url='https://znaci.org/00001/31.htm',
    predecessor_records=1312,
    parts=(
        Part(
            url='https://znaci.org/00001/31_263.htm',
            sha256='eb81e05599660a245664a31bab06b178bff1282a538ee97606361948bdc8c221',
            size_bytes=322602,
        ),
    ),
    notes=('The only source in this set served as HTML rather than as a '
           'scan, so it has no OCR layer and no page count.'),
))

_add(Roster(
    id='33_21',
    kind='combat',
    script='latin',
    title='Druga dalmatinska brigada (monografija)',
    landing_url='https://znaci.org/00001/33.htm',
    predecessor_records=642,
    parts=(
        Part(
            url='https://znaci.org/00001/33_21.pdf',
            sha256='c736b5afd91ba952062a87f474c82326df7eb944faf1a6a54b951e96574aad42',
            size_bytes=159452,
            pages_pdf=19,
        ),
    ),
    notes=('A command roster: nineteen pages of appointments and service '
           'dates, with no birth data at all.'),
))

_add(Roster(
    id='382',
    kind='combat',
    script='latin',
    author='Miloš Vuksanović',
    title='Prva proleterska brigada',
    landing_url='https://znaci.org/00003/382.htm',
    predecessor_records=1196,
    parts=(
        Part(
            url='https://znaci.org/00003/382.pdf',
            sha256='2f964f11b772e70b47c891ee1d3eb0c942b56e109383d6c6dd8ff2e52d8e733c',
            size_bytes=34535857,
            pages_pdf=568,
        ),
    ),
    notes='Two-column paragraph entries, not a table.',
))

_add(Roster(
    id='383',
    kind='combat',
    script='latin',
    author='Ljuban Đurić',
    title='Osma banijska NOU brigada',
    landing_url='https://znaci.org/00003/383.htm',
    predecessor_records=1073,
    parts=(
        Part(
            url='https://znaci.org/00003/383.pdf',
            sha256='4ef864c7eae2d8ebe7757060be69145525400ddacc99b7197d62c3c48e0e3fa2',
            size_bytes=25735652,
            pages_pdf=315,
        ),
    ),
))

_add(Roster(
    id='394',
    kind='combat',
    script='latin',
    title='Treća krajiška brigada: zbornik sjećanja, knj. 3',
    landing_url='https://znaci.org/00003/394.htm',
    predecessor_records=6279,
    parts=(
        Part(
            url='https://znaci.org/00003/394.pdf',
            sha256='c92f4a83e09df406c48751b65a81973d326e37a2a1c096b18a1a32e79e2f29f2',
            size_bytes=11756412,
            pages_pdf=1080,
        ),
    ),
    notes='Alphabetical members with paragraph biographies.',
))

_add(Roster(
    id='3kp',
    kind='combat',
    script='latin',
    author='Savo Trikić',
    title='Treća krajiška proleterska brigada',
    landing_url='https://znaci.org/00001/224.htm',
    predecessor_records=2295,
    parts=(
        Part(
            url='https://znaci.org/00001/224_18.pdf',
            sha256='760ec2dddf67e67d7777a7702bf58177decd64d7b25f4608677c825a290851b4',
            size_bytes=1615540,
            pages_pdf=130,
        ),
    ),
    notes=("Served as 224_18.pdf; the independent extraction's own slug is kept "
           'because its outputs are cited by it.'),
))

_add(Roster(
    id='499',
    kind='combat',
    script='latin',
    title='Beogradski bataljon Prve proleterske brigade 1941–1945',
    landing_url='https://znaci.org/00003/499.htm',
    predecessor_records=2239,
    parts=(
        Part(
            url='https://znaci.org/00003/499.pdf',
            sha256='a7bf6d0139303ce53e761ccde85b47404ebd4d5fdf5acecbc59a7fccfb9f57c0',
            size_bytes=50886939,
            pages_pdf=464,
        ),
    ),
    notes='Two-column paragraph biographies.',
))

_add(Roster(
    id='544',
    kind='combat',
    script='latin',
    author='Vladimir-Dušan Matetić',
    title='14. primorsko-goranska brigada',
    landing_url='https://znaci.org/00003/544.htm',
    predecessor_records=692,
    parts=(
        Part(
            url='https://znaci.org/00003/544.pdf',
            sha256='bf8916d3888c2ef82c2e0330f1ccfcf31dd1f5852c3c220c20afdaded9e09ccd',
            size_bytes=6927675,
            pages_pdf=270,
        ),
    ),
    notes='Alphabetical register of the fallen.',
))

_add(Roster(
    id='63_23',
    kind='combat',
    script='latin',
    author='Ljuban Đurić',
    title='Sedma banijska brigada “Vasilj Gaćeša”',
    landing_url='https://znaci.org/00001/63.htm',
    predecessor_records=1088,
    parts=(
        Part(
            url='https://znaci.org/00001/63_23.pdf',
            sha256='bf0c7a5cf8ca8c1d59777858d90c88c3e14ce7913930811e2f44424c3e09bff8',
            size_bytes=471036,
            pages_pdf=69,
        ),
    ),
))

_add(Roster(
    id='69_14',
    kind='combat',
    script='latin',
    author='Todor Radošević',
    title='Trinaesta proleterska brigada “Rade Končar”',
    landing_url='https://znaci.org/00001/69.htm',
    predecessor_records=8288,
    parts=(
        Part(
            url='https://znaci.org/00001/69_14.pdf',
            sha256='ec61762ee862a153269106e4887e888769af7dc4f7fc37e8b4661f43deefb2ef',
            size_bytes=1313454,
            pages_pdf=109,
        ),
    ),
))

_add(Roster(
    id='707_1',
    kind='combat',
    script='cyrillic',
    title='Peta proleterska crnogorska brigada: zbornik sjećanja, knj. 2',
    landing_url='https://znaci.org/00003/707.htm',
    predecessor_records=1102,
    parts=(
        Part(
            url='https://znaci.org/00003/707_1.pdf',
            sha256='3b2e9644d90842e9a290adb541e6789ddfbf7c77078d786202a7ae9c556f94b9',
            size_bytes=1712555,
            pages_pdf=79,
        ),
    ),
))

_add(Roster(
    id='767',
    kind='combat',
    script='slovene',
    title='Cankarjeva brigada',
    predecessor_records=2895,
    parts=(
        Part(
            url='https://znaci.org/00003/767.pdf',
            sha256='651b42e79fe568969afe2cabd60d74787710ffaa06b52953a980b95d2eb99045',
            size_bytes=15905470,
            pages_pdf=910,
        ),
    ),
    notes=('Slovene. A two-column “Seznam” of members followed by a “Padli” '
           'list of the fallen — the pattern most of the Slovene volumes '
           'follow.'),
))

_add(Roster(
    id='769',
    kind='combat',
    script='slovene',
    title='Prekomorska brigada',
    predecessor_records=313,
    parts=(
        Part(
            url='https://znaci.org/00003/769.pdf',
            sha256='c5a04e2d5631efff1256eae9cfd7fe64b7f41e3c2e0813c75dab3a5fb78059fb',
            size_bytes=8696253,
            pages_pdf=399,
        ),
    ),
    notes='Slovene; surnames set in full capitals.',
))

_add(Roster(
    id='782',
    kind='combat',
    script='slovene',
    title='Gubčeva brigada',
    predecessor_records=3011,
    parts=(
        Part(
            url='https://znaci.org/00003/782.pdf',
            sha256='fee19130e853c5d4c1f8731e079aaa80f36f5a57cd9fd899064c4d3dc7352825',
            size_bytes=15800972,
            pages_pdf=1077,
        ),
    ),
    notes='Slovene.',
))

_add(Roster(
    id='787',
    kind='combat',
    script='slovene',
    title='Tomšičeva brigada II',
    predecessor_records=1655,
    parts=(
        Part(
            url='https://znaci.org/00003/787.pdf',
            sha256='5f40582418e8197712841507ea107707ad5ccf8a7b33c2013e511d3c9416cdf5',
            size_bytes=33239495,
            pages_pdf=941,
        ),
    ),
    notes='Slovene; one line per person.',
))

_add(Roster(
    id='788',
    kind='combat',
    script='slovene',
    title='Tomšičeva brigada IV',
    predecessor_records=5240,
    parts=(
        Part(
            url='https://znaci.org/00003/788.pdf',
            sha256='43dcd2877dcfe0ab325a94d70b6a0b267850cd534038a3fe959f1923c99005da',
            size_bytes=19304947,
            pages_pdf=746,
        ),
    ),
    notes='Slovene.',
))

_add(Roster(
    id='811',
    kind='combat',
    script='slovene',
    title='Istrski odred',
    predecessor_records=1276,
    parts=(
        Part(
            url='https://znaci.org/00003/811.pdf',
            sha256='fb9831569978884a55b2862910c0fed13af26b2547451a45fe545ab246b637e8',
            size_bytes=17031818,
            pages_pdf=901,
        ),
    ),
    notes=('Slovene, and the richest per entry in this set: full birth dates '
           'rather than a year.'),
))

_add(Roster(
    id='813',
    kind='combat',
    script='slovene',
    title='Šercerjeva brigada',
    predecessor_records=647,
    parts=(
        Part(
            url='https://znaci.org/00003/813.pdf',
            sha256='9a75428e6415729320863ff786a40b8f74fbe6e0242f227d35d39c5dae02c6ba',
            size_bytes=17102912,
            pages_pdf=550,
        ),
    ),
    notes='Slovene.',
))

_add(Roster(
    id='816',
    kind='combat',
    script='slovene',
    title='Peta prekomorska brigada',
    predecessor_records=256,
    parts=(
        Part(
            url='https://znaci.org/00003/816.pdf',
            sha256='408c914512c9256436c4cdaa15ff7abf837014f5b9cd2f5ab42bf79568fa6341',
            size_bytes=29800301,
            pages_pdf=342,
        ),
    ),
    notes='Slovene; the fallen tabulated by battalion.',
))

_add(Roster(
    id='825',
    kind='combat',
    script='slovene',
    title='Gradnikova (Goriška) brigada',
    predecessor_records=798,
    parts=(
        Part(
            url='https://znaci.org/00003/825.pdf',
            sha256='31a5c2b351b396d1fdb020d6b9abbae2b373ffe45c195d86909ff695276c10e7',
            size_bytes=19289123,
            pages_pdf=888,
        ),
    ),
    notes='Slovene.',
))

_add(Roster(
    id='835',
    kind='combat',
    script='latin',
    title='Turopoljsko-posavski partizanski odred',
    predecessor_records=115,
    parts=(
        Part(
            url='https://znaci.org/00003/835.pdf',
            sha256='1133432f6b6e3bfcd8f7d5b5ff9ac9d7e430b3be1097e4231ff1c72abde30299',
            size_bytes=4166679,
            pages_pdf=32,
        ),
    ),
    notes='Short biographies over four pages; the smallest file here.',
))

_add(Roster(
    id='94_5',
    kind='combat',
    script='cyrillic',
    author='Rade Zorić',
    title='Četvrta krajiška NOU brigada',
    landing_url='https://znaci.org/00001/94.htm',
    predecessor_records=1666,
    parts=(
        Part(
            url='https://znaci.org/00001/94_5.pdf',
            sha256='74e556067b628a79450ee0338493361db0164535a3790cd6a956310e1050cfa5',
            size_bytes=1481443,
            pages_pdf=131,
        ),
    ),
    notes='The fallen, the deceased and the missing in one list.',
))

_add(Roster(
    id='bs',
    kind='combat',
    script='latin',
    author='Viktor Kučan',
    title='Borci Sutjeske',
    landing_url='https://znaci.org/00001/129.htm',
    predecessor_records=19501,
    parts=(
        Part(
            url='https://znaci.org/00001/129_4.pdf',
            sha256='5d0bf1aad6f64b383f516f7cbf1daed9b7726b09ccd851545c8294919458029e',
            size_bytes=75418,
            pages_pdf=2,
        ),
        Part(
            url='https://znaci.org/00001/129_5.pdf',
            sha256='fd960352df3e5c1aa2879f125ae46d41427f33ea82307bfa184d3b0947f814d2',
            size_bytes=433574,
            pages_pdf=34,
        ),
        Part(
            url='https://znaci.org/00001/129_6.pdf',
            sha256='16bcdb541ca877cd8d0377289ba4188c37e1b51ef11acef41b94aab4a1425718',
            size_bytes=237701,
            pages_pdf=14,
        ),
        Part(
            url='https://znaci.org/00001/129_7.pdf',
            sha256='0180c4beb587a9376cb2e083b870a5a2f7f62fbc5ad157ae0772a27ea5fcd387',
            size_bytes=193373,
            pages_pdf=9,
        ),
        Part(
            url='https://znaci.org/00001/129_8.pdf',
            sha256='32cbe6fe70316d00a3d733e209edc34479f62cd91357e41d1a36580e04530383',
            size_bytes=201304,
            pages_pdf=10,
        ),
        Part(
            url='https://znaci.org/00001/129_9.pdf',
            sha256='d3eaf2107d93488ca4030b59fe7126909d467fc94c0479f659a06393ff93a040',
            size_bytes=195359,
            pages_pdf=9,
        ),
        Part(
            url='https://znaci.org/00001/129_10.pdf',
            sha256='98d57388df37450a4ff41063bf2a02aa9bc98141429774c3637af7ec36d16c08',
            size_bytes=1263921,
            pages_pdf=110,
        ),
        Part(
            url='https://znaci.org/00001/129_11.pdf',
            sha256='c69998c60404173f509f2f9b935ca3a336685d49e0534fba6ff23efa0c185f27',
            size_bytes=902609,
            pages_pdf=73,
        ),
        Part(
            url='https://znaci.org/00001/129_12.pdf',
            sha256='6ff43fedfd186ac5b99870858ed1b77cf33a6a5e3689d5f36f0a799827096195',
            size_bytes=791285,
            pages_pdf=64,
        ),
        Part(
            url='https://znaci.org/00001/129_13.pdf',
            sha256='3430c22a6bfb474c0f17cac2c243d295bea826b561fe4880bc3fedab66ce1e4a',
            size_bytes=1124901,
            pages_pdf=98,
        ),
        Part(
            url='https://znaci.org/00001/129_14.pdf',
            sha256='0acedf9c58a7ec62c728d4af8d2530058fdea748fc4c3708c5076e628442cbf0',
            size_bytes=934376,
            pages_pdf=82,
        ),
        Part(
            url='https://znaci.org/00001/129_15.pdf',
            sha256='6bdc406b7ccbcbc19a20b9ffb92ddf9f55a56fad813cab21a9bf41c7da3d88f7',
            size_bytes=550954,
            pages_pdf=43,
        ),
        Part(
            url='https://znaci.org/00001/129_16.pdf',
            sha256='f01dea284280fb319e587574fe5a40825aa8d4504beef49f5fec2862f0cffcf0',
            size_bytes=948026,
            pages_pdf=77,
        ),
        Part(
            url='https://znaci.org/00001/129_17.pdf',
            sha256='67651b875aef4420de5e3951cb6e4e0c2c0340a9bcb355e92443f085b3e6a2d4',
            size_bytes=986628,
            pages_pdf=88,
        ),
        Part(
            url='https://znaci.org/00001/129_18.pdf',
            sha256='69cc8cccf441e136cd1fb77e85b09b10742b2eabd4091f41fa37677f2d9d13fa',
            size_bytes=524225,
            pages_pdf=41,
        ),
        Part(
            url='https://znaci.org/00001/129_19.pdf',
            sha256='f05e7eb4b8ced17a708a6c0f2a1027a7a5d194ab37530d59ff3f75c405d05b45',
            size_bytes=854101,
            pages_pdf=67,
        ),
        Part(
            url='https://znaci.org/00001/129_20.pdf',
            sha256='6f0cdc45f55a9af61cc1b1153f6ee9d2da482cefaea1f244f8ca2ace5dc40960',
            size_bytes=533195,
            pages_pdf=40,
        ),
        Part(
            url='https://znaci.org/00001/129_21.pdf',
            sha256='93e96972ff6b753070b71b3d061a263c0a559abf5b795b2cdce43085cd354fc2',
            size_bytes=1005020,
            pages_pdf=84,
        ),
        Part(
            url='https://znaci.org/00001/129_22.pdf',
            sha256='c006ba5e435f75a841a3687b14cc9c00297a160e8058ebe07415fdae93d182a2',
            size_bytes=883247,
            pages_pdf=73,
        ),
        Part(
            url='https://znaci.org/00001/129_23.pdf',
            sha256='dcf0556c2256c7b170c00272866ec047346bb7ecc052f67a9cf57cb13800d168',
            size_bytes=398013,
            pages_pdf=29,
        ),
        Part(
            url='https://znaci.org/00001/129_24.pdf',
            sha256='b64f2957057682ee339a5166cccce7765ca102ca3e7ce18fd15c308964d4decd',
            size_bytes=733732,
            pages_pdf=57,
        ),
        Part(
            url='https://znaci.org/00001/129_25.pdf',
            sha256='3d8c2ff341cc3be0b1089482ed24f4683d3063a67f698a52ecd6890e5c71267c',
            size_bytes=401055,
            pages_pdf=26,
        ),
        Part(
            url='https://znaci.org/00001/129_26.pdf',
            sha256='cefc16d708d44fdf065799719cb565aedb1047bde7e1bdddc5fcc8c4f58b5b58',
            size_bytes=545804,
            pages_pdf=40,
        ),
    ),
    notes=('Twenty-three parts and the largest holding in this set. Those '
           'who fought at the Sutjeska, so a match to it is a statement '
           'about a battle, not a camp.'),
))

_add(Roster(
    id='d1pb',
    kind='combat',
    script='latin',
    title='Dalmatinci u Prvoj proleterskoj',
    landing_url='https://znaci.org/00001/207.htm',
    predecessor_records=1456,
    parts=(
        Part(
            url='https://znaci.org/00001/207_4.pdf',
            sha256='b6d2cdd94984ec0877894411de603547991ba1337dcd3ee7a8f329c7476844be',
            size_bytes=16773529,
            pages_pdf=294,
        ),
    ),
    notes='Served as 207_4.pdf.',
))

# --------------------------------------------------------------------------
# MIXED -- 4 rosters.
# Both kinds in one volume, under the book's own separate
# headings. The heading a name was found under is part of the record:
# the distinction is the editor's, and dropping it would manufacture
# an ambiguity the page does not have.
# --------------------------------------------------------------------------

_add(Roster(
    id='144',
    kind='mixed',
    script='latin',
    title='Spomen-knjiga poginulih tuzlanskih boraca NOR-a i žrtava fašističkog terora 1941–1945',
    landing_url='https://znaci.org/00001/144.htm',
    predecessor_records=1478,
    parts=(
        Part(
            url='https://znaci.org/00001/144.pdf',
            sha256='b7710cd340f2e94536fd34822413388b5ffeb6b64cd5389ad9aa5aaf5b1fc344',
            size_bytes=7552656,
            pages_pdf=362,
        ),
    ),
    notes=('Two consecutive and independently alphabetical sections, fallen '
           'fighters and victims of terror. They must stay distinguishable '
           'after parsing.'),
))

_add(Roster(
    id='193',
    kind='mixed',
    script='cyrillic',
    title='Spomenica crnogorskim antifašistima 1941–1945',
    landing_url='https://znaci.org/00001/193.htm',
    predecessor_records=18571,
    parts=(
        Part(
            url='https://znaci.org/00001/193_1.pdf',
            sha256='6a073b995259ab405271a43d6bd6987c28592f36ef121c7783d008b7d4b7097d',
            size_bytes=1402011,
            pages_pdf=12,
            label='predgovor',
        ),
        Part(
            url='https://znaci.org/00001/193_2.pdf',
            sha256='d3273f1dea602204a6a22ef10852d4779056898e2c842ef2f26fb841d5155789',
            size_bytes=423226,
            pages_pdf=15,
        ),
        Part(
            url='https://znaci.org/00001/193_3.pdf',
            sha256='8b15d9932cd27bd3e5ea7d9d9188e96d6459d6934a3aa6a831ec19763ae0136b',
            size_bytes=344027,
            pages_pdf=19,
        ),
        Part(
            url='https://znaci.org/00001/193_4.pdf',
            sha256='807e89e8bd8908d661e94f67e070d47a8e4fd58362578d5885de30a5bcdf702c',
            size_bytes=296522,
            pages_pdf=20,
        ),
        Part(
            url='https://znaci.org/00001/193_5.pdf',
            sha256='b7dd6b02078c0c01acccef544e8fefb5b9058c65c51e6116cedce438e552723e',
            size_bytes=484063,
            pages_pdf=25,
        ),
        Part(
            url='https://znaci.org/00001/193_6.pdf',
            sha256='52fc80275c2f19f3844cea28c54a724459807bb4305842be1be9f0fb8ced2718',
            size_bytes=289127,
            pages_pdf=8,
        ),
        Part(
            url='https://znaci.org/00001/193_7.pdf',
            sha256='d5e3b0c07432c8b673d97c8cd11397bf24291f24c6ec871d955216756ba42c24',
            size_bytes=545642,
            pages_pdf=32,
        ),
        Part(
            url='https://znaci.org/00001/193_8.pdf',
            sha256='71229fdc0194d1e307ac72ffb567d946405db2ef3857c56cf7f0e9bbe8ff07be',
            size_bytes=203742,
            pages_pdf=10,
        ),
        Part(
            url='https://znaci.org/00001/193_9.pdf',
            sha256='c0ff7ec1625a0f73e37fdd8a4f1669fb76a493d1f2184f309765718067ee350b',
            size_bytes=506672,
            pages_pdf=20,
        ),
        Part(
            url='https://znaci.org/00001/193_10.pdf',
            sha256='4e9c492bc4bd141db21be1a6a7cc47abac36f0a72d15299965071505519b4af3',
            size_bytes=463176,
            pages_pdf=14,
        ),
        Part(
            url='https://znaci.org/00001/193_11.pdf',
            sha256='e07b198db20ff5b11e55a64ffb71dd037dd369c2a6505d33aedab51841893843',
            size_bytes=301506,
            pages_pdf=11,
        ),
        Part(
            url='https://znaci.org/00001/193_12.pdf',
            sha256='c41c4368107b3a78f64d80d13f874f323dd40e9a482a45438970ca68c8cdc669',
            size_bytes=609310,
            pages_pdf=49,
        ),
        Part(
            url='https://znaci.org/00001/193_13.pdf',
            sha256='049057d0085eaf57a851c7eb05fae260292923f06578b48421df36f739263e7c',
            size_bytes=262815,
            pages_pdf=20,
        ),
        Part(
            url='https://znaci.org/00001/193_14.pdf',
            sha256='aaa3fd5ebf8c8f8a00554377882f0492601dd93c2b6f459d21b1edcfa0eca292',
            size_bytes=528708,
            pages_pdf=33,
        ),
        Part(
            url='https://znaci.org/00001/193_15.pdf',
            sha256='a7f080ca4bc243a40e2a804731419c4af961fe941939f5b95be0d5d38d4dffee',
            size_bytes=533068,
            pages_pdf=56,
        ),
        Part(
            url='https://znaci.org/00001/193_16.pdf',
            sha256='c52d3651e52d04e93e48eb516b7d3d54234ab9ffc73405568b0427e8357d7ae0',
            size_bytes=414066,
            pages_pdf=38,
        ),
        Part(
            url='https://znaci.org/00001/193_17.pdf',
            sha256='b7c023fe7d03c8374d1fec23864d1228a1afbbc8210a9a2dc08523dca3462b65',
            size_bytes=288626,
            pages_pdf=4,
        ),
        Part(
            url='https://znaci.org/00001/193_18.pdf',
            sha256='c7d40f687ea3abbbe9af9dec20327946631b9dc04e88b80ae8ded3ce406a2fa8',
            size_bytes=397544,
            pages_pdf=5,
        ),
        Part(
            url='https://znaci.org/00001/193_19.pdf',
            sha256='4fd0ace3c445980968548d8de5d5b66dc8ffb813a395427ba51f82e4f1b25a2f',
            size_bytes=316424,
            pages_pdf=6,
        ),
        Part(
            url='https://znaci.org/00001/193_20.pdf',
            sha256='886f07f4021551056a0dc4e53706bfaf5e61255f0ec92044ab3f3723d3cc3fe7',
            size_bytes=416233,
            pages_pdf=11,
        ),
        Part(
            url='https://znaci.org/00001/193_21.pdf',
            sha256='f3028219f75e41223cf13372b8aee324e4811e32cc0295faecc906671b63a77b',
            size_bytes=416114,
            pages_pdf=44,
        ),
        Part(
            url='https://znaci.org/00001/193_22.pdf',
            sha256='bd5120fd1473b4c881028818e8bb3e34da50ed9474447505dc585c6d8083a463',
            size_bytes=393932,
            pages_pdf=19,
        ),
    ),
    notes=('One part per Montenegrin municipality. Part 1 is the preface and '
           'carries no names; it is fetched so that the set of files is the '
           'published set, and skipped at extraction.'),
))

_add(Roster(
    id='698',
    kind='mixed',
    script='cyrillic',
    title='Čačanski kraj u NOB: pali borci i žrtve',
    landing_url='https://znaci.org/00003/698.htm',
    predecessor_records=4623,
    parts=(
        Part(
            url='https://znaci.org/00003/698_0.pdf',
            sha256='0e0b332488c6e9cbed16e47af1234e74f672f8f1bcb6c2a84722f2a074332976',
            size_bytes=116532,
            pages_pdf=5,
            label='sadržaj',
        ),
        Part(
            url='https://znaci.org/00003/698_1.pdf',
            sha256='a740273039ef9934348ce490c8a2bcbac934a145fd732a23a95b0273baeb72bb',
            size_bytes=1975215,
            pages_pdf=60,
            label='Dragačevci',
        ),
        Part(
            url='https://znaci.org/00003/698_2.pdf',
            sha256='b32b7deb4133b04ce0ca4dd53d1d910c758629ba03fdcbd196184022185bec50',
            size_bytes=3046757,
            pages_pdf=83,
            label='Ljubićani',
        ),
        Part(
            url='https://znaci.org/00003/698_3.pdf',
            sha256='14396f4999dec71eb5202dd4686c8c2c1426698e694e490494199910d5158b37',
            size_bytes=3357281,
            pages_pdf=88,
            label='Takovci',
        ),
        Part(
            url='https://znaci.org/00003/698_4.pdf',
            sha256='660a04302b0dae8fc09b64e3e62d7202e1f280f654b956a31ecf6d8ad0bcc542',
            size_bytes=1667982,
            pages_pdf=45,
            label='Trnavci',
        ),
        Part(
            url='https://znaci.org/00003/698_5.pdf',
            sha256='403a3fe7dca98012816d17d5503eebe2e551d6cff5f01959085056191c78a4d6',
            size_bytes=1398747,
            pages_pdf=37,
            label='Čačani',
        ),
        Part(
            url='https://znaci.org/00003/698_6.pdf',
            sha256='28bf5755750f17da58e89a58e6964e16bc9e4758d12ccd75c921ed3f88cd6057',
            size_bytes=911149,
            pages_pdf=47,
            label='dokumentacija',
        ),
    ),
    notes=('Seven parts, one per district plus a table of contents and a '
           'documentary appendix. Fallen fighters and civilian victims in '
           'the same volume.'),
))

_add(Roster(
    id='803',
    kind='mixed',
    script='latin',
    title='Imotska krajina u NOB-u',
    predecessor_records=949,
    parts=(
        Part(
            url='https://znaci.org/00003/803.pdf',
            sha256='c8b8db3612b9e44eec9e49994816eaedaf1c333ee77f26880008b744cdd0d070',
            size_bytes=32032848,
            pages_pdf=483,
        ),
    ),
    notes=('Village by village, with two kinds of list under separate '
           'headings: “Poginuli borci” and “Žrtve fašizma”.'),
))

# --------------------------------------------------------------------------
# VICTIM -- 4 rosters.
# Civilians killed outside combat, compiled by locality rather
# than by unit. These are the rosters comparable to a camp register.
# --------------------------------------------------------------------------

_add(Roster(
    id='112',
    kind='victim',
    script='cyrillic',
    author='Gojko Škoro',
    title='Istina je u imenima: stradali u užičkom okrugu u drugom svetskom ratu',
    landing_url='https://znaci.org/00001/112.htm',
    predecessor_records=1850,
    parts=(
        Part(
            url='https://znaci.org/00001/112_1.pdf',
            sha256='6ee2d4edc80c8460d3f9f21de83ecb55379b73062574f0e7b7bd461eedbb708b',
            size_bytes=326995,
            pages_pdf=30,
        ),
        Part(
            url='https://znaci.org/00001/112_2.pdf',
            sha256='eb6542b62cd9924c3f8a46ecfe1ed7a3777fa919041b89956c2205a5c3276c21',
            size_bytes=165576,
            pages_pdf=13,
        ),
        Part(
            url='https://znaci.org/00001/112_3.pdf',
            sha256='a28b5a42984f87bf30f21a200a9bb4821effa72657765924c4e7779475e7163d',
            size_bytes=175942,
            pages_pdf=13,
        ),
        Part(
            url='https://znaci.org/00001/112_4.pdf',
            sha256='7ca4af8d5ec4fe625dce6bb7304d5c7d90e1a7424930694e3cc3a635cefc8ed5',
            size_bytes=799477,
            pages_pdf=121,
        ),
        Part(
            url='https://znaci.org/00001/112_5.pdf',
            sha256='9873a8199deed848576c750c982f6009bfac90d1dd00828fd51850a896e76973',
            size_bytes=102963,
            pages_pdf=5,
        ),
        Part(
            url='https://znaci.org/00001/112_6.pdf',
            sha256='f682cad65c62df4cc1bc8b6afe17e8694f2593792418c29ab6d07741eb941b8e',
            size_bytes=368902,
            pages_pdf=43,
        ),
        Part(
            url='https://znaci.org/00001/112_7.pdf',
            sha256='9f8367d4222a65eeea28352cf0c497e95792e8db9c75a63f82fc4a435bb7ce52',
            size_bytes=286495,
            pages_pdf=30,
        ),
        Part(
            url='https://znaci.org/00001/112_8.pdf',
            sha256='4925ece5b1b7d035f0a31d0d8b3578c75498456b367a652ea6c91cc6859a6285',
            size_bytes=79496,
            pages_pdf=2,
        ),
        Part(
            url='https://znaci.org/00001/112_9.pdf',
            sha256='120427f4ba3f36542ca0d813ee08a2d4a843c3b81e00a8e8ff381e4ff204a572',
            size_bytes=63987,
            pages_pdf=2,
        ),
        Part(
            url='https://znaci.org/00001/112_10.pdf',
            sha256='e48979e7d72ad1f755b57a6405bd722e015810e51e57cbe950018f32819719c1',
            size_bytes=328818,
            pages_pdf=31,
        ),
    ),
    notes=('Ten separately served parts. Civilian victims of the Užice '
           'district, the one register here that is organized by locality '
           'rather than by unit.'),
))

_add(Roster(
    id='242_36',
    kind='victim',
    script='cyrillic',
    author='Rade Poznanović, Milun Raonić and Milorad Radojčić',
    title='Tragom izdaje',
    landing_url='https://znaci.org/00001/242.htm',
    predecessor_records=820,
    parts=(
        Part(
            url='https://znaci.org/00001/242_36.pdf',
            sha256='41f4731162b70a5c079cdeed4949cf845093a4e6e2fcc15a82fdffa42959f07e',
            size_bytes=622340,
            pages_pdf=92,
        ),
    ),
    notes='Killed, captured and tortured persons of the Užice region.',
))

_add(Roster(
    id='44',
    kind='victim',
    script='cyrillic',
    author='Radisav S. Nedović',
    title='Čačanski kraj i NOB: slobodari na stratištima',
    landing_url='https://znaci.org/00001/44.htm',
    predecessor_records=2555,
    parts=(
        Part(
            url='https://znaci.org/00001/44_1.pdf',
            sha256='3ea6db204216d19353dba96b71dfdf75a3158bcbec7ac31e0ad5d838dd0e0ec8',
            size_bytes=200757,
            pages_pdf=18,
        ),
        Part(
            url='https://znaci.org/00001/44_2.pdf',
            sha256='5e81d2bf357da350c8ddd782a7b1cd4a0151e89a18ce7e224c617dd622c88fbf',
            size_bytes=1083677,
            pages_pdf=38,
        ),
        Part(
            url='https://znaci.org/00001/44_3.pdf',
            sha256='4092a04dd879c3dae5d47facd05f407654458c4077d47f57fe9fca31646e0725',
            size_bytes=2214306,
            pages_pdf=78,
        ),
        Part(
            url='https://znaci.org/00001/44_4.pdf',
            sha256='0b2ebfe5da8914682af2303a91d9ee2c33debc59c634b0d60c64ff4045bf8ef9',
            size_bytes=805761,
            pages_pdf=15,
        ),
        Part(
            url='https://znaci.org/00001/44_5.pdf',
            sha256='ef3809da4362773a43624b7095f99f89a445303b775dc5c137a82f4add823c0e',
            size_bytes=470856,
            pages_pdf=21,
        ),
        Part(
            url='https://znaci.org/00001/44_6.pdf',
            sha256='2fc08ae81b6a99423fd92ded9674926e5ec4c2a8c4406dbbbd56ae2529dfaf4d',
            size_bytes=880282,
            pages_pdf=21,
        ),
        Part(
            url='https://znaci.org/00001/44_7.pdf',
            sha256='d0c5edca42e0466acd129bd65ed87e2daa60f02709f19e12134225664592c714',
            size_bytes=126319,
            pages_pdf=5,
        ),
        Part(
            url='https://znaci.org/00001/44_8.pdf',
            sha256='1cbd408570d9564fc8ca6aff5c3f519ccb7a959e6ad538cffbcd6a0096771ec7',
            size_bytes=182550,
            pages_pdf=6,
        ),
        Part(
            url='https://znaci.org/00001/44_9.pdf',
            sha256='a407330851889f095cddd44c1435ebe72d0213526acccf83dbf2d50b6eb58cdd',
            size_bytes=727262,
            pages_pdf=19,
        ),
        Part(
            url='https://znaci.org/00001/44_10.pdf',
            sha256='5be99cfe60256cd82fa7ab97c928974274e6f1ff0a0b99541a1c29cc96c1dba4',
            size_bytes=698825,
            pages_pdf=21,
        ),
        Part(
            url='https://znaci.org/00001/44_11.pdf',
            sha256='b92501442429ea07191c3f7020b21d12cd90517eead16957f3d268dfa575bb71',
            size_bytes=105944,
            pages_pdf=5,
        ),
        Part(
            url='https://znaci.org/00001/44_12.pdf',
            sha256='e4c6dc964709fc8826dd5050719b65b1fecc80c53b30014d18e2fb0e1a7fa4bb',
            size_bytes=461317,
            pages_pdf=5,
        ),
        Part(
            url='https://znaci.org/00001/44_13.pdf',
            sha256='872860d81a2802e1c0aa04bdc3659263bf5d0e13b83edfa2a6dabf3452271503',
            size_bytes=950394,
            pages_pdf=61,
        ),
        Part(
            url='https://znaci.org/00001/44_14.pdf',
            sha256='13b94fc87c123ab91caf571994940c6eb1817b501b9c4f38e691c5c5aa2e6848',
            size_bytes=2976673,
            pages_pdf=145,
        ),
        Part(
            url='https://znaci.org/00001/44_15.pdf',
            sha256='df42c00d1b63b615c1b35f79c4535182d9647b4f1d58269d09016893e22b2652',
            size_bytes=767303,
            pages_pdf=40,
        ),
    ),
    notes=('Fifteen parts. Inhabitants of the Čačak district killed outside '
           'combat, which is what makes it a victim register and not a unit '
           'roll.'),
))

_add(Roster(
    id='446',
    kind='victim',
    script='latin',
    author='Smail Čekić',
    title='Genocid nad Bošnjacima u Drugom svjetskom ratu: dokumenti',
    landing_url='https://znaci.org/00003/446.htm',
    predecessor_records=517,
    parts=(
        Part(
            url='https://znaci.org/00003/446.pdf',
            sha256='882b475e6cdf1737407d97f8bf71a53ba38411a0833c104ba74ee447494a70f9',
            size_bytes=25933976,
            pages_pdf=890,
        ),
    ),
    notes=('Tabular victim lists by locality. The highest yield per record '
           "of any roster in this set under the independent extraction's own "
           'matcher.'),
))
