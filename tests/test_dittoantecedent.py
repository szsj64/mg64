# -*- coding: utf-8 -*-
"""What a repeat mark is allowed to point at, and where it is allowed to stand.

Widening :func:`linkkit.tables.ditto_vocabulary` -- so that a rare rendering of
the mark, in a column already known to be a repeat column, is still the mark --
recovered a hundred and twenty surnames.  It also made two older faults visible
for the first time, because neither of them bites until a mark is recognized as
one.  Neither is about *what the mark looks like*; both are about *what it is
answering*.

The first is positional.  A mark is a statement that a value was not set again,
and it can only be that about the column it stands in.  Where the edition sets
the whole name against the serial number and the cell beside it belongs to some
other column, joining the two writes that column's repeat mark into the middle
of a person's name -- and a name with a mark in the middle of it is not a name,
so the parse then loses whatever stood after it as well.

The second is about the antecedent.  A mark means *the same as the line above*,
and a line that did not name a person is not a line there is anything to repeat.
:func:`linkkit.schema.is_usable` is this study's test for naming a person, and a
record that will not be exported must not be allowed to decide what the records
under it are called either.

Both rules are structural -- one is about which column a cell is in, the other
about whether the record above is a record -- so a re-OCR of these pages needs
no change here.  Every excerpt below keeps the corpus's own lines as they
stand -- scanning errors, marks, indentation and column widths included --
because the shapes at issue are the scan's and inventing them would prove
nothing; only the people in them are changed.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse, schema, tables


def _parse(lines, number, title, book_id="knjiga1", volume="I", page=1):
    """Run a whole document through the real parser and return its people.

    Both faults are properties of a *sequence* of rows -- one row's cell
    reaching another row's field -- so neither can be shown on a single cell.
    ``book`` and ``segment`` are stood in for because the parser reads nothing
    from them but the labels it copies onto each record and the title, which
    decides several other readings and so is the real document's own.
    """
    book = SimpleNamespace(id=book_id, volume=volume)
    seg = SimpleNamespace(key="test", number=number, series="main", chapter="",
                          title=title, printed_page=page,
                          signature="Arhiv VII", start_pdf_page=1)
    recs, _report = listparse.parse_document(book, seg, lines, [len(lines)])
    return recs


def _by_serial(recs):
    """Serials are integers on the record and strings on the page; the tests
    below name them the way the page does."""
    return {str(r.serial): r for r in recs if r.serial is not None}


class AMarkCannotStandInTheMiddleOfAName(unittest.TestCase):
    """Volume II's Br. 356, and the twelve rows shaped like its line 3134.

    The document is a roster in three columns -- serial, name, work group --
    and on most rows the name is set in the name column.  On some it is set
    against the number instead, and then the cell beside it is the group
    column's, whose caption is printed once and repeated as a mark down the
    page.  Serial 3423 is the clearest case::

        3423. Rott Herman, Juliusa     \u00bb I .    TT ^ %

    *Rott Herman* is the name, *Juliusa* the father, ``\u00bb`` the repeat mark and
    ``I .`` the group.  Joining the two cells produced the name "Rott Herman,
    Juliusa \u00bb I", which nobody had -- and because the patronymic is read as
    what follows the comma, "Juliusa \u00bb I" is not a patronymic and the father's
    name was refused along with it.

    This row is driven through :func:`listparse._build_person` rather than
    through a quoted excerpt, and the reason is the fault itself: which column
    ``\u00bb I .`` belongs to is decided by a vote taken over the whole
    document, and no excerpt short enough to read reproduces a vote taken over
    three thousand two hundred rows.  Run inside eleven neighboring lines the
    cell types as ``other`` and the join never happens, so the excerpt would
    assert the repair while testing nothing.  The line is tokenized as printed
    and given the column type the real document assigns it, which is the input
    the rule is written against.
    """

    #: Line 3134 of ``knjiga2/documents/main-356.txt``, in its exact layout
    #: (the names constructed).
    LINE = (" 3423. Rott Herman, Juliusa                    "
            "\u00bb I .               TT ^ %")
    #: ...and the column types the 3,205-row vote gives its two cells.
    TYPED = {"serial": "3423. Rott Herman, Juliusa", "name": "\u00bb I ."}
    TITLE = "Spisak od 3.205 logora\u0161a koncentracionog logora Jasenovac"

    def setUp(self):
        book = SimpleNamespace(id="knjiga2", volume="II")
        seg = SimpleNamespace(key="main-356", number="356", series="main",
                              chapter="", title=self.TITLE, printed_page=791,
                              signature="", start_pdf_page=1)
        self.person = listparse._build_person(
            book, seg, 0, 1, 791, tables.tokenize(self.LINE), dict(self.TYPED),
            0, None, "Jasenovac", {}, False, False)

    def test_the_cells_are_where_the_page_puts_them(self):
        """The premise of the case, asserted rather than assumed: the name is
        in the serial cell and the group column's mark is in the cell beside
        it.  If a future tokenizer split this line differently, the rest of
        this class would be testing something else."""
        self.assertEqual([c.text for c in tables.tokenize(self.LINE)],
                         ["3423. Rott Herman, Juliusa", "\u00bb I .", "TT ^ %"])

    def test_the_name_stops_where_the_name_stops(self):
        self.assertEqual(self.person.surname, "Rott")
        self.assertEqual(self.person.given_name, "Herman")
        self.assertNotIn("\u00bb", self.person.name_raw)

    def test_the_patronymic_survives_the_mark_beside_it(self):
        """The half the join cost, and the reason the join is refused rather
        than the mark merely stripped afterward: by the time a stripper could
        reach it the comma has been read, and the father's name has already
        been taken to be "Juliusa \u00bb I".
        """
        self.assertEqual(self.person.father_name, "Juliusa")

    def test_the_refusal_is_recorded(self):
        self.assertIn("name_column_not_a_name", self.person.flags)


class ButOnlyWhereTheSerialCellCarriedAName(unittest.TestCase):
    """Volume I's Br. 231, and why the rule above needs its second half.

    That document sets a printer's dash after most numbers, and the surname of
    a dependant as a mark in the next column::

        89. \u2014      \u201e       Radmila            152. \u2014   Raji\u0107 Milosava

    The dash is all the serial cell carries, so "the serial cell has already
    carried the whole name" is exactly what must not be inferred from that cell
    being non-empty.  Here the name column holds the only name there is, and
    refusing the join would delete people rather than repair them -- which is
    why the test is for a *letter* in what the serial cell left behind.

    The page is set in two panels, and both are kept, because the panels are
    what make these rows rows at all.
    """

    #: Lines 83 to 94 of ``knjiga1/documents/main-231.txt``.
    LINES = [
        "83. \u2014   Stanojevi\u0107 Mila               146. \u2014   Jelovac Dragan (u\u010ditelj)",
        "84.     Vukota Milica                 147. \u2014         \u201e       Jovana",
        "85. \u2014   Vlaji\u0161i\u0107 Ljubinka             148. \u2014                 \u0110 uro",
        "86. \u2014        \u201e       Radovan          149. \u2014         \u201e       Milorad",
        "87.     Ko\u0161ta Stevo                   150. \u2014         \u201e       Vesna",
        "88. \u2014             Mara                151. \u2014                 Milijana",
        "89. \u2014      \u201e       Radmila            152. \u2014   Raji\u0107 Milosava",
        "90.     Kozarac Marko                 153. \u2014     \u201e       Mika",
        "91. \u2014        \u201e       Stanka           154. \u2014   Ko\u017ei\u0107a Milan",
        "92. \u2014   Vuleta Milanka                155. \u2014      \u201e       Smilja",
        "92.        \u201e       Lazo               156. \u2014      \u201e       Radomir",
        "93.        \u201e       Rade               157. \u2014   Vasili\u0107 Beba",
    ]
    TITLE = "Spisak od 194 Srbina koji su upu\u0107eni u logor Stara Gradi\u0161ka"

    def setUp(self):
        self.people = _by_serial(
            _parse(self.LINES, "231", self.TITLE, "knjiga1", "I", 544))

    def test_nobody_is_deleted_by_the_rule_above(self):
        for serial in ("86", "89", "91"):
            with self.subTest(serial=serial):
                self.assertIn(serial, self.people)

    def test_and_the_mark_still_resolves_to_the_family_above(self):
        self.assertEqual(self.people["89"].surname, "Ko\u0161ta")
        self.assertEqual(self.people["89"].given_name, "Radmila")
        self.assertEqual(self.people["91"].surname, "Kozarac")
        self.assertEqual(self.people["91"].given_name, "Stanka")


class AnUnusableRecordIsNotAnAntecedent(unittest.TestCase):
    """Volume I's Br. 188, and the surname a dropped record was handing down.

    The document lists families: the head of each is printed in full and the
    dependants under her carry a mark where the surname goes.  The scanner
    renders that mark many ways, and on serial 23 it renders it as an
    asterisk::

        22    Bun\u010dar Jelisava    5    M. Brusnica
       23          *     Cana      3              \u00bb
       24          \u201e     Lazo      1              n

    Once the asterisk is recognized as the mark it is, the surname cell of row
    23 holds a repeat sign and *Cana* stands in the given-name column.  For a
    while the two arrived at :func:`linkkit.listparse._build_person` as *Cana*
    alone, because both cells are typed ``name`` and the join through
    :func:`linkkit.listparse._to_typed` was dropping the mark; a lone token is
    filed as a surname, so the row ended with half a name and
    :func:`linkkit.schema.is_usable` refused it.  It was nevertheless being
    remembered as the surname most recently seen, and the two rows under it,
    whose surnames really are marks, inherited *Cana* as their family name
    instead of *Bun\u010dar*.

    Both halves of that are now settled, and the class asserts both because
    they are separate rules and either could lapse without the other.  The mark
    survives the join, so row 23 is read as the *Bun\u010dar Cana* the page prints
    rather than being lost; and a record that is refused does not speak for the
    rows after it, which is what keeps a row like Br. 223's serial 17 -- printed
    with no surname and no mark at all -- from naming the family below it.  See
    :class:`AndAnUnnumberedRowIsNotAnAntecedentEither` for that side of it.
    """

    #: Lines 480 to 497 of ``knjiga1/documents/main-188.txt``, blank lines and
    #: all: the blanks are part of what the row detector sees.
    LINES = [
        "   12          \u201e Milunka                  40                M",
        "   13       Bun\u010dar Milenka                40                n",
        "   14           \u201e    Lazar                12                i*",
        "   15           \u201e    Mitar                14                i\u00bb",
        "   16           \u201e Kata                    17                19",
        "   17           \u201e    Radosava              7                M",
        "   18           \u201e Nikola                   1                n",
        "   19           \u201e   Jela                  28                H",
        "   20           \u201e   Vlado                 10                H",
        "",
        "   21           \u201e Desanka                  7                m",
        "   22    Bun\u010dar Jelisava                5      M. Brusnica",
        "  23          *     Cana                3                \u00bb",
        "  24          \u201e     Lazo                1                n",
        "",
        "  25          \u201e     Jovica            70                 n",
        "",
        "  26     Radi\u010di\u0107 Mica                 43                 n",
    ]
    TITLE = "Spiskovi 1.008 lica upu\u0107eni u koncentracioni logor Jasenovac"

    def setUp(self):
        self.people = _by_serial(
            _parse(self.LINES, "188", self.TITLE, "knjiga1", "I", 462))

    def test_the_marked_row_is_read_and_not_lost(self):
        """The mark and the given name are two cells of one type, and the mark
        is the half that says what the surname is.  Kept in the join, it is
        read as a repeat and the row comes out whole; dropped, the given name
        stood alone and was filed as a surname."""
        self.assertEqual(self.people["23"].surname, "Bun\u010dar")
        self.assertEqual(self.people["23"].given_name, "Cana")
        self.assertIn("surname_inherited", self.people["23"].flags)
        self.assertTrue(schema.is_usable(self.people["23"]))

    def test_and_does_not_name_the_rows_under_it(self):
        for serial in ("24", "25"):
            with self.subTest(serial=serial):
                self.assertEqual(self.people[serial].surname, "Bun\u010dar")

    def test_the_test_used_is_the_one_the_export_uses(self):
        """Stated as a constraint rather than left to coincide: if
        ``is_usable`` ever changes, the antecedent rule has to change with it,
        or a record that is exported will be unable to speak for the rows below
        it -- or one that is not will start to.
        """
        head = self.people["22"]
        self.assertTrue(schema.is_usable(head))
        self.assertTrue(head.surname and head.given_name)


class AndAnUnnumberedRowIsNotAnAntecedentEither(unittest.TestCase):
    """Volume I's Br. 223, and the full stop the scanner read as a comma.

    The same rule as the class above, reached from the other side.  There the
    antecedent was lost because the row above named nobody; here it is lost
    because the row above was never a row.  A line is admitted to the table on
    the strength of its running number, so a number the scan renders ``15,``
    instead of ``15.`` takes the whole line out of the table -- and the marks
    under it then reach past it to the last line that was admitted.

    Br. 223 numbers nineteen people and the scan puts a comma on two of them::

        12.       Radeli\u0107 Milica    gr. ist.   Milosav            27   Trnjana
        13.          \u201e    Jela          "\u201e     Pere                7        M
        14.          \u201e    Danka         \u201e           1\u00bb             4        tt
        15,       Mitrovi\u0107 Stojanka    \u201e       t Anka             56   Majevac
        16.           \u201e    Branka      \u201e       t \u0110or\u0111e            11         \u00bbt
        18.           \u201e     Bogdan      \u201e           \u00abt            60   Brezika

    Stojanka is the head of the second family and the mark under her means
    *Mitrovi\u0107*; with her line refused it meant *Radeli\u0107*, and Branka and Bogdan
    were filed under a family they did not belong to.  The comma costs one
    person and misnames two more.

    The widening is a shape rule, not a repair fitted to this page: three cells
    in the whole corpus are a bare number followed by a comma, all three are
    running numbers, and a year with a comma after it is claimed by
    :data:`linkkit.tables._YEAR` before the serial pattern is ever consulted.
    """

    #: Lines 61 to 70 of ``knjiga1/documents/main-223.txt``, in their layout
    #: (the names constructed).
    LINES = [
        " 12.       Radeli\u0107 Milica    gr. ist.   Milosav            27   Trnjana",
        " 13.          \u201e    Jela          \"\u201e     Pere                7        M",
        "",
        " 14.          \u201e    Danka         \u201e           1\u00bb             4        tt",
        "",
        " 15,       Mitrovi\u0107 Stojanka    \u201e       t Anka             56   Majevac",
        " 16.           \u201e    Branka      \u201e       t \u0110or\u0111e            11         \u00bbt",
        " 17,                Radoje                   it             9         tt",
        " 18.           \u201e     Bogdan      \u201e           \u00abt            60   Brezika",
        " 19.       Gaji\u0161i\u0107 Lovro        \u201e       Mate               49   Mi\u0161kovaca",
    ]
    TITLE = "Nalog da se upu\u0107uje u logor 19 (ljudi, \u017eena i dece) Srba"

    def setUp(self):
        self.people = _by_serial(
            _parse(self.LINES, "223", self.TITLE, "knjiga1", "I", 533))

    def test_the_comma_is_read_as_the_number_it_is(self):
        self.assertEqual("serial", tables.cell_type("15,"))
        self.assertEqual("serial", tables.cell_type("102,"))

    def test_a_year_with_a_comma_is_still_a_year(self):
        """The one shape the widening could have taken, and does not: the
        rosters print "1942," as often as they print "1942.", and `cell_type`
        asks :data:`tables._YEAR` first for exactly this reason."""
        self.assertEqual("year", tables.cell_type("1942,"))

    def test_the_woman_the_comma_was_costing_is_exported(self):
        self.assertIn("15", self.people)
        self.assertEqual("Mitrovi\u0107", self.people["15"].surname)
        self.assertEqual("Stojanka", self.people["15"].given_name)
        self.assertTrue(schema.is_usable(self.people["15"]))

    def test_and_the_marks_under_her_name_her_family(self):
        for serial in ("16", "18"):
            with self.subTest(serial=serial):
                self.assertEqual("Mitrovi\u0107", self.people[serial].surname)

    def test_the_family_above_keeps_its_own(self):
        """The other half of the same claim: the mark is made to reach one line
        further back, not to reach further in general."""
        for serial in ("13", "14"):
            with self.subTest(serial=serial):
                self.assertEqual("Radeli\u0107", self.people[serial].surname)

    def test_a_row_that_names_nobody_still_names_nobody_below_it(self):
        """Serial 17 prints *Radoje* and nothing else -- no surname and no mark
        where one would stand -- so a lone token is filed as a surname and the
        row is refused.  Bogdan on the line under it inherits from Stojanka
        four lines up, not from Radoje, which is the antecedent rule of
        :class:`AnUnusableRecordIsNotAnAntecedent` holding inside a document
        where the marks are read out of two separate columns.
        """
        self.assertEqual("Radoje", self.people["17"].surname)
        self.assertIsNone(self.people["17"].given_name)
        self.assertFalse(schema.is_usable(self.people["17"]))
        self.assertEqual("Mitrovi\u0107", self.people["18"].surname)


class TheMarkSaysWhichHalfOfTheNameWasRepeated(unittest.TestCase):
    """Volume I's Br. 188, where the surname and the given name have a column
    each and the printer marks whichever of the two he did not set again.

    Most of these rosters set the whole name in one column and mark a repeated
    surname at the head of it.  Br. 188 does not: it gives the two halves
    separate columns, and it does not hold to one order.  Both shapes are four
    lines apart on the same page::

        41    Janko \u0110uri\u0107                    38
        42    Mirka        \u201e                 30
        44    Simi\u0107 Jefto                    20
        45        \u201e     Mika                 62

    Serial 42 is *Mirka \u0110uri\u0107* and serial 45 is *Simi\u0107 Mika*, and nothing but
    the side the mark stands on says so.  Two separate faults were losing this,
    and both had to go for either to help.

    The first is that both cells are typed ``name``, so
    :func:`linkkit.listparse._to_typed` joined them -- and dropped the mark on
    the way, which left *Mirka* standing alone to be filed as a surname and
    refused.  Br. 188, Br. 223 and Br. 231 are the three documents printed this
    way and between them they were losing a hundred and forty-six people.

    The second only becomes visible once the first is fixed.  A row that
    inherits takes the surname of the row above, and that row's own name order
    has not been settled yet: :func:`linkkit.listparse._fix_name_order` is a
    pass over the finished list, so at the moment serial 41 is stored it still
    reads surname *Janko*, given name *\u0110uri\u0107*.  Serial 42 was handed *Janko* and
    kept it, because the swap that puts \u0110uri\u0107 in the surname field runs
    afterward and has no reason to revisit the rows below.  The ending is
    therefore asked once more at the moment the surname is handed down; see
    :func:`linkkit.listparse._ending_marks_given_field`, which is now the one
    statement of that rule and is called from both places.

    The excerpt runs to twenty-two lines rather than the six the argument needs,
    because which columns are name columns is decided by a vote and six rows do
    not carry one: on the short excerpt the second name column is voted a place
    and the fault the class is about cannot arise.  See the note in
    :class:`AMarkCannotStandInTheMiddleOfAName` for the same difficulty met from
    the other end.
    """

    #: Lines 182 to 203 of ``knjiga1/documents/main-188.txt``, in their layout
    #: (the names constructed).
    LINES = [
        "29    Gavro Ra\u0161i\u0107                    57",
        "30    \u0110uri\u0107 Nikola                   78",
        "31    \u0110uri\u0107 Danka                    60",
        "32    Simi\u0107 Pavle                    45",
        "33        \u201e    Joka                  46",
        "34        \u201e    Lazo                  18",
        "35    Lazar Radonji\u0107                 65",
        "36    Jelka           \u201e              55",
        "37    Kata            \u201e              30",
        "38    Milojevi\u0107 Mladen               66",
        "39          \u201e         Stana          56",
        "40                    Ivo            12",
        "41    Janko \u0110uri\u0107                    38",
        "42    Mirka        \u201e                 30",
        "43    Vlajko \u201e                         1",
        "44    Simi\u0107 Jefto                    20",
        "45        \u201e     Mika                 62",
        "46        \u201e     Grozdana             22",
        "47        \u201e     \u017divan                 17",
        "48        \u201e     Petar                   2",
        "49    Babi\u0107 Stevan                    39",
        "50    Milka Babi\u0107                    38",
    ]
    TITLE = "Spiskovi 1.008 lica upu\u0107eni u koncentracioni logor Jasenovac"

    def setUp(self):
        self.people = _by_serial(
            _parse(self.LINES, "188", self.TITLE, "knjiga1", "I", 462))

    def test_the_mark_on_the_right_repeats_the_surname(self):
        self.assertEqual("\u0110uri\u0107", self.people["42"].surname)
        self.assertEqual("Mirka", self.people["42"].given_name)
        self.assertTrue(schema.is_usable(self.people["42"]))

    def test_the_mark_on_the_left_repeats_it_too(self):
        """The same claim from the other side, so that a fix keyed on the
        right-hand mark alone would not pass this class."""
        self.assertEqual("Simi\u0107", self.people["45"].surname)
        self.assertEqual("Mika", self.people["45"].given_name)

    def test_the_row_the_marks_point_at_is_read_the_way_it_ends(self):
        """Asserted on the antecedent itself, because this is what the second
        fault was about: if serial 41 comes out as a Janko, every row under it
        does too."""
        self.assertEqual("\u0110uri\u0107", self.people["41"].surname)
        self.assertEqual("Janko", self.people["41"].given_name)

    def test_and_the_row_between_them_that_names_nobody_is_skipped(self):
        """Serial 40 prints *Ivo* and an age and nothing else: the scan has
        lost the mark, so the row has half a name and is refused.  Serial 41
        prints its own name, and 42 under it inherits \u0110uri\u0107 rather than the
        *Ivo* that was the last surname field written."""
        self.assertEqual("Ivo", self.people["40"].surname)
        self.assertFalse(schema.is_usable(self.people["40"]))
        self.assertEqual("Milojevi\u0107", self.people["39"].surname)

    def test_the_ending_rule_is_stated_once(self):
        """The helper both call sites use, asked directly.  ``None`` is the
        answer that matters most: where the ending marks both fields or
        neither, it decides nothing and the row falls back to whatever the
        document as a whole does."""
        self.assertIs(True, listparse._ending_marks_given_field("Janko",
                                                                "\u0110uri\u0107"))
        self.assertIs(False, listparse._ending_marks_given_field("Simi\u0107",
                                                                 "Jefto"))
        self.assertIsNone(listparse._ending_marks_given_field("Radoje",
                                                              "Anka"))
        self.assertIsNone(listparse._ending_marks_given_field("Mitrovi\u0107",
                                                              "Radovanovi\u0107"))
        self.assertIsNone(listparse._ending_marks_given_field("Simi\u0107", ""))


class TheColumnTheMarkStandsInSaysWhichFieldItRepeats(unittest.TestCase):
    """Volume III's Br. 154, the Stara Gradi\u0161ka dental day-book.

    Every rule above asks what a repeat mark points *back* at.  This one asks
    what it points *down* at, which the mark's own column decides and which
    nothing was asking.  The day-book prints four columns -- the running
    number, the date, the patient's camp status, and the name, with the
    procedure last -- and it is the *status* that is dittoed, because a run of
    patients in a row are all ``zato\u010d.``::

        6873                  zato\u010d.               Ing. Levi           extr.
        6874                      >>                Gorup               pregl.
        6875                  vojni\u010dar             Kostanjac Lovro     otisak
        6876                  zato\u010d.               Asim                plomb.

    Serials 6874 and 6876 print the same thing about the name -- a bare
    surname, no given name -- and differ only in whether the status beside it
    was set again or marked.  They were coming out as different kinds of thing:
    *Asim* as a surname, and *Gorup* as the given name of a fabricated
    *Lukini\u0107 Gorup* assembled from the row two above.  The mark was being read
    as a statement about the surname because it is the first cell after the
    number, and no test asked which column that cell was in.

    Twenty rows of this document were composed that way, fifteen more in volume
    III's Prilog 16, and the same reading fabricated a surname wherever the
    scan ran a surname and a given name into one token -- ``Levi Mo\u0161o`` set as
    ``LeviMo\u0161o`` beside a dittoed father's name, ``\u0160olc Jure`` as
    ``\u0160olcJure`` beside a dittoed nationality.  All of them are now read as
    what the page prints.

    The rule is on the table's own column types, so it says nothing about how
    the marks are rendered and a re-OCR of these pages needs no change here.
    The excerpt is twenty-two lines because that is what it takes for the
    column vote to see the layout the whole document has; a shorter one types
    the fourth column differently and the fault cannot arise in it.
    """

    #: Lines 20 to 42 of ``knjiga3/documents/main-154.txt``, serials 6862-6883.
    LINES = [
        "6862        22.VI     zato\u010denik            Dr Rosenfeld        plomba",
        "6863                     \u00bb                 Danon               pregled",
        "6864                     \u00bb                 Hasanagi\u0107 Huso        \"",
        "",
        "6865                  zastavnik            Djemalji\u0107 Halid     proba",
        "6866                  du\u017enostnik           Halili\u010d Ramiz       \u010di\u0161\u0107enje",
        "6867                  zato\u010d.               Dr Lonardi Beni     le\u010denje",
        "6868                  rojnik               Stankovi\u010d Ante         \u00bb",
        "6869                  zato\u010d.               Pavi\u010di\u0107 Stipan      pregled",
        "6870                     I*                Dr Mati\u0107 Rafo           it",
        "6871                      I\u00bb               Pucelj Anton            ti",
        "6872        23.VI     ust. du\u017enos.         Lukini\u0107 Vera        \u010di\u0161\u0107enje",
        "6873                  zato\u010d.               Ing. Levi           extr.",
        "6874                      >>               Gorup               pregl.",
        "6875                  vojni\u010dar             Kostanjac Lovro     otisak",
        "6876                  zato\u010d.               Asim                plomb.",
        "6877                     }J                Mar\u010di\u0107 Milan        pregl.",
        "6878                     M                 Bauer                     \u00bb",
        "6879                     11                Stoji\u0107 Branko          Jf",
        "6880                  du\u017enos.              Radi\u010devi\u0107           cimentira",
        "6881                  zato\u010d.               Radan               pregl.",
        "6882                  gdja.                Weis Ela               it",
        "6883                  Uprav, samov.        Pe\u0161ki\u0107 Suljo        le\u010denje",
    ]
    TITLE = ("DEO KNJIGE ZUBNE AMBULANTE KONCENTRACIONOG LOGORA "
             "STARA GRADI\u0160KA")

    def setUp(self):
        self.people = _by_serial(
            _parse(self.LINES, "154", self.TITLE, "knjiga3", "III", 288))

    def test_the_excerpt_reproduces_the_documents_own_columns(self):
        """The premise of everything below, asserted rather than assumed: the
        fourth column is the name and the mark stands in the third, which the
        table types as the status it holds on the rows that print one."""
        book = SimpleNamespace(id="knjiga3", volume="III")
        seg = SimpleNamespace(key="test", number="154", series="main",
                              chapter="", title=self.TITLE, printed_page=288,
                              signature="Arhiv VII", start_pdf_page=1)
        _recs, report = listparse.parse_document(book, seg, self.LINES,
                                                 [len(self.LINES)])
        self.assertEqual(["serial", "occupation", "name", "occupation"],
                         report["layout"][0]["types"])

    def test_a_marked_status_does_not_hand_down_a_surname(self):
        """The row the defect was reported on.  *Gorup* is what the page
        prints and all it prints, so it is the surname; the *Lukini\u0107* two rows
        up has nothing to do with this patient."""
        self.assertEqual("Gorup", self.people["6874"].surname)
        self.assertIsNone(self.people["6874"].given_name)
        self.assertNotIn("surname_inherited", self.people["6874"].flags)

    def test_and_reads_the_same_as_the_row_that_spells_the_status_out(self):
        """Serial 6876 prints ``zato\u010d.`` where 6874 prints the mark, and the
        two rows print the same kind of name.  That they now agree is the whole
        of the fix."""
        self.assertEqual("Asim", self.people["6876"].surname)
        self.assertIsNone(self.people["6876"].given_name)
        for serial in ("6874", "6876"):
            with self.subTest(serial=serial):
                self.assertFalse(schema.is_usable(self.people[serial]))

    def test_the_rows_that_print_a_whole_name_are_untouched(self):
        """Nothing here is a claim about the rows that print both halves --
        including 6864, whose status is marked too."""
        self.assertEqual("Hasanagi\u0107", self.people["6864"].surname)
        self.assertEqual("Huso", self.people["6864"].given_name)
        self.assertEqual("Lukini\u0107", self.people["6872"].surname)
        self.assertEqual("Vera", self.people["6872"].given_name)

    def test_the_three_column_types_that_can_carry_a_surname_mark(self):
        """The rule stated as the parser states it.  ``name`` is the mark in
        the name column; ``other`` is the narrow column volume II's Br. 355 and
        Br. 356 print for no purpose but to hold it; ``serial`` is that same
        column where the geometry read it as part of the running number, which
        is never itself repeated.  ``occupation`` -- the day-book's status --
        and every other field type are outside it."""
        self.assertEqual({"name", "other", "serial"},
                         set(listparse._MARK_MAY_MEAN_THE_SURNAME))


if __name__ == "__main__":
    unittest.main()
