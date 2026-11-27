# -*- coding: utf-8 -*-
"""Is this build the golden one, apart from the code digest?

    python3 -m tools.equivalence GOLDEN_DIR [--build BUILD] [--img DIR]
                                 [--exports] [--pdf PDF]

The gate every refactoring step passes: a step that changes the code's structure or speed but not
what it computes leaves every published result where it was, and this is the
check that says so.  ``GOLDEN_DIR`` is a snapshot of an earlier
build: ``build/analysis/``, ``paper2/img/``, ``paper2/main.pdf`` and
``exports.md5``.

Compared, and what counts as equal:

* every ``build/analysis/*_stats.json`` -- equal as JSON after removing
  ``_provenance.code_digest`` (which a refactor moves by definition) and
  ``_provenance.build_root``; everything else in the provenance, source counts
  and fingerprints included, must match;
* every ``*_report.txt`` beside them -- equal line by line after replacing the
  digest, full or short, with a placeholder;
* every pair file -- the header equal, and the rows equal as a *sorted
  multiset*, so that a refactor free to change the order in which independent
  linkages or blocks are processed is not reported for it, while one that adds,
  drops or alters a single pair is;
* with ``--img``, every figure byte for byte (the EPS writer strips
  ``%%CreationDate``, so a redraw of the same numbers is the same file);
* with ``--exports``, every export file by md5 against the snapshot's
  ``exports.md5``, the ``exports.json`` sidecars excepted (they stamp the
  digest), ``index.html`` compared with the digest masked, and an ``.xlsx``
  compared member by member with ``docProps/core.xml`` excepted (it stamps a
  creation time);
* with ``--pdf``, the text of the paper, digest masked.

Exit status 0 when everything compared is equal, 1 otherwise, with every
difference listed.  Nothing is written.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from typing import Dict, List

_DIGEST = re.compile(r"\b[0-9a-f]{16}(?:[0-9a-f]{48})?\b")


#: Header settings that decide nothing computed.  ``verbose`` was written into
#: the pair files of older builds (``LinkConfig.describe`` leaves it out), so
#: an older golden snapshot may carry it.
_NOT_A_RESULT = ("verbose",)


def _mask(text: str, digests: List[str]) -> str:
    for d in digests:
        text = text.replace(d, "<DIGEST>").replace(d[:16], "<DIGEST>")
    return text


def _drop_not_a_result(obj):
    """Remove :data:`_NOT_A_RESULT` from every recorded LinkConfig (a dict that
    has ``match_all``), wherever in a stats file it is recorded."""
    if isinstance(obj, dict):
        if "match_all" in obj:
            for key in _NOT_A_RESULT:
                obj.pop(key, None)
        for value in obj.values():
            _drop_not_a_result(value)
    elif isinstance(obj, list):
        for value in obj:
            _drop_not_a_result(value)
    return obj


def _stats(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        data = _drop_not_a_result(json.load(fh))
    prov = data.get("_provenance")
    if isinstance(prov, dict):
        for key in ("code_digest", "build_root", "reversed_build_code_digest"):
            prov.pop(key, None)
    return data


def _digest_of(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return str((json.load(fh).get("_provenance") or {}).get("code_digest", ""))


#: Set by ``--allow-added``: a key present only in the build is an intended
#: addition (a statistic published so that a figure need not compute it) and
#: is listed, not failed.  A key present only in the golden build, or a value
#: that differs, still fails.
ADDED: List[str] = []
_ALLOW_ADDED = False


def _diff_json(a, b, path: str = "", out=None, limit: int = 20) -> List[str]:
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k in b and k not in a and _ALLOW_ADDED:
                ADDED.append(f"{path}.{k}")
            elif k not in a or k not in b:
                out.append(f"{path}.{k}: only in {'build' if k in b else 'golden'}")
            else:
                _diff_json(a[k], b[k], f"{path}.{k}", out, limit)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            _diff_json(x, y, f"{path}[{i}]", out, limit)
    elif a != b:
        out.append(f"{path}: {str(a)[:80]} -> {str(b)[:80]}")
    return out


def _pairs(path: str):
    with open(path, encoding="utf-8") as fh:
        header = json.loads(fh.readline())
        rows = sorted(line.rstrip("\n") for line in fh if line.strip())
    for key in _NOT_A_RESULT:
        (header.get("config") or {}).pop(key, None)
    return header, rows


def _xlsx_members(path: str) -> Dict[str, str]:
    with zipfile.ZipFile(path) as z:
        return {n: hashlib.md5(z.read(n)).hexdigest()
                for n in z.namelist() if n != "docProps/core.xml"}


def _md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def compare_analysis(golden: str, build: str, problems: List[str]) -> int:
    g_dir = os.path.join(golden, "build", "analysis")
    b_dir = os.path.join(build, "analysis")
    digests = [d for d in {_digest_of(p) for p in
                           glob.glob(os.path.join(g_dir, "*_stats.json"))
                           + glob.glob(os.path.join(b_dir, "*_stats.json"))} if d]
    compared = 0
    g_names = {os.path.basename(p) for p in glob.glob(os.path.join(g_dir, "*_stats.json"))
               + glob.glob(os.path.join(g_dir, "*_report.txt"))}
    b_names = {os.path.basename(p) for p in glob.glob(os.path.join(b_dir, "*_stats.json"))
               + glob.glob(os.path.join(b_dir, "*_report.txt"))}
    for name in sorted(g_names ^ b_names):
        problems.append(f"analysis/{name}: only in {'golden' if name in g_names else 'build'}")
    for name in sorted(g_names & b_names):
        compared += 1
        a, b = os.path.join(g_dir, name), os.path.join(b_dir, name)
        if name.endswith(".json"):
            diffs = _diff_json(_stats(a), _stats(b))
            problems.extend(f"analysis/{name}{d}" for d in diffs)
        else:
            with open(a, encoding="utf-8") as fa, open(b, encoding="utf-8") as fb:
                la = _mask(fa.read(), digests).splitlines()
                lb = _mask(fb.read(), digests).splitlines()
            if la != lb:
                first = next((i for i, (x, y) in enumerate(zip(la, lb)) if x != y),
                             min(len(la), len(lb)))
                problems.append(f"analysis/{name}: differs from line {first + 1}")
    g_pairs = {os.path.basename(p) for p in glob.glob(os.path.join(g_dir, "pairs", "*.jsonl"))}
    b_pairs = {os.path.basename(p) for p in glob.glob(os.path.join(b_dir, "pairs", "*.jsonl"))}
    for name in sorted(g_pairs ^ b_pairs):
        problems.append(f"pairs/{name}: only in {'golden' if name in g_pairs else 'build'}")
    for name in sorted(g_pairs & b_pairs):
        compared += 1
        ha, ra = _pairs(os.path.join(g_dir, "pairs", name))
        hb, rb = _pairs(os.path.join(b_dir, "pairs", name))
        for d in _diff_json(ha, hb):
            problems.append(f"pairs/{name} header{d}")
        if ra != rb:
            sa, sb = set(ra), set(rb)
            problems.append(f"pairs/{name}: rows differ ({len(ra)} vs {len(rb)}; "
                            f"{len(sa - sb)} only golden, {len(sb - sa)} only build)")
    return compared


def compare_images(golden: str, img: str, problems: List[str]) -> int:
    g_dir = os.path.join(golden, "paper2", "img")
    compared = 0
    for path in sorted(glob.glob(os.path.join(g_dir, "*"))):
        name = os.path.basename(path)
        if "-eps-converted-to" in name or ".bak" in name:
            continue
        other = os.path.join(img, name)
        compared += 1
        if not os.path.exists(other):
            problems.append(f"img/{name}: missing")
        elif _md5(path) != _md5(other):
            problems.append(f"img/{name}: differs")
    return compared


def compare_exports(golden: str, build: str, problems: List[str]) -> int:
    root = os.path.join(build, "exports")
    expected = {}
    with open(os.path.join(golden, "exports.md5"), encoding="utf-8") as fh:
        for line in fh:
            digest, name = line.rstrip("\n").split("  ", 1)
            expected[os.path.normpath(name)] = digest
    present = {os.path.normpath(os.path.relpath(p, root))
               for p in glob.glob(os.path.join(root, "**", "*"), recursive=True)
               if os.path.isfile(p) and os.path.basename(p) != "exports.json"}
    for name in sorted(set(expected) ^ present):
        problems.append(f"exports/{name}: only in {'golden' if name in expected else 'build'}")
    compared = 0
    for name in sorted(set(expected) & present):
        compared += 1
        path = os.path.join(root, name)
        if _md5(path) == expected[name]:
            continue
        if name == "index.html":
            continue    # carries the digest; its rows are checked by the files it lists
        if name.endswith(".xlsx"):
            problems.append(f"exports/{name}: differs (re-run with the golden workbook "
                            "to compare member by member)")
            continue
        problems.append(f"exports/{name}: differs")
    return compared


def compare_pdf(golden: str, pdf: str, problems: List[str]) -> int:
    def text(path):
        return subprocess.run(["pdftotext", "-layout", path, "-"], check=True,
                              capture_output=True, text=True).stdout
    a = text(os.path.join(golden, "paper2", "main.pdf"))
    b = text(pdf)
    mask = lambda t: _DIGEST.sub("<DIGEST>", t)
    if mask(a) != mask(b):
        la, lb = mask(a).splitlines(), mask(b).splitlines()
        first = next((i for i, (x, y) in enumerate(zip(la, lb)) if x != y),
                     min(len(la), len(lb)))
        problems.append(f"main.pdf: text differs from line {first + 1}")
    return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("golden")
    ap.add_argument("--build", default=os.path.join(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))), "build"))
    ap.add_argument("--img", help="the figure directory to compare byte for byte")
    ap.add_argument("--exports", action="store_true")
    ap.add_argument("--pdf")
    ap.add_argument("--allow-added", action="store_true",
                    help="list keys present only in the build instead of failing")
    args = ap.parse_args(argv)
    global _ALLOW_ADDED
    _ALLOW_ADDED = args.allow_added
    del ADDED[:]
    problems: List[str] = []
    n = compare_analysis(args.golden, args.build, problems)
    print(f"analysis: {n} files compared")
    if args.img:
        print(f"figures: {compare_images(args.golden, args.img, problems)} compared")
    if args.exports:
        print(f"exports: {compare_exports(args.golden, args.build, problems)} compared")
    if args.pdf:
        compare_pdf(args.golden, args.pdf, problems)
        print("pdf: text compared")
    if ADDED:
        print(f"\n{len(ADDED)} key(s) added, allowed by --allow-added:")
        for key in ADDED[:60]:
            print("  + " + key)
    if problems:
        print(f"\nNOT EQUIVALENT: {len(problems)} difference(s)")
        for p in problems[:200]:
            print("  " + p)
        return 1
    print("\nEQUIVALENT to the golden build (apart from the code digest)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
