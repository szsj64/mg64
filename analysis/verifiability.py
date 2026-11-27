# -*- coding: utf-8 -*-
"""How much of the linkage can be checked against an independent source at all.

    python3 -m analysis.verifiability -v

This is the central measurement of the study, and the one to read before
quoting anything else from this package.

The question
------------
Linking two post-war compilations to each other produces pairs of *claims*.
Where the Jasenovac Memorial Site list and the 1964 Yugoslav register describe
the same person differently, the linkage has found a disagreement between two
compilations; it has not found out what happened to the person.  Nothing about
a pair of compilations, however carefully matched, can settle that.

What can settle a little of it is a *third* record made independently of both:
a wartime document reproduced in Miletić's edition, an Italian internment file,
an Auschwitz death registration, a signed lexicon article, a community
register.  Where such a record names the same person, the two compilations'
readings can be checked against something outside themselves.  Where no such
record exists -- and for most people none does -- the pair remains a pair of
claims, and this module's job is to say how large that remainder is rather than
to quietly leave it out of the denominator.

So the measurement has three parts, and the paper quotes all three together:

**(a) How much is checkable at all.**  Of the linked pairs, how many have a
record on either side that also appears in an independent source, with
something more than a bare name in common.

**(b) What the checks say.**  Within that subset, how often the independent
source's statement about the death matches each compilation's, and how often it
matches neither.

**(c) How large the unchecked remainder is.**  Everything else -- reported as
a number, with an explicit refusal to extrapolate the rate in (b) onto it.

Why (c) cannot be extrapolated from (b)
---------------------------------------
The checkable subset is not a sample of the linkage.  Every one of the
independent sources over-represents the well documented: a lexicon contains the
notable; the internment files contain those who reached Italy; the *Sterbebücher*
contain the registered deaths whose registers survived; the wartime rosters
contain the transports whose paperwork was kept and later published.  Being
checkable is correlated with having been recorded carefully in the first place,
which is very likely correlated with being recorded consistently.  A rate
measured on the checkable subset therefore has no defensible claim to hold on
the rest, in either direction, and this module does not compute one.  The
refusal is printed in the report and repeated in the paper.

Neutrality, which is not a disclaimer here but a rule of the code
------------------------------------------------------------------
Nothing in this module decides which source is right about any person.  The
vocabulary is chosen so that it cannot: a pair is recorded as ``agrees_with``
one reading or another, or with neither, and those are statements about two
pieces of text matching, not about a fact of the world.  Where the register
places a death somewhere other than the camp and a lexicon article agrees with
the register, that is three sentences that say the same thing and one that says
something different.  It is not a finding that the Jasenovac list is wrong, and
this package never writes that it is.  A reader who wants to adjudicate a
particular case is given the citations to do it with -- which is the whole
purpose of the export layer -- and the adjudication remains theirs.

Tiers of evidence
-----------------
Not every cross-reference match is worth the same.  A match on name alone is
frequently a homonym: South-Slavic given-name and surname combinations repeat
heavily, and the register holds 657,101 records.  Each cross-reference pair is
therefore tiered by how many *corroborating fields* the independent source
actually stated and the linkage therefore actually compared -- father's name,
birth year, birth place:

``tier 0``  name only.  Counted, reported, and excluded from (a).
``tier 1``  one corroborating field agreed.
``tier 2+`` two or three agreed.

Only tier 1 and above count as checkable.  The name-only tier is reported as
the upper bound it is, so that a reader who thinks the study is too strict can
see exactly how much stricter it was than the alternative.

Parses, and why no confidence floor is applied
----------------------------------------------
Eight of the ten sources are transcriptions of print or of a database.  The
other two, the Miletić rosters and the znaci.org rosters, are parses of scanned
documents, and a parse can be wrong in a way a transcription cannot: the name
that makes a pair checkable may be a name the parser reconstructed from an
oblique form, or read at low confidence, or attached to a document it cannot
cite.

The tempting response is to impose a confidence floor and use only the clean
records.  That is not done here, for the same reason the name-only tier is
reported rather than hidden: a threshold applied silently inside a measurement
is a decision the reader cannot see or vary.  Instead every parsed record is
used, and the measurement is repeated with the doubtful ones withdrawn -- see
:meth:`analysis.corpus.Corpus.miletic_strict` and
:meth:`analysis.corpus.Corpus.znaci_strict` for what counts as doubtful in each
-- so that the difference between the two numbers is on the page.  If the
difference were large the headline would be resting on the parsers; it is not,
and the reader can see that it is not.

**Both parses are withdrawn together, and that is the point.**  Withdrawing
the 13,354 Miletić records while leaving 139,861 roster records standing would
answer a much smaller question than the sentence the report prints, and would
print it in the same words.  The sensitivity is worth reporting only if what it
withdraws is everything in the corpus that was read off a photograph.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit import campplace, fate, keys

from analysis import corpus as corpus_module
from analysis import pairs as pairs_module
from analysis import runner
from analysis import link_all
from analysis.link_all import CROSSREF_CONFIG
from analysis.paths import Paths

Record = Dict[str, object]

#: The fields that can corroborate a name.  Order is the order they are
#: reported in; the tier is simply how many of them the independent source
#: stated, since the linkage would not have produced the pair unless every
#: field it stated also agreed.
#:
#: Imported rather than restated.  This module used to carry its own identical
#: copy of the tuple -- never read -- beside its own inline re-implementation
#: of :func:`linkkit.keys.stated_fields`, whose docstring presents itself as
#: the single definition three analyses share.  The two agreed; nothing kept
#: them agreeing, and the measurement below is where the paper's headline
#: verifiability figure comes from.
CORROBORATING_FIELDS = keys.CORROBORATING_FIELDS

#: How an independent source's record relates to a placement at the
#: Jasenovac sites.  These are the values of the "external verdict" throughout.
EXTERNAL_AGREES_CAMP = "agrees_camp"          # places the DEATH at the Jasenovac sites
#: Places the person AT the Jasenovac sites without stating a death there: a
#: wartime roster, a transport list, a receipt.  Presence is not death, so it
#: is not counted as agreeing with the list's placement of the death (the
#: author's decision on a referee's cold read, 2026-09-28; until then the
#: Miletić rosters were counted as agreeing).
EXTERNAL_PRESENT = "places_the_person_at_the_camp"
EXTERNAL_ELSEWHERE = "names_other_place"      # names a different place of death
EXTERNAL_SURVIVED = "states_survived"         # states that the person survived
#: Dates the person ALIVE after the year the Jasenovac list gives for the
#: death -- a Miletić document of 1943, a Pizzuti internment in Italy in
#: 1943 -- for a list record dying in 1942.  Both cannot be true of one person,
#: so it contradicts the death itself, when as well as where; it is kept
#: apart from a place named elsewhere because it is a different statement
#: (added 2026-09-28 at the author's request).
EXTERNAL_ALIVE_AFTER = "attests_life_after_the_stated_death"
EXTERNAL_SILENT = "silent_on_the_death"       # identifies them, says nothing more

EXTERNAL_ORDER = (EXTERNAL_AGREES_CAMP, EXTERNAL_ELSEWHERE, EXTERNAL_SURVIVED,
                  EXTERNAL_ALIVE_AFTER, EXTERNAL_PRESENT, EXTERNAL_SILENT)

#: The order in which a checked pair's verdict is chosen from its evidence:
#: any dissent from the camp placement first, so that one dissenting source is
#: never outvoted by one that agrees.
PAIR_PRIORITY = (EXTERNAL_ELSEWHERE, EXTERNAL_SURVIVED, EXTERNAL_ALIVE_AFTER,
                 EXTERNAL_AGREES_CAMP, EXTERNAL_PRESENT, EXTERNAL_SILENT)

#: How the 1964 register's own record relates to the same placement.  The
#: Jasenovac list places every one of its records at the Jasenovac sites by
#: construction -- that is what the list is -- so the internal comparison is
#: entirely about what the register says.
INTERNAL_ORDER = ("register_agrees_camp", "register_names_other_place",
                  "register_states_survived", "register_silent_on_the_place")


def corroborating(independent: Record, principal: Record) -> Tuple[str, ...]:
    """Which corroborating fields the independent record and the principal
    record BOTH state -- the fields that were compared and agreed.

    Blank tolerance is symmetric, so a field either record leaves unstated is
    forgiven and never compared; only a field both state can corroborate.  A
    thin wrapper over :func:`linkkit.keys.compared_fields`, the shared pair-level
    definition ``aggregate``, ``adjudicate``, ``sensitivity`` and
    ``combat_deaths`` also use, kept only to bind the configuration once.

    Until 2026-09-23 this read the independent record alone, which equaled the
    compared fields only while blanks were forgiven on the left and nowhere else.
    """
    return keys.compared_fields(independent, principal, CROSSREF_CONFIG)


def external_verdict(rec: Record, stated_death_year: Optional[int] = None) -> str:
    """What an independent record says about the death, in four values.

    The place is consulted first because it is the harder statement: a source
    that names Auschwitz has said where, not merely that.  A source that names
    no place but records a survival is the second most informative, and one
    that names the person and nothing else is still evidence of identity, which
    is why it has a value of its own rather than being dropped.
    """
    place = campplace.classify_place(str(rec.get("death_place", "")))
    stated = fate.record_fate(rec)
    alive = _year((rec.get("extra") or {}).get("alive_in_year"))
    if place == "camp":
        # at the camp, but a death there only if the record states one: in
        # its fate, or by giving the year of it (a lexicon's "died 1942 in
        # Jasenovac" has no fate field and states a death all the same)
        if stated == fate.DIED or _year(rec.get("death_year")) is not None:
            return EXTERNAL_AGREES_CAMP
        if stated == fate.SURVIVED:
            return EXTERNAL_SURVIVED
        if alive is not None and stated_death_year is not None and stated_death_year < alive:
            return EXTERNAL_ALIVE_AFTER
        return EXTERNAL_PRESENT
    if place == "elsewhere":
        return EXTERNAL_ELSEWHERE
    if stated == fate.SURVIVED:
        return EXTERNAL_SURVIVED
    if alive is not None and stated_death_year is not None and stated_death_year < alive:
        return EXTERNAL_ALIVE_AFTER
    return EXTERNAL_SILENT


def internal_verdict(register_rec: Record) -> str:
    """What the 1964 register says about the same person's death."""
    place = campplace.classify_place(str(register_rec.get("death_place", "")))
    if place == "camp":
        return "register_agrees_camp"
    if place == "elsewhere":
        return "register_names_other_place"
    if fate.record_fate(register_rec) == fate.SURVIVED:
        return "register_states_survived"
    return "register_silent_on_the_place"


