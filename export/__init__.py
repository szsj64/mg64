# -*- coding: utf-8 -*-
"""What comes out of the pipeline for a person to read, rather than a program.

Everything in :mod:`analysis` produces counts.  Counts are what a paper is made
of, and they are also exactly what a historian working on a particular family,
a particular transport or a particular village cannot use.  This package is the
other half: it turns the linkage into one row per case, with both readings
printed, both citations attached and, wherever the source publishes one, the
address at which the cited record can be opened; and into a browser tool in
which those rows can be worked through and a verdict recorded for each.

Three rules, and they are the reason this package is separate from the analyses
rather than a flag on one of them.

**Both statements, both cited, neither endorsed.**  A row here says that the
Jasenovac Memorial Site list places a death at the Jasenovac sites and that the
1964 register names another place, and it gives the reference for each.  It
does not say which is correct, and no column in any output of this package
means "correct".  The verdict column exists for the reader to fill in *after*
consulting the sources cited; it is deliberately empty when the file is
written, and nothing in this repository ever fills it in automatically.

**A case is not a conclusion.**  The workbook is a worklist. Every one of its
rows is a difference between two compilations about a named person who was
killed or who survived, and the correct use of it is to go and look. The
paper's section on responsible use sets out what that obligation involves; the
first sheet of the workbook and the banner of the review tool carry the short
form of it, so that a file separated from the paper still carries its terms.

**This repository releases code, not data.**  Nothing in this package is run
for you and no output of it is committed.  The workbook and the review tool are
built locally, by someone who already holds the sources under whatever terms
the compilers of those sources set, from a build they made themselves.  The
rights in the underlying lists are not ours to pass on, the people named in
them did not consent to anything, and a spreadsheet of names detached from its
provenance is precisely the artifact this study argues against.  What is
published is the means to produce it and to check it.

Modules
-------
:mod:`export.casebook`      assembles the cases; the single source of truth
                            every exporter reads, so the workbook, the page and
                            the review tool cannot come to describe different
                            sets.
:mod:`export.sourcelink`    turns one cited record into one browser address.
:mod:`export.workbook`      writes the XLSX, and the page beside it.
:mod:`export.html_workbook` writes that page: the same worklist as one HTML
                            file, for a reader who has no spreadsheet program
                            or would rather not open one.
:mod:`export.review_tool`   writes a self-contained HTML review page.
:mod:`export.postgres`      writes the corpus and the linkage as three
                            relational tables, for the questions this study
                            did not think to ask.  DDL and a ``\\copy`` loader
                            only: the generated SQL holds no name, and the
                            abstention above is written into the schema as
                            ``COMMENT ON`` text so that it survives the
                            database being detached from its documentation.

A note on the addresses, because they are the one thing here that can rot.  An
address is a convenience, not evidence: the evidence is the citation beside it,
which names the edition, the document and the printed page and stays valid when
a website is reorganized.  Where an address opens a scan at the page the entry
is printed on it is marked as exact; where it can only open the source as a
whole -- a search form, a database with no per-record address -- it is marked
inexact and set quieter in both HTML outputs, so that the two kinds of offer are
visibly not the same.
"""
