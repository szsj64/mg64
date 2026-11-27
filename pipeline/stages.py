# -*- coding: utf-8 -*-
"""The map of the build: every stage, what it writes, and whether it can be got back.

    python3 -m pipeline.stages          # print the map
    python3 -m pipeline.stages --sizes  # ... and what each occupies on disk

This is the design the rest of the package is built on, so it is written down
once, here, as data rather than as prose.  Everything in :mod:`pipeline.cache`
and :mod:`pipeline.clean` is a consequence of one column of it.

The one distinction that matters
--------------------------------
Every stage is either **downloaded** or **derived**.

A *downloaded* stage got its bytes from somewhere that is not this machine: a
scan from znaci.org, tens of thousands of pages from a memorial site's server,
a spreadsheet from a museum.  It is slow, it is fragile, it depends on other
people's websites still being up and still serving the same file, and some of it
is now only obtainable from an archive snapshot.  **Nothing here ever deletes
it.**

A *derived* stage was computed from a downloaded one by code in this repository.
It can be got back by running that code again.  It is therefore the only thing
that may be cached, and the only thing that may be purged.

The two findings that shaped the purge
--------------------------------------
Both came from reading a real build tree rather than from reading the code, and
either of them would have made a plausible-looking implementation destructive.

**Some artifacts are symlinks out of the tree.**  On the machine this was
written for, ``jms/jms.json``, ``mg64/mg64.tsv`` and all six cross-reference
inputs are symbolic links into directories elsewhere -- between them, both
principal lists and the whole cross-reference corpus.  Removing the *link*
leaves the target alive and the build dead, and no re-download restores it,
because the link is standing in for work done outside this repository.  So:
**a symlink is never deleted and never followed**, whatever the map says about
the path it occupies.  See :func:`pipeline.clean.plan`.

**The build holds files this repository does not produce.**  ``build/reports/``
contains ``numbermap.json`` and ``numbermap.md``, written by the manuscript's
number checker, which lives outside the released code.  A purge that removed the
*directory* would take them with it.  So the allowlist names **what a released
stage writes**, item by item, and anything else found in the build is left where
it is.  The rule is worth stating as a rule: this package deletes what it can
explain, and nothing else.

About the cost column
---------------------
It is an order of magnitude, not a measurement, and it is here for one purpose:
deciding what is worth the risk of caching at all.  Two figures are measured and
are marked as such.  Nothing in the code branches on this column.
"""

from __future__ import annotations

import argparse
import dataclasses
import glob
import os
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

#: A downloaded stage: bytes from somebody else's server.  Never deleted.
DOWNLOADED = "downloaded"

#: A derived stage: computed here from downloaded bytes by code in this
#: repository.  Cacheable, and purgeable.
DERIVED = "derived"


@dataclasses.dataclass(frozen=True)
class Stage:
    """One step of the build."""

    #: ``group.step``, matching how the command is spelled.  Used on the
    #: command line, as the cache sidecar's name, and as the key of
    #: :data:`STAGES`.
    name: str
    #: :data:`DOWNLOADED` or :data:`DERIVED`.
    kind: str
    #: The command that produces it, as ``pipeline.sh`` runs it.  Quoted
    #: verbatim when something is missing, in the manner of
    #: :data:`analysis.paths.PRODUCED_BY`: a path is not an instruction.
    command: str
    #: What it writes, as paths relative to the build root.  A trailing ``/``
    #: means the whole directory; otherwise it is a glob over files.  This is
    #: the allowlist :mod:`pipeline.clean` deletes from, so it must name
    #: everything the stage writes and nothing it does not.
    writes: Tuple[str, ...]
    #: Patterns removed from what :attr:`writes` resolved to.  One case needs
    #: it and it is worth the field: the znaci.org rosters and Miletic's three
    #: volumes are downloaded into the same ``pdf/`` directory by different
    #: modules, and no glob separates them by name -- twenty of the roster
    #: files are numbered without a part suffix in exactly the way the three
    #: volumes are.  Without this, one stage claims another's files, the sizes
    #: are reported 125 MB too high, and the check that no two stages own the
    #: same path can only be made against the patterns rather than against what
    #: is on disk.  Both stages here are downloaded, so nothing was at risk of
    #: deletion; the next such overlap may not be so lucky.
    excludes: Tuple[str, ...] = ()
    #: The stages it consumes, by name.  A derived stage's *inputs* are exactly
    #: what these wrote, which is how :mod:`pipeline.cache` fingerprints it
    #: without a second declaration of the same fact to keep in step.
    reads: Tuple[str, ...] = ()
    #: Order of magnitude only -- see the module docstring.
    cost: str = ""
    #: One sentence, for the printed map.
    note: str = ""