#: Cross-reference sources that may have drawn on the 1964 register itself, so
#: that no pair of the principal linkage is counted as checked by them.
MAY_DERIVE_FROM_THE_REGISTER: Tuple[str, ...] = ("baic",)

#: Cross-reference sources other than the memorial books that the Jasenovac
#: list cites by a tag of its own (folded, as
#: :func:`analysis.declared_provenance.canonical_tags` returns them).
#: ``da-rom`` and ``mv-rom`` are Acković and Vranješ, not Romano.
#:
#: CENDO was missing until 2026-09-30, although the key of 2026-09-29 was said
#: to have been checked for every source.  The list's key names ``MŠ-ŽID`` as
#: Melita Švob, *Židovi u Hrvatskoj -- židovske zajednice*, knjiga II, CENDO,
#: 2004 -- the study the CENDO register continues, in its own title's words
#: "korekcije i dopune" -- and ``ŽOZ`` as the Jewish Community of Zagreb's list
#: of victims, the community whose documentation center CENDO is.  4,037 list
#: entries cite the first (six of them spelled ``ms.zid``) and 1,453 the second.
#: Withheld at the author's decision; it moves the checkable share from 7.52%
#: to 4.53%, almost all of it through ``ms-zid``.
CITED_BY_TAG: Dict[str, Tuple[str, ...]] = {
    "romano": ("rom-j",),
    "cendo": ("ms-zid", "ms.zid", "zoz"),
}

#: The znaci.org rosters the list's key names, by roster: a znaci record is
#: withheld as a check only for an entry citing ITS book, since the 46 rosters
#: are 46 books.  Found by reading the key's 259 entries against the 46 roster
#: titles (2026-10-03, after a referee's reading): ``SPO-TU`` is roster 144,
#: the Tuzla memorial book; ``SCA-CG`` 193, the *Spomenica crnogorskim
#: antifašistima*; ``IMNOR`` 803, Kujundžić's *Imotska krajina*; ``TR-TRI``
#: 69_14, Radošević's Thirteenth Proletarian Brigade.  Near misses that are
#: other books: ``GR-KRA`` (Gončin and Rauš, the FIRST Krajina brigade; 133_15
#: is Gončin's second), ``DM-MUS`` (Dedijer and Miletić; 446 is Čekić),
#: ``LJĐ-BPO`` (Đurić's partisan detachment, not his brigades) and ``TU-ŽFT``
#: (the Užice memorial of 1951, not Škoro's 2008 book).
CITED_ROSTER_BY_TAG: Dict[str, str] = {
    "spo-tu": "144",
    "sca-cg": "193",
    "imnor": "803",
    "tr-tri": "69_14",
}


