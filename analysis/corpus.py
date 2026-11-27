# -*- coding: utf-8 -*-
"""Every source, loaded once, in canonical form.

Each analysis script needs some subset of the ten datasets, and several need
the same one.  Before this module each script opened the files it wanted with
its own arguments -- one passed ``min_confidence=0.75`` to the Miletić loader,
another passed nothing, and the two then reported different denominators for
what was described in the text as the same corpus.  Nobody had decided that;
it was simply never written down in one place.

So it is written down here.  :class:`Corpus` is the only thing in the analysis
package that opens a source file, and the loading arguments it uses are the
study's arguments.  A script that wants a different subset says so explicitly
and visibly -- :meth:`Corpus.miletic_strict` rather than a second literal
``0.75`` somewhere in the middle of a function.

Laziness and sharing
--------------------
Nothing is read until it is asked for, because the register is 657,101 records
and most scripts do not want it.  Each dataset is read at most once per
``Corpus`` instance and the list is then handed out again on every subsequent
call.

**The lists are shared, not copied.**  A caller that mutates a record mutates
it for every later caller in the same process.  Nothing in this package does;
the analyses filter and count, they do not write into records.  Copying
defensively would double the memory of the register for no benefit.

Missing artifacts
-----------------
Every accessor calls :meth:`analysis.paths.Paths.require` before opening
anything, so a partial build produces the acquisition command that would fix
it rather than a traceback from inside a CSV reader.
"""

from __future__ import annotations

import hashlib
from collections import Counter
import json

from typing import Callable, Dict, List, Optional, Tuple

from linkkit import namenorm
from sources import booklists, crossref, jms, lexicon, mg64, miletic, znaci

from analysis.paths import Paths

Record = Dict[str, object]
Records = List[Record]

#: Confidence floor for the Miletić rosters when they are used as *evidence*
#: rather than as a population.  A record below this, or one whose name the
#: parser reconstructed rather than read, cannot support a statement about
#: what a wartime document said, so it is excluded from the checkable set --
#: see :func:`sources.miletic.is_independently_readable`, which uses the same
#: value.  Used by :mod:`analysis.verifiability` to repeat its central count
#: with the doubtful parses withdrawn; it does not filter anything the paper
#: quotes as a headline.  The number is quoted in the paper and this is where
#: it lives.
MILETIC_EVIDENCE_CONFIDENCE = 0.75

#: The camp names as the Jasenovac Memorial Site writes them in its ``Camp:``
#: field.  The list distinguishes the two and so does every count in the paper;
#: the totals are never silently merged.
CAMP_JASENOVAC = "JASENOVAC"
CAMP_STARA_GRADISKA = "STARA GRADIŠKA"

#: Printable titles, used by the report writers and the inventory table so that
#: the same dataset is not called three different things in three outputs.
TITLES: Dict[str, str] = {
    "jms": "Jasenovac Memorial Site list",
    "mg64": "1964 Yugoslav register of war victims",
    "miletic": "Miletić, Dokumenta I--III (nominal rosters)",
    "romano": "Romano, Jevreji Jugoslavije 1941--1945",
    "cendo": "CENDO / Švob, Jewish communities register",
    "pizzuti": "Pizzuti, foreign Jews interned in Italy",
    "auschwitz": "Auschwitz death certificates 1942--1943",
    "hbl": "Hrvatski biografski leksikon",
    "zbl": "Židovski biografski leksikon",
    "znaci": "znaci.org nominal rosters (unit rolls and memorial books)",
    "tulekovic": "Tuleković, Knjiga iz tišine (Međeđa)",
    "lukic": "Lukić, Rat i djeca Kozare",
    "dizdarevic": "Dizdarević, Radnički pokret i NOR Dervente",
    "baic": "Kotar Vrginmost u NO borbi 1941--1945",
    "miljkovic": "Miljković, Stradanja u Cazinskoj krajini",
}

#: The two lists whose linkage is the subject of the study.
PRINCIPAL_SOURCES: Tuple[str, ...] = ("jms", "mg64")