#: The five memorial books' parse stages, which every stage that loads all the
#: sources reads.  Named once, because the first version of this map listed
#: them as stages and forgot them as inputs: under ``--reuse`` a changed book
#: would then not have invalidated ``analyze``.
BOOKLISTS_PARSE = ("tulekovic.parse", "lukic.parse", "dizdarevic.parse",
                   "baic.parse", "miljkovic.parse")


def _stages() -> Tuple[Stage, ...]:
    """The map itself.  A function only so the long list is indented once."""
    return (
        # ---- downloaded: the scans -------------------------------------
        Stage("miletic.download", DOWNLOADED,
              "python3 -m acquire.miletic.download",
              ("pdf/510.pdf", "pdf/512.pdf", "pdf/513.pdf",
               "toc/510.html", "toc/512.html", "toc/513.html",
               "manifest.json"),
              cost="tens of minutes, ~160 MB",
              note="Miletic's three volumes as published scans, with their "
                   "tables of contents and a SHA-256 for each."),
        Stage("znaci.download", DOWNLOADED,
              "python3 -m acquire.znaci.download -v",
              # The landing pages are ``.htm``, Miletic's are ``.html``, which
              # is the accident of two sites' conventions that keeps ``toc/``
              # unambiguous.  ``pdf/*.htm`` is a single file: one roster whose
              # znaci.org id serves a page rather than a scan.
              ("pdf/*.pdf", "pdf/*.htm", "toc/*.htm", "znaci/manifest.json"),
              # znaci.org ids 510, 512 and 513 are Miletic's three volumes.
              # acquire/znaci/rosters.py excludes them by name, because reading
              # the same book on both sides of a linkage would count its
              # agreement with itself as evidence; the map has to exclude them
              # here for the same reason it excludes anything -- so that the
              # stage that does download them is their only owner.
              excludes=("pdf/510.pdf", "pdf/512.pdf", "pdf/513.pdf"),
              cost="hours, ~600 MB",
              note="The 123 pinned znaci.org roster scans."),
        # ---- downloaded: the two principal lists ------------------------
        Stage("jms.fetch", DOWNLOADED,
              "python3 -m acquire.jms fetch",
              ("jms/pages/", "jms/page_urls.txt"),
              cost="hours -- one HTTP request per person, politely delayed",
              note="One HTML page per named victim from the memorial site."),
        Stage("mg64.download", DOWNLOADED,
              "python3 -m acquire.mg64 download",
              ("mg64/pdf/",),
              cost="minutes",
              note="The eight PDFs of the 1964 register."),
        # ---- downloaded: the five local memorial books -------------------
        Stage("tulekovic.download", DOWNLOADED,
              "python3 -m acquire.booklists.tulekovic -v",
              ('crossref/tulekovic/tanja_tulekovic.pdf',),
              cost="seconds",
              note="The book as znaci.org serves it, checked against a pinned SHA-256."),
        Stage("lukic.download", DOWNLOADED,
              "python3 -m acquire.booklists.lukic -v",
              ('crossref/lukic/106_7.htm', 'crossref/lukic/106_8.htm',),
              cost="seconds",
              note="The book as znaci.org serves it, checked against a pinned SHA-256."),
        Stage("dizdarevic.download", DOWNLOADED,
              "python3 -m acquire.booklists.dizdarevic -v",
              ('crossref/dizdarevic/827.pdf',),
              cost="seconds",
              note="The book as znaci.org serves it, checked against a pinned SHA-256."),
        Stage("baic.download", DOWNLOADED,
              "python3 -m acquire.booklists.baic -v",
              ('crossref/baic/142_60.pdf',),
              cost="seconds",
              note="The book as znaci.org serves it, checked against a pinned SHA-256."),
        Stage("miljkovic.download", DOWNLOADED,
              "python3 -m acquire.booklists.miljkovic -v",
              ('crossref/miljkovic/587.pdf',),
              cost="seconds",
              note="The book as znaci.org serves it, checked against a pinned SHA-256."),
        # ---- downloaded: the cross-references ---------------------------
        Stage("romano.download", DOWNLOADED,
              "python3 -m acquire.crossref.romano.download",
              ("crossref/romano/jr.pdf",), cost="minutes",
              note="Romano's book, scanned."),
        Stage("cendo.download", DOWNLOADED,
              "python3 -m acquire.crossref.svob.download",
              ("crossref/svob/cendo.pdf",), cost="minutes",
              note="Svob's database, as published."),
        Stage("pizzuti.download", DOWNLOADED,
              "python3 -m acquire.crossref.pizzuti.download",
              ("crossref/pizzuti/pages/",), cost="tens of minutes",
              note="Pizzuti's database, one page at a time."),
        Stage("pizzuti.download_pdf", DOWNLOADED,
              "python3 -m acquire.crossref.pizzuti.download_pdf",
              ("crossref/pizzuti/dbcompleto.pdf",), cost="seconds",
              note="The publisher's own complete export, which is what dates "
                   "and hashes the snapshot the paged HTML was taken from.  "
                   "Nothing reads it; see the module's docstring for why it is "
                   "fetched anyway and why it is not the parse input."),
        Stage("auschwitz.download", DOWNLOADED,
              "python3 -m acquire.crossref.auschwitz.get_table",
              ("crossref/auschwitz/*.xlsx",), cost="seconds",
              note="The Auschwitz death certificates table."),
        Stage("hbl.download", DOWNLOADED,
              "python3 -m acquire.crossref.lexicon.hbl_get_pages",
              ("crossref/lexicon/hbl/pages/",
               "crossref/lexicon/hbl/list.html"),
              cost="tens of minutes",
              note="The Croatian biographical lexicon, page by page."),
        Stage("zbl.download", DOWNLOADED,
              "python3 -m acquire.crossref.lexicon.zbl_get_pages",
              ("crossref/lexicon/zbl/pages/",), cost="tens of minutes",
              note="The Jewish biographical lexicon, page by page."),

        # ---- derived: Miletic -------------------------------------------
        Stage("miletic.extract", DERIVED,
              "python3 -m acquire.miletic.extract",
              ("text/*.layout.txt", "text/*.pagemap.json"),
              reads=("miletic.download",), cost="minutes",
              note="pdftotext -layout over the three volumes, plus a map from "
                   "page number to character offset."),
        Stage("miletic.segment", DERIVED,
              "python3 -m acquire.miletic.segment_docs",
              ("miletic/*/documents/", "reports/*.segmentation.json"),
              reads=("miletic.extract",), cost="a minute",
              note="The running text cut into the 655 numbered documents."),
        Stage("miletic.parse", DERIVED,
              "python3 -m acquire.miletic.parse_tables",
              # The last two were missing from the first version of this map,
              # and the full-scale purge-and-rebuild is what found them: a
              # hundred and three files survived a purge that was supposed to
              # have removed everything derived, and the rebuild then wrote
              # over some but not all of them.  That is the failure this map
              # exists to prevent, so the manner of finding it is worth
              # recording -- an allowlist can only be checked against a real
              # build, by listing every file no stage claims.
              ("exports/persons.csv", "exports/persons.jsonl",
               "reports/*.tables.json",
               "miletic/*/tables/", "miletic/*/persons.csv"),
              reads=("miletic.segment",), cost="minutes",
              note="One row per named person in the rosters, with provenance."),
        Stage("miletic.register", DERIVED,
              "python3 -m acquire.miletic.register",
              ("miletic/knjiga3/register.csv", "reports/knjiga3.register.json"),
              reads=("miletic.extract",), cost="a minute",
              note="Volume III's index of personal names -- the editor's own "
                   "statement of who is printed in the three books."),
        Stage("miletic.validate", DERIVED,
              "python3 -m acquire.miletic.validate",
              ("reports/corpus.json",),
              reads=("miletic.parse", "miletic.register"), cost="seconds",
              note="The corpus report the data-quality audit reads."),
        # ---- derived: the two principal lists ---------------------------
        Stage("jms.extract", DERIVED,
              "python3 -m acquire.jms extract",
              ("jms/jms.json",), reads=("jms.fetch",), cost="minutes",
              note="The fetched pages read into one record per person."),
        Stage("mg64.extract", DERIVED,
              "python3 -m acquire.mg64 extract",
              ("mg64/lines/",), reads=("mg64.download",), cost="minutes",
              note="One text line per register entry, with its location."),
        Stage("mg64.parse", DERIVED,
              "python3 -m acquire.mg64 parse",
              ("mg64/mg64.tsv",), reads=("mg64.extract",), cost="minutes",
              note="The register's fifteen columns, one row per record."),
        # ---- derived: the cross-references ------------------------------
        Stage("romano.extract", DERIVED,
              "python3 -m acquire.crossref.romano.extract",
              ("crossref/romano/jr_persons.txt",),
              reads=("romano.download",), cost="minutes",
              note="The person entries lifted out of the scan."),
        Stage("romano.parse", DERIVED,
              "python3 -m acquire.crossref.romano.parse",
              ("crossref/romano/jr_parsed.json",),
              reads=("romano.extract",), cost="seconds",
              note="Those entries read into fields."),
        Stage("cendo.extract", DERIVED,
              "python3 -m acquire.crossref.svob.extract",
              ("crossref/svob/cendo.xlsx", "crossref/svob/cendo.json"),
              reads=("cendo.download",), cost="minutes",
              note="The published tables as data."),
        Stage("pizzuti.extract", DERIVED,
              "python3 -m acquire.crossref.pizzuti.extract",
              ("crossref/pizzuti/ap.json",),
              reads=("pizzuti.download",), cost="minutes",
              note="The fetched pages read into records, in Italian."),
        Stage("pizzuti.translate", DERIVED,
              "python3 -m acquire.crossref.pizzuti.translate",
              ("crossref/pizzuti/ap_hr.json",),
              reads=("pizzuti.extract",), cost="seconds",
              note="The same records with the field names the loader expects."),
        # ---- derived: the five local memorial books ----------------------
        Stage("tulekovic.parse", DERIVED,
              "python3 -m acquire.booklists.tulekovic -v",
              ("crossref/tulekovic/tulekovic.json",),
              reads=("tulekovic.download",), cost="seconds",
              note="The book's lists of the dead read into rows."),
        Stage("lukic.parse", DERIVED,
              "python3 -m acquire.booklists.lukic -v",
              ("crossref/lukic/lukic.json",),
              reads=("lukic.download",), cost="seconds",
              note="The book's lists of the dead read into rows."),
        Stage("dizdarevic.parse", DERIVED,
              "python3 -m acquire.booklists.dizdarevic -v",
              ("crossref/dizdarevic/dizdarevic.json",),
              # mg64.parse too: acquire/booklists/locative.py puts a printed
              # locative back into the nominative only where the 1964
              # register attests it, and without mg64.tsv the module stops.
              reads=("dizdarevic.download", "mg64.parse"), cost="seconds",
              note="The book's lists of the dead read into rows."),
        Stage("baic.parse", DERIVED,
              "python3 -m acquire.booklists.baic -v",
              ("crossref/baic/baic.json",),
              # mg64.parse too: acquire/booklists/locative.py puts a printed
              # locative back into the nominative only where the 1964
              # register attests it, and without mg64.tsv the module stops.
              reads=("baic.download", "mg64.parse"), cost="seconds",
              note="The book's lists of the dead read into rows."),
        Stage("miljkovic.parse", DERIVED,
              "python3 -m acquire.booklists.miljkovic -v",
              ("crossref/miljkovic/miljkovic.json",),
              reads=("miljkovic.download",), cost="seconds",
              note="The book's lists of the dead read into rows."),
        # ---- derived: znaci ---------------------------------------------
        Stage("znaci.extract", DERIVED,
              "python3 -m acquire.znaci.extract -v",
              ("znaci/text/",), reads=("znaci.download",),
              cost="tens of minutes -- 18,793 pages",
              note="A page of text from every pinned roster scan."),
        Stage("znaci.segment", DERIVED,
              "python3 -m acquire.znaci.segment -v",
              ("znaci/entries/",), reads=("znaci.extract",), cost="minutes",
              note="Those pages cut into one entry per named person."),
        Stage("znaci.persons", DERIVED,
              "python3 -m acquire.znaci.persons",
              ("znaci/persons/",), reads=("znaci.segment",), cost="minutes",
              note="A person read out of every entry, field by field."),

        # ---- derived: the analyses --------------------------------------
        Stage("analyze", DERIVED,
              "python3 -m analysis.run_all -v",
              ("analysis/",),
              reads=("jms.extract", "mg64.parse", "miletic.validate",
                     "miletic.parse", "miletic.register", "romano.parse",
                     "cendo.extract", "pizzuti.translate", "auschwitz.download",
                     "hbl.download", "zbl.download", "znaci.persons",
                     *BOOKLISTS_PARSE),
              cost="MEASURED: about twenty minutes",
              note="The sixteen analyses, in dependency order, and the pair "
                   "files they all read."),

        # ---- derived: the exports ----------------------------------------
        # These run only under ``pipeline.sh --export``, never by default --
        # they are for a reader rather than for the paper, and every one of them
        # requires an explicit output path because the files name people who
        # were killed.  They are claimed here regardless of how they are
        # invoked: a stage that writes into the build and is not on this map
        # survives a purge, and the rebuild then writes over some of what
        # survived but not all of it, which is exactly the failure this map
        # exists to prevent.  The commands below therefore name the directory
        # *this* project writes them to, not a default there is none of, and
        # they are the same paths ``--export`` passes.
        #
        # ``export.postgres`` is still deliberately absent: nothing in this
        # project fixes a location for it, so a path here would be a guess.  If
        # it is run into the build tree ``--unclaimed`` will say so, which is
        # the map working and not the map failing.
        Stage("export.review", DERIVED,
              "python3 -m export.review_tool -o $B/exports/review.html -v",
              # ``exports.json`` is the whole folder's manifest sidecar and this
              # is the folder's principal writer, so it is claimed here.  The
              # two ``persons`` files beside it belong to ``miletic.persons``,
              # which names them itself.
              ("exports/review.html", "exports/scans/", "exports/exports.json"),
              reads=("analyze",),
              cost="MEASURED: about a minute",
              note="The cases one at a time, for a reviewer to work through. "
                   "The scans/ folder beside it holds the cited pages the "
                   "links in it point into, so the two travel together."),
        Stage("export.checked", DERIVED,
              "python3 -m export.checked -o $B/exports/checked/checked.xlsx -v",
              ("exports/checked/",),
              reads=("analyze",),
              cost="minutes",
              note="Every pair of the principal linkage an independent source "
                   "can check, agreeing or not, with what each source says."),
        Stage("export.review_linkages", DERIVED,
              "python3 -m export.review_tool -o $B/exports/review_linkages "
              "--linkage ALL -v",
              ("exports/review_linkages/",),
              reads=("analyze",),
              cost="MEASURED: about ten minutes, and the largest page it "
                   "writes is miletic__mg64 at ten thousand cases",
              note="The same tool over every other linkage, one page "
                   "each. Separate from review.html because that file is the "
                   "principal linkage and is the one to hand to someone who "
                   "asked for the cases; these answer a different question "
                   "and carry no independent-evidence block, because "
                   "'independent' in this study means independent of the two "
                   "principal lists."),
        Stage("figures", DERIVED,
              "python3 -m figures.make_all",
              ("reports/figures/",),
              # The numbers each figure prints, one JSON per figure, which the
              # manuscript's number checker reads.  The images themselves go to
              # the paper's img/ directory by default, outside the build; a run
              # into another build root draws them here instead (pipeline.sh),
              # so that it never overwrites the figures the paper prints.
              reads=("analyze",),
              cost="seconds",
              note="The fifteen figures, and the numerals each one prints."),
        Stage("export.variants", DERIVED,
              "python3 -m export.variants --linkage jms__mg64 -v",
              ("reports/pair_variants/",),
              # Not under exports/: it is a sidecar the exporters join against,
              # never a thing a reader opens, so it sits with the other reports.
              reads=("analyze",),
              cost="MEASURED: about two and a half minutes",
              note="Per pair of the principal linkage: the birth-year "
                   "tolerances at which it still forms, and the "
                   "Fellegi-Sunter verdict on it. Both re-asserted against "
                   "the published stats on every run."),
        Stage("export.overview", DERIVED,
              "python3 -m export.overview -o $B/exports/overview.html -v",
              ("exports/overview.html",),
              # After the sidecar, whose two columns it shows, and after the
              # review tool, whose cases its first column links to: run before
              # either and the page is written with the columns saying "not
              # computed" and the links opening nothing.
              reads=("analyze", "export.variants", "export.review"),
              cost="MEASURED: about a minute",
              note="One row per case, with how firmly each is linked: at "
                   "which birth-year tolerances the pair still forms, and "
                   "what a probabilistic model made of it."),
        Stage("export.agreement", DERIVED,
              "python3 -m export.agreement_page "
              "-o $B/exports/agreement.html -v",
              ("exports/agreement.html",),
              # One published stats file and nothing else: no sidecar, no
              # linkage, no scans folder beside it.  It is also the only
              # export whose output could safely have had a default path,
              # because it names nobody; the path is given here all the same,
              # so that this map and the file agree on where it lands.
              reads=("analyze",),
              cost="seconds",
              note="Every pair of the fifteen sources against each other: how "
                   "often the two state the same place of death and the same "
                   "fate, over how many comparisons, and whether this study "
                   "configures a linkage for the pair at all."),
        Stage("export.compare", DERIVED,
              "python3 -m export.source_pair -o $B/exports/compare.html -v",
              ("exports/compare.html",),
              # The counts are the stats files'; the places and examples are
              # worked out here from the pair files and, for the 78 pairs of
              # sources that are not configured linkages, by linking them in
              # memory exactly as analysis.triangulate does.
              reads=("analyze",),
              cost="minutes",
              note="Any two of the fifteen sources side by side: the linked "
                   "pairs, where their death places differ, the places most "
                   "often named there, and example pairs record above record."),
        Stage("export.pairs", DERIVED,
              "python3 -m export.pair_workbook -d $B/exports/pairs/ -v",
              ("exports/pairs/",),
              reads=("analyze",),
              cost="MEASURED: about two minutes",
              note="One workbook per linkage: every pair formed, the near "
                   "misses beside them, and neither judged."),
        Stage("export.pair_pages", DERIVED,
              "python3 -m export.pair_page -d $B/exports/pairs_html/ -v",
              # Its own scans/ folder, under the directory it was given, for the
              # same reason the review tool has one.
              ("exports/pairs_html/",),
              reads=("analyze",),
              cost="MEASURED: about two minutes",
              note="The same rows as the workbooks, as pages: no hyperlink "
                   "cap, so every address is a link a reader can follow."),
        Stage("export.sources", DERIVED,
              "python3 -m export.source_browser -v",
              ("exports/sources/",),
              reads=("jms.extract", "mg64.parse", "miletic.validate",
                     "miletic.parse", "miletic.register", "romano.parse",
                     "cendo.extract", "pizzuti.translate", "auschwitz.download",
                     "hbl.download", "zbl.download", "znaci.persons",
                     *BOOKLISTS_PARSE),
              cost="MEASURED: about a minute, ~140 MB",
              note="One page over each source -- every record, a filter and a "
                   "distribution per column -- and a front door over the fifteen. "
                   "Generated locally and never committed."),
        Stage("export.cases", DERIVED,
              "python3 -m export.workbook -o $B/exports/cases.xlsx -v",
              # Two files from one command: the workbook and, beside it, the
              # same cases as a page.  The scans/ folder they both link into is
              # claimed by ``export.review``, which writes it first.
              ("exports/cases.xlsx", "exports/cases.html"),
              reads=("analyze",),
              cost="MEASURED: about a minute",
              note="The worklist: one sheet of terms, one row per case, and "
                   "one empty verdict column for the reader to fill in."),
        Stage("export.people", DERIVED,
              "python3 -m export.person_browser -d $B/exports/people/ -v",
              # ``people/`` and not ``persons/``: ``exports/persons.csv`` and
              # ``exports/persons.jsonl`` beside it are the Miletić register's,
              # claimed by ``miletic.persons``, and two names one letter apart
              # over two different things is how a purge deletes the wrong one.
              ("exports/people/",),
              reads=("analyze",),
              cost="MEASURED: about seventeen minutes, ~1.1 GB",
              note="Every person the study read, sharded so no file is over "
                   "two thousand records: type a name and get an answer."),
        # NOT a reader-facing export (a reader need not know the earlier
        # project's story): an internal check,
        # written under reports/ so the index of the exports never lists it.
        Stage("report.predecessor", DERIVED,
              "python3 ../predecessor_compare.py "
              "-o $B/reports/predecessor/index.html",
              # The csv is this study's own case table, regenerated by the
              # script through ``export.casebook`` and kept so a rerun can be
              # pointed at it with ``--cases``; it is the one thing the script
              # writes outside the folder it was given.
              ("reports/predecessor/", "reports/predecessor_cases.csv"),
              # The only stage whose command is not a module of the released
              # code.  The script sits at the repository root beside
              # ``checknums.py`` because it is *about* this build rather than
              # part of it: it needs a match list frozen out of the earlier
              # project, which is not ours to redistribute.  It is claimed here
              # regardless, because what it writes lands in the build tree and
              # anything there that this map does not name survives a purge.
              reads=("analyze",),
              cost="MEASURED: about half a minute",
              note="Every match the reference extraction makes over these same inputs, "
                   "and what became of it here -- kept, reclassified, linked "
                   "to another register record, or not linked at all."),
        Stage("export.index", DERIVED,
              "python3 -m export.index_page -d $B/exports -v",
              ("exports/index.html",),
              # Last, and reads the others, because it is built from the
              # manifests they write and reports when a folder mixes builds.
              reads=("export.review", "export.overview", "export.agreement",
                     "export.compare",
                     "export.pairs", "export.pair_pages", "export.sources",
                     "export.cases", "export.people"),
              cost="seconds",
              note="One page over the whole exports folder: what is in it, "
                   "how big, and which build wrote each file."),
    )