def _cites(jms_rec: Record, wanted) -> bool:
    from analysis import declared_provenance as dp
    return any(t == w or (t.startswith(w) and not t[len(w):len(w) + 1].isalpha())
               for t in dp.canonical_tags(jms_rec) for w in wanted)


def cited_by_the_list(source: str, independent: Record, jms_rec: Record) -> bool:
    """True when the Jasenovac record itself cites the document the
    independent record comes from, so the two are not independent.

    The list records, per entry, the compilations it was drawn from, and among
    them are the Miletić volumes -- ``mil-1=314``, volume and printed page --
    and ``pak-44``, the parcel-office index that is Miletić's volume II, Br.
    356.  A Miletić record agreeing with a list entry built from that same
    volume is the list agreeing with its own source, not a check of it.  The
    test is by VOLUME, not by page: a page cited is often the page a document
    begins on, and a document runs over many.  That errs toward withholding a
    check, never toward counting one.  Added 2026-09-27 at the author's
    question; one rule, called from every place that counts independent checks.

    The five local memorial books are held to the same rule by the list's own
    source tags (:data:`sources.booklists.JMS_TAGS`): a list entry declaring
    ``vrg-zj`` is not checked against the Vrginmost book.  A tag the list
    printed with a page or a name run on (``lukic0198``, ``sam-bd328``) is
    read as the tag it opens with.

    Romano's *Jevreji Jugoslavije* is held to it too: the list's key names it
    ``ROM-J`` (``sources_review/jusp_sources_key_2026-09-27.html``), and 109
    entries cite it (:data:`CITED_BY_TAG`; found 2026-09-29, when the paper
    still called Romano independent of both lists).  So is the CENDO register,
    for the entries that cite Švob's 2004 CENDO volume or the Jewish Community
    of Zagreb's list (found 2026-09-30), and a znaci.org roster, for the
    entries that cite that roster's own book (:data:`CITED_ROSTER_BY_TAG`).

    A source that may itself be drawn from the *register* is withheld as a
    check altogether (:data:`MAY_DERIVE_FROM_THE_REGISTER`): the paper says
    the Vrginmost volume "also drew on the statistical offices' data, perhaps
    the register's own", and a source that may repeat the register cannot
    check a pair the register is half of (the author's decision, 2026-09-30,
    after a referee's reading).
    """
    if source in MAY_DERIVE_FROM_THE_REGISTER:
        return True
    from analysis import declared_provenance as dp
    from sources import booklists
    tagged = {**booklists.JMS_TAGS, **CITED_BY_TAG}
    if source in tagged:
        wanted = tagged[source]
        if not wanted:
            return False
        return any(t == w or (t.startswith(w) and not t[len(w):len(w) + 1].isalpha())
                   for t in dp.canonical_tags(jms_rec) for w in wanted)
    if source == "znaci":
        roster = str((independent.get("extra") or {}).get("roster", ""))
        wanted = [tag for tag, r in CITED_ROSTER_BY_TAG.items() if r == roster]
        return bool(wanted) and _cites(jms_rec, wanted)
    if source != "miletic":
        return False
    extra = independent.get("extra") or {}
    volume = str(extra.get("volume", ""))
    cited = {v for v, _page in dp.miletic_citations(jms_rec)}
    if volume in cited:
        return True
    return (volume == "II" and str(extra.get("document_key", "")) == "main-356"
            and dp.declares(jms_rec, "pak-44"))


def list_citations(jms_records) -> Dict[str, Dict[str, object]]:
    """For each other source: how many Jasenovac list entries cite it, and how
    the study therefore treats it as a check.

    The provenance figure's arrows (2026-10-03).  Counted with exactly the tag
    rules :func:`cited_by_the_list` applies -- the memorial books' tags, the
    sources in :data:`CITED_BY_TAG`, and for Miletić any volume citation or
    the parcel-office index -- so that an arrow the figure draws and a check
    the analysis withholds are the same fact.  The register is counted as
    :mod:`analysis.declared_provenance` counts it.
    """
    from analysis import declared_provenance as dp
    from sources import booklists
    tagged = {**booklists.JMS_TAGS, **CITED_BY_TAG}
    records = list(jms_records)

    def citing(wanted) -> int:
        return sum(1 for rec in records if any(
            t == w or (t.startswith(w) and not t[len(w):len(w) + 1].isalpha())
            for t in dp.canonical_tags(rec) for w in wanted))

    out: Dict[str, Dict[str, object]] = {
        "mg64": {"entries_citing_it": sum(1 for rec in records if dp.declares(rec, "szsj64")),
                 "as_a_check": "the other principal list"}}
    for source in corpus_module.CROSSREF_SOURCES:
        if source == "miletic":
            n = sum(1 for rec in records
                    if dp.miletic_citations(rec) or dp.declares(rec, "pak-44"))
        elif source == "znaci":
            n = citing(tuple(CITED_ROSTER_BY_TAG))
        elif tagged.get(source):
            n = citing(tagged[source])
        else:
            n = 0
        if source in MAY_DERIVE_FROM_THE_REGISTER:
            treatment = "withheld altogether: may repeat the register"
        elif n:
            treatment = "withheld for the entries that cite it"
        else:
            treatment = "a check wherever it reaches"
        out[source] = {"entries_citing_it": n, "as_a_check": treatment}
    return out


_DIVERGENT = (EXTERNAL_ELSEWHERE, EXTERNAL_SURVIVED, EXTERNAL_ALIVE_AFTER)


def _divergence(pair_evidence, without: Optional[str] = None) -> Tuple[int, int]:
    """``(divergent, definite)`` over checked pairs, each pair's verdict
    chosen by :data:`PAIR_PRIORITY` from its evidence less ``without``."""
    divergent = definite = 0
    for evidence in pair_evidence:
        verdicts = {v for s, v in evidence if s != without}
        if not verdicts:
            continue
        verdict = next(v for v in PAIR_PRIORITY if v in verdicts)
        if verdict in _DIVERGENT:
            divergent += 1
            definite += 1
        elif verdict == EXTERNAL_AGREES_CAMP:
            definite += 1
    return divergent, definite