#: The sources against which a link between the two principal lists can be
#: checked.  Membership of this tuple is what makes a record count toward
#: "independently checkable" in :mod:`analysis.verifiability`, so adding to it
#: changes a headline number and must be a deliberate act.
#:
#: The Miletić rosters lead the list because they are the only *wartime
#: documents* among them; the rest are post-war scholarship, compiled with
#: care and independently of the two principal lists, but compiled after the
#: fact all the same.
#: The znaci.org rosters come last, and their being in this tuple at all is
#: the one entry that has to be argued rather than simply listed.  They are
#: post-war compilations, and thirty-eight of the forty-two are rolls of
#: Partisan units rather than lists of camp victims.  What qualifies them is
#: the test the tuple actually applies: a record made independently of both
#: principal lists, which names the same person, and which states enough
#: beside the name for the match to be worth something.  A veterans'
#: association's roll of its own brigade was compiled for a purpose neither
#: principal list served and from records neither list used, and it states a
#: birth year for 86.3% of its entries.
#:
#: What must not be read out of that is a check on where somebody died.  A
#: brigade roll that records a death records a death *in action*; where that
#: meets a camp list the two texts describe different kinds of event, and
#: :mod:`analysis.combat_deaths` is the module that counts it as such.  The
#: paper says so where it reports the figures this membership moves.
#:
#: The five local memorial books (:mod:`sources.booklists`) were added on
#: 2026-09-27 at the author's request.  Four of them are among the
#: compilations the Jasenovac list names as its own sources, and a list entry
#: that declares the book is never checked against it
#: (:func:`analysis.verifiability.cited_by_the_list`).
CROSSREF_SOURCES: Tuple[str, ...] = (
    "miletic", "romano", "cendo", "pizzuti", "auschwitz", "hbl", "zbl",
    "znaci", "tulekovic", "lukic", "dizdarevic", "baic", "miljkovic",
)

#: Everything, in the order used for tables.
ALL_SOURCES: Tuple[str, ...] = PRINCIPAL_SOURCES + CROSSREF_SOURCES


# -- one load for a whole run_all ------------------------------------------
#
# Every analysis builds its own Corpus, and before 2026-09-29 every one of the
# sixteen reloaded the register and the rest from disk: about four minutes of a
# full run.  analysis.run_all now opens a shared store for the duration of the
# run, and a Corpus built while one is open reads through it.  What each
# Corpus *reports* is unchanged: it sees, in counts(), fingerprints() and
# tallies, exactly the datasets it asked for itself, because a dataset is
# copied into its own view only when asked for.  Fingerprints are deliberately
# NOT shared -- each analysis hashes what it was given, as before -- so if one
# analysis ever altered records it was handed, the next one's provenance would
# differ from a clean build and the equivalence gate would say so.

class _SharedStore:
    def __init__(self, root: str):
        self.root = root
        self.values: Dict[str, object] = {}
        self.tallies: Dict[str, Dict[str, int]] = {}


_SHARED: Optional[_SharedStore] = None


def open_shared(paths: Optional[Paths] = None) -> None:
    """Share loaded datasets between the Corpus objects built from now on,
    for the build ``paths`` names.  Called by :mod:`analysis.run_all`."""
    global _SHARED
    _SHARED = _SharedStore((paths or Paths()).root)


def close_shared() -> None:
    global _SHARED
    _SHARED = None


#: What computing each cached key loads besides itself, read off the Corpus
#: methods below.  Every source whose fathers are put into the nominative
#: consults :meth:`Corpus.father_lexicon`, which loads both principal lists; a
#: strict view filters its source; Romano's converted records are cached under
#: their own key.  A key missing here would make a later analysis's provenance
#: omit a dataset it used -- which the equivalence gate reports, and which is
#: how this table was found to be needed (2026-09-29).
_NOMINATIVE = ("_father_lexicon", "jms", "mg64")
_DEPENDS_ON: Dict[str, Tuple[str, ...]] = {
    "_father_lexicon": ("jms", "mg64"),
    "miletic": _NOMINATIVE,
    "znaci": _NOMINATIVE,
    "_romano_converted": ("romano",) + _NOMINATIVE,
    "romano": (),
    "miletic_strict": ("miletic",),
    "znaci_strict": ("znaci",),
    **{book: _NOMINATIVE for book in ("tulekovic", "lukic", "dizdarevic",
                                      "baic", "miljkovic")},
}


