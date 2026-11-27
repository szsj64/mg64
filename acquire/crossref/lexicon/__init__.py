# -*- coding: utf-8 -*-
"""The Croatian and Jewish biographical lexicons.

    python3 -m acquire.crossref.lexicon.hbl_get_pages \\
        -o build/crossref/lexicon/hbl/pages \\
        -l build/crossref/lexicon/hbl/list.html -v
    python3 -m acquire.crossref.lexicon.zbl_get_pages \\
        -o build/crossref/lexicon/zbl/pages -v

Two reference works of the Miroslav Krleža Institute of Lexicography, Zagreb:
the *Hrvatski biografski leksikon* (hbl.lzmk.hr) and the *Židovski biografski
leksikon* (zbl.lzmk.hr).  Both are published online article by article with no
bulk export, so acquisition means saving one HTML page per biography.
``sources.lexicon`` parses them; read its docstring for why they are in the
study at all.

One stage each, no parsing here
-------------------------------
These two modules only fetch.  All parsing lives in ``sources.lexicon``, which
is unusual in this package -- the other four cross-reference sources each parse
in ``acquire`` and hand a JSON file onward.  The reason is that both lexicons
are read by the *same* parser, differing only in a small
:class:`sources.lexicon.LexiconSpec`, so splitting the parse across two
acquisition subpackages would duplicate it for no gain.

Why the two sites are scraped differently
-----------------------------------------
Because they are built differently, and each module follows its own site's
structure rather than a shared abstraction that would fit neither:

``hbl``  has an alphabetical index that accepts a page-size parameter, so the
         entire inventory arrives in one request and the articles are then
         fetched by slug.
``zbl``  is a WordPress site with numeric post ids grouped into alphabetical
         categories, so the inventory is assembled by walking the categories.

Fetching standard
-----------------
Both wait between requests, both resume from what is already on disk, and both
identify themselves honestly rather than sending a browser user-agent string.
Together this is roughly 16,700 requests against a public research institute's
servers; it is meant to be run once, slowly.  ``zbl_get_pages`` additionally keeps a brute-force id-enumeration
mode that is *off by default*; its docstring explains why it stays off.

Verification
------------
Parsing the saved pages reproduces the published counts exactly:

    HBL   13,087 pages -> 13,083 records (4 without a readable headword;
                          1,982 parsed but carrying no year)
    ZBL    3,586 pages -> 3,586 records  (313 carrying no year)

The HBL inventory was checked against the live index and still lists exactly
13,087 articles.  The ZBL inventory could not be checked: at the time of
writing zbl.lzmk.hr resolves but refuses connections, so the walk could not be
run.  Only the parse of the saved pages is verified for ZBL, not the fetch.

The counts of what did *not* parse are reported rather than dropped, and they
are carried into the paper, because the reach of these two sources is itself a
result -- see ``analysis/verifiability.py``.
"""
