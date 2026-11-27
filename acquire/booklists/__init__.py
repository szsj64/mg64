"""Nominal victim lists printed in books on znaci.org.

One module per book: each downloads its file (pinned by SHA-256 in
:mod:`acquire.booklists.registry`), reads its lists into a common row schema and
writes ``build/crossref/<id>/<id>.json``, which :mod:`sources.booklists` loads.
"""
