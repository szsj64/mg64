# -*- coding: utf-8 -*-
"""The cross-checks beside the study: other algorithms, same pairs.

    python3 -m crosschecks.run            # every check -> ../crosschecks/
    python3 -m crosschecks.run --only a3

The four checks are placed **in the code and not in the paper**: each asks
what a different method makes of the published linkage, and none of them
forms, removes or changes a published pair.  They sit outside ``analysis/``
on purpose -- a seventeenth analysis would change what the paper says the
build contains -- and they read a finished build the way ``matchstats`` does.

* **a1** -- the Fellegi--Sunter cross-check with the name's frequency as the
  prior odds of a pair (:mod:`crosschecks.frequency`);
* **a2** -- family linkage: whether a pair's siblings are linked into the same
  register household (:mod:`crosschecks.families`);
* **a3** -- one-to-one assignment (:mod:`crosschecks.one_to_one`);
* **a4** -- OCR confusions learned from Miletić's own name index, and whether
  the one-edit pairs they explain corroborate better
  (:mod:`crosschecks.ocr_confusions`).

Results go to ``<repo>/crosschecks/crosschecks.json`` with a readable
``README.md`` beside it, stamped with the build's code digest.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

from analysis import corpus as corpus_module
from analysis.paths import Paths

OUT_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        "..", "..", "crosschecks"))

CHECKS = {
    "a1": ("Fellegi-Sunter with the name's frequency as prior odds", "crosschecks.frequency"),
    "a2": ("family linkage: does a pair's household come along with it", "crosschecks.families"),
    "a3": ("one-to-one assignment", "crosschecks.one_to_one"),
    "a4": ("OCR confusions learned from Miletic's own index", "crosschecks.ocr_confusions"),
}


def _digest(paths) -> str:
    with open(os.path.join(paths.analysis, "link_all_stats.json"), encoding="utf-8") as fh:
        return json.load(fh)["_provenance"]["code_digest"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", default=None)
    ap.add_argument("--only", action="append", choices=sorted(CHECKS))
    args = ap.parse_args(argv)
    paths = Paths(args.build)
    corpus = corpus_module.Corpus(paths)
    target = os.path.join(OUT_DIR, "crosschecks.json")
    os.makedirs(OUT_DIR, exist_ok=True)
    try:
        with open(target, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, ValueError):
        payload = {}
    payload["_provenance"] = {"code_digest": _digest(paths), "build": paths.root}
    import importlib
    for key in (args.only or sorted(CHECKS)):
        title, module = CHECKS[key]
        began = time.time()
        payload[key] = {"title": title, **importlib.import_module(module).run(paths, corpus)}
        print(f"{key} {title}: {time.time() - began:.0f}s", file=sys.stderr)
        with open(target, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1, ensure_ascii=False, sort_keys=True)
            fh.write("\n")
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