#: Every stage, by name, in the order the pipeline runs them.
STAGES: Dict[str, Stage] = {stage.name: stage for stage in _stages()}

#: The derived stages -- the only ones that may be cached or purged.
DERIVED_STAGES: Tuple[str, ...] = tuple(
    name for name, stage in STAGES.items() if stage.kind == DERIVED)

#: The downloaded ones, named here so that a caller asking to purge one gets a
#: refusal that says *why* rather than "unknown stage".
DOWNLOADED_STAGES: Tuple[str, ...] = tuple(
    name for name, stage in STAGES.items() if stage.kind == DOWNLOADED)


def resolve(root: str, pattern: str) -> List[str]:
    """The paths under ``root`` that one :attr:`Stage.writes` entry names.

    A trailing ``/`` means a directory and yields the directory itself; anything
    else is a glob over files.  Symbolic links are returned like anything else
    -- deciding what to do about them is :mod:`pipeline.clean`'s job and is not
    quietly settled here, where it would be easy to miss.
    """
    if pattern.endswith("/"):
        found = glob.glob(os.path.join(root, pattern[:-1]))
        return sorted(path for path in found if os.path.isdir(path))
    return sorted(glob.glob(os.path.join(root, pattern)))


def outputs(root: str, stage: Stage) -> List[str]:
    """Everything of ``stage``'s that is on disk, in :attr:`Stage.writes` order."""
    refused = {path for pattern in stage.excludes
               for path in resolve(root, pattern)}
    return [path for pattern in stage.writes
            for path in resolve(root, pattern) if path not in refused]