def _leave_one_out(pair_evidence) -> Dict[str, object]:
    """The headline divergence recomputed with each source withdrawn in turn
    (a referee's reading, 2026-10-03): how far the 32.92% of that day rests
    on any one source.  Every source that checks a pair is withdrawn once."""
    sources = sorted({s for evidence in pair_evidence for s, _v in evidence})
    rows = {}
    for source in sources:
        divergent, definite = _divergence(pair_evidence, without=source)
        rows[source] = {"divergent": divergent, "definite": definite,
                        "pct": runner.pct(divergent, definite, 2)}
    pcts = {s: float(r["pct"]) for s, r in rows.items() if r["definite"]}
    low = min(pcts, key=pcts.get) if pcts else None
    high = max(pcts, key=pcts.get) if pcts else None
    return {"by_source_withdrawn": rows,
            "lowest_pct": rows[low]["pct"] if low else None,
            "lowest_when_withdrawn": low,
            "highest_pct": rows[high]["pct"] if high else None,
            "highest_when_withdrawn": high}


def coverage_index(paths: Paths, corpus: corpus_module.Corpus,
                   source: str, principal: str
                   ) -> Dict[str, List[Tuple[Record, Tuple[str, ...], bool]]]:
    """Index one cross-reference linkage by the principal record it touches.

    Returns ``principal_record_id -> [(independent_record, corroborating fields,
    matched_via_an_alternative_reading), ...]``.

    Public, and taking a build and a corpus rather than a :class:`Run`, because
    three callers ask this same question of the same files and all three must
    get the same answer: this module, :mod:`analysis.adjudicate`, and the
    export layer, which is not an analysis and has no ``Run`` to offer.  Two
    indexes built by two similar functions is how the code this package
    replaces came to report two different counts of the same thing.

    ``source`` and ``principal`` name the two datasets; which of them the
    linkage put on the *left* is a separate question, answered by
    :func:`analysis.link_all.crossref_pair`, and the two are not the same
    question for every source.  Asking it here rather than assuming is what
    lets the caller go on saying "the cross-reference source and the principal
    list" while the file underneath may be ``znaci__mg64`` or ``jms__znaci``.
    """
    left_source, right_source = link_all.crossref_pair(source, principal)
    pairset = pairs_module.load(paths, left_source, right_source)
    left = corpus.get(left_source)
    right = corpus.get(right_source)
    out: Dict[str, List[Tuple[Record, Tuple[str, ...], bool]]] = defaultdict(list)
    for left_rec, right_rec, row in pairset.resolve(left, right):
        independent, principal_rec = ((left_rec, right_rec)
                                      if left_source == source
                                      else (right_rec, left_rec))
        # A post-war list is not an independent check of the Jasenovac list,
        # which was compiled partly from post-war local lists of the same kind
        # (linkkit.miletic_documents; decided with the author 2026-09-27).  The
        # pair still exists and is shown; it just is not counted as a check.
        if (independent.get("extra") or {}).get("post_war"):
            continue
        out[str(principal_rec["record_id"])].append(
            (independent, corroborating(independent, principal_rec),
             bool(row.via_alternative)))
    return out


def _year(value: object) -> Optional[int]:
    text = str(value or "").strip()[:4]
    return int(text) if text.isdigit() and len(text) == 4 else None


def agreement_by_citation(corpus: corpus_module.Corpus,
                          coverage: Dict[str, Dict[str, Dict[str, list]]],
                          min_tier: int) -> Dict[str, Dict[str, object]]:
    """What a source the list can cite says of the list entries it matches,
    split by whether the entry cites it.

    The test of :func:`cited_by_the_list` itself, and a caution about reading
    agreement between sources.  Where the list drew an entry from a source,
    the two should say the same thing, and if they do, a check by that source
    is circular; where it did not, they agree only as often as two separate
    compilations do.  Found 2026-09-30 at the author's question: the entries
    citing Švob's CENDO volume agreed with CENDO on the death in about nine
    pairs in ten, the others in about one in three -- which is also why
    CENDO and the list agree so often in the contradictions figure, whose
    pairs are not split this way.

    Over the cross-reference linkage with the Jasenovac list (not the pairs of
    the principal linkage), counting each (source record, list record) pair
    once, at the same corroboration floor as a check.  The verdict is the
    source's statement, read as for a check (:func:`external_verdict`) against
    the list entry's own death year.  Only sources the list entry can cite and
    that are not withheld altogether are reported, and only where at least one
    entry cites them.
    """
    out: Dict[str, Dict[str, object]] = {}
    groups: Dict[str, Dict[bool, Counter]] = {}
    for source, cites, verdict, _jms_id in _citation_rows(corpus, coverage, min_tier):
        groups.setdefault(source, {True: Counter(), False: Counter()})[cites][verdict] += 1
    for source in corpus_module.CROSSREF_SOURCES:
        g = groups.get(source)
        if not g or not g[True]:
            continue
        out[source] = {"entries_citing_it": _verdict_summary(g[True]),
                       "entries_not_citing_it": _verdict_summary(g[False])}
    return out


def citation_totals(corpus: corpus_module.Corpus,
                    coverage: Dict[str, Dict[str, Dict[str, list]]],
                    min_tier: int) -> Dict[str, object]:
    """The same rows as :func:`agreement_by_citation`, over every source at once.

    How often the other sources contradict what the list says of a death,
    stated and not interpreted (2026-10-01, at the author's request): pairs
    in which the source names another place of death or a survival, and the
    distinct list entries those pairs touch, split by whether the source is
    one the entry itself cites.  Every source counts here, not only those a
    list entry can cite: the uncited group is "a source the entry does not
    cite".  The Vrginmost book is left out, as everywhere it is withheld.
    """
    pairs = {True: Counter(), False: Counter()}
    entries: Dict[bool, Dict[str, set]] = {True: defaultdict(set), False: defaultdict(set)}
    for _source, cites, verdict, jms_id in _citation_rows(
            corpus, coverage, min_tier, every_source=True):
        pairs[cites][verdict] += 1
        entries[cites][verdict].add(jms_id)
    out: Dict[str, object] = {}
    for cites, label in ((True, "by_a_source_the_entry_cites"),
                         (False, "by_a_source_it_does_not_cite")):
        out[label] = {
            "pairs": sum(pairs[cites].values()),
            "pairs_naming_another_place": pairs[cites].get(EXTERNAL_ELSEWHERE, 0),
            "pairs_stating_a_survival": pairs[cites].get(EXTERNAL_SURVIVED, 0),
            "entries_naming_another_place": len(entries[cites][EXTERNAL_ELSEWHERE]),
            "entries_stating_a_survival": len(entries[cites][EXTERNAL_SURVIVED]),
        }
    either = {verdict: entries[True][verdict] | entries[False][verdict]
              for verdict in (EXTERNAL_ELSEWHERE, EXTERNAL_SURVIVED)}
    out["either"] = {
        "pairs_naming_another_place": sum(pairs[c].get(EXTERNAL_ELSEWHERE, 0) for c in pairs),
        "pairs_stating_a_survival": sum(pairs[c].get(EXTERNAL_SURVIVED, 0) for c in pairs),
        "entries_naming_another_place": len(either[EXTERNAL_ELSEWHERE]),
        "entries_stating_a_survival": len(either[EXTERNAL_SURVIVED]),
    }
    return out