class _View(dict):
    """One Corpus's cache, reading through the shared store.

    A key found in the store is copied into this view, and its parse tally
    into the owner's ``tallies``, the first time the owner asks for it -- so
    the owner holds exactly what it would have loaded itself.  Keys starting
    ``_fingerprint_`` are never shared (see above).
    """

    def __init__(self, store: _SharedStore, tallies: Dict[str, Dict[str, int]]):
        super().__init__()
        self._store = store
        self._tallies = tallies

    def _pull(self, key) -> bool:
        if dict.__contains__(self, key):
            return True
        if (isinstance(key, str) and not key.startswith("_fingerprint_")
                and key in self._store.values):
            dict.__setitem__(self, key, self._store.values[key])
            if key in self._store.tallies:
                self._tallies[key] = self._store.tallies[key]
            # what computing this key would have loaded as well, so that the
            # owner's counts() and fingerprints() name the same datasets
            for dependency in _DEPENDS_ON.get(key, ()):
                self._pull(dependency)
            return True
        return False

    def __contains__(self, key) -> bool:
        return self._pull(key)

    def __getitem__(self, key):
        self._pull(key)
        return dict.__getitem__(self, key)

    def get(self, key, default=None):
        return dict.__getitem__(self, key) if self._pull(key) else default

    def __setitem__(self, key, value) -> None:
        dict.__setitem__(self, key, value)
        if isinstance(key, str) and not key.startswith("_fingerprint_"):
            self._store.values[key] = value


class _Tallies(dict):
    """The owner's tallies, also recorded in the shared store."""

    def __init__(self, store: _SharedStore):
        super().__init__()
        self._store = store

    def __setitem__(self, key, value) -> None:
        dict.__setitem__(self, key, value)
        self._store.tallies[key] = value


