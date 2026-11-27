# -*- coding: utf-8 -*-
"""The corpus and the linkage as a relational database, for querying.

    python3 -m export.postgres -o pgload -v
    psql -d jasenovac -f pgload/schema.sql
    psql -d jasenovac -f pgload/load.sql

The rest of the export layer answers questions this study asked.  A workbook
row is a *case*, chosen by the adjudicator; a report is a count somebody
decided to take.  A historian working on one village, one transport or one
surname is asking questions nobody here anticipated, and the honest way to
support that is not to guess at another twenty reports but to hand over the
corpus in a form that can be queried directly.  Three tables are enough:
``sources``, ``persons``, ``links``.

What this writes, and the one rule that shapes it
-------------------------------------------------
Six files, into a directory of the caller's choosing:

``schema.sql``   the data definition -- tables, keys, indexes, and a comment on
                 every table and on each column whose meaning is not obvious.
``load.sql``     ``\\copy`` commands, one per table, in dependency order.
``*.csv``        the three tables' contents.

**The SQL files contain no data.**  Not one name, not one record, in either of
them: they are declarations and load instructions, and the names live only in
the CSVs beside them, which are produced from a build the reader made
themselves.  That split is deliberate and is the same rule the rest of this
package follows.  A file of ``INSERT INTO persons VALUES ('Baruch', 'David',
...)`` is a redistributable register of named dead people that happens to be
written in SQL; it would travel by email, arrive without provenance, and be
exactly the artifact Section *Responsible use* argues against.
``\\copy`` costs nothing, loads an order of magnitude faster, and keeps the
generated SQL something that can be read, reviewed and quoted in public.

What the tables do not say
--------------------------
A row in ``links`` records that the comparison rule of this study paired two
records.  It does **not** record that the two are the same person, and no
column in it means "correct", "confirmed", or "resolved".  Both directions of
that abstention are written into the schema as ``COMMENT ON`` text, because a
database gets detached from its documentation faster than any other artifact
here: ``\\d+ links`` in a psql session a year from now should still say what
the table is and is not.

Review-zone pairs are loaded alongside the links, with ``zone`` telling them
apart, for the reason :mod:`analysis.pairs` keeps them in the same file: a
probabilistic run leaves a band of pairs it declines to decide, and a table
that dropped them would let the size of the undecided zone be forgotten.

Types, and the one that looks wrong
-----------------------------------
Every field of :data:`linkkit.records.FIELDS` is stored as ``text``, including
the years.  That is not laziness.  The sources print ``9999`` for a year they
do not know, print ranges, and print years with a question mark; casting to
``integer`` would mean deciding what each of those means, at load time, out of
sight, and a value the loader could not cast would become ``NULL`` --- silently
converting *the source printed something we cannot parse* into *the source said
nothing*.  The canonical records carry what the source printed and so does this
table.  A reader who wants arithmetic can cast in the query, where the decision
is visible.

``extra`` is ``jsonb`` because it is the one column whose keys differ by source
-- ``camps_named`` for a Miletić roster line, ``apparatus`` for a lexicon entry
-- and because that is the column somebody querying this will most want to
reach into.  A GIN index is created on it for that reason.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Dict, Iterator, List, Optional, Sequence

from export import manifest
from linkkit import emit
from linkkit.records import FIELDS

#: The three tables, in the order they must be created and loaded.  ``persons``
#: references ``sources`` and ``links`` references both, so the order is a
#: constraint and not a preference.
TABLES = ("sources", "persons", "links")

#: The record fields that get a column of their own.  ``record_id`` and
#: ``source`` are declared separately below because they carry the keys, so
#: they are excluded here rather than special-cased in the loop.
_VALUE_FIELDS = tuple(f for f in FIELDS if f not in ("record_id", "source"))

#: ``COMMENT ON COLUMN`` text for the columns whose meaning a reader could get
#: wrong.  A column not named here is what its name says.
_COLUMN_NOTES = {
    ("persons", "record_id"):
        "Positional within its source and prefixed with it, so it is unique "
        "across the corpus but only meaningful against the build that "
        "produced it.",
    ("persons", "birth_year"):
        "Text, as printed. The sources print 9999 for an unknown year, and "
        "casting here would turn an unparseable value into a stated silence.",
    ("persons", "alt_text"):
        "Variant readings the source itself preserves. The comparison rule "
        "searches this for an alternative name, year or place, as a whole "
        "word.",
    ("persons", "extra"):
        "Source-specific fields the matcher never reads. Keys differ by "
        "source; see the package README.",
    ("links", "zone"):
        "'link' or 'review'. A review-zone pair is one a probabilistic run "
        "scored between the two thresholds and declined to decide; no count "
        "in the paper treats it as a link.",
    ("links", "score"):
        "The Fellegi-Sunter match weight, or NULL for a deterministic pass.",
    ("links", "via_alternative"):
        "Space-separated field names that matched only through a variant "
        "reading one of the two sources preserves.",
    ("links", "relaxed"):
        "True if the pair was formed by the relaxed second pass.",
    ("sources", "role"):
        "'principal' for the two lists whose linkage is the subject of the "
        "study, 'crossref' for the seven a link between them is checked "
        "against.",
}

#: ``COMMENT ON TABLE`` text.  The one on ``links`` is the important one and is
#: the reason this dictionary exists at all: a database outlives the paper it
#: came from, and the abstention has to travel inside it.
_TABLE_NOTES = {
    "sources": "The ten compilations this study reads. Row counts are of the "
               "build the CSVs were written from.",
    "persons": "One row per record, as parsed, with nothing repaired. Two "
               "rows may describe the same person; no row is a person.",
    "links": "One row per pair the comparison rule formed. A row states that "
             "two records carry the same identifying data under the rule. It "
             "does NOT state that they are one person, it does not say which "
             "source is right where they differ, and no column here means "
             "correct, confirmed or resolved. Deciding is work for a "
             "historian with the cited documents in front of them.",
}


def _ddl_columns() -> List[str]:
    """The ``persons`` column list.  See the module docstring on the types."""
    width = max(len(f) for f in FIELDS)
    pad = lambda name: name.ljust(width)
    return ([f"    {pad('record_id')}  text PRIMARY KEY",
             f"    {pad('source')}  text NOT NULL REFERENCES sources (source_id)"]
            + [f"    {pad(f)}  text NOT NULL DEFAULT ''" for f in _VALUE_FIELDS]
            + [f"    {pad('extra')}  jsonb NOT NULL DEFAULT '{{}}'::jsonb"])


def schema_sql() -> str:
    """The whole of ``schema.sql``, as one string.  Contains no data."""
    out = [
        "-- Schema for the Jasenovac record-linkage corpus.",
        "-- Generated by export/postgres.py. Contains declarations only:",
        "-- no name, no record, and nothing that could be redistributed as a",
        "-- register of dead people. The data is loaded by load.sql from the",
        "-- CSV files beside it, which are built locally from local sources.",
        "",
        "BEGIN;",
        "",
        "CREATE TABLE sources (",
        "    source_id  text PRIMARY KEY,",
        "    title      text NOT NULL,",
        "    role       text NOT NULL CHECK (role IN ('principal', 'crossref')),",
        "    records    integer NOT NULL",
        ");",
        "",
        "CREATE TABLE persons (",
        ",\n".join(_ddl_columns()),
        ");",
        "",
        "CREATE TABLE links (",
        "    left_id          text NOT NULL REFERENCES persons (record_id),",
        "    right_id         text NOT NULL REFERENCES persons (record_id),",
        "    left_source      text NOT NULL REFERENCES sources (source_id),",
        "    right_source     text NOT NULL REFERENCES sources (source_id),",
        "    method           text NOT NULL,",
        "    zone             text NOT NULL CHECK (zone IN ('link', 'review')),",
        "    score            double precision,",
        "    via_alternative  text NOT NULL DEFAULT '',",
        "    relaxed          boolean NOT NULL DEFAULT false,",
        "    PRIMARY KEY (left_id, right_id, method)",
        ");",
        "",
        "-- Indexes, for the accesses these three tables exist to support: by",
        "-- source, by name, into extra, and from either end of a link.",
        "CREATE INDEX persons_source_idx ON persons (source);",
        "CREATE INDEX persons_name_idx   ON persons (surname, name);",
        "CREATE INDEX persons_extra_idx  ON persons USING gin (extra);",
        "CREATE INDEX links_left_idx     ON links (left_id);",
        "CREATE INDEX links_right_idx    ON links (right_id);",
        "",
        "-- The abstentions, written where psql's \\d+ will show them. A",
        "-- database outlives the paper it came from.",
    ]
    for table in TABLES:
        out.append(f"COMMENT ON TABLE {table} IS\n"
                   f"    {_quote(_TABLE_NOTES[table])};")
    for (table, column), note in sorted(_COLUMN_NOTES.items()):
        out.append(f"COMMENT ON COLUMN {table}.{column} IS\n"
                   f"    {_quote(note)};")
    out += ["", "COMMIT;", ""]
    return "\n".join(out)


def load_sql() -> str:
    """The whole of ``load.sql``.  Also contains no data.

    ``\\copy`` and not ``COPY``: the first is a psql client command and reads
    the file as the person running it, the second runs inside the server and
    needs superuser or a granted role.  A reader loading their own build into
    their own database should not have to be a database administrator.
    """
    out = [
        "-- Loads the CSVs written beside this file. Run from this directory,",
        "-- after schema.sql. \\copy is a psql command, not SQL: it reads the",
        "-- files as you, so no server-side privileges are needed.",
        "",
        "BEGIN;",
    ]
    out += [f"\\copy {t} FROM '{t}.csv' WITH (FORMAT csv, HEADER true)"
            for t in TABLES]
    out += ["COMMIT;", "",
            "-- Sanity check: these three counts must match the CSVs.",
            "SELECT 'sources' AS t, count(*) FROM sources",
            "UNION ALL SELECT 'persons', count(*) FROM persons",
            "UNION ALL SELECT 'links',   count(*) FROM links;",
            ""]
    return "\n".join(out)


def _quote(text: str) -> str:
    """A SQL string literal.  Only doubling of the single quote is needed."""
    return "'" + text.replace("'", "''") + "'"


def source_rows(corpus, corpus_module) -> List[dict]:
    """One row per source, with the record count of this build."""
    return [{"source_id": name,
             "title": corpus_module.TITLES[name],
             "role": ("principal" if name in corpus_module.PRINCIPAL_SOURCES
                      else "crossref"),
             "records": len(corpus.get(name))}
            for name in corpus_module.ALL_SOURCES]


def person_rows(corpus, corpus_module) -> Iterator[dict]:
    """Every record in the corpus, flattened, with ``extra`` as JSON text."""
    for name in corpus_module.ALL_SOURCES:
        for rec in corpus.get(name):
            row = {f: rec.get(f, "") for f in FIELDS}
            row["extra"] = json.dumps(rec.get("extra") or {},
                                      ensure_ascii=False, sort_keys=True)
            yield row


def link_rows(paths, pairs_module) -> Iterator[dict]:
    """Every pair in the build, links and review-zone alike.

    Read from the pair files rather than recomputed, so that this table and
    every count in the paper are the same linkage: a second matcher run here
    would be a second thing that can disagree.
    """
    for stem in pairs_module.available(paths):
        left_source, right_source = stem.split("__", 1)
        for row in pairs_module.load(paths, left_source, right_source).rows:
            yield {"left_id": row.left_id, "right_id": row.right_id,
                   "left_source": left_source, "right_source": right_source,
                   "method": row.method, "zone": row.zone,
                   "score": "" if row.score is None else row.score,
                   "via_alternative": " ".join(row.via_alternative),
                   "relaxed": "true" if row.relaxed else "false"}


def write(out_dir: str, corpus, corpus_module, paths, pairs_module,
          verbose: bool = False) -> Dict[str, int]:
    """Write all six files.  Returns the row count of each table."""
    emit.ensure_dir(out_dir)
    written: Dict[str, int] = {}

    for name, rows, fields in (
            ("sources", source_rows(corpus, corpus_module),
             ["source_id", "title", "role", "records"]),
            ("persons", list(person_rows(corpus, corpus_module)),
             list(FIELDS) + ["extra"]),
            ("links", list(link_rows(paths, pairs_module)),
             ["left_id", "right_id", "left_source", "right_source", "method",
              "zone", "score", "via_alternative", "relaxed"])):
        path = os.path.join(out_dir, f"{name}.csv")
        written[name] = emit.write_csv(path, rows, fields)
        manifest.record(path, kind="database table", title=name,
                        rows=written[name], note=_TABLE_NOTES[name])
        if verbose:
            print(f"  {written[name]:>9,}  {path}")

    for name, text in (("schema.sql", schema_sql()), ("load.sql", load_sql())):
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        if verbose:
            print(f"  {'':>9}  {path}")
    return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    from analysis import corpus as corpus_module, pairs as pairs_module
    from analysis.paths import Paths

    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("-o", "--out", required=True, metavar="DIR",
                    help="Where to write the six files. Required, and "
                         "deliberately has no default: three of them hold the "
                         "names of people who were killed and should be "
                         "written somewhere their author has chosen.")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    paths = Paths(args.build)
    corpus = corpus_module.Corpus(paths, verbose=args.verbose)
    written = write(args.out, corpus, corpus_module, paths, pairs_module,
                    verbose=args.verbose)
    print(f"{written['persons']:,} persons, {written['links']:,} links, "
          f"{written['sources']} sources -> {args.out}")
    print(f"  psql -d DBNAME -f {os.path.join(args.out, 'schema.sql')}")
    print(f"  cd {args.out} && psql -d DBNAME -f load.sql")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
