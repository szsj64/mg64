# -*- coding: utf-8 -*-

import argparse
import collections
import re
import fitz


HEADER_Y_THRESHOLD = 192
FOOTNOTE_PATTERN = re.compile(r'^\*\s')
TITLE_TEXTS = {"SPISAK UČESNIKA U NOR", "J. Romano"}
PAGE_NUMBER_PATTERN = re.compile(r'^\d{1,3}$')


def get_column_lines(page):
    """Extract text lines organized by column.
    Uses PyMuPDF's text blocks to detect column boundaries, then returns
    a list of columns, where each column is a sorted list of
    (y, x0, is_bold, text) tuples."""
    blocks = page.get_text("dict")["blocks"]

    # First, find the content blocks (skip small header blocks)
    content_blocks = []
    for block in blocks:
        if "lines" not in block:
            continue
        bbox = block["bbox"]
        # Skip blocks entirely in header area
        if bbox[3] < HEADER_Y_THRESHOLD:
            continue
        # Count meaningful lines
        n_lines = 0
        for line in block["lines"]:
            for span in line["spans"]:
                if span["text"].strip() and span["bbox"][1] >= HEADER_Y_THRESHOLD:
                    n_lines += 1
                    break
        if n_lines >= 3:
            content_blocks.append((bbox, block))

    if not content_blocks:
        return []

    # Cluster blocks into columns by their x-center
    content_blocks.sort(key=lambda b: b[0][0])  # sort by x0
    column_groups = []
    for bbox, block in content_blocks:
        x_center = (bbox[0] + bbox[2]) / 2
        placed = False
        for group in column_groups:
            group_center = sum(((b[0] + b[2]) / 2) for b, _ in group) / len(group)
            if abs(x_center - group_center) < 80:
                group.append((bbox, block))
                placed = True
                break
        if not placed:
            column_groups.append([(bbox, block)])

    # Sort column groups left-to-right
    column_groups.sort(key=lambda g: min(b[0] for b, _ in g))

    # Extract lines from each column
    columns = []
    for group in column_groups:
        col_lines = []
        for bbox, block in group:
            for line in block["lines"]:
                spans = line["spans"]
                if not spans:
                    continue
                parts = []
                first_x0 = None
                first_bold = False
                for span in spans:
                    text = span["text"]
                    if not text.strip():
                        continue
                    if first_x0 is None:
                        first_x0 = span["bbox"][0]
                        first_bold = bool(span["flags"] & (1 << 4))
                    parts.append(text)
                if not parts or first_x0 is None:
                    continue
                y = spans[0]["bbox"][1]
                full_text = " ".join(parts)
                full_text = re.sub(r'\s+', ' ', full_text).strip()
                # Filter noise
                if is_header_or_noise(y, full_text):
                    continue
                col_lines.append((y, first_x0, first_bold, full_text))

        col_lines.sort(key=lambda t: t[0])
        if col_lines:
            columns.append(col_lines)

    return columns


def is_header_or_noise(y, text):
    """Check if a line is a page header, page number, title, or footnote."""
    if y < HEADER_Y_THRESHOLD:
        return True
    stripped = text.strip()
    if stripped in TITLE_TEXTS:
        return True
    if PAGE_NUMBER_PATTERN.match(stripped):
        return True
    if FOOTNOTE_PATTERN.match(stripped):
        return True
    return False


def detect_indent_levels(col_lines, col_x0_min, col_x0_max):
    """For lines within a column, find the name-start x0 and continuation x0.
    Returns (name_x0, cont_x0) or None if can't determine."""
    all_x0 = [x0 for _, x0, _, _ in col_lines]
    if len(all_x0) < 3:
        return None

    rounded = [round(x) for x in all_x0]
    counts = collections.Counter(rounded)
    top = counts.most_common(5)

    # The most common x0 is continuation; the name-start is ~6 pts less
    cont_x = top[0][0]
    name_x_candidates = [(x, c) for x, c in top[1:] if x < cont_x - 2]
    if name_x_candidates:
        name_x = name_x_candidates[0][0]
    else:
        name_x = cont_x - 6  # fallback

    return (name_x, cont_x)


def is_person_start(x0, y, is_bold, text, name_x, cont_x, col_min):
    """Determine if a line starts a new person entry.
    Uses both bold detection and indent detection."""
    rounded_x0 = round(x0)

    # Must be within the column's indented name-start zone
    # (not a random word fragment from the right edge of the other column)
    if rounded_x0 < col_min - 2:
        return False

    # Bold at the name-start indent level is a strong signal
    if is_bold and rounded_x0 <= name_x + 2:
        return True

    # Non-bold but at the name-start indent level (for pages without bold OCR)
    # Additional heuristic: person names typically start with an uppercase letter
    if rounded_x0 <= name_x + 1 and rounded_x0 < cont_x - 2:
        # Check if it looks like a name (starts with uppercase, has comma)
        if text and text[0].isupper():
            return True

    return False


