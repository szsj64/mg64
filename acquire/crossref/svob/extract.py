# -*- coding: utf-8 -*-

import argparse
import json
import re
from collections import Counter, defaultdict

import fitz
from openpyxl import Workbook
from openpyxl.styles import Font

# Community detection
PATTERN_PREFIX = "Židovska općina"
TABLE_HEADER_PATTERN = "Prezime i ime"
TABLE_LAST_HEADER = "Sudbina"
FONT_SIZE_PATTERN = 16
RUNNING_HEADER_MAX_FONT_SIZE = 10

# Page layout thresholds (in PDF points)
RUNNING_HEADER_Y_MAX = 55
DATA_Y_MAX = 640

# Table parsing tolerances
COLUMN_MERGE_TOLERANCE = 5
HEADER_Y_TOLERANCE = 10
ROW_GAP_THRESHOLD = 8
WIDE_SPAN_THRESHOLD = 150
MULTICOL_X_THRESHOLD = 200

# Name parsing — maiden name indicators: rođ. / rođ / rođena / rođen
RODJ_SPLIT = re.compile(r'\s+rođ(?:ena|en)?\.?\s+')
RODJ_START = re.compile(r'^rođ(?:ena|en)?\.?\s*')
RODJ_TRAIL = re.compile(r',?\s+rođ(?:ena|en)?\.?\s*$')

# Name parsing — title patterns (ordered: longest first to match "mr. ph." before "mr")
# (?!\w) prevents matching "dr" inside "Drajsinger" or "ing" inside "Ingrid"
TITLE_RE = re.compile(
    r'\b(?:mr\.?\s*ph\.?|dipl\.?\s*ing\.?|dr\.?\s*ing\.?|dr\.?|ing\.?|prof\.?)(?!\w)',
    re.IGNORECASE)
TITLE_TOKEN_RE = re.compile(r'^(dr|ing|mr|ph|dipl|prof)\.?$', re.IGNORECASE)

# Name parsing — parenthesized content
PAREN_RE = re.compile(r'\(([^)]*)\)')

# Name parsing — special descriptor words (not names)
SPECIAL_WORDS = frozenset({
    'ud.', 'ud', 'supruga', 'stariji', 'starija', 'mlađi', 'mlađa',
    'dijete', 'dete', 'kćer', 'sestra', 'majka', 'unuka', 'unuk',
    'djevojčica', 'ili', 'vidi', 'mama', 'r.', 'r', '?',
})

# Minimum frequency for a word to be considered a known firstname
FIRSTNAME_MIN_FREQ = 2

# Excel output
EXCEL_MAX_SHEET_NAME = 31
EXCEL_MAX_COL_WIDTH = 40
EXCEL_AUTOWIDTH_SAMPLE = 100

STANDARD_HEADERS = [
    "Prezime i ime", "Prezime", "Alternativno prezime", "Ime",
    "Alternativno ime", "Titula", "Djevojačko prezime",
    "Ime oca", "Mjesto rođenja", "Godina rođenja",
    "Mjesto stradanja", "Godina stradanja", "Sudbina",
]


# ---------------------------------------------------------------------------
# PDF extraction helpers
# ---------------------------------------------------------------------------

def get_page_spans(page):
    spans = []
    for block in page.get_text("dict")["blocks"]:
        if block["type"] == 0:
            for line in block["lines"]:
                spans.extend(line["spans"])
    return spans


def get_running_header(spans):
    """Get community name from the running page header (small font, top of page)."""
    for s in spans:
        if (s["bbox"][1] < RUNNING_HEADER_Y_MAX
                and PATTERN_PREFIX in s["text"]
                and s["size"] <= RUNNING_HEADER_MAX_FONT_SIZE):
            return s["text"].strip()
    return None