def _verdict_summary(counts: Counter) -> Dict[str, object]:
    n = sum(counts.values())
    return {"pairs": n,
            "verdicts": {name: counts.get(name, 0) for name in EXTERNAL_ORDER},
            "verdicts_pct": {name: runner.pct(counts.get(name, 0), n, 1)
                             for name in EXTERNAL_ORDER}}


def _citation_rows(corpus, coverage, min_tier, every_source: bool = False):
    """``(source, cites, verdict, jms_id)`` once per (source record, list
    record) pair at the corroboration floor of a check.  With
    ``every_source`` False, only sources at least one list entry cites."""
    jms_by_id = {str(r["record_id"]): r for r in corpus.jms()}
    for source in corpus_module.CROSSREF_SOURCES:
        if source in MAY_DERIVE_FROM_THE_REGISTER:
            continue
        seen = set()
        rows = []
        for jms_id, hits in coverage[source]["jms"].items():
            jms_rec = jms_by_id.get(jms_id)
            if jms_rec is None:
                continue
            death = _year(jms_rec.get("death_year"))
            for rec, fields, _alt in hits:
                if len(fields) < max(1, min_tier):
                    continue
                key = (str(rec["record_id"]), jms_id)
                if key in seen:
                    continue
                seen.add(key)
                rows.append((source, cited_by_the_list(source, rec, jms_rec),
                             external_verdict(rec, death), jms_id))
        if every_source or any(cites for _s, cites, _v, _j in rows):
            yield from rows


