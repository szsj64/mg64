# -*- coding: utf-8 -*-
"""Regenerate ``linkkit/scnorm.py`` from the reference implementation.

The Serbo-Croatian de-inflection logic (father-name genitive -> nominative and
place-name oblique -> nominative) used throughout this project is *not* a
re-implementation.  It is the reviewed, regression-tested code from an earlier
parser in the same family of projects, copied here verbatim.

Earlier packages imported that file at run time by absolute path.  That works
on the machine where it happens to live and nowhere else, so here the relevant
block is *vendored* instead: this script copies lines [START, END] of the
reference file into ``scnorm.py`` verbatim, behind a provenance header that
records the file's SHA-256 and the line range.  It records no date: the
generated file is inside the project's code digest, so a timestamp in it would
move that digest every time the generator ran, and the SHA-256 already
identifies the copy.

The reference file is *not* part of this repository and its location is not
recorded in it.  Point ``SCNORM_REFERENCE`` at it if you need to regenerate::

    SCNORM_REFERENCE=/path/to/parse.py python3 -m linkkit.vendor_scnorm

Deliberately no default path.  A hard-coded ``/home/<someone>/...`` in a
generated file is both useless to anyone else and a way of leaking whose
machine built it, which matters for a manuscript under review.  The SHA-256 in
the header is what establishes provenance, and it identifies the file without
naming anybody.

Usage:
    python3 -m linkkit.vendor_scnorm            # regenerate + verify
    python3 -m linkkit.vendor_scnorm --check    # verify only, non-zero on drift

``--check`` re-imports the reference module and asserts that the vendored copy
returns identical results for every key of every lookup table plus a fixed
probe list, so silent divergence is impossible.  Without the reference file
both modes are no-ops that report the vendored copy is already in place --
which is the normal situation for anyone who is not the original author, and is
why the vendored copy is committed rather than generated at build time.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import sys

#: Path to the reference implementation, supplied by the operator.  Empty by
#: default on purpose -- see the module docstring.
REFERENCE = os.environ.get("SCNORM_REFERENCE", "")

# Block boundaries in the reference file (1-based, inclusive).  The block runs
# from the "Genitive to nominative" banner comment to the last line of
# ``place_to_nominative``; it has been verified to be self-contained (the only
# external-looking name, ``_vowels_set``, is a local inside ``_place_word_to_nom``).
START_LINE = 596
END_LINE = 1152

START_MARKER = "# \u2500\u2500 Genitive to nominative"
END_MARKER = "return ' '.join(_place_word_to_nom(w) for w in words)"

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scnorm.py")

HEADER = '''# -*- coding: utf-8 -*-
# ---------------------------------------------------------------------------
# GENERATED FILE - DO NOT EDIT BY HAND.
#
# Serbo-Croatian grammatical-case normalization (oblique -> nominative) for
# personal patronymics and toponyms.
#
# Vendored verbatim from the project's earlier reviewed parser:
#     sha256 : {sha}
#     lines  : {start}-{end} (inclusive)
#
# The digest identifies the source file; its path is deliberately not recorded
# here.  See linkkit/vendor_scnorm.py.
#
# There is deliberately no date of the copy in this header.  This file is one
# of the files the project's code digest is computed over, and the digest is
# meant to change when and only when something that can affect a number
# changes.  A "copied :" line stamped with date.today() broke that in both
# directions: re-running the generator on any later day rewrote the file --
# ``render()`` is compared byte-for-byte against the copy on disk -- and moved
# the digest of the whole package although not one character of the vendored
# logic had changed.  The SHA-256 above identifies the copy exactly, which is
# the part that is checkable; the date was not.
#
# Regenerate / verify with:
#     SCNORM_REFERENCE=/path/to/parse.py python3 -m linkkit.vendor_scnorm
#     SCNORM_REFERENCE=/path/to/parse.py python3 -m linkkit.vendor_scnorm --check
#
# Public API:
#     genitive_to_nominative(word)  -> str   # "Nikole" -> "Nikola"
#     place_to_nominative(place)    -> str   # "Zagreba" -> "Zagreb"
#
# Rationale for vendoring rather than importing by absolute path: the corpus
# build must be reproducible on a machine that does not have the reference
# tree.  The provenance above plus the --check mode keep the copy honest.
# ---------------------------------------------------------------------------

import re

'''

PROBES_FATHER = [
    "Jove", "Ilije", "\u0110ure", "Steve", "Petra", "Nikole", "Mile", "Save",
    "Bo\u017ee", "Marka", "Stevana", "Milana", "Rade", "Pere", "Luke", "Ante",
    "Josipa", "Franje", "Adama", "Abrahama", "Mojsija", "Hasana", "Ibre",
    "", "Nikola", "Petar", "X",
]
PROBES_PLACE = [
    "Zagreba", "Osijeka", "Maribora", "Kutine", "Bodegraja", "Bre\u017eice",
    "Beograda", "Sarajeva", "Banje Luke", "Bosanske Gradi\u0161ke",
    "Novoj Gradi\u0161ci", "Slavonskom Brodu", "Jasenovcu", "Stare Gradi\u0161ke",
    "Kozarcu", "Prijedoru", "Dvoru na Uni", "Sisku", "Zemunu",
    "Beograd", "Zagreb", "", "Nema",
]


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _slice_reference():
    with open(REFERENCE, encoding="utf-8") as fh:
        lines = fh.readlines()
    block = lines[START_LINE - 1:END_LINE]
    if START_MARKER not in block[0]:
        raise SystemExit(
            f"start marker not found at line {START_LINE} of {REFERENCE}: {block[0]!r}"
        )
    if END_MARKER not in block[-1]:
        raise SystemExit(
            f"end marker not found at line {END_LINE} of {REFERENCE}: {block[-1]!r}"
        )
    return "".join(block)


def render():
    body = _slice_reference()
    # No clock is read here.  See the note in HEADER on why the date of the
    # copy was removed: this generator's output is a digest-hashed file, so
    # anything time-varying in it makes the digest move for a non-reason.
    header = HEADER.format(
        sha=_sha256(REFERENCE),
        start=START_LINE,
        end=END_LINE,
    )
    return header + body.rstrip("\n") + "\n"


def _equivalence_report():
    """Compare the vendored copy against the live reference. Returns list of diffs."""
    ref = _load(REFERENCE, "_bs_parse_reference")
    van = _load(OUT, "_znacikit_scnorm_vendored")

    diffs = []
    fathers = set(PROBES_FATHER)
    fathers |= set(getattr(ref, "_GENITIVE_TO_NOMINATIVE", {}))
    places = set(PROBES_PLACE)
    places |= set(getattr(ref, "_PLACE_NOM_MULTI", {}))
    places |= set(getattr(ref, "_PLACE_NOM_SINGLE", {}))

    for w in sorted(fathers):
        a, b = ref.genitive_to_nominative(w), van.genitive_to_nominative(w)
        if a != b:
            diffs.append(("genitive_to_nominative", w, a, b))
    for p in sorted(places):
        a, b = ref.place_to_nominative(p), van.place_to_nominative(p)
        if a != b:
            diffs.append(("place_to_nominative", p, a, b))
    return diffs, len(fathers) + len(places)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="verify the existing copy instead of rewriting it")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    if not REFERENCE or not os.path.exists(REFERENCE):
        # The normal case for anyone but the original author.  The vendored
        # copy is committed, so this is not an error.
        print("Reference implementation not available "
              "(set SCNORM_REFERENCE to regenerate).", file=sys.stderr)
        print("scnorm.py is already vendored; nothing to do.", file=sys.stderr)
        return 0 if os.path.exists(OUT) else 1

    if not args.check:
        text = render()
        old = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else None
        if old == text:
            if args.verbose:
                print(f"{OUT}: unchanged")
        else:
            with open(OUT, "w", encoding="utf-8") as fh:
                fh.write(text)
            print(f"{OUT}: written ({len(text)} bytes)")

    if not os.path.exists(OUT):
        print(f"{OUT} missing; run without --check first", file=sys.stderr)
        return 1

    diffs, n = _equivalence_report()
    if diffs:
        print(f"EQUIVALENCE FAILED: {len(diffs)} of {n} probes differ", file=sys.stderr)
        for fn, inp, a, b in diffs[:20]:
            print(f"  {fn}({inp!r}): reference={a!r} vendored={b!r}", file=sys.stderr)
        return 1
    print(f"equivalence OK: {n} probes identical to {REFERENCE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