def parse_header(spans):
    """Parse table header spans into column definitions.
    Returns (columns, header_y_max) where columns is [(name, x0), ...].
    """
    header_start_y = None
    for s in spans:
        if TABLE_HEADER_PATTERN in s["text"].strip():
            header_start_y = s["bbox"][1]
            break
    if header_start_y is None:
        return None, None

    sudbina_y1 = None
    for s in spans:
        if (TABLE_LAST_HEADER in s["text"].strip()
                and s["bbox"][1] >= header_start_y - 2):
            sudbina_y1 = s["bbox"][3]
            break
    if sudbina_y1 is None:
        return None, None

    header_spans = [
        s for s in spans
        if header_start_y - HEADER_Y_TOLERANCE <= s["bbox"][1] <= sudbina_y1 + 2
        and s["text"].strip()
    ]
    header_y_max = max(s["bbox"][3] for s in header_spans)

    columns = []
    for s in sorted(header_spans, key=lambda s: (s["bbox"][0], s["bbox"][1])):
        text = s["text"].strip()
        x0 = s["bbox"][0]
        merged = False
        for col in columns:
            if abs(col["x0"] - x0) < COLUMN_MERGE_TOLERANCE:
                col["texts"].append(text)
                merged = True
                break
        if not merged:
            columns.append({"x0": x0, "texts": [text]})

    return [(" ".join(c["texts"]), c["x0"]) for c in columns], header_y_max


def assign_column(x0, col_x0s):
    return min(range(len(col_x0s)), key=lambda i: abs(x0 - col_x0s[i]))


def parse_rows(data_spans, col_x0s):
    """Group data spans into table rows by y-gap, assign spans to columns."""
    filtered = [s for s in data_spans if s["text"].strip()]
    if not filtered:
        return []

    sorted_spans = sorted(filtered, key=lambda s: s["bbox"][1])

    row_groups = [[sorted_spans[0]]]
    for s in sorted_spans[1:]:
        if s["bbox"][1] - row_groups[-1][-1]["bbox"][1] > ROW_GAP_THRESHOLD:
            row_groups.append([s])
        else:
            row_groups[-1].append(s)

    num_cols = len(col_x0s)
    rows = []
    for group in row_groups:
        cells = [""] * num_cols
        for s in sorted(group, key=lambda s: (s["bbox"][0], s["bbox"][1])):
            col = assign_column(s["bbox"][0], col_x0s)
            text = s["text"].strip()
            if text:
                if cells[col]:
                    cells[col] += " " + text
                else:
                    cells[col] = text
        rows.append(cells)
    return rows


# ---------------------------------------------------------------------------
# Per-page column re-anchoring
# ---------------------------------------------------------------------------
#
# A community's table header is printed once, on its first page, and the
# continuation pages are read with that page's column positions.  That holds
# for every community but one: from printed page 358 on (PDF index 359, to the
# end of the book), the Zagreb table is set in a wider layout -- father's name
# +9 pt, birth year +19, death year +9 -- and its birth years fall nearer the
# header's death-place column than its birth-year column.  Read with the
# header's columns, 6,565 of the 18,126 records (every Zagreb record on those
# pages) come out with the birth year glued to the front of the death place
# ("1888 Jankomir") and no birth year, and a survivor's death place reads
# "1898" (as in "Pavao Low ... 1910 Jasenovac").
#
# The fix measures, on every page, where the page's own years and fates sit,
# compares that with the same measurement on the header page, and moves the
# columns accordingly.  Only the columns are moved, never a span, and a page
# whose anchors agree with the header page is read exactly as before.

YEAR_RE = re.compile(r"\d{4}\??")
FATE_WORDS = frozenset({"žrtva", "preživjeli", "nepoznato"})
#: A page's anchors must be this far from the header page's to count as moved.
ANCHOR_SHIFT_MIN = 4
#: ... and each anchor must be seen at least this often on the page.
ANCHOR_MIN_COUNT = 5


def page_anchors(spans, col_x0s):
    """The x of the birth-year, death-year and fate text on one page.

    Each is the most frequent left edge of that kind of span, looked for
    around its own header column (a year is either a birth or a death year, so
    the two are split at the midpoint of their header columns).  Returns None
    for an anchor seen fewer than ANCHOR_MIN_COUNT times."""
    if len(col_x0s) != 7:
        return None
    split = (col_x0s[3] + col_x0s[5]) / 2
    by, dy, fa = Counter(), Counter(), Counter()
    for s in spans:
        t = s["text"].strip()
        x = round(s["bbox"][0])
        if YEAR_RE.fullmatch(t):
            (by if x < split else dy)[x] += 1
        elif t in FATE_WORDS:
            fa[x] += 1
    out = []
    for c in (by, dy, fa):
        if not c or c.most_common(1)[0][1] < ANCHOR_MIN_COUNT:
            out.append(None)
        else:
            out.append(c.most_common(1)[0][0])
    return out