def alive_after_a_stated_death(paths: Paths, corpus: corpus_module.Corpus,
                               principal_jms: set, principal_mg64: set
                               ) -> Dict[str, object]:
    """Miletić documents and Pizzuti's internment files that attest a person
    ALIVE after a principal list's stated year of death.

    :mod:`linkkit.miletic_documents` records, for each wartime document, the
    year it attests its people alive in: an order that sent them to a camp, a
    receipt that took them in, a workshop roster, the release order of 14 July
    1944.  Where such a record is linked -- on the name AND at least one
    corroborating field, the checkable standard used everywhere in this module
    -- to a Jasenovac-list or register record whose stated year of death is
    EARLIER, the two sources disagree about whether the person was alive, and
    the disagreement is counted and listed here.  Asked at the author's request
    (2026-09-27).  It is a disagreement to be read, never a correction: the
    name may be shared, the year may be misprinted on either side, and nothing
    here says which.  Post-war lists attest nothing of the kind and are not in
    it; the two registers whose rows carry their own fates are not either.
    """
    out: Dict[str, object] = {}
    examples = []
    # Miletić's wartime documents and, since 2026-09-28, Pizzuti's
    # internment files, which date a person alive in Italy
    # (sources.crossref._pizzuti_alive_year).
    for principal, in_linkage in (("jms", principal_jms), ("mg64", principal_mg64)):
        by_principal = {str(r["record_id"]): r for r in corpus.get(principal)}
        out[principal] = {}
        for source in ("miletic", "pizzuti"):
            index = coverage_index(paths, corpus, source, principal)
            pairs_seen = contradicted = cites_it = 0
            tiers = Counter()
            principal_ids, source_ids = set(), set()
            for principal_id, hits in index.items():
                death = _year(by_principal[principal_id].get("death_year"))
                for rec, fields, _alt in hits:
                    alive = _year((rec.get("extra") or {}).get("alive_in_year"))
                    if alive is None or len(fields) < 1:
                        continue
                    pairs_seen += 1
                    if death is not None and death < alive:
                        contradicted += 1
                        if principal == "jms" and cited_by_the_list(
                                source, rec, by_principal[principal_id]):
                            cites_it += 1
                        tiers[len(fields)] += 1
                        principal_ids.add(principal_id)
                        source_ids.add(str(rec["record_id"]))
                        if len(examples) < 600:
                            examples.append({
                                "principal": principal_id,
                                "principal_death_year": death,
                                "source": source,
                                "record": str(rec["record_id"]),
                                "alive_in_year": alive,
                                "document": (rec.get("extra") or {}).get("document_key", ""),
                                "fields": list(fields),
                            })
            out[principal][source] = {
                "pairs_with_a_dated_attestation_and_a_corroborating_field": pairs_seen,
                "pairs_where_the_stated_death_is_earlier": contradicted,
                # the list entry cites the very source that shows the person
                # alive after the death it states
                "of_those_the_list_cites_that_source": cites_it,
                "by_corroborating_fields": dict(sorted(tiers.items())),
                "distinct_principal_records": len(principal_ids),
                "distinct_source_records": len(source_ids),
                "of_those_principal_records_in_the_principal_linkage":
                    len(principal_ids & in_linkage),
            }
    out["examples"] = sorted(examples, key=lambda e: (e["principal"], e["source"], e["record"]))
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("--min-tier", type=int, default=1, metavar="N",
                    help="Corroborating fields an independent match must have "
                         "to count as a check (default 1: more than a name).")
    args = ap.parse_args(argv)
    run = runner.Run("verifiability", args)
    min_tier = max(0, int(args.min_tier))

    # -- the linkage being checked ----------------------------------------
    principal_pairs = pairs_module.load(run.paths, "jms", "mg64")
    jms = run.corpus.jms()
    mg64 = run.corpus.mg64()
    resolved = list(principal_pairs.resolve(jms, mg64))
    run.log(f"principal linkage: {len(resolved):,} pairs")

    # -- the independent evidence, indexed by principal record -------------
    # Two indexes per source, because a pair can be checkable through either
    # of its two records: a wartime document that names the person is evidence
    # about the person, whichever compilation the linkage found them in.
    # The roster records whose names the parser read rather than reconstructed,
    # and whose page can be cited.  Not used to filter the evidence -- see the
    # module docstring -- but to repeat the count without them afterward.
    #
    # BOTH parses, not one.  Two of the cross-reference sources are parses of
    # scanned books rather than transcriptions of a database, and the whole
    # point of this set is to ask what the headline would fall to if every
    # uncertain parse were wrong.  A version of that question which withdrew
    # the 13,354 Miletić records and kept the 139,861 znaci ones would answer a
    # smaller question while printing the same sentence.
    readable_parses: Dict[str, set] = {
        "miletic": {str(r["record_id"]) for r in run.corpus.miletic_strict()},
        "znaci": {str(r["record_id"]) for r in run.corpus.znaci_strict()},
    }
    readable_roster = readable_parses["miletic"]
    for parsed, clean in readable_parses.items():
        run.log(f"{parsed}: {len(clean):,} of "
                f"{len(run.corpus.get(parsed)):,} parsed records read cleanly "
                f"enough to stand as evidence on their own")

    coverage: Dict[str, Dict[str, Dict[str, list]]] = {}
    for source in corpus_module.CROSSREF_SOURCES:
        coverage[source] = {
            "jms": coverage_index(run.paths, run.corpus, source, "jms"),
            "mg64": coverage_index(run.paths, run.corpus, source, "mg64"),
        }
        run.log(f"{source}: {len(coverage[source]['jms']):,} JMS records, "
                f"{len(coverage[source]['mg64']):,} register records touched")

    # -- walk the principal pairs -----------------------------------------
    per_source_pairs = Counter()          # pairs each source can check
    per_source_tier0 = Counter()          # ... and pairs it touches on name alone
    per_source_verdict: Dict[str, Counter] = defaultdict(Counter)
    tier_histogram = Counter()
    checkable = 0
    checkable_firm = 0                    # ... ignoring doubtful roster parses
    name_only_only = 0                    # touched, but by nothing that qualifies:
    reached_only_by_a_cited_source = 0    # ... of which on a field, by a cited source
    unchecked = 0
    external_totals = Counter()
    cross_tab: Dict[Tuple[str, str], int] = Counter()
    internal_all = Counter()
    sources_per_pair = Counter()
    sources_split = 0                     # one source at the camp, another not
    pair_evidence: List[set] = []         # per checked pair: {(source, verdict)}

    for jms_rec, mg_rec, _row in resolved:
        jms_id = str(jms_rec["record_id"])
        mg_id = str(mg_rec["record_id"])

        # every independent record touching either side of this pair
        evidence: List[Tuple[str, Record, Tuple[str, ...]]] = []
        # ... and whether any of it would survive withdrawing the roster lines
        # the parsers did not read cleanly.  A pair checked by any source that
        # is a transcription rather than a parse is firm whatever the parse
        # quality, because no parse was involved in it.
        firm = False
        touched_at_all = False
        withheld_as_cited = False
        for source in corpus_module.CROSSREF_SOURCES:
            hits = (coverage[source]["jms"].get(jms_id, [])
                    + coverage[source]["mg64"].get(mg_id, []))
            if not hits:
                continue
            touched_at_all = True
            # An independent record linked to BOTH records of the pair comes
            # back from both indexes; it is one piece of evidence, not two
            # (de-duplicated 2026-10-03, after a referee's reading: Lukić's
            # 1,102 evidence entries were 589 records).
            seen_here = set()
            qualifying = []
            for rec, fields, _alt in hits:
                rid = str(rec["record_id"])
                if rid in seen_here or len(fields) < min_tier:
                    continue
                if cited_by_the_list(source, rec, jms_rec):
                    withheld_as_cited = True
                    continue
                seen_here.add(rid)
                qualifying.append((rec, fields))
            if not qualifying:
                per_source_tier0[source] += 1
                continue
            per_source_pairs[source] += 1
            for rec, fields in qualifying:
                evidence.append((source, rec, fields))
                tier_histogram[len(fields)] += 1
                clean = readable_parses.get(source)
                if clean is None or str(rec["record_id"]) in clean:
                    firm = True

        internal = internal_verdict(mg_rec)
        internal_all[internal] += 1

        if not evidence:
            if touched_at_all:
                name_only_only += 1
                if withheld_as_cited:
                    reached_only_by_a_cited_source += 1
            else:
                unchecked += 1
            continue

        checkable += 1
        if firm:
            checkable_firm += 1
        sources_per_pair[len({source for source, _r, _f in evidence})] += 1

        # The pair's external verdict: any independent statement other than
        # the camp placement makes the pair divergent (PAIR_PRIORITY; the
        # author's decision 2026-10-03 -- until then a source at the camp
        # outranked one elsewhere, which leaned the headline toward
        # agreement).  Otherwise the most informative statement: a place,
        # then a survival, then presence, then a bare identification.  Where
        # sources split, the pair is counted once and the split is counted
        # too (``pairs_where_the_sources_split``).
        # the year the list gives for the death, or the register's where the
        # list states none: what an attestation of life is set against
        stated = _year(jms_rec.get("death_year")) or _year(mg_rec.get("death_year"))
        verdicts = {external_verdict(rec, stated) for _s, rec, _f in evidence}
        # One verdict per pair and source, chosen as the pair's own is
        # (PAIR_PRIORITY): Table 1's DPd and the verdicts figure count PAIRS
        # (2026-10-03; they counted evidence entries, one record per pair it
        # reached and twice when it reached both sides -- Lukić's 265 were
        # 138 pairs).
        by_source: Dict[str, set] = defaultdict(set)
        for source, rec, _fields in evidence:
            by_source[source].add(external_verdict(rec, stated))
        for source, found in by_source.items():
            per_source_verdict[source][next(v for v in PAIR_PRIORITY if v in found)] += 1
        pair_evidence.append({(source, external_verdict(rec, stated))
                              for source, rec, _f in evidence})
        external = next(v for v in PAIR_PRIORITY if v in verdicts)
        if EXTERNAL_AGREES_CAMP in verdicts and external != EXTERNAL_AGREES_CAMP:
            sources_split += 1
        external_totals[external] += 1
        cross_tab[(internal, external)] += 1

    # -- statistics ---------------------------------------------------------
    total = len(resolved)
    run.stats["principal_linkage"] = {
        "pairs": total,
        "distinct_jms_records": len({str(r["record_id"]) for r, _m, _x in resolved}),
        "distinct_register_records": len({str(m["record_id"]) for _r, m, _x in resolved}),
        # The short label of the run that produced these pairs, e.g.
        # "exact_M0_alt"; the full settings are in the pair file's header.
        "configuration": principal_pairs.stats.get("configuration"),
    }
    run.stats["checkability"] = {
        "min_tier": min_tier,
        "checkable": checkable,
        "checkable_pct": runner.pct(checkable, total, 2),
        # touched, but by nothing that qualifies as a check -- either on the
        # name alone, or on a field but only by a source the entry cites (the
        # two split 2026-10-03; until then all were called "name alone")
        "touched_without_a_check": name_only_only,
        "of_those_reached_on_a_field_only_by_a_source_the_entry_cites":
            reached_only_by_a_cited_source,
        "of_those_reached_on_the_name_alone":
            name_only_only - reached_only_by_a_cited_source,
        "not_touched_by_any_independent_source": unchecked,
        "unchecked_remainder": name_only_only + unchecked,
        "unchecked_remainder_pct": runner.pct(name_only_only + unchecked, total, 2),
        "corroborating_fields_histogram": {str(k): v for k, v in sorted(tier_histogram.items())},
        "independent_sources_per_checkable_pair":
            {str(k): v for k, v in sorted(sources_per_pair.items())},
        # one independent record at the camp, another saying something else:
        # counted as divergent (PAIR_PRIORITY)
        "pairs_where_the_sources_split": sources_split,
    }
    # The same count with the doubtful roster parses withdrawn.  Reported, not
    # applied: the headline above is the one the paper quotes, and this is how
    # far it could fall if every parse the parser was unsure of were wrong.
    run.stats["checkability_without_doubtful_roster_parses"] = {
        "roster_records": len(run.corpus.miletic()),
        "roster_records_read_cleanly": len(readable_roster),
        "confidence_floor": corpus_module.MILETIC_EVIDENCE_CONFIDENCE,
        # The second parse, kept as its own pair of numbers rather than added
        # into the first: they are two different books read by two different
        # parsers, and one summed figure would hide which of them the
        # sensitivity is actually driven by.  It has no confidence floor
        # because it has no confidence -- see
        # :func:`sources.znaci.is_independently_readable`.
        "znaci_records": len(run.corpus.znaci()),
        "znaci_records_read_cleanly": len(readable_parses["znaci"]),
        "checkable": checkable_firm,
        "checkable_pct": runner.pct(checkable_firm, total, 2),
        "pairs_resting_only_on_a_doubtful_parse": checkable - checkable_firm,
    }
    run.stats["external_verdicts"] = {
        name: external_totals.get(name, 0) for name in EXTERNAL_ORDER}
    run.stats["external_verdicts_pct"] = {
        name: runner.pct(external_totals.get(name, 0), checkable, 2)
        for name in EXTERNAL_ORDER}
    run.stats["register_verdicts_all_pairs"] = {
        name: internal_all.get(name, 0) for name in INTERNAL_ORDER}
    run.stats["cross_tabulation"] = {
        internal: {external: cross_tab.get((internal, external), 0)
                   for external in EXTERNAL_ORDER}
        for internal in INTERNAL_ORDER}
    run.stats["per_source"] = {
        source: {
            "records": len(run.corpus.get(source)),
            "pairs_it_can_check": per_source_pairs.get(source, 0),
            "pairs_touched_on_name_alone": per_source_tier0.get(source, 0),
            "verdicts": {name: per_source_verdict[source].get(name, 0)
                         for name in EXTERNAL_ORDER},
            # the row total the verdicts figure prints, published rather than
            # summed there: the checkable pairs this source checks, each once
            "pairs_checked": sum(per_source_verdict[source].get(name, 0)
                                 for name in EXTERNAL_ORDER),
            # withheld as a check altogether (MAY_DERIVE_FROM_THE_REGISTER), so
            # that a figure can say why its row is empty rather than draw nothing
            "withheld_as_a_check": source in MAY_DERIVE_FROM_THE_REGISTER,
        }
        for source in corpus_module.CROSSREF_SOURCES}

    # The number the paper leads with, computed here so that it exists in
    # exactly one place: among the pairs that can be checked at all, how often
    # does the independent record place the death outside the Jasenovac sites or
    # record a survival.
    definite = sum(external_totals.get(name, 0) for name in
                   (EXTERNAL_AGREES_CAMP, EXTERNAL_ELSEWHERE, EXTERNAL_SURVIVED,
                    EXTERNAL_ALIVE_AFTER))
    divergent = sum(external_totals.get(name, 0) for name in
                    (EXTERNAL_ELSEWHERE, EXTERNAL_SURVIVED, EXTERNAL_ALIVE_AFTER))
    if _divergence(pair_evidence) != (divergent, definite):
        raise RuntimeError("the leave-one-out recount does not reproduce the headline")
    run.stats["divergence_leaving_out_one_source"] = _leave_one_out(pair_evidence)
    run.stats["headline"] = {
        "pairs_checkable": checkable,
        "pairs_with_a_definite_external_statement": definite,
        "of_those_the_external_source_agrees_with_the_camp_placement":
            external_totals.get(EXTERNAL_AGREES_CAMP, 0),
        "of_those_the_external_source_says_something_different": divergent,
        "divergence_within_the_checkable_subset_pct": runner.pct(divergent, definite, 2),
        # Deliberately absent: any projection of the rate above onto the
        # unchecked remainder.  See the module docstring; the report says so
        # in words and the JSON says so by not containing the field.
        "projection_onto_the_unchecked_remainder": None,
    }

    run.stats["agreement_with_the_list_by_citation"] = agreement_by_citation(
        run.corpus, coverage, min_tier)
    run.stats["the_list_cites"] = list_citations(run.corpus.jms())
    run.stats["the_other_sources_against_the_list"] = citation_totals(
        run.corpus, coverage, min_tier)

    run.stats["alive_after_a_stated_death"] = alive_after_a_stated_death(
        run.paths, run.corpus, {str(j["record_id"]) for j, _m, _x in resolved},
        {str(m["record_id"]) for _j, m, _x in resolved})

    _write_report(run, total, checkable, checkable_firm, name_only_only,
                  unchecked, definite, divergent, external_totals, internal_all,
                  cross_tab, tier_histogram, sources_per_pair, per_source_pairs,
                  per_source_tier0, per_source_verdict, min_tier,
                  len(readable_roster), len(readable_parses["znaci"]))
    return run.write()


