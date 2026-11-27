# -*- coding: utf-8 -*-
"""Anna Pizzuti's database of foreign Jews interned in Italy.

    python3 -m acquire.crossref.pizzuti.download  -o build/crossref/pizzuti/pages -v
    python3 -m acquire.crossref.pizzuti.extract   -d build/crossref/pizzuti/pages \\
                                                  -o build/crossref/pizzuti/ap.json -v
    python3 -m acquire.crossref.pizzuti.translate -i build/crossref/pizzuti/ap.json \\
                                                  -o build/crossref/pizzuti/ap_hr.json -v

The source is *Ebrei stranieri internati in Italia durante il periodo bellico*,
Anna Pizzuti's database at annapizzuti.it, built over years from Italian
prefectural and municipal records.  ``sources.crossref`` reads ``ap_hr.json``.

The three stages
----------------
``download``   saves the 33 result pages verbatim.  Polite and resumable; see
               its own docstring for the fetching decisions.
``extract``    parses the HTML tables into 9,736 records keyed by Italian field
               name, plus the internal ``recid``.
``translate``  renames the keys to English and translates three closed
               vocabularies -- nationality, sex, deportation outcome -- into
               Croatian, so the field values line up with the other sources.

Why this source is here at all
------------------------------
It is the only one of the five that mostly records **survival**.  Italian
internment was not extermination: a large share of these people were still
alive at the liberation, and the database says so.  That makes it a check of a
kind the other sources cannot provide -- a name appearing here with a
post-liberation location is evidence about that person that is independent of
any victim list.

What it does *not* record
-------------------------
A place of death.  ``Ultima località o campo di internamento`` is where someone
was last interned, which is a different fact, and :mod:`sources.crossref`
deliberately leaves ``death_place`` empty for these records rather than filling
it from that field.  Treating an internment location as a death location would
manufacture agreement or disagreement with the sources that do record one, and
that agreement would then be counted.  The internment data is carried through
in full under ``extra`` and is available to anything that wants to read it as
what it is.

Encoding
--------
The pages are served as ISO-8859-1 and are read as ISO-8859-1.  They are saved
as bytes by ``download`` for the same reason: the encoding is the site's fact
to state, not this pipeline's to guess.

Verification
------------
This chain reproduces the published ``ap.json`` and ``ap_hr.json`` exactly:
9,736 records each, identical field for field.  See the note in the parent
package before changing anything here.
"""