def reanchor(col_x0s, ref, page):
    """Move the header's columns by the shift between two sets of anchors.

    ``ref`` and ``page`` are (birth year, death year, fate) x positions on the
    header page and on this page.  The name column never moves; a column
    between two anchors moves by the linear interpolation of their shifts.
    Returns None when an anchor is missing -- the caller then keeps the
    previous page's columns, since a table's layout changes at a page break
    and a sparse final page cannot be measured -- and the header's columns
    unchanged when no anchor moved by ANCHOR_SHIFT_MIN."""
    if ref is None or page is None or None in ref or None in page:
        return None
    shifts = [p - r for p, r in zip(page, ref)]
    if max(abs(d) for d in shifts) < ANCHOR_SHIFT_MIN:
        return col_x0s
    # anchor points: (header x, shift); the name column is pinned
    pts = [(col_x0s[0], 0.0), (col_x0s[3], shifts[0]),
           (col_x0s[5], shifts[1]), (col_x0s[6], shifts[2])]
    out = []
    for x in col_x0s:
        for (xa, da), (xb, db) in zip(pts, pts[1:]):
            if xa <= x <= xb:
                d = da + (db - da) * (x - xa) / (xb - xa) if xb != xa else da
                break
        else:
            d = pts[-1][1] if x > pts[-1][0] else 0.0
        out.append(x + d)
    return out


def is_table_page(data_spans):
    """Check if data spans look like table data (multi-column, no wide text)."""
    if not data_spans:
        return False
    has_wide = any(s["bbox"][2] - s["bbox"][0] > WIDE_SPAN_THRESHOLD for s in data_spans)
    has_multicol = max(s["bbox"][0] for s in data_spans) > MULTICOL_X_THRESHOLD
    return has_multicol and not has_wide


# ---------------------------------------------------------------------------
# Name parsing — lookup-based, built from extracted data
# ---------------------------------------------------------------------------

def build_name_lookups(all_raw_names):
    """Build firstname set, surname set, and confirmed surname pairs.

    Returns (firstname_set, surname_set, firstname_freq, confirmed_pairs) where:
      - firstname_set: words confirmed as first names (appear as word2
        in simple 2-word entries at least FIRSTNAME_MIN_FREQ times)
      - surname_set: all words that appear as word1 (position of surname)
      - firstname_freq: Counter of word2 frequencies from 2-word entries
      - confirmed_pairs: (word1, word2) tuples confirmed as
        (surname, alt_surname) pairs (same pair maps to 2+ different word3)
    """
    names = [n.strip() for n in all_raw_names if n.strip()]

    # Build firstname frequency from clean 2-word entries
    fc = Counter()
    surname_set = set()
    for n in names:
        words = n.split()
        if not words:
            continue
        surname_set.add(words[0].rstrip(',').rstrip('?'))
        if len(words) == 2 and not RODJ_SPLIT.search(n) and not RODJ_START.match(n):
            if not any(TITLE_TOKEN_RE.match(w) for w in words):
                fc[words[1].rstrip(',').rstrip('?')] += 1

    firstname_set = frozenset(k for k, v in fc.items() if v >= FIRSTNAME_MIN_FREQ)
    surname_set = frozenset(surname_set)

    # Build confirmed surname pairs from clean 3-word entries
    w12_to_w3 = defaultdict(set)
    for n in names:
        words = n.split()
        if len(words) != 3:
            continue
        if RODJ_SPLIT.search(n) or RODJ_START.match(n):
            continue
        if ',' in n or '(' in n or '-' in n:
            continue
        if any(TITLE_TOKEN_RE.match(w) for w in words):
            continue
        if any(w.lower().rstrip('.,') in SPECIAL_WORDS for w in words):
            continue
        w1, w2, w3 = (w.rstrip(',').rstrip('?') for w in words)
        w12_to_w3[(w1, w2)].add(w3)

    confirmed_pairs = frozenset(
        (w1, w2) for (w1, w2), w3s in w12_to_w3.items() if len(w3s) >= 2
    )

    return firstname_set, surname_set, fc, confirmed_pairs


