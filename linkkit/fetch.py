# -*- coding: utf-8 -*-
"""Reproducible retrieval of source PDFs and HTML tables of contents.

Two routes, in this order:

1. **Live** ``https://znaci.org/00003/<id>.pdf``.  znaci.org serves plain 200s;
   there is no robots.txt (404) and no bot check.  We still identify ourselves
   honestly with a non-browser User-Agent and never spoof a browser.

2. **Archived** ``web.archive.org``.  The ``archive.org/wayback/available``
   endpoint rate-limits aggressively (HTTP 429), so we use the CDX API and pick
   a snapshot ourselves, filtering on ``statuscode == 200``,
   ``mimetype == application/pdf`` and a minimum length -- znaci.org captures
   include ~1 MB error pages and at least one truncated partial that would
   otherwise be selected as "newest".  A specific timestamp can be pinned in
   ``books.py`` so that ``--archive`` is byte-reproducible.

Every successful fetch is recorded in ``build/manifest.json`` with the URL
actually used, the HTTP date, the byte size and the SHA-256, so a later
verification run can prove the corpus was built from the expected bytes.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from typing import Optional

import requests

USER_AGENT = "academic-oa-fetch/1.0 (research)"
CDX = "https://web.archive.org/cdx/search/cdx"
TIMEOUT = 300
RETRIES = 3
RETRY_WAIT = 5


# ---------------------------------------------------------------- helpers

def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def _log(verbose, *a):
    if verbose:
        print(*a, file=sys.stderr, flush=True)


def _warn(*a):
    """Say something the caller does not get to silence.

    ``_log`` is for narration and is rightly suppressed by default.  A pinned
    file arriving with the wrong bytes is not narration: it is the single
    condition this module exists to detect, and it used to be reported through
    ``_log``, so a default (non-verbose) run printed *nothing at all* when a
    download did not match its pin.  Two of the five callers happened to
    inspect ``sha256_match`` afterward and the rest inherited the silence.
    Whether a mismatch should stop the run is the caller's decision -- volume II
    is deliberately kept despite being damaged -- but whether the operator gets
    to hear about it is not.
    """
    print(*a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- wayback

def cdx_snapshots(url: str, *, verbose=False, session=None):
    """Return CDX rows for `url`, newest first, as list of dicts."""
    session = session or _session()
    params = {
        "url": url.split("://", 1)[-1],
        "output": "json",
        "fl": "timestamp,original,statuscode,mimetype,length,digest",
        "collapse": "digest",
        "limit": "200",
    }
    r = session.get(CDX, params=params, timeout=60)
    r.raise_for_status()
    rows = r.json()
    if not rows:
        return []
    head, body = rows[0], rows[1:]
    out = [dict(zip(head, row)) for row in body]
    out.sort(key=lambda d: d["timestamp"], reverse=True)
    _log(verbose, f"  CDX: {len(out)} snapshots for {url}")
    return out


def pick_snapshot(rows, *, min_bytes: int, mimetype: Optional[str] = "application/pdf",
                  pinned: Optional[str] = None, verbose=False):
    """Choose one CDX row. `pinned` (a 14-digit timestamp) wins if present."""
    if pinned:
        for r in rows:
            if r["timestamp"] == pinned:
                return r
        _log(verbose, f"  pinned snapshot {pinned} not in CDX listing; falling back")
    for r in rows:
        if r.get("statuscode") != "200":
            continue
        if mimetype and r.get("mimetype") != mimetype:
            continue
        try:
            if int(r.get("length") or 0) < min_bytes:
                continue
        except ValueError:
            continue
        return r
    return None


def wayback_url(row) -> str:
    # the `id_` suffix asks for the original bytes, without the Wayback banner
    return f"https://web.archive.org/web/{row['timestamp']}id_/{row['original']}"


# ---------------------------------------------------------------- download

def _stream_to(session, url, dest, *, verbose=False):
    tmp = dest + ".part"
    try:
        return _stream_to_tmp(session, url, dest, tmp, verbose=verbose)
    finally:
        # a retry must not be able to mistake a half-written body for the file
        if os.path.exists(tmp):
            os.remove(tmp)


def _stream_to_tmp(session, url, dest, tmp, *, verbose=False):
    with session.get(url, stream=True, timeout=TIMEOUT) as r:
        r.raise_for_status()
        declared = r.headers.get("Content-Length")
        # Content-Length counts the *transferred* bytes; when the server
        # compresses the body (znaci.org gzips its HTML) it will not match the
        # decoded size we write out, so the short-read check is meaningless.
        if r.headers.get("Content-Encoding"):
            declared = None
        n = 0
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(1 << 16):
                if chunk:
                    fh.write(chunk)
                    n += len(chunk)
        http_date = r.headers.get("Date")
    if declared is not None and int(declared) != n:
        raise IOError(f"short read: got {n} bytes, Content-Length said {declared}")
    os.replace(tmp, dest)
    _log(verbose, f"  wrote {n} bytes -> {dest}")
    return {"bytes": n, "http_date": http_date,
            "content_length_declared": int(declared) if declared else None}


def looks_like_pdf(path: str, min_bytes: int = 1 << 20) -> Optional[str]:
    """Return None if the file passes basic structural checks, else a reason."""
    size = os.path.getsize(path)
    if size < min_bytes:
        return f"too small ({size} bytes)"
    with open(path, "rb") as fh:
        if fh.read(5) != b"%PDF-":
            return "missing %PDF- magic"
        fh.seek(max(0, size - 4096))
        if b"%%EOF" not in fh.read():
            return "no %%EOF in trailing 4 KiB (file is truncated)"
    return None


def fetch(url: str, dest: str, *, archive=False, pinned=None, min_bytes=1 << 20,
          mimetype="application/pdf", overwrite=False, verbose=False,
          expect_sha256: Optional[str] = None):
    """Fetch `url` to `dest`. Returns a manifest dict describing what happened.

    With ``archive=False`` the live URL is tried first and Wayback is used only
    if the live fetch *fails*.  A live fetch that succeeds and returns a
    structurally damaged PDF is kept, with ``integrity_warning`` set: volume II
    is that case, and its Wayback captures were checked by hand and are all
    smaller still, so silently preferring one of them would substitute a worse
    file for the one whose SHA-256 is pinned in ``books.py``.  Run with
    ``archive=True`` to fetch from Wayback instead and compare for yourself.
    """
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    session = _session()

    if os.path.exists(dest) and not overwrite:
        digest = sha256_file(dest)
        _log(verbose, f"  {dest} exists ({os.path.getsize(dest)} bytes); skipping")
        if expect_sha256 and digest != expect_sha256:
            # The cached path needs the warning at least as much as the fresh
            # one: this is the branch that runs on every re-run after the first.
            _warn(f"  SHA-256 MISMATCH (cached): {dest}\n"
                  f"    expected {expect_sha256}\n"
                  f"    got      {digest}")
        return {"url": None, "source": "cache", "path": dest,
                "bytes": os.path.getsize(dest), "sha256": digest,
                "sha256_expected": expect_sha256,
                "sha256_match": None if not expect_sha256 else digest == expect_sha256}

    def archive_attempt():
        rows = []
        try:
            rows = cdx_snapshots(url, verbose=verbose, session=session)
        except Exception as e:                       # network / CDX outage
            _log(verbose, f"  CDX query failed: {e}")
        row = pick_snapshot(rows, min_bytes=min_bytes, mimetype=mimetype,
                            pinned=pinned, verbose=verbose)
        if row:
            return [(f"archive:{row['timestamp']}", wayback_url(row))]
        if archive:
            raise SystemExit(f"no usable Wayback snapshot for {url}")
        return []

    # Wayback is the fallback, so its CDX index is only queried when it is
    # actually needed: a normal run should not put three extra requests on
    # archive.org to fetch files that znaci.org is serving perfectly well.
    attempts = archive_attempt() if archive else [("live", url)]
    tried_archive = archive

    last_err = None
    while attempts:
        source, attempt_url = attempts.pop(0)
        for i in range(RETRIES):
            try:
                _log(verbose, f"  GET [{source}] {attempt_url}"
                              + (f" (retry {i})" if i else ""))
                info = _stream_to(session, attempt_url, dest, verbose=verbose)
                break
            except Exception as e:
                last_err = e
                _log(verbose, f"    failed: {e}")
                if i + 1 < RETRIES:
                    time.sleep(RETRY_WAIT * (i + 1))
        else:
            if not attempts and not tried_archive:
                tried_archive = True
                attempts = archive_attempt()
            continue

        if mimetype == "application/pdf":
            reason = looks_like_pdf(dest, min_bytes=min_bytes)
            if reason:
                # A structurally damaged file is still returned when it came
                # from the live site and no better copy exists (volume II is
                # exactly this case), but it is flagged loudly in the manifest.
                _log(verbose, f"    integrity warning: {reason}")
                info["integrity_warning"] = reason

        digest = sha256_file(dest)
        info.update({
            "url": attempt_url, "source": source, "path": dest,
            "sha256": digest, "sha256_expected": expect_sha256,
            "sha256_match": None if not expect_sha256 else digest == expect_sha256,
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
        if expect_sha256 and digest != expect_sha256:
            _warn(f"  SHA-256 MISMATCH: {dest}\n"
                  f"    expected {expect_sha256}\n"
                  f"    got      {digest}\n"
                  f"    from     [{source}] {attempt_url}")
        return info

    raise SystemExit(f"all fetch attempts failed for {url}: {last_err}")


def fetch_text(url: str, dest: str, *, overwrite=False, verbose=False, archive=False):
    """Fetch an HTML page (table of contents). Same fallback policy, no PDF checks."""
    return fetch(url, dest, archive=archive, min_bytes=200, mimetype=None,
                 overwrite=overwrite, verbose=verbose)


# ---------------------------------------------------------------- manifest

def update_manifest(manifest_path: str, key: str, record: dict):
    """Add one provenance record to build/manifest.json, keeping the rest.

    The manifest is the evidence that the corpus was built from the bytes
    ``books.py`` pins, and each book writes to it separately, so the two ways
    of losing it both have to be closed off.  An unreadable manifest raises
    rather than starting a fresh one: overwriting it would erase the other
    volumes' provenance to recover from a fault the caller has not seen yet.
    And the new copy is written beside the old one and renamed over it, so an
    interrupted run leaves the previous manifest intact instead of a truncation.
    """
    os.makedirs(os.path.dirname(os.path.abspath(manifest_path)), exist_ok=True)
    data = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            try:
                data = json.load(fh)
            except json.JSONDecodeError as e:
                raise SystemExit(
                    f"{manifest_path} is not readable JSON ({e}); refusing to "
                    f"overwrite it and lose the provenance of the other books. "
                    f"Inspect or move it, then re-run.")
    data[key] = record
    tmp = manifest_path + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, manifest_path)
    return data
