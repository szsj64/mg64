# -*- coding: utf-8 -*-
"""The relational export: declarations in the SQL, names only in the CSVs.

:mod:`export.postgres` writes six files, and the division between them is the
whole point.  ``schema.sql`` and ``load.sql`` are declarations and load
instructions; the three CSVs hold the corpus.  A generated file of ``INSERT
INTO persons VALUES ('Baruch', 'David', ...)`` would be a redistributable
register of named dead people that happens to be written in SQL, and the tests
below are what stops one being introduced by a well-meaning change.

The rest is drift: a column added to :data:`linkkit.records.FIELDS` must reach
the table, a table must not be loaded before the one it references, and the
abstention printed on ``links`` must stay printed.  None of that is checked by
running the pipeline, because nothing in the pipeline reads these files.

What is *not* tested here is the load itself.  That needs a PostgreSQL server,
which a unit-test run must not require.  The DDL's grammar has been checked
separately against libpg_query (the server's own parser, via ``pglast``); what
these tests hold in place is the structure and the rule.
"""

from __future__ import annotations

import unittest

from linkkit.records import FIELDS

from export import postgres


class TheSqlCarriesNoData(unittest.TestCase):
    """The rule the whole module exists to keep."""

    def test_the_schema_declares_and_nothing_else(self):
        for statement in ("INSERT", "VALUES", "UPDATE"):
            self.assertNotIn(statement, postgres.schema_sql())

    def test_the_loader_copies_and_does_not_insert(self):
        text = postgres.load_sql()
        self.assertNotIn("INSERT", text)
        for table in postgres.TABLES:
            self.assertIn(f"\\copy {table} FROM '{table}.csv'", text)

    def test_the_loader_uses_the_client_side_copy(self):
        r"""``\copy``, not ``COPY``: the second needs a privileged role.

        A reader loading their own build into their own database should not
        have to be a database administrator, and the failure if they are not
        is a permission error at the end of a long run.
        """
        for line in postgres.load_sql().splitlines():
            self.assertFalse(line.startswith("COPY "), line)


class TheTablesFollowTheRecords(unittest.TestCase):
    """Drift between the schema and the canonical record shape."""

    def test_every_canonical_field_gets_a_column(self):
        ddl = postgres.schema_sql()
        for field in FIELDS:
            with self.subTest(field=field):
                self.assertRegex(ddl, rf"\n    {field}\s+\w")

    def test_extra_is_jsonb(self):
        """It is the one column whose keys differ by source, so it is queried."""
        self.assertIn("extra", postgres.schema_sql())
        self.assertRegex(postgres.schema_sql(), r"extra\s+jsonb NOT NULL")

    def test_the_years_are_text(self):
        """Casting would turn an unparseable value into a stated silence.

        The sources print ``9999`` for a year they do not know. An integer
        column forces a decision about that at load time, out of sight, and a
        value the loader could not cast would arrive as NULL --- which is the
        schema saying the source said nothing, about a source that did.
        """
        for field in ("birth_year", "death_year"):
            with self.subTest(field=field):
                self.assertRegex(postgres.schema_sql(),
                                 rf"{field}\s+text NOT NULL")

    def test_the_tables_are_created_and_loaded_in_dependency_order(self):
        """``persons`` references ``sources``; ``links`` references both."""
        self.assertEqual(postgres.TABLES, ("sources", "persons", "links"))
        for text in (postgres.schema_sql(), postgres.load_sql()):
            found = [t for t in ("sources", "persons", "links")
                     if t in text]
            self.assertEqual(
                sorted(found, key=text.index), ["sources", "persons", "links"])


class TheAbstentionTravelsWithTheDatabase(unittest.TestCase):
    """A database outlives the paper it came from.

    Every other output of this package states, in words a reader will meet,
    that a pair is not a person. A database detached from its documentation
    states nothing at all unless the statement is inside it, so it goes in as
    ``COMMENT ON``, where ``\\d+ links`` will show it.
    """

    def test_the_links_table_says_what_it_is_not(self):
        ddl = postgres.schema_sql()
        self.assertIn("COMMENT ON TABLE links IS", ddl)
        comment = ddl.split("COMMENT ON TABLE links IS", 1)[1].split(";", 1)[0]
        self.assertIn("does NOT state that they are one person", comment)

    def test_no_column_anywhere_means_correct(self):
        """There is no verdict column, in this output or in any other."""
        ddl = postgres.schema_sql()
        columns = [line.strip().split()[0] for line in ddl.splitlines()
                   if line.startswith("    ") and not line.strip().startswith("--")]
        for banned in ("verdict", "correct", "confirmed", "resolved", "truth"):
            self.assertNotIn(banned, columns)

    def test_the_review_zone_is_representable(self):
        """Pairs a probabilistic run declined to decide are loaded too.

        They are kept for the reason ``analysis.pairs`` keeps them in the same
        file as the links: a table that dropped them would let the size of the
        undecided zone be forgotten. A build may contain none, which is why
        this tests the schema and not a count.
        """
        self.assertIn("zone IN ('link', 'review')", postgres.schema_sql())

    def test_every_comment_is_a_well_formed_literal(self):
        """Quotes inside the text are doubled, or the file will not load."""
        self.assertEqual(postgres._quote("it's"), "'it''s'")
        for line in postgres.schema_sql().splitlines():
            if line.startswith("    '") and line.endswith("';"):
                self.assertEqual(line.strip()[1:-2].count("'") % 2, 0, line)


if __name__ == "__main__":
    unittest.main()
