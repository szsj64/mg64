# -*- coding: utf-8 -*-
"""Acquisition of the five independent cross-reference sources.

Read :mod:`sources.crossref` first: it explains *why* these sources are in the
study.  This package is only about *getting* them, and it is organized one
subpackage per source because they have nothing in common.  Each is a different
publication in a different format made by different people, and every attempt
to make them share a parser would amount to pretending they are more alike than
they are.

    acquire.crossref.romano      Romano's name register, from a scanned PDF
    acquire.crossref.svob        the CENDO register of Croatia's Jewish communities
    acquire.crossref.pizzuti     Pizzuti's database of foreign Jews interned in Italy
    acquire.crossref.auschwitz   the Auschwitz death registrations, 1942-1943
    acquire.crossref.lexicon     the Croatian and Jewish biographical lexicons

A note for whoever maintains this next
--------------------------------------
The modules below are the code that produced the results reported in the paper,
carried over with their behavior intact.  That is deliberate.  Each of them
encodes dozens of small decisions about a specific printed page -- which comma
separates fields and which belongs to a name, which abbreviation is an
occupation and which is a rank -- and those decisions were arrived at by reading
the source, not by reasoning from first principles.  Rewriting them to look
tidier would silently change what the paper reports.

So: if you improve one of these parsers, re-run it and diff its output against
what it produced before.  That diff is the only thing standing between a
refactor and an unnoticed change to the results.

Note the shape of the trap, though, because the reproduce-it-exactly rule above
was itself wrong for a while.  ``acquire.crossref.romano`` reproduced its
published output byte for byte -- 4,447 records -- and twelve of those records
were people the register does not print.  Fidelity to what a parser produced
before is a defense against accidental change, and nothing at all against a
defect that was there from the start.  Diff the output; then read some of it.

The style in these modules is not the style of the rest of the repository, and
that is a consequence of the same decision.  Do not normalize it for its own
sake.
"""
