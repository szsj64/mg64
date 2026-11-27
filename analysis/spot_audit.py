# -*- coding: utf-8 -*-
"""A deterministic sample of links, rendered back to the scanned page.

Why this exists
---------------
Every other check in this package compares one machine-readable table against
another.  :mod:`analysis.validate_parse` goes one step further and compares a
record against the OCR of the line it was read from, which is the deepest
check the rest of the package can reach -- but it is still a comparison of two
pieces of text produced by the same OCR pass.  If the OCR misread the page, the
record and the line it is checked against are wrong in exactly the same way,
and nothing downstream can see it.

This module is the only thing in the study that leaves the text behind.  It
takes a sample of the linked pairs that involve the Miletić rosters, renders
the page of the scanned volume each roster record came from, and writes a
manifest that puts the two linked records, the OCR'd line and the image file
side by side, with an empty ``verdict`` column.  A person then looks at the
photograph of the page and writes down whether the record is what the page
says.  There is no way to automate that step and no attempt is made to; what
is automated is everything around it, so that the sample is reproducible and
the person's verdicts survive a re-run.

Only Miletić, and why that is worth saying plainly
--------------------------------------------------
Of the ten sources, two are page images inside this build: the three Miletić
volumes and the 123 files of the znaci.org rosters.  The 1964 register and the
Memorial list were delivered as data; the Auschwitz certificates as a
spreadsheet; the two lexicons and the CENDO register as web pages, which are
not photographs of anything.  Romano's volumes exist as scans but are not part
of the build this package reconstructs.

This audit samples the Miletić volumes only, and that is a limit of the audit
and not of the build.  The rosters could be sampled the same way -- the pages
are here and :mod:`export.sourcelink` already addresses any one of them -- and
until they are, what stands behind the roster parse is the page-text check in
:mod:`analysis.validate_parse`, which for that source reaches every field of
every record rather than a hand-read sample of them.

So a clean verdict here says the Miletić parse is faithful to the page, and
says nothing whatsoever about the other nine sources.  What stands in its place
for them is :mod:`analysis.validate_parse` and, for the two largest, the fact
that they are published lists whose own compilers stand behind them.

Sampling
--------
Seedless and reproducible.  Pairs are ordered by the SHA-256 of their
identifier pair and the first ``--sample`` are taken.  This gives every pair
the same chance of selection without a PRNG and without a seed to record, and
re-running the module reproduces the identical sample so long as the pair files
have not changed.  A seeded shuffle would do the same job, but only if the seed
and the exact version of the interpreter's random module traveled with the
result; a hash of the key travels with nothing.

Checking the page reference rather than trusting it
---------------------------------------------------
Each roster record states which PDF page it was read from.  This module does
not take that on trust: it looks for the record's own OCR'd line in the text
layer of the page the record names, and, if it is not there, scans the whole
volume for it and reports where it actually is.  A page reference that cannot
be confirmed is reported as such rather than quietly rendered, because the page
citation is the thing the paper offers a historian in place of an assertion,
and an unverified citation is worth very little.

Outputs
-------
``spot_audit_stats.json`` and ``spot_audit_report.txt`` as usual, plus a
directory ``spot_audit/`` under the build's analysis directory holding
``manifest.tsv`` and one PNG per sampled pair.  The images are large and are
not written when ``--no-render`` is given, which is how the report is
regenerated after the manifest has been filled in.

A rendering run also deletes the images the new manifest does not name, so that
the directory holds the sample and nothing else; ``--no-render`` never deletes
anything.
"""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import pairs as pairs_module
from analysis import runner
from acquire import books as books_module
from linkkit import ocr

Record = Dict[str, object]

#: How many pairs to put in front of a human by default.  Forty is not a
#: statistically motivated number and is not presented as one: it is the size
#: of sample one person can actually examine against page images in a sitting,
#: and the report says so rather than attaching a confidence interval to it.
DEFAULT_SAMPLE = 40

#: Resolution of the rendered pages.  150 dpi is enough to read wartime
#: typescript at the sizes these documents were printed; 300 doubles the file
#: size for no gain on a screen.
DPI = 150