class Corpus:
    """Lazy, memoized access to every dataset in the study.

    ``paths`` is an :class:`analysis.paths.Paths`; passing one built from a
    different build root is how an analysis is re-run against another build.
    """

    def __init__(self, paths: Optional[Paths] = None, verbose: bool = False):
        self.paths = paths or Paths()
        self.verbose = verbose
        #: Parse tallies from the loaders that produce one, keyed by source.
        #: Populated as a side effect of loading; read by the inventory table
        #: and by dq_audit, which report what did *not* parse.
        self.tallies: Dict[str, Dict[str, int]] = {}
        self._cache: Dict[str, object] = {}
        store = _SHARED
        if store is not None and store.root == self.paths.root:
            self.tallies = _Tallies(store)
            self._cache = _View(store, self.tallies)

    # -- the memoization itself -------------------------------------------

    def _load(self, key: str, artifact: str, loader: Callable[[str], object]) -> object:
        """Load ``key`` once, from the artifact named ``artifact``.

        ``artifact`` is an attribute name on :class:`Paths`, not a path, so
        that the missing-file message can name the command that produces it.
        """
        if key not in self._cache:
            self.paths.require([artifact])
            path = getattr(self.paths, artifact)
            if self.verbose:
                print(f"corpus: reading {key} from {path}")
            self._cache[key] = loader(path)
            if self.verbose:
                loaded = self._cache[key]
                if isinstance(loaded, list):
                    print(f"corpus: {key}: {len(loaded)} records")
        return self._cache[key]

    # -- fathers printed in the genitive -------------------------------------

    #: The sources that print a father's name in the genitive ("BABIĆ Petra
    #: Marko") and whose loaders pass the printed form on.  Romano is not here:
    #: its own parser converts, with a converter tuned on its names.
    GENITIVE_FATHER_SOURCES: Tuple[str, ...] = (
        "miletic", "znaci", "romano", "tulekovic", "lukic", "dizdarevic", "baic",
        "miljkovic")

    def father_lexicon(self) -> Dict[str, int]:
        """How often the two principal lists print each father's name.  They
        print it in the nominative, which makes them the arbiter
        :func:`linkkit.patronymic.to_nominative` scores its candidates by."""
        if "_father_lexicon" not in self._cache:
            from linkkit import patronymic
            self._cache["_father_lexicon"] = patronymic.lexicon(
                list(self.jms()) + list(self.mg64()))
        return self._cache["_father_lexicon"]  # type: ignore[return-value]

    def _nominative_fathers(self, found: Records) -> Records:
        """Put every father's name into the nominative, the printed form kept.

        Added 2026-09-28.  The znaci.org rosters print the father in the
        genitive and their loader passed it on as printed, so 14,582 fathers
        (``Petra``, ``Nikole``) could never agree with the lists' nominatives
        (``Petar``, ``Nikola``) and those rosters linked almost only where a
        father was blank.  The predecessor project converted them; the port
        had not.  The Miletić and memorial-book loaders converted with a
        simpler rule, which this replaces: measured against the principal
        lists it is better attested on 5,250 of their 5,280 differing names.
        """
        from linkkit import patronymic
        from acquire.crossref.romano import parse as romano_parse
        lex = self.father_lexicon()
        # A source's own hand-reviewed genitive table, where it has one: see
        # the ``reviewed`` argument of patronymic.to_nominative.
        reviewed = {"romano": dict(romano_parse._GENITIVE_TO_NOMINATIVE)}
        for rec in found:
            extra = rec.setdefault("extra", {})
            printed = str(extra.get("father_name_printed") or rec.get("father_name") or "").strip()
            if not printed:
                continue
            extra["father_name_printed"] = printed
            rec["father_name"] = patronymic.to_nominative(
                printed, lex, reviewed=reviewed.get(str(rec.get("source", ""))))
        return found

    def _respace_inferred_villages(self, found: Records) -> Records:
        """Give a letterspaced village heading its spaces back.

        The appendices set some village headings letterspaced -- ``S T A R A
        KRI VAJ A`` -- and the OCR closes them up or splits them anywhere, so
        the heading reads ``Starakrivaja`` or ``Kri Vaj A``.  Where the letters,
        spaces ignored, spell exactly one place the two principal lists print,
        that place is used; otherwise the heading is left as it is.  Applied
        only to inferred birth places, which are the only ones taken from a
        heading.  Added 2026-09-28.
        """
        index: Dict[str, Counter] = {}
        for rec in list(self.jms()) + list(self.mg64()):
            place = str(rec.get("birth_place", "") or "").strip()
            if place:
                key = "".join(namenorm.fold_diacritics(place.lower()).split())
                index.setdefault(key, Counter())[place] += 1
        for rec in found:
            extra = rec.get("extra") or {}
            if not extra.get("birth_place_inferred"):
                continue
            printed = str(rec.get("birth_place", "") or "")
            key = "".join(namenorm.fold_diacritics(printed.lower()).split())
            hits = index.get(key)
            if hits:
                best = hits.most_common(1)[0][0]
                if best != printed:
                    extra["birth_place_printed"] = printed
                    rec["birth_place"] = best
        return found

    # -- the two principal lists -------------------------------------------

    def jms(self) -> Records:
        """The Jasenovac Memorial Site list, every published record."""
        return self._load("jms", "jms", jms.load)  # type: ignore[return-value]

    # There is no ``jms_camp(camp)`` accessor.  There was one, returning the
    # part of the list assigned to :data:`CAMP_JASENOVAC` or
    # :data:`CAMP_STARA_GRADISKA`, and nothing called it: the one place that
    # needs the split is ``analysis.aggregate._check_camp_assumption``, which
    # wants the two counts and the leftover rather than the records, and which
    # tests each record with :func:`sources.jms.is_camp_record` itself.  Kept as
    # a note because the leftover is the point -- a few records carry an empty
    # or ``NULL`` camp field, so the two parts do not add up to the list, and an
    # accessor that returns one part at a time makes that easy not to notice.

    def mg64(self) -> Records:
        """The 1964 register, every parsed record, in canonical sort order.

        Every register record, and there is no filtered variant of this
        accessor.  There was one -- ``mg64_non_camp`` -- whose docstring called
        it "the population the paper links against"; nothing called it, and the
        claim was false, because :mod:`analysis.link_all` links against this
        method.  See the note in :mod:`sources.mg64` for why it and its
        predicate were deleted rather than corrected.
        """
        return self._load("mg64", "mg64", mg64.load)  # type: ignore[return-value]

    # -- the cross-reference sources ---------------------------------------

    def miletic(self) -> Records:
        """The Miletić nominal rosters, every parsed person record.

        No confidence floor: this is the population, and reporting how much of
        it is low-confidence is part of the result.  For the subset that can
        carry evidential weight use :meth:`miletic_strict`.
        """
        if "miletic" not in self._cache:
            self._load("miletic", "miletic", miletic.load)
            self._nominative_fathers(self._cache["miletic"])  # type: ignore[arg-type]
            self._respace_inferred_villages(self._cache["miletic"])  # type: ignore[arg-type]
        return self._cache["miletic"]  # type: ignore[return-value]

    def miletic_strict(self) -> Records:
        """The roster records that can stand as a check on another source.

        Read from the same file and filtered in memory rather than re-read with
        a stricter ``min_confidence``, so that the strict count and the full
        count are always two views of one parse.

        The single caller is :mod:`analysis.verifiability`, and it uses this
        set to *re-measure*, never to measure: the published checkable count
        uses every roster record, and this one is reported beside it as the
        floor it would fall to were every uncertain parse wrong.  Substituting
        it for :meth:`miletic` anywhere would turn a disclosed sensitivity into
        an undisclosed filter.
        """
        if "miletic_strict" not in self._cache:
            self._cache["miletic_strict"] = [
                r for r in self.miletic()
                if miletic.is_independently_readable(r, MILETIC_EVIDENCE_CONFIDENCE)
            ]
        return self._cache["miletic_strict"]  # type: ignore[return-value]

    def romano(self) -> Records:
        if "_romano_converted" not in self._cache:
            found = self._load("romano", "romano", crossref.load_romano)
            self._cache["_romano_converted"] = self._nominative_fathers(found)  # type: ignore[arg-type]
        return self._cache["_romano_converted"]  # type: ignore[return-value]

    def cendo(self) -> Records:
        return self._load("cendo", "cendo", crossref.load_cendo)  # type: ignore[return-value]

    def pizzuti(self) -> Records:
        return self._load("pizzuti", "pizzuti", crossref.load_pizzuti)  # type: ignore[return-value]

    def auschwitz(self) -> Records:
        return self._load("auschwitz", "auschwitz", crossref.load_auschwitz)  # type: ignore[return-value]

    def book(self, name: str) -> Records:
        """One of the five local memorial books (:mod:`sources.booklists`)."""
        if name not in self._cache:
            self._load(name, name, lambda path: booklists.load(path, name))
            self._nominative_fathers(self._cache[name])  # type: ignore[arg-type]
        return self._cache[name]  # type: ignore[return-value]

    def hbl(self) -> Records:
        return self._lexicon("hbl", lexicon.HBL, "hbl_pages")

    def zbl(self) -> Records:
        return self._lexicon("zbl", lexicon.ZBL, "zbl_pages")

    def znaci(self) -> Records:
        """The znaci.org rosters, for the rosters this run selects.

        The selection is resolved once, here, and stored in
        ``tallies["znaci"]`` together with what it left out, so that a run's
        provenance records which books its figures were taken over.  Nothing
        downstream re-resolves it: a second resolution could see a different
        environment and would then produce a table whose denominator no other
        table shares.

        The book titles and kinds come from :mod:`acquire.znaci.rosters`, which
        is imported here rather than in :mod:`sources.znaci` so that the loader
        stays a reader of the parse and nothing more.  They are *labels* --
        title, author, kind, landing page -- and not one of them enters a
        comparison; what they are for is the citation.
        """
        if "znaci" not in self._cache:
            self.paths.require(["znaci_persons"])
            path = self.paths.znaci_persons
            from acquire.znaci import rosters as roster_registry
            titles = {r.id: {"title": r.title, "kind": r.kind,
                             "author": r.author, "landing_url": r.landing_url}
                      for r in roster_registry.all_rosters()}
            if self.verbose:
                print(f"corpus: reading znaci from {path}")
            found, tally = znaci.load(path, titles=titles)
            self._cache["znaci"] = self._nominative_fathers(found)
            self.tallies["znaci"] = tally
            if self.verbose:
                print(f"corpus: znaci: {len(found)} records from "
                      f"{tally['rosters_read']} of {tally['rosters_in_build']} "
                      f"rosters ({tally['unnamed']} entries named nobody)")
        return self._cache["znaci"]  # type: ignore[return-value]

    def znaci_strict(self) -> Records:
        """The roster records that can stand as a check on another source.

        The counterpart of :meth:`miletic_strict`, and it exists for the same
        reason: these two sources are the only ones in the corpus that are
        *parses of scans* rather than transcriptions of a database, so they are
        the only two whose evidence can fail in a way the reader cannot see.
        :mod:`analysis.verifiability` re-measures with both withdrawn, never
        with only one, because a sensitivity that withdrew the smaller parse
        and kept the larger would understate exactly what it is there to
        bound.

        Filtered in memory from the same list :meth:`znaci` returns, so the
        strict count and the full count are always two views of one parse.
        """
        if "znaci_strict" not in self._cache:
            self._cache["znaci_strict"] = [
                r for r in self.znaci() if znaci.is_independently_readable(r)
            ]
        return self._cache["znaci_strict"]  # type: ignore[return-value]

    def _lexicon(self, key: str, spec: lexicon.LexiconSpec, artifact: str) -> Records:
        """Parse one lexicon's page directory, keeping its parse tally.

        The tally -- how many pages yielded no headword, how many yielded no
        year -- is not diagnostic noise.  These two sources are among the few
        against which the linkage can be checked at all, so any page that did
        not parse is a check the study did not get to make, and the paper
        reports the number.
        """
        if key not in self._cache:
            self.paths.require([artifact])
            pages = getattr(self.paths, artifact)
            if self.verbose:
                print(f"corpus: parsing {key} pages under {pages}")
            found, tally = lexicon.load(spec, pages, verbose=self.verbose)
            self._cache[key] = found
            self.tallies[key] = tally
        return self._cache[key]  # type: ignore[return-value]

    # -- collections --------------------------------------------------------

    def get(self, name: str) -> Records:
        """One dataset by name, for code that iterates over source names.

        Only the names in :data:`ALL_SOURCES` resolve.  A typo is a
        ``KeyError`` naming the valid keys rather than an empty list that a
        report would then print as a genuine zero.
        """
        accessors: Dict[str, Callable[[], Records]] = {
            "jms": self.jms, "mg64": self.mg64, "miletic": self.miletic,
            "romano": self.romano, "cendo": self.cendo, "pizzuti": self.pizzuti,
            "auschwitz": self.auschwitz, "hbl": self.hbl, "zbl": self.zbl,
            "znaci": self.znaci,
        }
        for name_ in booklists.BOOKS:
            accessors[name_] = (lambda n=name_: self.book(n))
        if name not in accessors:
            raise KeyError(f"unknown source {name!r}; known: {', '.join(ALL_SOURCES)}")
        return accessors[name]()

    def crossref(self, names: Optional[Tuple[str, ...]] = None) -> Dict[str, Records]:
        """The cross-reference sources, as a name -> records mapping.

        Loads them all, which is the point: a script that asks for the
        cross-reference sources is asking how far the whole body of independent
        evidence reaches, and quietly omitting the one that failed to load
        would answer a different question.
        """
        return {name: self.get(name) for name in (names or CROSSREF_SOURCES)}

    def fingerprints(self) -> Dict[str, str]:
        """A SHA-256 over the loaded records of every dataset already loaded.

        The code digest identifies the code that computed a number; it cannot
        see the data the code was given.  On 2026-09-26 a fix to the CENDO
        table extractor (``acquire/``, outside the digest) changed 6,565
        records while every stats file kept the same digest and the same
        record counts -- two builds over different data, indistinguishable by
        their provenance.  This closes that: each dataset is fingerprinted as
        the loader produced it, in canonical JSON (sorted keys, record order
        as loaded), so any change in extraction, parsing or loading changes the
        fingerprint whatever format the input file had.  Like :meth:`counts`,
        it never loads anything, and it is computed once per dataset.
        """
        out: Dict[str, str] = {}
        for name in ALL_SOURCES:
            value = dict.get(self._cache, name)  # what THIS corpus holds; never pulls
            if not isinstance(value, list):
                continue
            key = "_fingerprint_" + name
            if key not in self._cache:
                h = hashlib.sha256()
                for record in value:
                    h.update(json.dumps(record, sort_keys=True,
                                        ensure_ascii=False,
                                        default=str).encode("utf-8"))
                    h.update(b"\n")
                self._cache[key] = h.hexdigest()[:16]
            out[name] = self._cache[key]  # type: ignore[assignment]
        return out

    def counts(self) -> Dict[str, int]:
        """Record counts for every dataset that has already been loaded.

        Deliberately does not load anything.  A script's provenance stamp
        should record the sizes of what it actually read, not pull in the
        register in order to be able to mention it.
        """
        out: Dict[str, int] = {}
        for name in ALL_SOURCES:
            value = dict.get(self._cache, name)  # what THIS corpus holds; never pulls
            if isinstance(value, list):
                out[name] = len(value)
        return out
