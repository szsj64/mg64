# -*- coding: utf-8 -*-
"""Analysis: everything the paper quotes a number for.

The rule this package is built around is simple and it is not negotiable:
**no number appears in the manuscript that is not written by a script in
here into a JSON file.**  Not a number retyped from a terminal, not a number
remembered from an earlier run, not a number rounded by hand.  Every claim in
the paper cites a key in one of these stats files, and re-running the package
either reproduces the manuscript's numbers or says loudly that it did not.

That is a stronger discipline than it may look.  It is also the only one that
survives the situation this study is actually in: a contested subject, a
reviewer who is entitled to disbelieve any individual figure, and an author who
cannot ship the underlying person data.  What can be shipped is the code and
the assertion that the code produces the figures; so the code has to be the
only place the figures come from.

Layout
------
Three modules are infrastructure and are imported by everything else:

``paths``     where each artifact lives under the build root.  One place.
``corpus``    loads every source into canonical records, once, with a cache.
``runner``    the common CLI, the deterministic JSON/report writer, and the
              provenance stamp that goes into every output.

``pairs``     the one interchange format for linked pairs.  The earlier code
              round-tripped its matches through a two-line-per-pair text file
              that five separate scripts each re-parsed with their own slightly
              different reader; one of those readers silently dropped the last
              pair of any file with an odd line count.  Here the linkage writes
              JSONL and everything downstream reads it with one function.

Then the analyses proper.  They fall into three groups.

**Producing the linkage**

``link_all``        run the matcher over every configured source pair.
``sensitivity``     re-run it under single-setting variations and tabulate.
``fs_crossref``     re-run it probabilistically and report the overlap.

**Measuring what the linkage found**

``verifiability``   *the central one.*  How much of the linkage can be checked
                    against an independent source at all, how often those
                    checks disagree, and how large the unchecked remainder is.
                    Read its docstring before quoting anything from it.
``aggregate``       corpus-wide counts and the agreement/disagreement split.
``adjudicate``      per-case labeling of the disagreements, and a precision.
``triangulate``     do the cross-reference sources agree with *each other*.
``combat_deaths``   the manner-of-death evidence, which is orthogonal to place.
``match_provenance`` which pairs depend on a synonym rewrite or on a value read
                    out of a source's alternative-readings field.

**Measuring the data itself**

``age_heaping``     Myers' and Whipple's indices per source.
``dq_audit``        the defects that survive parsing, sized and cross-referenced
                    against whether they touch a linked pair.
``validate_parse``  is every parsed field traceable to the line it was read from.
``spot_audit``      a deterministic sample rendered back to page images.
``inventory_table`` the appendix table of sources, sizes and coverage.

Conventions every script in here follows
----------------------------------------
* Read-only with respect to the corpus.  Nothing here writes into ``build``
  except under ``build/analysis/``.
* Deterministic.  No PRNG, no wall-clock inside the payload, sorted iteration
  everywhere.  Two runs over the same build produce byte-identical outputs, so
  a diff between two runs shows only what actually changed.
* Every script writes ``<name>_stats.json`` and ``<name>_report.txt``.  The
  JSON is what the paper cites; the report is what a human reads.
* Counts that were *not* computable are written as ``null``, never as ``0``.
  The difference between "none" and "could not tell" is load-bearing in this
  study and it is not allowed to be lost in a summary table.
"""