#: The source whose pages this audit can reach.  A list of one, written as a
#: list because the mechanism is general and the restriction is a fact about
#: the build rather than about the code -- if Romano's scans are added to the
#: build, only this and :func:`_page_reference` need to learn about them.
IMAGED_SOURCES = ("miletic",)

#: Fields shown in the manifest for each side of a pair, in this order.  Kept
#: short deliberately: a manifest with thirty columns does not get read.
SHOWN = ("name", "surname", "father_name", "birth_year", "birth_place",
         "death_place", "fate")


def _squash(text: str) -> str:
    """The comparison form for finding a line in a PDF text layer.

    Case, diacritics, hyphens and all white space are removed.  This is far
    more aggressive than the fold :mod:`analysis.validate_parse` uses, and for
    the opposite reason: there the question is whether a value was printed, so
    the fold must not invent agreement, whereas here the question is only
    *which page* a line is on, and a page number cannot be made wrong by
    ignoring a hyphen.  Soft hyphens are included because the extractor emits
    them at line breaks in justified text.

    Repeat marks go the same way, and for a sharper reason: the two extractors
    in this package disagree about them.  The rosters set a repeated surname as
    a ditto mark, and where ``pdftotext -layout`` -- which the parse runs on --
    drops it, PyMuPDF -- which this module runs on -- keeps it as ``>>``.  So
    the parsed line ``14. J. Izak 602`` and the same line as read here differ
    by two characters that stand for nothing, the confirmation fails, the
    volume-wide scan falls through to the name alone, and the name is then
    found in the volume's own index of names, which carries every name in the
    book.  The audit reported a citation to page 708 for a record printed on
    page 231 and citing it correctly.  Nothing about which page a line is on
    can turn on a ditto mark, so the forms :data:`linkkit.ocr.ANY_DITTO`
    already knows are folded away -- that list and not a second one, which
    would drift away from it.
    """
    # First of all, and in particular before the compatibility normalization:
    # NFKD decomposes the double prime into two single primes, which is not a
    # form on the list, and the hyphen strip would eat the outer halves of the
    # ``-"-`` form.
    text = ocr.ANY_DITTO.sub("", text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[\s\u00ad\u2010-\u2015-]+", "", text).upper()


#: Shortest key accepted when confirming that a line is on the page the record
#: already names, and when hunting for it across a whole volume.  The two
#: differ, and the difference is the point.  Confirmation asks "is this line on
#: this page", where a short key is safe because a false hit would have to be
#: on the very page the record cites, which would make the citation right
#: anyway.  A volume-wide scan asks "which page is this line on", where a short
#: key is dangerous: ``LEVIMAJER`` occurs on many pages of a roster of Jews
#: from Bosnia, and the first page carrying it is not evidence of anything.
#:
#: :data:`_NAME_SCAN_FLOOR` is a third floor, and it is written out rather than
#: left as an arithmetic adjustment at the point of use, because it is a
#: separate judgment and not a variation on the one above.  The scan floor
#: applies to a prefix of the printed line, which carries a serial number and
#: whatever else the row begins with; the name alone is all signal, so two
#: characters fewer of it are worth as much.  It sits where it does so that
#: ``LEVIMAJER`` -- nine characters -- still falls below it.
_CONFIRM_FLOOR = 6
_SCAN_FLOOR = 12
_NAME_SCAN_FLOOR = 10


def _confirm_keys(rec: Record) -> List[str]:
    """Strings that would show the record's line is on a given page."""
    extra = rec.get("extra") or {}
    keys = [_squash(str(extra.get("row_raw") or "")),
            _squash(f"{rec.get('surname') or ''}{rec.get('name') or ''}")]
    return [k for i, k in enumerate(keys)
            if len(k) >= _CONFIRM_FLOOR and k not in keys[:i]]


def _search_keys(rec: Record) -> List[str]:
    """Strings specific enough to identify a page across a whole volume.

    The whole OCR'd line is tried first because it is the most specific thing
    available.  Progressively shorter prefixes follow, because the line may
    have been re-flowed differently by the text extractor than by the parser,
    and a shorter prefix survives that.  The name is the last resort and is
    only used when it is long enough not to appear on half the pages of the
    volume.

    A record can legitimately yield no key at all -- ``7. Papo Moric`` squashes
    to eleven characters -- and that is reported as its own outcome rather than
    as a missing page, because "too short to look for" and "looked for and not
    there" say different things about the citation.
    """
    extra = rec.get("extra") or {}
    keys: List[str] = []
    raw = str(extra.get("row_raw") or "")
    for length in (60, 40, 25):
        candidate = _squash(raw[:length])
        if len(candidate) >= _SCAN_FLOOR and candidate not in keys:
            keys.append(candidate)
    name = _squash(f"{rec.get('surname') or ''}{rec.get('name') or ''}")
    if len(name) >= _NAME_SCAN_FLOOR and name not in keys:
        keys.append(name)
    return keys


def _page_reference(rec: Record) -> Tuple[Optional[object], Optional[int], str]:
    """``(book, zero-based pdf page, printed page)`` the record claims.

    Returns ``(None, None, ...)`` when the record does not carry a usable
    reference, which is reported rather than skipped: a roster record without a
    page reference is one a historian cannot be sent to check.
    """
    extra = rec.get("extra") or {}
    # The canonical identifier is ``miletic/knjiga1/main-007/L56.0``: the source
    # name, then the volume, then the document and the line.  The volume is
    # picked out by name rather than by position so that a change to the
    # identifier scheme fails loudly here instead of silently selecting the
    # wrong component -- which it did, taking "miletic" for a volume and
    # reporting every record in the sample as having no page reference.
    book = next((books_module.BOOKS[part]
                 for part in str(rec.get("record_id") or "").split("/")
                 if part in books_module.BOOKS), None)
    printed = str(extra.get("printed_page") or "")
    try:
        pdf_page = int(str(extra.get("pdf_page") or "").strip())
    except ValueError:
        return book, None, printed
    return book, pdf_page - 1, printed


class Volumes:
    """The opened PDFs, and their page text, loaded once and reused.

    A sample of forty draws on at most three volumes, but a naive
    implementation opens and closes a fifty-megabyte file forty times and
    re-extracts the text of a page it has already read.  Both caches are keyed
    by volume so that a run touching one volume never pays for the other two.
    """

    def __init__(self, pdf_dir: str, log=lambda _msg: None):
        import fitz  # PyMuPDF; imported here so the module imports without it

        self._fitz = fitz
        #: Where the scans are.  Taken from the run's :class:`analysis.paths.Paths`
        #: rather than from ``Book.pdf_path``, which resolves the build root from
        #: the environment and would therefore ignore ``--build`` -- pointing a
        #: run at one build's pairs and another build's page images.
        self.pdf_dir = pdf_dir
        self._docs: Dict[str, object] = {}
        self._text: Dict[Tuple[str, int], str] = {}
        self._full: Dict[str, List[str]] = {}
        self.log = log

    def path_for(self, book) -> str:
        return os.path.join(self.pdf_dir, f"{book.znaci_id}.pdf")

    def doc(self, book) -> Optional[object]:
        if book.id not in self._docs:
            path = self.path_for(book)
            if not os.path.exists(path):
                self._docs[book.id] = None
            else:
                self.log(f"spot_audit: opening {path}")
                self._docs[book.id] = self._fitz.open(path)
        return self._docs[book.id]

    def page_text(self, book, page: int) -> str:
        key = (book.id, page)
        if key not in self._text:
            doc = self.doc(book)
            if doc is None or not 0 <= page < doc.page_count:
                self._text[key] = ""
            else:
                self._text[key] = _squash(doc[page].get_text())
        return self._text[key]

    def find(self, book, keys: Sequence[str]) -> Optional[int]:
        """The first page of the volume whose text contains one of ``keys``.

        Only reached when the page the record names does not contain the line,
        so the cost of extracting the whole volume's text is paid only when
        there is something wrong to diagnose.
        """
        doc = self.doc(book)
        if doc is None:
            return None
        if book.id not in self._full:
            self.log(f"spot_audit: scanning all {doc.page_count} pages of {book.id}")
            self._full[book.id] = [_squash(doc[p].get_text())
                                   for p in range(doc.page_count)]
        for key in keys:
            for page, text in enumerate(self._full[book.id]):
                if key in text:
                    return page
        return None

    def render(self, book, page: int, path: str) -> bool:
        doc = self.doc(book)
        if doc is None or not 0 <= page < doc.page_count:
            return False
        doc[page].get_pixmap(dpi=DPI).save(path)
        return True

    def close(self):
        for doc in self._docs.values():
            if doc is not None:
                doc.close()


def candidate_pairs(paths, corpus) -> List[Tuple[str, str, str, Record, Record]]:
    """Every linked pair with one side in a source this audit can image.

    Returns ``(pairset name, imaged id, other id, imaged record, other
    record)``.  Review-zone pairs are excluded: they are not links, and putting
    one in front of an auditor would invite a verdict on a pair the study does
    not claim.
    """
    out = []
    for stem in pairs_module.available(paths):
        left_source, right_source = stem.split("__", 1)
        if left_source not in IMAGED_SOURCES and right_source not in IMAGED_SOURCES:
            continue
        pairset = pairs_module.read(pairs_module.path_for(
            paths, left_source, right_source))
        left = corpus.get(left_source)
        right = corpus.get(right_source)
        imaged_is_left = left_source in IMAGED_SOURCES
        for lrec, rrec, row in pairset.resolve(left, right, zone="link"):
            imaged, other = (lrec, rrec) if imaged_is_left else (rrec, lrec)
            out.append((stem, str(imaged["record_id"]), str(other["record_id"]),
                        imaged, other))
    # Sorted so that the sample below depends on the set of pairs and not on
    # the order the files happened to be read in.
    out.sort(key=lambda item: (item[0], item[1], item[2]))
    return out


def _orientation_free(stem: str) -> str:
    """``jms__miletic`` and ``miletic__jms`` are the same linkage: one name.

    The pair-forming rule is symmetric, so reversing every linkage leaves every
    link where it was -- measured 2026-09-26, 0 of 159,461 changed.  The one
    thing that still moved was this sample, because it hashed the linkage's
    FILE name, which does depend on which source sits on the left.  Hashing the
    sorted pair of source names makes the sample depend only on the links.
    """
    return "__".join(sorted(stem.split("__", 1)))


def sample(candidates, size: int):
    """The first ``size`` candidates in hash order.  See the module docstring."""
    return sorted(
        candidates,
        key=lambda item: hashlib.sha256(
            "|".join((_orientation_free(item[0]),) + tuple(item[1:3]))
            .encode("utf-8")).hexdigest())[:size]


def _image_key(stem: str, imaged_id: str, other_id: str) -> str:
    """A short filename-safe key for one audited pair.

    The same three identifiers :func:`read_verdicts` keys on, and the same
    hash :func:`sample` orders by, so an image is named after the pair it
    shows rather than after the pair's position in the sample.  Record
    identifiers carry slashes -- ``miletic/knjiga1/main-090/L38.1`` -- and are
    not usable in a filename as they stand.
    """
    return hashlib.sha256(
        "|".join((stem, imaged_id, other_id)).encode("utf-8")).hexdigest()[:12]


def _cell(value: object) -> str:
    """One manifest cell, with the two characters the format cannot carry gone.

    The manifest is tab-separated and one row per pair, and the record fields
    interpolated into it are OCR output: an embedded newline splits a row in
    two and :func:`read_verdicts` then drops that verdict silently, because
    the short half has no verdict column.  Tabs were already being replaced in
    one of the seven fields; this does both characters in all of them.
    """
    return str(value).replace("\t", " ").replace("\r", " ").replace("\n", " ")


def _fields(rec: Record) -> str:
    """The record's shown fields as one pipe-separated cell of the manifest.

    One source needs a special case.  The Jasenovac list keeps a person's name
    in ``name_full`` and leaves ``name`` and ``surname`` empty, so reading
    :data:`SHOWN` literally hands the auditor a nameless counterpart on every
    pair drawn against that list -- the one field the audit most needs to show.
    Where both name fields are empty and ``name_full`` is not, the full name is
    printed in their place.  This is a display fallback only: nothing here is
    read back by any other part of the package.
    """
    shown = {f: str(rec.get(f) or "") for f in SHOWN}
    if not shown.get("name") and not shown.get("surname") and rec.get("name_full"):
        shown["name"] = str(rec["name_full"])
    return " | ".join(shown[f] for f in SHOWN)


def read_verdicts(path: str) -> Dict[Tuple[str, str, str], str]:
    """Verdicts recorded in an existing manifest, keyed by the pair.

    The sample is deterministic, so a re-run selects the same pairs and can
    carry forward the verdicts already written against them.  Without this the
    visual pass -- the one part of this that costs a person's attention -- would
    be destroyed by re-running the script that produced it.
    """
    verdicts: Dict[Tuple[str, str, str], str] = {}
    if not os.path.exists(path):
        return verdicts
    with open(path, "r", encoding="utf-8") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        try:
            columns = {name: header.index(name) for name in
                       ("pairs", "imaged_id", "other_id", "verdict")}
        except ValueError:
            return verdicts
        for line in fh:
            cells = line.rstrip("\n").split("\t")
            if len(cells) <= columns["verdict"]:
                continue
            verdict = cells[columns["verdict"]].strip()
            if verdict:
                verdicts[(cells[columns["pairs"]], cells[columns["imaged_id"]],
                          cells[columns["other_id"]])] = verdict
    return verdicts


MANIFEST_COLUMNS = ("rank", "pairs", "imaged_id", "other_id", "imaged_fields",
                    "other_fields", "row_raw", "citation", "volume",
                    "printed_page", "pdf_page_claimed", "pdf_page_found",
                    "image", "verdict")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("-n", "--sample", type=int, default=DEFAULT_SAMPLE,
                    metavar="N", help=f"Pairs to sample (default {DEFAULT_SAMPLE}).")
    ap.add_argument("--no-render", action="store_true",
                    help="Write the manifest but not the page images.")
    args = ap.parse_args(argv)
    run = runner.Run("spot_audit", args)

    from sources import miletic as miletic_module  # for the citation helper

    out_dir = run.paths.out("spot_audit")
    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "manifest.tsv")
    verdicts = read_verdicts(manifest_path)

    candidates = candidate_pairs(run.paths, run.corpus)
    chosen = sample(candidates, args.sample)
    run.log(f"spot_audit: {len(candidates):,} candidate pairs, sampling {len(chosen)}")

    # Opened even under --no-render: the page-reference check reads the text
    # layer, and that check is the part of this module that produces a number.
    volumes = Volumes(run.paths.pdf_dir, run.log)
    rows: List[List[object]] = []
    confirmed = 0
    elsewhere: List[Tuple[str, int, int]] = []
    unlocated: List[str] = []
    unsearchable: List[str] = []
    no_reference: List[str] = []

    try:
        for rank, (stem, imaged_id, other_id, imaged, other) in enumerate(chosen, 1):
            book, claimed, printed_page = _page_reference(imaged)
            found: Optional[int] = None
            if book is None or claimed is None:
                no_reference.append(imaged_id)
            elif any(k in volumes.page_text(book, claimed)
                     for k in _confirm_keys(imaged)):
                found = claimed
                confirmed += 1
            else:
                keys = _search_keys(imaged)
                found = volumes.find(book, keys) if keys else None
                if found is not None:
                    elsewhere.append((imaged_id, claimed + 1, found + 1))
                elif keys:
                    unlocated.append(imaged_id)
                else:
                    unsearchable.append(imaged_id)

            # The page rendered is the one that was actually located, falling back
            # to the one claimed.  Rendering the claimed page when the line is
            # demonstrably elsewhere would put the auditor in front of a page that
            # does not contain the record, and they would record a failure of the
            # parse where the fault is in the page reference.
            render_page = found if found is not None else claimed
            image = ""
            if book is not None and render_page is not None:
                # The filename is derived, not invented at render time, so that the
                # manifest names the image whether or not this run drew it.  The
                # column is filled from what is on disk afterward: --no-render is
                # meant for regenerating the report over a manifest somebody has
                # been filling in, and a run that blanked the image column would
                # take away the only thing linking a verdict to a page.
                #
                # Keyed by the pair, not by its rank in the sample, which is the
                # key read_verdicts uses.  A rank-keyed name survives a change of
                # -n, the sample being a hash-ordered prefix, but it does not
                # survive the candidate pool changing underneath it -- and a
                # carried-forward verdict pointing at a renamed image is exactly
                # the loss the verdict key exists to prevent.
                name = (f"{_image_key(stem, imaged_id, other_id)}"
                        f"_{book.id}_{render_page + 1}.png")
                path = os.path.join(out_dir, name)
                if not args.no_render:
                    volumes.render(book, render_page, path)
                if os.path.exists(path):
                    image = name

            rows.append([
                rank, stem, imaged_id, other_id, _fields(imaged), _fields(other),
                _cell((imaged.get("extra") or {}).get("row_raw") or ""),
                miletic_module.citation(imaged),
                book.volume if book is not None else "",
                printed_page,
                "" if claimed is None else claimed + 1,
                "" if found is None else found + 1,
                image,
                verdicts.get((stem, imaged_id, other_id), ""),
            ])

    finally:
        volumes.close()

    with open(manifest_path, "w", encoding="utf-8") as fh:
        fh.write("\t".join(MANIFEST_COLUMNS) + "\n")
        for row in rows:
            fh.write("\t".join(_cell(cell) for cell in row) + "\n")

    # Images the manifest no longer names are deleted.  The image name is keyed
    # by the pair, so a run over a changed candidate pool renders a different
    # set and leaves the previous one behind: the directory an auditor opens
    # then holds pages belonging to no row of the manifest they are working
    # from, and there is nothing in a filename to say which is which.  Only
    # images are removed, and only on a run that rendered: --no-render exists to
    # rebuild the report over images an earlier run drew, and a --no-render run
    # that deleted them would be the one command in this module that destroys
    # the auditor's material.
    if not args.no_render:
        keep = {row[-2] for row in rows if row[-2]}
        for name in sorted(os.listdir(out_dir)):
            if name.endswith(".png") and name not in keep:
                os.remove(os.path.join(out_dir, name))
                run.log(f"spot_audit: removed orphaned image {name}")

    filled = sum(1 for row in rows if row[-1])
    run.stats.update({
        "candidate_pairs": len(candidates),
        "sampled": len(chosen),
        "page_reference_confirmed": confirmed,
        "page_reference_elsewhere": len(elsewhere),
        "page_reference_unlocated": len(unlocated),
        "page_reference_unsearchable": len(unsearchable),
        "records_without_page_reference": len(no_reference),
        # Present, not written: the image column is filled from what is on
        # disk, so under --no-render this counts the images an earlier run
        # drew.  That is the number an auditor wants -- how many pages they
        # can actually look at -- but it is not a count of work this run did,
        # and the key used to claim it was.
        "page_images_present": sum(1 for row in rows if row[-2]),
        "verdicts_recorded": filled,
        "manifest": manifest_path,
        "sample_size_requested": args.sample,
        "dpi": DPI,
    })
    _write_report(run, rows, elsewhere, unlocated, unsearchable, no_reference,
                  confirmed, filled, manifest_path, out_dir)
    return run.write()


