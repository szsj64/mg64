# -*- coding: utf-8 -*-
"""Where every artifact lives, in one place.

The acquisition modules under ``acquire/`` each document the output path they
write to, and the loaders under ``sources/`` each take a path argument.  Until
now the connection between the two was made in the reader's head, or in a shell
script, or -- most often -- by a default argument repeated in a dozen files
that had already drifted apart from one another.  (The Švob downloader is the
example: it had the live URL, the archive fallback and the default filename
pointing at *three* different things, two of them wrong.  Nobody noticed for a
long time, because nothing forced the three to be written next to each other.)

Everything here is derived from a single build root, so a run against a
different build -- a partial one, a re-download, a colleague's copy -- is
``--build /somewhere/else`` and nothing more.

Resolution order for the build root:

1. the ``--build`` command-line option (see :mod:`analysis.runner`),
2. the ``JRL_BUILD`` environment variable,
3. ``build`` beside the code tree, i.e. ``<code root>/../build``.

The third is the default because the acquisition modules' documented commands
all write to ``build/...`` beside the code tree, so a reader who follows the
``acquire`` docstrings verbatim ends up with a tree this module can read
without being told anything.

Nothing in this module touches the filesystem beyond joining strings and, in
:func:`missing`, asking whether a path exists.  In particular it never creates
the build tree: a script that finds an artifact missing should say which
acquisition command produces it, which is what :data:`PRODUCED_BY` is for.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional

#: The root of the *code* tree -- the directory containing ``analysis``,
#: ``sources``, ``linkkit`` and ``acquire``, which is the published repository.
#: This file is ``<code root>/analysis/paths.py``.
CODE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Default build root: a sibling of the code tree, never inside it.  Keeping
#: the data out of the code directory is not tidiness, it is the thing that
#: makes "this repository ships no data" checkable by looking at the repository.
DEFAULT_BUILD = os.path.normpath(os.path.join(CODE_ROOT, "..", "build"))


def build_root(explicit: Optional[str] = None) -> str:
    """The build root, resolved as documented in the module docstring."""
    return os.path.abspath(explicit or os.environ.get("JRL_BUILD") or DEFAULT_BUILD)


class Paths:
    """Every artifact path, derived from one build root.

    Attributes are plain strings, computed in ``__init__`` rather than as
    properties, so that a misspelled attribute is an ``AttributeError`` at the
    point of use instead of a silently empty path that a loader then reports as
    a missing file.
    """

    def __init__(self, root: Optional[str] = None):
        self.root = build_root(root)
        join = lambda *parts: os.path.join(self.root, *parts)

        # ---- the two principal lists -------------------------------------
        #: Jasenovac Memorial Site list, one JSON object per published record.
        self.jms = join("jms", "jms.json")
        #: 1964 Yugoslav register, fifteen tab-separated columns per record.
        self.mg64 = join("mg64", "mg64.tsv")

        # ---- the documentary corpus --------------------------------------
        #: Miletić nominal rosters, one CSV row per person, with provenance.
        self.miletic = join("exports", "persons.csv")
        #: The Miletić pipeline's own validation report, read by dq_audit.
        self.miletic_corpus_report = join("reports", "corpus.json")
        #: Volume III's ``Registar ličnih imena``, one row per index entry, with
        #: the volume and the printed pages that entry cites.  It is a second,
        #: independent reading of the same three books -- the editor's own
        #: statement of who is printed in them -- and so it is the only artifact
        #: in the build that can be asked how many of the printed names the
        #: roster parse actually recovered.  Note that it is an OCR reading too:
        #: see :func:`analysis.validate_parse.register_recall`, which says what
        #: that costs and how the figure is bounded because of it.
        self.miletic_register = join("miletic", "knjiga3", "register.csv")

        # ---- the five cross-reference sources ----------------------------
        self.romano = join("crossref", "romano", "jr_parsed.json")
        self.cendo = join("crossref", "svob", "cendo.json")
        #: The Croatian rendering of Pizzuti's Italian-language database.  The
        #: untranslated ``ap.json`` sits beside it and is deliberately not the
        #: default: the loader's field names are the translated ones.
        self.pizzuti = join("crossref", "pizzuti", "ap_hr.json")
        self.auschwitz = join(
            "crossref", "auschwitz", "Auschwitz_Death_Certificates_1942-1943.xlsx")
        #: Lexicon *page directories*, not files: the parser walks them.
        self.hbl_pages = join("crossref", "lexicon", "hbl", "pages")
        self.zbl_pages = join("crossref", "lexicon", "zbl", "pages")
        #: The znaci.org nominal rosters, parsed: a *directory*, one CSV per
        #: roster, because which of them a run reads is a selection rather
        #: than a constant -- see :data:`sources.znaci.DEFAULT_ROSTERS`.  A
        #: single merged file would make the selection invisible in the build.
        self.znaci_persons = join("znaci", "persons")
        #: Five local memorial books on znaci.org, each read by its own module
        #: under :mod:`acquire.booklists`: one JSON of rows per book.
        for book in ("tulekovic", "lukic", "dizdarevic", "baic", "miljkovic"):
            setattr(self, book, join("crossref", book, f"{book}.json"))

        # ---- the scanned volumes, for the page-image spot audit -----------
        self.pdf_dir = join("pdf")

        # ---- where this package writes ------------------------------------
        #: Analyses write here and nowhere else.  Kept under the build root
        #: rather than under the code tree so that ``git status`` on a clean
        #: checkout stays clean after a full run.
        self.analysis = join("analysis")
        #: The linked pairs, written by link_all and read by everything else.
        self.pairs = join("analysis", "pairs")

    # -- helpers -----------------------------------------------------------

    def out(self, *parts: str) -> str:
        """A path under ``build/analysis``, with its parent directory created."""
        path = os.path.join(self.analysis, *parts)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        return path

    def missing(self, names: List[str]) -> List[str]:
        """Which of the named attributes point at something that is not there.

        Takes attribute *names* rather than paths so that the caller's list
        reads as a declaration of what it needs -- ``["jms", "mg64"]`` -- and
        so that the error message can name the acquisition command.
        """
        return [n for n in names if not os.path.exists(getattr(self, n))]

    def require(self, names: List[str]):
        """Raise with a usable message if any named artifact is absent.

        The message names the command that produces each missing file.  This
        matters more than it sounds: the whole corpus takes a long time to
        acquire, most people will run a partial build, and "FileNotFoundError:
        build/crossref/svob/cendo.json" is not an instruction.
        """
        gone = self.missing(names)
        if not gone:
            return
        lines = [f"missing {len(gone)} artifact(s) under {self.root}:"]
        for name in gone:
            lines.append(f"  {getattr(self, name)}")
            lines.append(f"      produced by: {PRODUCED_BY.get(name, '(unknown)')}")
        lines.append("Set --build / JRL_BUILD if your build root is elsewhere.")
        raise SystemExit("\n".join(lines))


#: The acquisition command that produces each artifact, quoted verbatim in the
#: error message when it is absent.  Kept next to the paths so the two cannot
#: drift; if you change a path above, change the command here.
PRODUCED_BY: Dict[str, str] = {
    "jms": "python3 -m acquire.jms fetch && python3 -m acquire.jms extract",
    "mg64": ("python3 -m acquire.mg64 download && python3 -m acquire.mg64 extract "
             "&& python3 -m acquire.mg64 parse"),
    "miletic": "acquire/miletic/pipeline.sh   (stages 1-5)",
    "miletic_corpus_report": "acquire/miletic/pipeline.sh   (stage 5, validate)",
    "miletic_register": "python3 -m acquire.miletic.register",
    "romano": "python3 -m acquire.crossref.romano.{download,extract,parse}",
    "cendo": "python3 -m acquire.crossref.svob.{download,extract}",
    "pizzuti": "python3 -m acquire.crossref.pizzuti.{download,extract,translate}",
    "auschwitz": "python3 -m acquire.crossref.auschwitz.get_table",
    "hbl_pages": "python3 -m acquire.crossref.lexicon.hbl_get_pages",
    "zbl_pages": "python3 -m acquire.crossref.lexicon.zbl_get_pages",
    "znaci_persons": ("python3 -m acquire.znaci.download && "
                      "python3 -m acquire.znaci.extract && "
                      "python3 -m acquire.znaci.segment && "
                      "python3 -m acquire.znaci.persons"),
    "pdf_dir": "python3 -m acquire.miletic.download",
    "tulekovic": "python3 -m acquire.booklists.tulekovic",
    "lukic": "python3 -m acquire.booklists.lukic",
    "dizdarevic": "python3 -m acquire.booklists.dizdarevic",
    "baic": "python3 -m acquire.booklists.baic",
    "miljkovic": "python3 -m acquire.booklists.miljkovic",
}
