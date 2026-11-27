# -*- coding: utf-8 -*-
"""Melita Švob's CENDO register of Croatia's Jewish communities.

    python3 -m acquire.crossref.svob.download -o build/crossref/svob/cendo.pdf -v
    python3 -m acquire.crossref.svob.extract  -i build/crossref/svob/cendo.pdf \\
                                              -o build/crossref/svob/cendo.xlsx \\
                                              -j build/crossref/svob/cendo.json -v

The source is Melita Švob, *Židovi u Hrvatskoj / Jews in Croatia: Baza podataka
Istraživačkog i dokumentacijskog centra CENDO -- Korekcije i dopune* (Zagreb:
CENDO, 2021), ISBN 978-953-8338-05-2.  ``sources.crossref`` reads the JSON.

The two stages
--------------
``download``  fetches the PDF and checks its SHA-256 against a pinned digest.
``extract``   reads the community tables out of the PDF and splits the names.

Why ``extract`` needs two passes over the same data
---------------------------------------------------
The register prints one column, ``Prezime i ime``, holding the whole name::

    Klein Marija rođ. Weiss
    Kabiljo, dr. Ezra
    Grünfeld Elisabeth Bežika, Supruga Lea

Surname first, then optionally an alternative surname, then the forename, then
optionally an alternative forename -- but nothing marks which is which, and a
word like *Rosenberg* is a surname in one row and a forename in another.  There
is no dictionary of Croatian Jewish forenames that would settle it.

So the module builds one from the register itself.  The first pass extracts the
raw name column from all 28 communities; ``build_name_lookups`` then treats
unambiguous two-word rows as evidence (in ``Klein Marija`` the second word is
a forename) and three-word rows where one prefix pairs with several different
third words as evidence of a surname pair.  The second pass parses every name
against those learned sets.  The register is its own authority, which is the
right answer here: it makes the parse reflect this book's naming conventions
rather than an outside assumption about them.

Verification
------------
This chain reproduces the published ``cendo.json`` exactly: 28 communities,
18,126 records, identical field for field.  Because the name lookups are
learned from the whole corpus, *any* change to what the first pass extracts can
shift how unrelated names in other communities are parsed.  Re-run and diff --
see the note in the parent package.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""