def _clean(w):
    """Strip trailing punctuation from a name word."""
    return w.rstrip(',').rstrip('?').lstrip('?').rstrip('.')


def _extract_titles(text):
    """Remove title tokens from text. Returns (cleaned_text, title_string)."""
    titles = []

    def _repl(m):
        titles.append(m.group(0).strip())
        return ' '

    cleaned = TITLE_RE.sub(_repl, text)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    # Clean artifacts left by title removal: ", ," -> "," and ", ?" -> ","
    cleaned = re.sub(r',\s*,', ',', cleaned)
    cleaned = re.sub(r',\s*\?(?=\s|,|$)', ',', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    if not titles:
        return cleaned, ''
    title = ' '.join(titles).lower()
    title = re.sub(r'\s+', ' ', title)
    # Normalize common forms
    for src, dst in [('mr ph', 'mr. ph.'), ('dipl ing', 'dipl. ing.'),
                     ('dr.ing', 'dr. ing.'), ('dr ing', 'dr. ing.')]:
        title = title.replace(src, dst)
    if title in ('dr', 'ing', 'prof'):
        title += '.'
    # Clean up double periods
    title = title.replace('..', '.')
    return cleaned, title


def _extract_parens(text):
    """Extract parenthesized content. Returns (cleaned_text, paren_content)."""
    parens = PAREN_RE.findall(text)
    if not parens:
        return text, ''
    cleaned = PAREN_RE.sub(' ', text)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    # Filter out small gender suffixes (-a, -o) and descriptor content
    useful = []
    for p in parens:
        p = p.strip()
        if not p:
            continue
        if re.fullmatch(r'-[a-z]', p):
            continue
        # Skip descriptor words in parens (e.g., "(majka Josipa)", "(kćer)")
        if any(p.lower().startswith(d) for d in ('majka', 'kćer', 'sestra', 'supruga')):
            continue
        useful.append(p)
    content = ' '.join(useful)
    return cleaned, content


def _extract_maiden(text):
    """Extract maiden name from text. Returns (cleaned_text, maiden_name)."""
    m = RODJ_START.match(text)
    if m:
        return '', text[m.end():].strip().rstrip(',')
    parts = RODJ_SPLIT.split(text, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip().rstrip(',')
    cleaned = RODJ_TRAIL.sub('', text).strip()
    if cleaned != text.strip():
        return cleaned, ''
    return text, ''


def _is_special(w):
    return w.lower().rstrip('.,') in SPECIAL_WORDS


def parse_name(raw, firstname_set, surname_set, firstname_freq, confirmed_pairs):
    """Parse raw 'Prezime i ime' into a dict with keys:
    surname, alt_surname, firstname, alt_firstname, title, maiden.
    """
    r = {'surname': '', 'alt_surname': '', 'firstname': '',
         'alt_firstname': '', 'title': '', 'maiden': ''}

    if not raw or not raw.strip():
        return r

    text = raw.strip()

    # 1. Extract titles
    text, r['title'] = _extract_titles(text)

    # 2. Extract parenthesized content (defer classification)
    text, paren_content = _extract_parens(text)

    # 3. Extract maiden name
    text, r['maiden'] = _extract_maiden(text)

    if not text.strip():
        # Only paren content — treat as alt_surname
        if paren_content:
            r['alt_surname'] = paren_content
        return r

    # 4. Handle commas — usually separate alt firstname or alt surname variants
    if ',' in text:
        r = _parse_with_comma(text, r, firstname_set, surname_set, confirmed_pairs)
    else:
        # 5. Standard multi-word parsing
        r = _parse_words(text.split(), r, firstname_set, surname_set, confirmed_pairs)

    # 6. Classify parenthesized content as alt_surname or alt_firstname
    if paren_content:
        pc = _clean(paren_content)
        fn_freq = firstname_freq.get(pc, 0)
        is_likely_fn = (fn_freq >= 5 or
                        (pc in firstname_set and pc not in surname_set) or
                        (r['firstname'] and pc not in surname_set))
        if r['firstname'] and is_likely_fn:
            if not r['alt_firstname']:
                r['alt_firstname'] = pc
            else:
                r['alt_firstname'] += ' ' + pc
        else:
            if not r['alt_surname']:
                r['alt_surname'] = paren_content
            else:
                r['alt_surname'] += ' ' + paren_content

    return r


def _parse_with_comma(text, r, firstname_set, surname_set, confirmed_pairs):
    """Handle comma-containing names."""
    parts = text.split(',', 1)
    before = parts[0].strip()
    after = parts[1].strip() if len(parts) > 1 else ''

    before_words = before.split()
    after_words = after.split() if after else []

    if len(before_words) >= 2 and after_words:
        # "Surname [AltSurname] Firstname, AltFirstname [rest]"
        # Parse the before part normally, then handle after
        sub = _parse_words(before_words, dict(r), firstname_set, surname_set, confirmed_pairs)

        if len(after_words) == 1:
            sub['alt_firstname'] = _clean(after_words[0])
        else:
            # After comma has multiple words — could be "AltFirstname Surname..."
            # Most common: first word is alt_firstname
            sub['alt_firstname'] = _clean(after_words[0])
            # Remaining after-comma words: often descriptors or additional alt info
            # (e.g., "Supruga Lea" in "Grünfeld Elisabeth Bežika, Supruga Lea")
        return sub

    if len(before_words) == 1 and after_words:
        # "Surname, AltSurname Firstname" or "Surname, Firstname" or "Surname, AltSurname"
        r['surname'] = _clean(before_words[0])
        has_title = bool(r['title'])
        if len(after_words) == 1:
            w = _clean(after_words[0])
            if w in firstname_set or has_title:
                # Known firstname, or title was present (e.g., "Kajon, dr. Ezra")
                r['firstname'] = w
            elif w in surname_set:
                if not r['alt_surname']:
                    r['alt_surname'] = w
            else:
                r['firstname'] = w
        else:
            w1 = _clean(after_words[0])
            w2 = _clean(after_words[1]) if len(after_words) >= 2 else ''
            # If w1 is both firstname and surname, and w2 is a clear firstname,
            # prefer treating w1 as alt_surname
            w1_is_fn = w1 in firstname_set
            w1_is_sn = w1 in surname_set
            w2_is_fn = w2 in firstname_set if w2 else False
            if w1_is_fn and not w1_is_sn:
                r['firstname'] = w1
                if w2:
                    r['alt_firstname'] = w2
            elif w1_is_sn and w2_is_fn:
                if not r['alt_surname']:
                    r['alt_surname'] = w1
                r['firstname'] = w2
                if len(after_words) >= 3:
                    r['alt_firstname'] = _clean(after_words[2])
            elif w1_is_fn:
                r['firstname'] = w1
                if w2:
                    r['alt_firstname'] = w2
            elif has_title and not w1_is_sn:
                r['firstname'] = w1
                if w2:
                    r['alt_firstname'] = w2
            else:
                if not r['alt_surname']:
                    r['alt_surname'] = w1
                if w2:
                    r['firstname'] = w2
                if len(after_words) >= 3:
                    r['alt_firstname'] = _clean(after_words[2])
        return r

    if not before_words and after_words:
        # Starts with comma (unusual) — just parse after
        return _parse_words(after_words, r, firstname_set, surname_set, confirmed_pairs)

    # Fallback: rejoin and parse as words
    return _parse_words(text.replace(',', ' ').split(), r, firstname_set, surname_set, confirmed_pairs)


def _parse_words(words, r, firstname_set, surname_set, confirmed_pairs):
    """Parse a list of name words (no commas, no rođ, no parens, no titles)."""
    # Filter out special descriptor words
    clean_words = [w for w in words if not _is_special(w)]

    if not clean_words:
        return r

    # word[0] is always the surname
    r['surname'] = _clean(clean_words[0])

    if len(clean_words) == 1:
        return r

    if len(clean_words) == 2:
        r['firstname'] = _clean(clean_words[1])
        return r

    # 3+ words remaining: classify word[1] and word[2]
    w0 = _clean(clean_words[0])
    w1 = _clean(clean_words[1])
    w2 = _clean(clean_words[2])

    w1_is_fn = w1 in firstname_set
    w1_is_pair = (w0, w1) in confirmed_pairs
    w2_is_fn = w2 in firstname_set

    if w1_is_pair:
        # Confirmed: w1 is alt_surname
        if not r['alt_surname']:
            r['alt_surname'] = w1
        r['firstname'] = w2
        if len(clean_words) >= 4:
            r['alt_firstname'] = _clean(clean_words[3])
    elif w1_is_fn:
        # w1 is firstname
        r['firstname'] = w1
        if w2_is_fn:
            # Both are firstnames — w2 is alt_firstname
            r['alt_firstname'] = w2
        else:
            # w2 is not a known firstname — likely alt_surname
            if not r['alt_surname']:
                r['alt_surname'] = w2
        if len(clean_words) >= 4:
            extra = _clean(clean_words[3])
            if not r['alt_firstname']:
                r['alt_firstname'] = extra
    elif w2_is_fn:
        # w1 is not firstname but w2 is — w1 is alt_surname
        if not r['alt_surname']:
            r['alt_surname'] = w1
        r['firstname'] = w2
        if len(clean_words) >= 4:
            r['alt_firstname'] = _clean(clean_words[3])
    else:
        # Neither known: default to w1=alt_surname, w2=firstname
        if not r['alt_surname']:
            r['alt_surname'] = w1
        r['firstname'] = w2
        if len(clean_words) >= 4:
            r['alt_firstname'] = _clean(clean_words[3])

    return r


def split_name_column(rows, firstname_set, surname_set, firstname_freq, confirmed_pairs):
    """Expand each row: replace column 0 (Prezime i ime) with parsed columns.

    Output columns: [original, surname, alt_surname, firstname, alt_firstname,
                     title, maiden] + remaining data columns (col 1..N).
    """
    result = []
    for row in rows:
        raw = row[0] if row else ""
        p = parse_name(raw, firstname_set, surname_set, firstname_freq, confirmed_pairs)
        result.append([
            raw,
            p['surname'], p['alt_surname'], p['firstname'],
            p['alt_firstname'], p['title'], p['maiden'],
        ] + row[1:])
    return result


# ---------------------------------------------------------------------------
# Excel output
# ---------------------------------------------------------------------------

def write_workbook(communities, output_path):
    """Write all communities to an Excel workbook, one worksheet per community."""
    wb = Workbook()
    wb.remove(wb.active)
    bold = Font(bold=True)
    num_headers = len(STANDARD_HEADERS)

    for community_name, rows in communities:
        sheet_name = community_name.replace(PATTERN_PREFIX + " ", "").strip()
        if len(sheet_name) > EXCEL_MAX_SHEET_NAME:
            sheet_name = sheet_name[:EXCEL_MAX_SHEET_NAME]
        ws = wb.create_sheet(title=sheet_name)

        for col_idx, header in enumerate(STANDARD_HEADERS, start=1):
            ws.cell(row=1, column=col_idx, value=header).font = bold

        for row_idx, row_data in enumerate(rows, start=2):
            for col_idx in range(min(len(row_data), num_headers)):
                if row_data[col_idx]:
                    ws.cell(row=row_idx, column=col_idx + 1, value=row_data[col_idx])

        ws.freeze_panes = "A2"

        # Auto-width from data directly (sample first N rows)
        sample_end = min(len(rows), EXCEL_AUTOWIDTH_SAMPLE)
        for col_idx in range(num_headers):
            max_len = len(STANDARD_HEADERS[col_idx])
            for row_data in rows[:sample_end]:
                if col_idx < len(row_data) and row_data[col_idx]:
                    max_len = max(max_len, len(row_data[col_idx]))
            col_letter = ws.cell(row=1, column=col_idx + 1).column_letter
            ws.column_dimensions[col_letter].width = min(max_len + 2, EXCEL_MAX_COL_WIDTH)

    wb.save(output_path)


def write_json(communities, output_path):
    """Write all communities to a JSON file as a list of record objects."""
    records = []
    num_headers = len(STANDARD_HEADERS)
    for community_name, rows in communities:
        for row in rows:
            record = {"community": community_name}
            for col_idx, header in enumerate(STANDARD_HEADERS):
                record[header] = row[col_idx] if col_idx < len(row) else ""
            records.append(record)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# Main extraction pipeline
# ---------------------------------------------------------------------------

def extract(input_path, output_path, json_path=None, verbose=False):
    if verbose:
        print(f"Extracting from {input_path} to {output_path}...")

    # --- Pass 1: extract raw rows from PDF ---
    raw_communities = []
    with fitz.open(input_path) as doc:
        current_community = None
        columns = None
        col_x0s = None
        header_y_max = None
        ref_anchors = None
        last_cols = None
        all_rows = []

        def flush():
            nonlocal current_community, columns, col_x0s, all_rows
            if current_community and columns and all_rows:
                raw_communities.append((current_community, list(all_rows)))
            current_community = None
            columns = None
            col_x0s = None
            all_rows = []

        for page_number in range(len(doc)):
            page = doc.load_page(page_number)
            spans = get_page_spans(page)

            header_result = parse_header(spans)
            if header_result[0] is not None:
                flush()
                current_community = get_running_header(spans)
                columns, header_y_max = header_result
                col_x0s = [c[1] for c in columns]
                all_rows = []
                data_spans = [
                    s for s in spans
                    if header_y_max < s["bbox"][1] < DATA_Y_MAX
                ]
                ref_anchors = page_anchors(data_spans, col_x0s)
                last_cols = col_x0s
                all_rows.extend(parse_rows(data_spans, col_x0s))
                continue

            if columns is not None:
                data_spans = [
                    s for s in spans
                    if RUNNING_HEADER_Y_MAX < s["bbox"][1] < DATA_Y_MAX
                ]
                if is_table_page(data_spans):
                    page_cols = reanchor(col_x0s, ref_anchors,
                                         page_anchors(data_spans, col_x0s))
                    if page_cols is None:
                        page_cols = last_cols
                    last_cols = page_cols
                    if verbose and page_cols is not col_x0s:
                        print(f"  page {page_number}: columns re-anchored "
                              f"{[round(x) for x in col_x0s]} -> "
                              f"{[round(x) for x in page_cols]}")
                    all_rows.extend(parse_rows(data_spans, page_cols))
                else:
                    flush()

        flush()

    # --- Build name lookups from all extracted names ---
    all_raw_names = []
    for _, rows in raw_communities:
        for row in rows:
            if row:
                all_raw_names.append(row[0])

    firstname_set, surname_set, firstname_freq, confirmed_pairs = build_name_lookups(all_raw_names)
    if verbose:
        print(f"Name lookups: {len(firstname_set)} firstnames, "
              f"{len(surname_set)} surnames, "
              f"{len(confirmed_pairs)} confirmed surname pairs")

    # --- Pass 2: parse names and build final output ---
    communities = []
    total_rows = 0
    for community_name, rows in raw_communities:
        expanded = split_name_column(rows, firstname_set, surname_set, firstname_freq, confirmed_pairs)
        communities.append((community_name, expanded))
        total_rows += len(expanded)
        if verbose:
            print(f"  {community_name}: {len(expanded)} rows")

    if verbose:
        print(f"Total: {len(communities)} communities, {total_rows} rows")

    write_workbook(communities, output_path)
    print(f"Saved {len(communities)} worksheets ({total_rows} rows) to {output_path}")

    if json_path:
        write_json(communities, json_path)
        if verbose:
            print(f"Saved {total_rows} records to {json_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Extract victim tables from CENDO PDF into an Excel workbook.")
    parser.add_argument("-i", "--input", dest="input_path", required=True,
                        help="Input PDF file path")
    parser.add_argument("-o", "--output", dest="output_path", required=True,
                        help="Output Excel file path")
    parser.add_argument("-j", "--json", dest="json_path", default=None,
                        help="Optional output JSON file path")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Print per-community progress")
    args = parser.parse_args()
    extract(args.input_path, args.output_path, json_path=args.json_path, verbose=args.verbose)


if __name__ == "__main__":
    main()