def _write_report(run, total, checkable, checkable_firm, name_only_only,
                  unchecked, definite, divergent, external_totals, internal_all,
                  cross_tab, tier_histogram, sources_per_pair, per_source_pairs,
                  per_source_tier0, per_source_verdict, min_tier,
                  readable_roster_records, znaci_records_read_cleanly):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "This report measures how much of the linkage between the Jasenovac "
        "Memorial Site list and the 1964 Yugoslav register can be checked "
        "against a source that is independent of both, what those checks say, "
        "and how large the part that cannot be checked is. It does not decide "
        "which source is right about any person, and no number in it should be "
        "read as doing so.")

    report.heading("(a) how much is checkable")
    report.kv("linked pairs", total)
    report.kv("checkable against an independent source", checkable,
              f"{runner.pct(checkable, total, 2)}% of pairs")
    report.kv("touched only on a bare name", name_only_only,
              "excluded: homonyms")
    report.kv("touched by no independent source", unchecked)
    report.kv("unchecked remainder", name_only_only + unchecked,
              f"{runner.pct(name_only_only + unchecked, total, 2)}% of pairs")
    report.blank()
    report.paragraph(
        f"A pair counts as checkable when an independent source names the "
        f"person on one side or the other and states at least {min_tier} of "
        f"the corroborating fields (father's name, birth year, birth place), "
        f"all of which then had to agree. A match on a bare name is not "
        f"counted, because in a register of 657,101 people a shared "
        f"South-Slavic name is more often a coincidence than a person.")
    report.blank()
    report.line("corroborating fields per independent match:")
    report.table(["fields agreed", "matches"],
                 [[k, v] for k, v in sorted(tier_histogram.items())])
    report.blank()
    report.line("independent sources per checkable pair:")
    report.table(["sources", "pairs"],
                 [[k, v] for k, v in sorted(sources_per_pair.items())])
    report.blank()
    report.paragraph(
        f"No confidence floor is applied to any source, including the two that "
        f"are parses of scanned books rather than transcriptions: the Miletić "
        f"rosters and the znaci.org rosters. Withdrawing the lines whose names "
        f"a parser reconstructed rather than read, or whose page cannot be "
        f"cited, or -- for Miletić, which scores its own rows -- which it read "
        f"at a confidence below "
        f"{corpus_module.MILETIC_EVIDENCE_CONFIDENCE}, leaves "
        f"{readable_roster_records:,} of "
        f"{len(run.corpus.miletic()):,} Miletić records and "
        f"{znaci_records_read_cleanly:,} of "
        f"{len(run.corpus.znaci()):,} znaci records, and leaves "
        f"{checkable_firm:,} of the {checkable:,} checkable pairs "
        f"({runner.pct(checkable_firm, total, 2)}% of the linkage rather than "
        f"{runner.pct(checkable, total, 2)}%). That is the amount by which "
        f"the figure above depends on the parsers having been right.")

    report.heading("(b) what the checks say")
    report.paragraph(
        "For each checkable pair, the most informative statement any "
        "independent source makes about the death. 'Agrees with the camp "
        "placement' means the independent record names a place inside the "
        "Jasenovac sites; it is a statement about two texts matching, "
        "not a verification.")
    report.blank()
    report.table(
        ["what the independent source says", "pairs", "% of checkable"],
        [[name.replace("_", " "), external_totals.get(name, 0),
          runner.pct(external_totals.get(name, 0), checkable, 2)]
         for name in EXTERNAL_ORDER])
    report.blank()
    report.kv("pairs with a definite external statement", definite)
    report.kv("  of those, agreeing with the camp placement",
              external_totals.get(EXTERNAL_AGREES_CAMP, 0),
              f"{runner.pct(external_totals.get(EXTERNAL_AGREES_CAMP, 0), definite, 2)}%")
    report.kv("  of those, saying something different", divergent,
              f"{runner.pct(divergent, definite, 2)}%")
    report.paragraph(
        "Where an independent source says something different, this study "
        "records that there is a difference between the sources. It does not "
        "record that the Jasenovac list is mistaken, and it does not record "
        "that the independent source is. Both statements exist, both are "
        "cited, and the reader is given what is needed to examine the case: "
        "that is the point of the export layer, and the adjudication is the "
        "reader's, not this package's.")

    report.heading("the two compilations against the independent record")
    report.paragraph(
        "Rows: what the 1964 register says about the death. Columns: what the "
        "independent source says. The Jasenovac list places all of its records "
        "at the Jasenovac sites by construction, so the register is the only one "
        "of the two compilations with something to vary. Read this as a "
        "cross-tabulation of three statements, not as a scoreboard.")
    report.blank()
    report.table(
        ["register says"] + [name.replace("_", " ") for name in EXTERNAL_ORDER],
        [[internal.replace("register_", "").replace("_", " ")]
         + [cross_tab.get((internal, external), 0) for external in EXTERNAL_ORDER]
         for internal in INTERNAL_ORDER])

    report.heading("(c) the unchecked remainder")
    report.kv("pairs no independent source can check", name_only_only + unchecked,
              f"{runner.pct(name_only_only + unchecked, total, 2)}% of the linkage")
    report.paragraph(
        "The rate in section (b) is not carried onto these pairs, here or "
        "anywhere in the paper, and the stats file records the projection as "
        "null rather than omitting the question.")
    report.paragraph(
        "The reason is that the checkable subset is not a sample of the "
        "linkage. Every independent source used here over-represents the well "
        "documented: a biographical lexicon contains the notable, the Italian "
        "files contain those who reached Italy, the Auschwitz certificates "
        "contain the registrations that were made and survived, and the "
        "wartime rosters contain the transports whose paperwork was kept and "
        "later published. Being checkable is correlated with having been "
        "recorded carefully, which is very likely correlated with having been "
        "recorded consistently. A rate measured where the documentation is "
        "best has no defensible claim on the part where there is none -- in "
        "either direction. Anyone quoting section (b) is asked to quote this "
        "paragraph with it.")

    report.heading("per independent source")
    report.paragraph(
        "'can check' counts linked pairs this source corroborates beyond a "
        "name; 'name only' counts pairs it touches on a name alone and which "
        "are therefore not counted as checked. The verdict columns count "
        "independent records, not pairs, so a pair checked by two sources "
        "appears in both rows.")
    report.blank()
    report.table(
        ["source", "records", "can check", "name only"]
        + [name.replace("_", " ") for name in EXTERNAL_ORDER],
        [[source, len(run.corpus.get(source)), per_source_pairs.get(source, 0),
          per_source_tier0.get(source, 0)]
         + [per_source_verdict[source].get(name, 0) for name in EXTERNAL_ORDER]
         for source in corpus_module.CROSSREF_SOURCES])


if __name__ == "__main__":
    raise SystemExit(main())