def extract_persons_from_page(page, page_idx):
    """Extract person entries from a single page.
    Returns list of text strings, one per person."""
    columns = get_column_lines(page)
    if not columns:
        return []

    persons = []

    for col_lines in columns:
        if not col_lines:
            continue

        # Determine column x-range from actual lines
        col_x0_min = min(x0 for _, x0, _, _ in col_lines)

        indent = detect_indent_levels(col_lines, col_x0_min, col_x0_min + 200)
        if indent is None:
            combined = " ".join(text for _, _, _, text in col_lines)
            if combined.strip():
                persons.append(combined.strip())
            continue

        name_x, cont_x = indent

        # Group lines into person entries
        current_parts = []
        for y, x0, bold, text in col_lines:
            if is_person_start(x0, y, bold, text, name_x, cont_x, col_x0_min):
                if current_parts:
                    persons.append(" ".join(current_parts))
                current_parts = [text]
            else:
                current_parts.append(text)

        if current_parts:
            persons.append(" ".join(current_parts))

    return persons


def clean_person_text(text):
    """Clean up a person's text entry."""
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    # Remove hyphenation at line breaks (word- continuation -> word continuation)
    # But be careful: some hyphens are part of names (e.g., "Abeles-Špicer")
    # Only de-hyphenate when a hyphen is followed by a space (artifact of line break)
    text = re.sub(r'(\w)- (\w)', r'\1\2', text)
    return text


def looks_like_person_start(text):
    """Check if text looks like the start of a new person entry.
    Person entries start with: Surname [MiddleName] Name, description
    The name part (before the first comma or period) should have at least
    two words, all alphabetic. This distinguishes names from continuation
    fragments that happen to start with a capitalized word."""
    if not text:
        return False
    if not text[0].isupper():
        return False

    # Extract the "name part" - everything before the first comma or period
    name_part = re.split(r'[,.]', text)[0].strip()
    words = name_part.split()

    # Person names have at least 2 words (surname + given name)
    if len(words) < 2:
        return False

    # First word (surname) must be alphabetic (with hyphens/accents allowed)
    first_word = words[0]
    if any(c.isdigit() for c in first_word):
        return False

    # Known non-name starting words that could appear at page boundaries
    NON_NAME_STARTS = {
        'Po', 'Početkom', 'Poginuo', 'Prema', 'Pred', 'Pre',
        'Od', 'Na', 'U', 'Iz', 'Za', 'Do', 'Kao',
        'NOV', 'NOP', 'NOO', 'NOR',
        'Godine', 'Radio', 'Radila', 'Borac', 'Bio', 'Bila',
        'Split', 'Italijana', 'Mađarski',
        'Bolničarka', 'Referent',
        'Stara', 'Star', 'Stari',
        'Posle', 'Nakon', 'Krajem', 'Tokom', 'Prilikom',
        'Septembra', 'Oktobra', 'Novembra', 'Decembra',
        'Januara', 'Februara', 'Marta', 'Aprila', 'Maja', 'Juna',
        'Jula', 'Avgusta',
    }
    if first_word in NON_NAME_STARTS:
        return False

    return True


def merge_cross_page_entries(persons):
    """Merge entries that were split across page boundaries.
    A fragment is a continuation if it doesn't look like a proper person
    entry start (name, surname). Also handles hyphenated word breaks."""
    if not persons:
        return persons

    merged = [persons[0]]
    for entry in persons[1:]:
        if not entry:
            continue
        prev = merged[-1]
        is_continuation = not looks_like_person_start(entry)
        if not is_continuation and prev.endswith('-'):
            is_continuation = True

        if is_continuation:
            if prev.endswith('-'):
                merged[-1] = prev[:-1] + entry
            else:
                merged[-1] = prev + " " + entry
        else:
            merged.append(entry)

    return merged


def extract_all_persons(pdf_path, verbose=False):
    """Extract all person entries from the PDF."""
    doc = fitz.open(pdf_path)
    num_pages = len(doc)
    all_persons = []

    page_iter = range(num_pages)
    if verbose:
        # tqdm is optional everywhere else in this package, and it has to be
        # optional here too: pipeline.sh runs this stage with -v, so an
        # unguarded import made a progress bar a hard dependency of the whole
        # acquisition -- and a progress bar is the one thing that should never
        # be able to stop a run.
        try:
            from tqdm import tqdm
        except ImportError:
            pass
        else:
            page_iter = tqdm(page_iter, desc="Extracting pages", unit="page")

    for pg_idx in page_iter:
        persons = extract_persons_from_page(doc[pg_idx], pg_idx)
        for p in persons:
            cleaned = clean_person_text(p)
            if cleaned:
                all_persons.append(cleaned)

    doc.close()

    all_persons = merge_cross_page_entries(all_persons)

    if verbose:
        print(f"  Total: {len(all_persons)} persons extracted from {num_pages} pages.")

    return all_persons


def main():
    parser = argparse.ArgumentParser(
        description="Extract person entries from the J. Romano PDF (SPISAK UČESNIKA U NOR).")
    parser.add_argument("-i", "--input", dest="input_path", default="jr.pdf",
                        help="Input PDF file path (default: jr.pdf)")
    parser.add_argument("-o", "--output", dest="output_path", default="jr_persons.txt",
                        help="Output text file path (default: jr_persons.txt)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose output")
    args = parser.parse_args()

    if args.verbose:
        print(f"Extracting persons from {args.input_path}...")

    persons = extract_all_persons(args.input_path, verbose=args.verbose)

    with open(args.output_path, "w", encoding="utf-8") as f:
        for person in persons:
            f.write(person + "\n")

    if args.verbose:
        print(f"Wrote {len(persons)} person entries to {args.output_path}")


if __name__ == "__main__":
    main()
