# -*- coding: utf-8 -*-
"""Jaša Romano's register of Jewish victims and participants, 1941-1945.

    python3 -m acquire.crossref.romano.download -o build/crossref/romano/jr.pdf -v
    python3 -m acquire.crossref.romano.extract  -i build/crossref/romano/jr.pdf \\
                                                -o build/crossref/romano/jr_persons.txt -v
    python3 -m acquire.crossref.romano.parse    -i build/crossref/romano/jr_persons.txt \\
                                                -o build/crossref/romano/jr_parsed.json -v

The source is the name register printed at the back of Jaša Romano, *Jevreji
Jugoslavije 1941-1945: žrtve genocida i učesnici narodnooslobodilačkog rata*
(Belgrade, 1980), scanned and served by znaci.org.  ``sources.crossref`` reads
the JSON that ``parse`` writes.

The three stages
----------------
``download``  fetches the scan, with a Wayback fallback.
``extract``   pulls the register's entries out of the PDF's text layer.
``parse``     turns each entry into fields.

Why ``parse`` is as long as it is
---------------------------------
A Romano entry is a compressed sentence rather than a table row::

    ADLER ing. Pavla (Ignjata), rođ. 1912. u Zagrebu, službenica,
    ubijena 1942. u logoru Stara Gradiška

Everything in it is optional and everything is positional: a title may or may
not precede the given name, the father's name is in the genitive inside
parentheses, the occupation may be absent, and the place of death may be a
camp, a town, or a phrase.  Nearly all of ``parse.py`` is the accumulated
reading of those variations, one printed convention at a time.  It is regex-
heavy and it is not pretty, and both of those are the shape of the problem.

Verification
------------
This chain produces 4,435 records.  Re-run it and diff the output before and
after any change -- see the note in the parent package for why that diff, and
not a reading of the code, is what protects the results.

Without ``merge_continuation_lines`` it produces 4,447, and those twelve are
the reason to read that function in ``parse`` before touching anything here.
Twelve entries are broken across a column or page break, and the second half
would be read as a person of its own: a surname and a given name assembled out
of the middle of somebody else's sentence.  The register would gain twelve
people it does not print, and -- worse -- the person the sentence belongs to
would lose what it says.  Five of them are recorded by Romano as killed and
would be carried by this pipeline as survivors, four of those with a place
and year of death that would go to the invention instead.  The death place is
this study's principal comparison, so the defect would reach the main result.

Two things the register prints are *not* corrected here, and the temptation to
correct them should be resisted without new evidence.  Entry "Altarac mr ph.
Isak-2ak" almost certainly means *Isak-Žak*, and "Štraus 1. dr Zvonimir"
almost certainly means the father's initial *I.*; both were checked against the
page at 300 dpi and the published PDF prints the digit in both
places.  What would be corrected is therefore the publisher's edition and not a
misreading of it, which is a different act and needs the printed book.  They
are the only two name fields in the register that contain a digit, and
``tests/test_romano_parse.py`` pins that so a third cannot appear unnoticed.

One decision worth knowing about, because it reaches into the linkage: Romano
usually gives an *age*, not a year of birth.  The age is carried through as an
age and is never turned into a birth year by subtracting it from a year of
death.  Doing that would invent a figure the source does not state, and the
invented figure would then be compared against real ones.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""
