# -*- coding: utf-8 -*-
"""The Auschwitz death registrations, 1942-1943.

    python3 -m acquire.crossref.auschwitz.get_table \\
        -o build/crossref/auschwitz/Auschwitz_Death_Certificates_1942-1943.xlsx -v

One stage, because there is nothing to parse: the source is already a table.
``sources.crossref`` reads the workbook directly.

What it contains
----------------
65,280 registrations transcribed from the surviving *Sterbebücher von
Auschwitz*, with surname, forename, date of birth, date of death, birthplace,
residence and religion.  Full dates of death, which none of the other four
cross-reference sources give -- most of them give a year at best.

What it does not contain
------------------------
Most of the dead.  The registers survive only for 1942 and part of 1943, and
within those years they record only the deaths that went through the camp's
civil registry at all; people murdered on arrival were never registered.  So
presence in this table is strong evidence about a person and absence from it is
almost no evidence at all.  That asymmetry is the whole basis on which this
source is used, and it is stated again in :mod:`sources.crossref` because it is
the single easiest thing to get wrong when reading a coverage figure.

The one mutable source
----------------------
The four other cross-reference sources are printed editions with a year and an
ISBN.  This one is a spreadsheet that its owner can edit at any time.  The
downloader therefore pins the *contents* rather than the file bytes -- an .xlsx
export embeds its generation timestamp, so identical sheets produce different
files -- and refuses to overwrite the output if the contents have changed.  The
reasoning is set out in ``get_table.py``.  It is a genuine weakness relative to
the printed sources and the paper says so rather than glossing it.

Verification
------------
Re-exporting the sheet reproduces the published workbook exactly: 65,281 rows
(65,280 records plus the header) by 7 columns, identical cell for cell.
"""
