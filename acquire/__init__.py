# -*- coding: utf-8 -*-
"""Acquisition: turning published sources into the files the loaders read.

The modules under :mod:`sources` all begin from a local file.  This package is
what produces those files, and it exists as a separate layer for one reason:
this repository ships no data.  The lists name identifiable victims and the
scans are other people's copyright, so what is published is the code that
fetches and parses them.  A reader who wants the tables runs this package.

Each source has its own route, and the routes are not interchangeable:

``acquire.miletic``
    Five stages -- download, extract, segment, parse, validate -- over three
    scanned volumes served by znaci.org.  This is the only source that has to
    be read out of OCR, and consequently the only one whose records carry a
    per-record confidence.

``acquire.books``
    The registry of those scans: printed edition, URL, and a pinned SHA-256 and
    page count for each, so a rebuild either reproduces the corpus this study
    used or says loudly that it did not.

Stages 2 to 5 are pure functions of the files on disk, so a re-run is
byte-identical.  Stage 1 is the only one that touches the network.
"""