def inputs(root: str, stage: Stage) -> List[str]:
    """Everything the stage reads, as paths: what the stages it reads wrote.

    Declared once, in :attr:`Stage.reads`, rather than a second time as a list
    of paths.  A second list would be a second thing to keep in step with the
    first, and a cache whose idea of its own inputs has drifted is a cache that
    serves a stale result -- which is worse than no cache at all.
    """
    return [path for name in stage.reads
            for path in outputs(root, STAGES[name])]


def owners(root: str) -> Dict[str, str]:
    """Every file in the build that some stage claims, mapped to that stage."""
    claimed: Dict[str, str] = {}
    for name, stage in STAGES.items():
        for path in outputs(root, stage):
            if os.path.isdir(path):
                for here, _dirs, files in os.walk(path):
                    for leaf in files:
                        claimed[os.path.join(here, leaf)] = name
            else:
                claimed[path] = name
    return claimed


#: ``pipeline.cache.SIDECAR_DIR``, named here because ``cache`` imports this
#: module and not the other way round; a test holds the two equal.
REUSE_RECORD_DIR = ".pipeline"


def unclaimed(root: str) -> List[str]:
    """Files in the build that no stage says it wrote, relative to ``root``.

    The one check an allowlist cannot be given by reading itself.  Two kinds of
    thing turn up here and they need opposite treatment:

    *Something this repository writes that the map forgot.*  That is a bug, and
    a quiet one: :mod:`pipeline.clean` will leave it behind after a purge that
    reported success, and the next run will write over some of it and not the
    rest.  Exactly that happened to ``miletic/*/tables/`` and
    ``miletic/*/persons.csv``, and this is how it was found -- by purging a real
    build and asking what was still standing.

    *Something written by a tool that is not in this repository.*  That is
    correct and must stay correct.  ``reports/numbermap.json`` and
    ``numbermap.md`` come from the manuscript's number checker; they are the
    reason the map names files rather than directories.

    Symbolic links are not followed, so a link to another repository does not
    drag its contents into the answer.
    """
    claimed = owners(root)
    found: List[str] = []
    for here, dirs, files in os.walk(root):
        dirs[:] = [name for name in sorted(dirs)
                   if not os.path.islink(os.path.join(here, name))
                   # the reuse records, written by pipeline.cache and purged
                   # with their stages -- this repository's, and no stage's
                   and not (here == root and name == REUSE_RECORD_DIR)]
        for leaf in sorted(files):
            path = os.path.join(here, leaf)
            if path not in claimed:
                found.append(os.path.relpath(path, root))
    return found


