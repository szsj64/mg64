# -*- coding: utf-8 -*-
"""That the person browser answers for one person, and can be opened at all.

:mod:`export.personbook` and :mod:`export.person_browser` answer the question a
historian arrives with --- *what does this study hold about this person?* ---
and three quite different things could go wrong with that answer.

*It could be unreachable.*  The corpus is 822,114 people over 945,809 records
and no browser shows that in one file, so the people are cut into files.  The
rule has to bound the file **and** keep a person whole, and it is not obvious
that anything does: a prefix of the compared name cannot, because *Jovanović*
folds to ``iovanovic`` and is the commonest surname there is.
:class:`TheFilesAreBounded` holds :func:`export.personbook.cut` to both
promises at once, and :class:`TheFileNamesAreUsable` to the third: that a
prefix taken from OCR of a Croatian roster --- the corpus really does produce
``/a``, ``"g`` and ``mi`` with a trailing space --- still yields a file name
that can be written to a disk and sent to a colleague.

*It could say less than it knows.*  Nine people in ten here are named by one
source only, and an interface that answered those with an empty page would be
silent where it could speak.  :class:`AbsenceIsAnAnswer` requires the three
counts that explain the silence to add up to the corpus.

*It could describe a different build from the page beside it.*  The browser
shows single records where the linkage pages show pairs, so both go through
:func:`export.pairbook.side` and the workbook's own columns.
:class:`ThePageIsTheIndex` reads that back out by **parsing the generated
HTML**: the columns, the rows, the addresses and every translated attribute.

Nothing here needs a build.  The index is built from a stub corpus of a dozen
records chosen for the cases that matter --- one person in two sources, one
alone, one co-named without a birth year, one co-named with a different one ---
which is also why these tests run in a second rather than in four minutes.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import collections
import html
import html.parser
import json
import shutil
import subprocess
import unittest
from typing import Dict

from analysis import corpus as corpus_module
from linkkit import keys, namenorm

from export import htmlkit, i18n, pair_workbook, person_browser, personbook

#: A corpus small enough to reason about, holding one of each case the browser
#: has a column for.  Field names are the pipeline's own, so that the records
#: pass through :func:`export.pairbook.side` exactly as real ones do.
RECORDS = (
    # Two sources naming one person, and a third record of that name whose
    # birth year differs, and a fourth that states none at all.
    {"source": "jms", "record_id": "jms-1", "name": "Jovanović Milan",
     "father_name": "Petar", "birth_year": "1900", "birth_place": "Zagreb",
     "death_place": "Jasenovac"},
    {"source": "mg64", "record_id": "mg64-1", "name": "Jovanovic Milan",
     "birth_year": "1900", "death_place": "Jasenovac"},
    {"source": "mg64", "record_id": "mg64-2", "name": "Jovanovic Milan",
     "birth_year": "1901", "death_place": "Zagreb"},
    {"source": "mg64", "record_id": "mg64-3", "name": "Jovanovic Milan",
     "death_place": ""},
    # Named by one source and by nothing else at all.
    {"source": "miletic", "record_id": "mil-1", "name": "Marković Ana",
     "birth_year": "1912", "death_place": "Jasenovac"},
    # A record with no comparable name, which no person can reach.
    {"source": "znaci", "record_id": "zn-1", "name": "", "birth_year": "1920"},
)


class _Corpus:
    """Enough of :class:`analysis.corpus.Corpus` for :func:`build_index`."""

    def __init__(self, records):
        self.records = records

    def get(self, source):
        return [r for r in self.records if r.get("source") == source]


def _index(records=RECORDS) -> personbook.Index:
    return personbook.build_index(corpus=_Corpus(records))


class TheFilesAreBounded(unittest.TestCase):
    """A file the reader can open, and a person who is all in one of them."""

    def _keys(self, count, per_person=1, name="iovanovic milan"):
        keys = [(name, 1900 + n) for n in range(count)]
        return keys, {key: per_person for key in keys}

    def test_no_file_holds_more_records_than_the_cap(self):
        keys, sizes = self._keys(1000, per_person=7)
        for part in personbook.cut(keys, sizes):
            with self.subTest(part=part[0]):
                self.assertLessEqual(sum(sizes[key] for key in part),
                                     personbook.RECORDS_PER_FILE)

    def test_a_person_larger_than_the_cap_gets_a_file_to_themselves(self):
        """A person is never divided, whatever it costs.

        Divided, they would be a person the browser answered twice and fully
        neither time, which is the one thing this export exists to prevent.
        """
        keys, sizes = self._keys(3)
        sizes[keys[1]] = personbook.RECORDS_PER_FILE * 3
        parts = personbook.cut(keys, sizes)
        self.assertIn([keys[1]], parts)

    def test_every_person_is_written_exactly_once_and_in_name_order(self):
        keys, sizes = self._keys(500, per_person=9)
        written = [key for part in personbook.cut(keys, sizes) for key in part]
        self.assertEqual(written, sorted(keys))

    def test_the_parts_of_a_prefix_are_contiguous_stretches_of_the_alphabet(self):
        """So that the contents page can name a file by what it runs between.

        A reader who is looking for a name and sees six files beginning *io*
        has nothing to choose by except the range each one covers, and a range
        is only a choice if the ranges do not overlap.
        """
        index = _index(tuple(
            {"source": "jms", "record_id": f"jms-{n}",
             "name": f"Jovanović {chr(97 + n)}", "birth_year": "1900"}
            for n in range(20)))
        personbook.RECORDS_PER_FILE, cap = 3, personbook.RECORDS_PER_FILE
        try:
            shards = index.shards()
        finally:
            personbook.RECORDS_PER_FILE = cap
        self.assertGreater(len(shards), 1)
        for earlier, later in zip(shards, shards[1:]):
            with self.subTest(earlier=earlier.name, later=later.name):
                self.assertLess(earlier.covers[1], later.covers[0])

    def test_a_prefix_that_fits_is_one_file_and_says_so(self):
        """The part number is shown only when there is another part."""
        shards = _index().shards()
        self.assertEqual(sorted(shard.name for shard in shards), ["an", "io"])
        self.assertTrue(all(shard.parts == 1 for shard in shards))

    def test_every_person_of_the_corpus_reaches_exactly_one_file(self):
        index = _index()
        written = collections.Counter(
            key for shard in index.shards() for key in shard.keys)
        self.assertEqual(set(written), set(index.members))
        self.assertEqual(set(written.values()), {1})


class TheFileNamesAreUsable(unittest.TestCase):
    """A prefix comes out of OCR; a file name has to go onto a disk."""

    #: Prefixes this corpus really produces, taken from a whole run.
    AWKWARD = ('/a', '\\o', '"g', "'a", "mi ", "..", "^b", "iá", ">e", "±k")

    def _shard(self, prefix, part=1, parts=1):
        return personbook.Shard(prefix=prefix, part=part, parts=parts,
                                keys=((prefix, 1900),), records=1)

    def test_a_file_name_holds_nothing_a_filesystem_could_object_to(self):
        for prefix in self.AWKWARD:
            with self.subTest(prefix=prefix):
                name = person_browser.file_name(self._shard(prefix))
                # The two characters the scheme adds itself: the escape and
                # the separator before the part number.
                self.assertTrue(
                    set(name) <= person_browser.FILE_SAFE | {"-", "_"}, name)

    def test_two_prefixes_never_land_on_one_file(self):
        """The escape character is itself escaped, so the mapping is injective.

        Worth a test rather than an argument: two prefixes sharing a file
        would silently lose one of them, and the loss would be a stretch of
        the alphabet nobody looked in.
        """
        names = [person_browser.file_name(self._shard(prefix))
                 for prefix in self.AWKWARD + ("a-", "a", "-a", "a0031")]
        self.assertEqual(len(names), len(set(names)))

    def test_the_part_number_can_always_be_told_from_the_prefix(self):
        """``_`` cannot come out of an escape, so the split is unambiguous."""
        for prefix in self.AWKWARD:
            with self.subTest(prefix=prefix):
                name = person_browser.file_name(self._shard(prefix, 12, 20))
                self.assertEqual(name.rsplit("_", 1)[1], "12")
                self.assertNotIn("_", name.rsplit("_", 1)[0])


class AbsenceIsAnAnswer(unittest.TestCase):
    """Being named once is the ordinary case, and the browser has to say why."""

    def setUp(self):
        self.index = _index()

    def test_a_record_with_no_comparable_name_is_counted_not_dropped(self):
        self.assertEqual(self.index.unnamed, 1)

    def test_the_three_counts_account_for_every_record_of_the_name(self):
        """``co_named`` is the whole of it: this person's records, the ones
        with another birth year, and the ones that could not be keyed."""
        for shard in self.index.shards():
            for person in personbook.people(shard, self.index):
                with self.subTest(person=person.address):
                    others = person.co_named - len(person.records)
                    self.assertGreaterEqual(
                        others, person.co_named_without_a_year)
                    self.assertEqual(
                        self.index.co_named[person.key[0]], person.co_named)

    def test_a_person_no_other_source_names_is_marked_alone(self):
        people = {person.address: person
                  for shard in self.index.shards()
                  for person in personbook.people(shard, self.index)}
        self.assertTrue(people["mil-1"].alone)
        self.assertFalse(people["jms-1"].alone)

    def test_the_sources_of_a_person_are_in_the_corpus_order(self):
        """The same order on every page: a browser that ordered the sources
        per person would be ranking them page by page."""
        people = [person for shard in self.index.shards()
                  for person in personbook.people(shard, self.index)]
        rank = {source: n
                for n, source in enumerate(corpus_module.ALL_SOURCES)}
        for person in people:
            with self.subTest(person=person.address):
                got = [rank[source] for source in person.sources]
                self.assertEqual(got, sorted(got))

    def test_the_address_is_the_smallest_record_id_naming_the_person(self):
        for key, ids in self.index.members.items():
            with self.subTest(person=key):
                self.assertEqual(personbook.person(key, self.index).address,
                                 min(ids))


class _Page(html.parser.HTMLParser):
    """The generated page, read back as a table, ids and attributes.

    Parsed rather than searched with a regular expression, for the reason
    :mod:`tests.test_pairbook` gives: what is being checked is the *document*,
    and a substring search passes on a page whose tags never closed.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        #: The header row of ``table.rows``, then its body rows.
        self.headings = []
        self.rows = []
        #: Every id the document defines, in the order it defines them.
        self.ids = []
        #: Attribute name -> every value it takes anywhere on the page.
        self.attrs = collections.defaultdict(list)
        #: Every ``href`` the page offers.
        self.hrefs = []
        self._in_table = False
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        got = dict(attrs)
        if "id" in got:
            self.ids.append(got["id"])
        if tag == "a" and "href" in got:
            self.hrefs.append(got["href"])
        for name, value in got.items():
            if name.startswith("data-"):
                self.attrs[name].append(value)
        if tag == "table":
            self._in_table = "rows" in (got.get("class") or "").split()
        elif tag == "tr" and self._in_table:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag == "table":
            self._in_table = False
        elif tag in ("td", "th") and self._cell is not None:
            self._row.append("".join(self._cell).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if not self.headings:
                self.headings = self._row
            else:
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


class ThePageIsTheIndex(unittest.TestCase):
    """What the page shows is what the index holds, in the workbook's columns."""

    @classmethod
    def setUpClass(cls):
        cls.index = _index()
        cls.shards = cls.index.shards()
        cls.shard = [s for s in cls.shards if s.prefix == "io"][0]
        cls.people = personbook.people(cls.shard, cls.index)
        cls.text = person_browser.render(cls.shard, cls.people,
                                         len(cls.index.members), 2)
        cls.page = _Page()
        cls.page.feed(cls.text)

    def test_the_columns_are_the_browsers_four_then_the_workbooks_ten(self):
        expected = ([i18n.PERSON_COLUMN_HEADINGS[i18n.DEFAULT][key]
                     for key in person_browser.PERSON_COLUMNS]
                    + [heading for _key, heading, _width
                       in person_browser.RECORD_COLUMNS])
        self.assertEqual(self.page.headings, expected)

    def test_there_is_one_row_for_every_record_of_every_person(self):
        self.assertEqual(len(self.page.rows),
                         sum(len(person.records) for person in self.people))

    def test_a_sampled_cell_is_what_the_workbook_would_print(self):
        """The record columns go through the same accessors the pair page
        uses, so a record cannot read one way here and another there."""
        plain = ("name", "father", "birth_year", "birth_place", "death_place",
                 "record_id")
        offset = len(person_browser.PERSON_COLUMNS)
        record = self.people[0].records[0]
        for index, (key, _h, _w) in enumerate(person_browser.RECORD_COLUMNS):
            if key not in plain:
                continue
            with self.subTest(column=key):
                self.assertEqual(self.page.rows[0][offset + index],
                                 str(getattr(record, key)))

    def test_a_person_is_addressed_once_and_by_their_own_address(self):
        """Only the first row of a person carries the id, so that an address
        names one place in the document.

        The page's own controls have ids too; what is checked is that the
        people's addresses are all there, each exactly once, in the order the
        rows are written.
        """
        wanted = [person.address for person in self.people]
        self.assertEqual([i for i in self.page.ids if i in set(wanted)],
                         wanted)

    def test_every_translated_attribute_resolves_in_all_four_languages(self):
        """A ``data-`` key the browser cannot look up shows the reader the raw
        key, in English, in the middle of a Croatian page."""
        tables = {
            "data-paircol": lambda code: dict(
                i18n.PAIR_COLUMN_HEADINGS[code],
                **i18n.PERSON_COLUMN_HEADINGS[code]),
            "data-kind": lambda code: i18n.PLACE_KIND[code],
            "data-i18n": lambda code: i18n.bundle(code)["ui"],
            "data-counted": lambda code: i18n.bundle(code)["ui"],
            "data-k": lambda code: i18n.bundle(code)["phrases"],
        }
        for attr, table_for in tables.items():
            values = sorted(set(self.page.attrs[attr]))
            self.assertTrue(values, f"{attr} appears nowhere on the page")
            for code in i18n.CODES:
                table = table_for(code)
                for value in values:
                    with self.subTest(attr=attr, lang=code, value=value):
                        self.assertIn(value, table)

    def test_a_counted_phrase_carries_the_count_it_states(self):
        """The script rewrites the phrase from the number in the attribute, so
        a page whose text and attribute disagreed would change its own figures
        the moment a reader switched language."""
        for value, count in zip(self.page.attrs["data-counted"],
                                self.page.attrs["data-count"]):
            with self.subTest(phrase=value):
                self.assertIn(i18n.t(value).format(count=int(count)),
                              self.text)

    def test_the_notice_is_the_row_builders_notice_word_for_word(self):
        alone_here = sum(1 for person in self.people if person.alone)
        for _heading, paragraphs in personbook.terms_for(
                len(self.people), alone_here, len(self.index.members), 2):
            for paragraph in paragraphs:
                with self.subTest(paragraph=paragraph[:40]):
                    self.assertIn(html.escape(paragraph), self.text)

    def test_the_notice_is_written_in_all_four_languages(self):
        """Same sections in the same order, and none of them empty.

        The order is what the translation is looked up by --- the shared
        sections come from :data:`export.casebook.TERMS` by heading and the
        browser's own three are rewritten in place --- so a language that
        returned a different shape would be a page missing a paragraph.
        """
        english = personbook.terms_for(1, 1, 1, 1)
        for code in i18n.CODES:
            other = i18n.person_terms(1, 1, 1, 1, lang=code)
            self.assertEqual(len(other), len(english))
            for (heading, paragraphs), (_, in_english) in zip(other, english):
                with self.subTest(lang=code, heading=heading):
                    self.assertTrue(heading.strip())
                    self.assertEqual(len(paragraphs), len(in_english))
                    self.assertTrue(all(p.strip() for p in paragraphs))


class TheContentsPageFindsThem(unittest.TestCase):
    """The one page that has to be openable without knowing anything."""

    @classmethod
    def setUpClass(cls):
        cls.index = _index()
        cls.shards = cls.index.shards()
        cls.text = person_browser.render_contents(
            [(shard, len(shard.keys)) for shard in cls.shards])
        cls.page = _Page()
        cls.page.feed(cls.text)

    def test_every_file_is_listed_once_and_linked(self):
        wanted = sorted(f"{person_browser.file_name(shard)}.html"
                        for shard in self.shards)
        # The jump bar's anchors and the way back to the export index are the
        # only other links.
        files = [h for h in self.page.hrefs
                 if not h.startswith("#") and not h.startswith("../")]
        self.assertEqual(sorted(files), wanted)
        self.assertIn("../index.html", self.page.hrefs)

    def test_a_row_states_what_its_file_covers_and_how_much(self):
        # Letter, the range by printed name, the file, the
        # people, the records; the symbol files in a second table after the
        # letters.  With no printed names given, the range is the keys.
        body = [row for row in self.page.rows if row and row[0] != "Letter"]
        ordered = ([s for s in self.shards if person_browser.letter_of(s)]
                   + [s for s in self.shards if not person_browser.letter_of(s)])
        self.assertEqual(len(body), len(ordered))
        for row, shard in zip(body, ordered):
            with self.subTest(shard=shard.name):
                first, last = shard.covers
                self.assertEqual(row[2], shard.name)
                self.assertEqual(row[1], first if first == last
                                 else f"{first} \u2013 {last}")
                self.assertEqual(row[4], f"{shard.records:,}")

    def test_the_headings_are_keys_the_browser_can_look_up(self):
        for value in self.page.attrs["data-i18n"]:
            for code in i18n.CODES:
                with self.subTest(key=value, lang=code):
                    self.assertIn(value, i18n.bundle(code)["ui"])

    def test_the_records_it_lists_are_the_records_the_index_holds(self):
        self.assertEqual(sum(shard.records for shard in self.shards),
                         len(self.index.records))

    def test_a_row_carries_the_two_ends_the_search_compares_against(self):
        self.assertEqual(self.page.attrs["data-first"],
                         [shard.covers[0] for shard in self.shards])
        self.assertEqual(self.page.attrs["data-last"],
                         [shard.covers[1] for shard in self.shards])


class TheContentsPageCanBeSearchedByAName(unittest.TestCase):
    """The query is folded the way the names it is searching were folded.

    The rows of that page are comparison keys, so a reader who types a name as
    it is printed is typing something that does not occur on the page:
    Jovanović is ``iovanovic`` there.  The page therefore ships the study's own
    folding tables and repeats :func:`linkkit.namenorm.prepare_name` in
    JavaScript, and what is checked here is that the repetition still says the
    same thing -- first that the tables are the study's rather than a copy of
    them, then, where there is an engine to run it, that the two folds agree
    name by name.
    """

    #: Names the fold treats in materially different ways: a plain one, the
    #: two single-letter merges, both alphabets, a diacritic, three entries of
    #: the synonym table, a hyphen, and the order-insensitivity.
    NAMES = ("Jovanović Milan", "Marković Ana", "Đuro Šuvar", "Мирко Његош",
             "Weiß Karl", "Jakob Schwarz", "Moshe Kabiglio", "Bijelić Josip",
             "Salih- Jakubović", "Milan Jovanović", "Nn", "5370", "")

    @classmethod
    def setUpClass(cls):
        cls.tables = json.loads(person_browser.fold_payload())

    @staticmethod
    def _study_fold(name: str) -> str:
        """The comparison key, by the study's own route.

        Spelled out rather than taken from :func:`linkkit.keys.name_key`
        because that one reads a record and this one reads what was typed; the
        three calls it makes are the thing being reproduced in the browser.
        """
        return keys.block_token(
            namenorm.sorted_parts(namenorm.prepare_name(name)))

    def test_the_shipped_tables_are_the_studys_own(self):
        self.assertEqual(self.tables["cyrillic"], namenorm.CYRILLIC_LETTERS)
        for key, table in (("croatian", namenorm.CROATIAN_LETTERS),
                           ("german", namenorm.GERMAN_LETTERS),
                           ("synonyms", namenorm.SYNONYM_PAIRS),
                           ("simplifications",
                            namenorm.LETTER_SIMPLIFICATIONS)):
            with self.subTest(table=key):
                # As lists of pairs, and in order: the synonym table is applied
                # top to bottom and reordering it changes what it equates.
                self.assertEqual(self.tables[key],
                                 [list(pair) for pair in table])

    def test_the_page_carries_the_tables_and_both_scripts(self):
        text = person_browser.render_contents([])
        self.assertIn(person_browser.fold_payload(), text)
        self.assertIn(person_browser.CONTENTS_SCRIPT, text)
        # The matcher must be installed before the search script reads it.
        self.assertLess(text.index(person_browser.CONTENTS_SCRIPT),
                        text.index(htmlkit.SCRIPT))
        # ``</`` inside an inlined script ends the block wherever the parser
        # finds it, which would take the search with it.  The tables are names
        # and cannot hold one; this is the check that they still cannot.
        self.assertNotIn("</", person_browser.fold_payload())

    @unittest.skipIf(shutil.which("node") is None, "no JavaScript engine")
    def test_the_browsers_fold_agrees_with_the_studys(self):
        got = self._run("names.map(window.NAMEKEY)", {"names": self.NAMES})
        for name, folded in zip(self.NAMES, got):
            with self.subTest(name=name):
                self.assertEqual(folded, self._study_fold(name))

    @unittest.skipIf(shutil.which("node") is None, "no JavaScript engine")
    def test_a_name_finds_the_files_whose_stretch_could_hold_it(self):
        # Three files, each a stretch of compared names.  The parts of a name
        # are alphabetized before it is cut, so Marković Ana is filed under
        # "ana markovic" and Jakob Schwarz under "iakov svarc" -- which is the
        # whole reason the search cannot be a substring test.
        covers = {"io": ("iovanovic ana", "iovanovic zorka"),
                  "an": ("ana markovic", "ana zoric"),
                  "ia": ("iakov svarc", "iakov zoric")}
        got = self._run(
            "names.map(function (name) {"
            "  var out = [];"
            "  for (var tag in covers) {"
            "    if (window.ROWMATCH({_t: '', getAttribute: function (a) {"
            "          return covers[tag][a === 'data-first' ? 0 : 1]; }},"
            "        name.toLowerCase(), name)) { out.push(tag); }"
            "  } return out.sort(); })",
            {"names": ["Jovanović Milan", "Milan Jovanović", "Marković Ana",
                       "Jakob Schwarz", "Nobody At All"],
             "covers": covers})
        self.assertEqual(got, [["io"], ["io"], ["an"], ["ia"], []])

    @staticmethod
    def _run(expression: str, variables: Dict[str, object]) -> object:
        """Evaluate one expression against the page's own script, in node.

        The script is taken from the module rather than from a copy, and the
        tables with it, so this cannot pass against a fold the page does not
        actually carry.
        """
        program = "\n".join([
            # The page assigns to window; a bare engine has no such object.
            "var window = {};",
            f"var FOLD = {person_browser.fold_payload()};",
            person_browser.CONTENTS_SCRIPT,
            *(f"var {name} = {json.dumps(value)};"
              for name, value in variables.items()),
            f"console.log(JSON.stringify({expression}));",
        ])
        done = subprocess.run(["node", "-"], input=program, text=True,
                              capture_output=True)
        if done.returncode:
            raise AssertionError(done.stderr.strip())
        return json.loads(done.stdout)


if __name__ == "__main__":
    unittest.main()