def _write_report(run, rows, elsewhere, unlocated, unsearchable, no_reference,
                  confirmed, filled, manifest_path, out_dir):
    report = run.report

    report.paragraph(
        "This is the only check in the package that leaves the text behind and "
        "looks at the photograph of the page. It samples linked pairs, renders "
        "the scanned page each Miletić record was read from, and writes a "
        "manifest with an empty verdict column for a person to fill in. "
        "Nothing here decides whether a link is right; it prepares the "
        "evidence for someone who can.")

    report.heading("what it reaches, and what it does not")
    report.paragraph(
        "Two sources are page images in this build -- the three Miletić "
        "volumes and the znaci.org rosters -- and this audit samples the "
        "first of them only, so only links involving the wartime rosters can "
        "be examined this way. The two large lists were delivered as data, "
        "the Auschwitz certificates as a spreadsheet, and the lexicons and "
        "the CENDO register as web pages, which are not photographs of "
        "anything. A clean verdict here therefore supports the Miletić parse "
        "and says nothing about the other nine sources; what stands in its "
        "place for them is validate_parse.")

    report.heading("the sample")
    report.kv("linked pairs with an imaged side", run.stats["candidate_pairs"])
    report.kv("sampled for visual audit", run.stats["sampled"])
    report.kv("page images on disk", run.stats["page_images_present"],
              f"{run.stats['dpi']} dpi")
    report.kv("verdicts recorded so far", filled,
              "filled in by hand; preserved across re-runs")
    report.paragraph(
        "The sample is drawn without a random number generator: pairs are "
        "ordered by the SHA-256 of their two identifiers and the first "
        f"{run.stats['sample_size_requested']} are taken. Every pair has the "
        "same chance of selection, no seed has to be recorded, and re-running "
        "this module over the same pair files reproduces the identical "
        "sample -- which is what lets the verdicts written against it survive.")
    report.paragraph(
        f"{run.stats['sampled']} is not a statistically motivated sample size "
        "and no confidence interval is attached to it. It is the number of "
        "pages one person can examine carefully in a sitting. The claim it can "
        "support is qualitative: that a reader who follows the citations "
        "arrives at the documents the records say they came from.")

    report.heading("whether the page citations hold")
    report.paragraph(
        "Each roster record states the volume and page it was read from, and "
        "that citation is what the study offers a historian in place of an "
        "assertion. It is checked here rather than trusted: the record's own "
        "OCR'd line is looked for in the text layer of the page the record "
        "names, and if it is not there the whole volume is scanned to find "
        "where it is.")
    report.blank()
    report.kv("line found on the page the record names", confirmed)
    report.kv("line found on a different page", len(elsewhere))
    report.kv("line not found in the volume at all", len(unlocated))
    report.kv("line too short to search for", len(unsearchable))
    report.kv("records carrying no page reference", len(no_reference))
    if unsearchable:
        report.blank()
        report.paragraph(
            "A line too short to search for is a limit of this check and not a "
            "fault in the citation. A roster entry reading '7. Papo Moric' "
            "squashes to eleven characters, which is specific enough to "
            "confirm on the page the record names but not specific enough to "
            "identify a page among five hundred; the difference is set out at "
            "_CONFIRM_FLOOR. These rows still carry an image and are still to "
            "be examined by eye.")
        report.blank()
        for record_id in unsearchable:
            report.line(f"    {record_id}")
    if elsewhere:
        report.blank()
        report.line("cited page and located page differ:")
        for record_id, claimed, found in elsewhere:
            report.line(f"    {record_id}  cites PDF page {claimed}, "
                        f"line found on {found}")
    if unlocated:
        report.blank()
        report.paragraph(
            "A line not found anywhere in the volume is not by itself evidence "
            "of a bad citation. Volume II's scan is truncated in the file "
            "znaci.org publishes -- the defect is recorded in acquire/books.py "
            "-- and pages beyond the truncation have no text layer to search. "
            "The affected records are listed so the distinction can be made by "
            "looking, which is what this module is for.")
        report.blank()
        for record_id in unlocated:
            report.line(f"    {record_id}")

    report.heading("how to do the visual pass")
    report.paragraph(
        f"The manifest is at {manifest_path} and the images beside it in "
        f"{out_dir}. Each row carries the two linked records' fields, the "
        "OCR'd roster line, the printed citation, and the image file. Open the "
        "image, find the line, and write one word in the verdict column.")
    report.blank()
    report.line("    ok         the record states what the page states")
    report.line("    field      the page is legible and one or more fields "
                "differ from it")
    report.line("    illegible  the page cannot be read well enough to say")
    report.line("    absent     the line is not on the page")
    report.paragraph(
        "The verdict is about the parse, not about the link: whether the two "
        "people are the same person is a separate judgment and a much harder "
        "one, and this manifest deliberately does not ask for it. Re-running "
        "the module keeps whatever has been written.")
    if not filled:
        report.paragraph(
            "No verdicts have been recorded yet. Any statement in the "
            "manuscript about the outcome of the visual pass must wait for "
            "them; this report is the instrument, not the result.")


if __name__ == "__main__":
    raise SystemExit(main())