def size(paths: Iterable[str]) -> int:
    """How many bytes the given paths occupy, following no symbolic link."""
    total = 0
    for path in paths:
        if os.path.islink(path):
            continue
        if os.path.isdir(path):
            for here, _dirs, files in os.walk(path):
                total += sum(
                    os.path.getsize(os.path.join(here, name))
                    for name in files
                    if not os.path.islink(os.path.join(here, name)))
        elif os.path.exists(path):
            total += os.path.getsize(path)
    return total


def human(count: int) -> str:
    if count < 1024:
        return f"{count} B"
    if count < 1024 * 1024:
        return f"{count / 1024:.0f} kB"
    if count < 1024 * 1024 * 1024:
        return f"{count / (1024 * 1024):.1f} MB"
    return f"{count / (1024 * 1024 * 1024):.2f} GB"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else "
                         "<repo>/../build).")
    ap.add_argument("--sizes", action="store_true",
                    help="Also report what each stage occupies on disk, which "
                         "needs a build to look at.")
    ap.add_argument("--unclaimed", action="store_true",
                    help="Instead of the map, list the files in the build that "
                         "no stage claims -- the check that the allowlist is "
                         "complete.  Exits 1 if there are any.")
    args = ap.parse_args(argv)

    from analysis.paths import build_root  # only needed for --build resolution
    root = build_root(args.build)

    if args.unclaimed:
        found = unclaimed(root)
        for path in found:
            print(path)
        print(f"\n{len(found)} files under {root} are claimed by no stage.")
        if found:
            print("Each is either an output this map forgot -- a bug, because "
                  "a purge will leave it behind -- or a file written by a tool "
                  "outside this repository, which is why the map names files "
                  "and not directories.")
        return 1 if found else 0

    width = max(len(name) for name in STAGES)
    for kind in (DOWNLOADED, DERIVED):
        print(f"\n{kind.upper()}")
        for stage in STAGES.values():
            if stage.kind != kind:
                continue
            found = outputs(root, stage) if args.sizes else []
            tail = f"  [{human(size(found))} on disk]" if args.sizes else ""
            print(f"  {stage.name:<{width}}  {stage.cost}{tail}")
            print(f"  {'':<{width}}  {stage.note}")
            print(f"  {'':<{width}}  writes: {', '.join(stage.writes)}")
    print(f"\n{len(DOWNLOADED_STAGES)} downloaded stages are never deleted; "
          f"{len(DERIVED_STAGES)} derived stages may be reused or purged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
