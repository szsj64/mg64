# -*- coding: utf-8 -*-
"""The work-group column, the label it dittoes, and the fate it was hiding.

Volume II's Br. 356 is a roster of 3,205 Jasenovac prisoners and the only large
document in the corpus with a labor-group column.  It sets the caption *grupa*
once, in its first row, and for the three thousand rows below it prints a repeat
mark where the caption stood and the unit beside it:

    59. Kamhi Leon, Jakoba             grupa IX.
    60.    "     Isak, Avrama              "   IX.

The mark repeats the *label*, not the value.  Where the scan resolved the two
into separate cells ``listparse._to_typed`` already dropped it; where it ran
them into one cell -- which happens whenever the printer set them close together
-- the whole cell was stored, and **239 records carried a work group of "" E" or
"» V" or "' " IX"**.

Beside that, for roughly one row in ten the roster states what became of the
man, in the same column and with no caption of its own: ``V. (Likvidiran
5.XI.44.)``, ``III. -- Otpusten 30.IV.44``, ``IX.b. Objesen 21.IX.44``,
``Otpusten`` alone where the man had no unit.  **310 records were storing such a
statement as the name of a labor unit** while their ``fate`` field stayed
empty; the document contributed exactly one fate to the corpus.

Fixing both took the column from **478 distinct values to 34**, every one of
them a unit the roster prints, withdrew 134 unreadable cells, corrected 614, and
raised the corpus fate count from 608 to 908 without losing a single fate that
had been read before.

The caption has a third way of going wrong, and it costs a field the column has
nothing to do with.  On the pages where the scan sets *grupa* a column to the
left of where it belongs, the word lands in the column the type vote calls
``name``, is inherited from there by every repeat mark below it, and is then
joined to the name recovered from the serial cell: **138 records read "Kosor
Mato, Pere grupa"**, and because "Pere grupa" is not a patronymic, **134
fathers' names were cleared**.

What the fix must *not* do has a class of its own below: the remainder of a
split cell is a fate only where :mod:`linkkit.fate` -- the same vocabulary every
analysis in the package reads this field with -- says it is one.  The column
also holds trades, place names, a dagger and a date, and scanning debris.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse, tables


#: Br. 356's serials 204--244, quoted exactly as ``pdftotext -layout`` renders
#: them, spacing included.  A run this long rather than a handful of rows
#: because the column anchors are resolved from the density of the page: too
#: few lines and the group column is never separated from the name column, and
#: the test would pass while proving nothing.  The block was chosen because it
#: happens to contain every case at once -- plain units, the ``U.B.`` hospital
#: code, a dittoed label fused to its value, a fate in brackets, a fate after a
#: dash, a fate with no unit beside it, and two cells that are pure debris.
ROSTER = [
    "204. Vidak Rade, Savin                             Otpu\u0161ten",
    "205. Hammer Robert, Zvonimira           \u201e    E.",
    "206. Hammer Otto, Leonarda              \u201e    IV.",
    "207. Hammer Kurt, Leonarda              \u201e    V.",
    "208. Haemmer Ervin, Albina              \u201e    III.",
    "209. Kerner Branimir, Vilima            \u201e    IXb. Likvidiran 5.XI.44.",
    "210. Hofmann Vladimir, Ignaca           \u201e    E.",
    "211. Hofmann Branko, Vladimira          \u201e    VII.",
    "212. Stojakovi\u0107 Mile, Vuka\u0161a          \u201e,   V.",
    "213. Tomicki Goran, Dragoljuba          \u201e    E.",
    "214. Pavi\u0107 Mile, Jove                   \u201e    II.",
    "215. Funk Mario, Mojsija                \u201e    I.",
    "216. Hirsch Jakob, Ernsta               \u201e    IV.",
    "217. Mati\u0161i\u0107 Pavao, Antuna              \u201e    E\u2014 Otpu\u0161ten 26.7.44.",
    "218. Mati\u0161i\u0107 Andrej, Antuna     ?       ,    E\u2014",
    "219. Crnobarevi\u0107 Vukan, Rado\u0161a          \u201e    V.",
    "220. Crnogorac Ljubomir                 \u201e    I.",
    "221. Dragojevi\u0107 Stojam, Branka          \u201e    X.",
    "222. Dragojevi\u0107 Gavro, Ilijin           \u201e    U.B.",
    "223. Kraus Edo, Bernarda                \u201e    I.",
    "224. Fras Velimir, Gerharda             \u201e    I.",
    "225. Fras Darko, Karla                  \u201e    II.",
    "226. Hrastar Bernard, Antuna                        Odpu\u0161ten",
    "227. Weinberg Ing. Imre, Leona          \u201e    I.",
    "228. Weinberg Andrej, Leona             \u201e    I.",
    "229. Kne\u017eevi\u0107 Stevan, Pejin             \u201e    III. Likvidiran 5.XI.44.",
    "230. Lukanac Radoslav, Ivanov           \u201e    U.B. \u2014 Otpu\u0161ten 28.VIII.1944.",
    "231. Radmani\u0107 Stipan, Pavlov            \u201e    I.",
    "232 Radmani\u0107 Stipe, Gavrin              \u201e    IV.",
    "233. Peji\u0107 Goran, Mile                   \u201e    E.",
    "234. Milo\u0161evi\u0107 Vojo, Lazin              \u201e    III.",
    "235. Dukan \u0110uro, Mitrin                 \u201e    III. \u2014 Likvidiran 5.XI.44.",
    "236. Kos\u0458evi\u0107 Mirko, Milanov            \u201e    E.",
    "237. Rogulji\u0107 Mato                      \u201e    III.",
    "238. Marjani\u0107 Pero, Radoslava ;         \u201e    I.",
    "239. Bjelovi\u0107 Vuka\u0161, Lazara             \u201e    X.",
    "240. Szentkuti Bruno, Ladislava         \u201e    IX-b",
    "241. Kova\u010d Lajos Imre                   \u201e    I.",
    "242. Kova\u010di\u0107 Pero, Leopolda             \u201e    V.    \u2014 Otpu\u0161ten 28.VIII.1944.",
    "243. Popovi\u0107 Rajko                       \u201e    V.",
    "244. Kosanac Stanoje                    \u201e    III.",
]


def _parse(lines=ROSTER):
    """Run the real parser over the block and return its people.

    Whole-parser rather than a unit call, because what is under test is the
    ditto resolver and that depends on a column typing decided several steps
    earlier.  ``book`` and ``segment`` are stood in for; the parser copies
    labels off them and reads nothing else.
    """
    book = SimpleNamespace(id="knjiga2", volume="II")
    seg = SimpleNamespace(key="test", number="356", series="main", chapter="",
                          title="Spisak od 3.205 logora\u0161a koncentracionog "
                                "logora Jasenovac",
                          printed_page=791, signature="", start_pdf_page=1)
    recs, _report = listparse.parse_document(book, seg, lines, [len(lines)])
    return recs


def _by_serial(recs, serial):
    return next(r for r in recs if r.serial == serial)


class TheRepeatMarkStandsForTheLabel(unittest.TestCase):
    """"\u201e IX" is the caption dittoed and the unit printed, not a unit called ""\u201e IX"."""

    def test_the_word_itself_is_taken_off(self):
        self.assertEqual(tables.read_work_group("grupa IX.")[0], "IX")
        self.assertEqual(tables.read_work_group("gr. V")[0], "V")

    def test_and_so_is_a_mark_standing_in_for_it(self):
        for cell in ("\u201e E.", "\u00bb V.", ",, II.", ">> VI", "\u201e   IX.b."):
            with self.subTest(cell=cell):
                self.assertIsNotNone(tables.read_work_group(cell)[0])

    def test_and_so_is_the_debris_the_mark_decays_into(self):
        """None of these occurs often enough for `ditto_vocabulary` to learn it.

        They are stepped over on their shape and not on a list of readings: the
        label's *position* holds either a word or a mark, and anything made of
        punctuation is standing in that position rather than filling the column.
        A future re-scan will mangle the mark differently and this still works.
        """
        for cell, unit in (("' \u201e IX", "IX"), ("',\u00bb IX", "IX"),
                           (">, IXb", "IXb"), (">. E", "E"), (">\u2022 E", "E"),
                           ("\u00bb \u00ab E", "E"), ("\u2022 \u201e IX.b", "IX.b"),
                           ("\u2022> IX.a", "IX.a"), ("* V", "V")):
            with self.subTest(cell=cell):
                self.assertEqual(tables.read_work_group(cell)[0], unit)

    def test_the_whole_document_reads_as_one_of_its_own_units(self):
        recs = _parse()
        self.assertEqual(_by_serial(recs, 205).work_group, "E")
        self.assertEqual(_by_serial(recs, 212).work_group, "V")
        self.assertEqual(_by_serial(recs, 222).work_group, "U.B")
        self.assertEqual(_by_serial(recs, 240).work_group, "IX-b")


#: Br. 356's serials 3144--3183, exactly as ``pdftotext -layout`` renders them.
#: A second page of the same roster, quoted separately because of its last two
#: lines: the caption *grupa*, which this document prints at the head of each of
#: its fifty pages, has been scanned a column to the left of where it belongs
#: and lands in the column the type vote calls ``name``.  The vote is not wrong
#: -- that column carries genuine name fragments on other pages, "\u201e Rudolf,
#: Leonarda" three lines from the top of this one -- and four cells of a word
#: were never going to overturn fifty-nine of a name.
#:
#: Forty lines is far short of what the whole document gives the column
#: geometry, and the shortfall shows: parsed on its own this block leaves the
#: unit welded to the name on rows the full parse separates cleanly.  That is
#: the same limit the block above is chosen to avoid and it is left in view
#: here rather than papered over, because no shorter quotation reproduces the
#: caption landing in the name column at all.  The two rows the tests below
#: name are the two the full parse also flags, and they carry there exactly
#: what they carry here.
CAPTION_TO_THE_LEFT = [
    '3144. Grabnik Mirko, Leopolda             \u201e V.',
    '3145. Kaufmann Ervin, Leonarda            \u201e VII. (Likvidiran)',
    '3146.        \u201e      Rudolf, Leonarda      \u201e   IX.a. (Likvidiran)',
    '3147.        \u201e      Zvonimir, Ignaca      ,, I-',
    '3148. Grbac Simo, Lazara                  \u201e E.',
    '3149. Rup\u010di\u0107 Branko, Stanoja              \u201e E.',
    '3150. Krpanec Pero, Ambroza               \u201e   IX.a.',
    '3151. Kozica Milan, Pavla                 ,, I.',
    '3152. Kozica Rajko, Nikole                \u201e " H-',
    '3153. Rabi\u0107 Gojo, Marka                   \u201e E.',
    '3154. Rabi\u0107 Stojan, Mile                  \u201e E.',
    '3155. Lukin Radoje, Dimitra               \u201e E.',
    '3156. Radonovi\u0107 Pavle, Ante               \u201e III.     + 28.VII.44.',
    '3157. Gutaji\u0107 Vukan, Laze                 \u201e I.',
    '3158. Kosori\u0107 Radomir, Ljube              \u201e   IX.b.',
    '3159. Kozomara Lazar, Lazara              \u201e   III.',
    '3160. Kozomara Simo, Rade                 \u201e   IX.b.',
    '3161. Ko\u0161ak Branimir, Zlatka               \u201e U.B. (Ubijen X.1944.)',
    '3162. Crnoglavac Jakov, Dragana            \u201e V.',
    '3163. Pellegrin Matteo, Antona             \u201e II.     (Likvidiran)',
    '3164. Pa\u017ei Svetozar, Dimitra               \u201e V.',
    '3165. Grabov\u010devi\u0107 Ivan, Gabriela           \u201e V.',
    '3166. Stefanovi\u0107 Velimir, Mile             \u201e V.',
    '3167. Ra\u0161ki Robert, Antuna                 \u201e V.',
    '3168. Kati\u0107 Vojin, Nikole                  \u201e   V.',
    '3169. Bunkovi\u0107 Josip, Ignaca               \u201e V.',
    '3170. Gruba\u010d Mirko, Marka                  \u201e   II.',
    ' 3171. Ko\u017eul Stipe, Grgura                     V.',
    ' 3172. Mar\u010di\u0107 Pavle, Mate                  \u201e   IX.',
    ' 3173. Kostanjak Vinko, Matije             \u201e   IX.',
    ' 3174. Petra\u010d Luka, Toma\u017ea                     V.',
    ' 3175. Vrabec Albert, Ante,                .. IX.     (Poginuo) 22.IV.45.',
    ' 3176. Kraji\u0107 Martin, Luke                 \xbb, v-',
    ' 3177. Kuzmin Slavomir, Antuna                 L',
    ' 3178. Kaufmann Rudolf, Leona              \u201e   IV.',
    ' 3179. Kova\u010devi\u0107 Zlatko, Gabriela          \u201e   VIII.',
    ' 3180. Kaufmann Zdenko, Ignaca             \u201e   I.',
    ' 3181. Lepoja Ivo, Mihala                  \u201e   X.',
    '3182. Jovi\u010devi\u0107 Gojko, Pavla            grupa   E.',
    '3183. Grab\u0161ek Valerij, Stipe               \u201e    IX.',
]


class TheCaptionAtTheHeadOfEachPage(unittest.TestCase):
    """The word "grupa" is a label; nobody in these volumes is called one.

    The label is read by *position* inside the group column -- that is what
    `read_work_group` does and the class above tests -- but this is the case
    where the word never reaches the group column to be read there.  Stored
    instead as the name its column stated, it is inherited by every repeat mark
    under it, and the row builder then joins it to the name it recovered from
    the serial cell.  138 men came out as "Kosor Mato, Pere grupa", and since
    "Pere grupa" is not a patronymic, 134 fathers' names were cleared.
    """

    def test_the_label_alone_is_recognized(self):
        for cell in ("grupa", "Grupa", "GRUPA", " grupa ", "grupa.", "gr.",
                     "gr"):
            with self.subTest(cell=cell):
                self.assertTrue(tables.is_group_label(cell))

    def test_a_label_with_a_unit_beside_it_is_not_a_label_alone(self):
        """That cell states a value and belongs to the group column, where
        `read_work_group` has already read it."""
        for cell in ("grupa IX.", "gr. V", "grupa E.", "grupa Otpu\u0161ten"):
            with self.subTest(cell=cell):
                self.assertFalse(tables.is_group_label(cell))

    def test_a_name_is_never_a_label(self):
        for cell in ("Grubi\u0161i\u0107", "Gruja", "Grubor Ilija, Petra", "Grgi\u0107",
                     "", "   "):
            with self.subTest(cell=cell):
                self.assertFalse(tables.is_group_label(cell))

    def test_the_caption_does_not_reach_the_name(self):
        for r in _parse(CAPTION_TO_THE_LEFT):
            with self.subTest(serial=r.serial):
                self.assertNotIn("grupa", (r.name_raw or "").lower())

    def test_the_patronymic_it_was_costing_comes_back(self):
        """"Jovi\u010devi\u0107 Gojko, Pavla grupa" left no patronymic to read;
        "Jovi\u010devi\u0107 Gojko, Pavla" leaves one."""
        recs = _parse(CAPTION_TO_THE_LEFT)
        self.assertEqual(_by_serial(recs, 3182).father_name, "Pavla")
        self.assertEqual(_by_serial(recs, 3183).father_name, "Stipe")

    def test_dropping_the_caption_drops_the_cell_and_not_the_record(self):
        rec = _by_serial(_parse(CAPTION_TO_THE_LEFT), 3182)
        self.assertEqual(rec.surname, "Jovi\u010devi\u0107")
        self.assertEqual(rec.given_name, "Gojko")
        self.assertEqual(rec.work_group, "E")
        self.assertIn("name_column_not_a_name", rec.flags)


class ACellThatIsNotAUnitIsWithdrawn(unittest.TestCase):
    """Refusing is not the same as resolving; the difference is the whole point."""

    def test_pure_debris_states_no_unit(self):
        for cell in ("*x-", "j1-", "f?-", "TT ^ %", "M rv \u00ab i", "\u2022> -", "}"):
            with self.subTest(cell=cell):
                self.assertIsNone(tables.read_work_group(cell)[0])

    def test_a_row_with_no_unit_inherits_none(self):
        """The resolver hands on every value it stores, so anything admitted
        here would not fabricate one work group -- it would fabricate one for
        every row beneath it until the next legible cell.  Serials 204 and 226
        print no unit; the rows above them print "III" and "II", and neither
        reaches them.
        """
        recs = _parse()
        self.assertEqual(_by_serial(recs, 225).work_group, "II")
        self.assertIsNone(_by_serial(recs, 226).work_group)
        self.assertEqual(_by_serial(recs, 227).work_group, "I")
        self.assertIsNone(_by_serial(recs, 204).work_group)

    def test_a_name_that_bled_into_the_column_is_refused_whole(self):
        """Sixteen rows have the name column overflowing into this one.  The
        unit is legible at the end of them, but reading past a name to find it
        would be the parser deciding where a cell it cannot segment begins."""
        self.assertIsNone(tables.read_work_group("Joso, Ivana \u201e III")[0])
        self.assertIsNone(tables.read_work_group("Milorad, Mihajla \u201e VIII")[0])

    def test_dropping_the_cell_drops_the_cell_and_not_the_record(self):
        rec = _by_serial(_parse(), 226)
        self.assertEqual(rec.surname, "Hrastar")
        self.assertEqual(rec.given_name, "Bernard")
        self.assertEqual(rec.father_name, "Antuna")


class TheColumnAlsoHoldsAFate(unittest.TestCase):
    """One column, two things; the roster gives the second no caption at all."""

    def test_a_fate_in_brackets_after_the_unit(self):
        unit, rest = tables.read_work_group("V. (Likvidiran 5.XI.44.)")
        self.assertEqual(unit, "V")
        self.assertEqual(rest, "Likvidiran 5.XI.44")

    def test_a_fate_after_a_dash(self):
        unit, rest = tables.read_work_group("U.B. \u2014 Otpu\u0161ten 28.VIII.1944.")
        self.assertEqual(unit, "U.B")
        self.assertEqual(rest, "Otpu\u0161ten 28.VIII.1944")

    def test_both_halves_reach_their_own_field(self):
        rec = _by_serial(_parse(), 230)
        self.assertEqual(rec.work_group, "U.B")
        self.assertEqual(rec.fate, "Otpu\u0161ten")
        self.assertEqual(rec.fate_date, "28.VIII.1944")

    def test_the_date_is_separated_from_the_word(self):
        rec = _by_serial(_parse(), 209)
        self.assertEqual(rec.work_group, "IXb")
        self.assertEqual(rec.fate, "Likvidiran")
        self.assertEqual(rec.fate_date, "5.XI.44")

    def test_a_fate_with_no_unit_beside_it_is_still_read(self):
        """Some men have an outcome and no group.  The unit half being absent
        is not a reason to drop the half that is there."""
        rec = _by_serial(_parse(), 204)
        self.assertIsNone(rec.work_group)
        self.assertEqual(rec.fate, "Otpu\u0161ten")

    def test_the_label_does_not_travel_with_it(self):
        """"grupa   Otpusten" -- the caption printed, the unit not."""
        self.assertEqual(tables.read_work_group("grupa Otpu\u0161ten"),
                         (None, "Otpu\u0161ten"))


class OnlyTheFateVocabularyDecidesWhatIsAFate(unittest.TestCase):
    """The remainder is as likely to be a trade or a village as an outcome."""

    def test_a_trade_in_brackets_is_not_a_fate(self):
        for cell in ("I. (remenar)", "IV. (Kroja\u010d)", "IV. (Tokar)",
                     "I.B.S. (automehani\u010dar)", "I. (Strojobravar)"):
            with self.subTest(cell=cell):
                _unit, rest = tables.read_work_group(cell)
                self.assertEqual(listparse.fate.classify(rest),
                                 listparse.fate.UNKNOWN)

    def test_a_place_in_the_column_is_not_a_fate(self):
        for cell in ("St. Gradi\u0161ka", "V. Dubica", "(Dubica)",
                     "Otpremljen u St. Gradi\u0161ku"):
            with self.subTest(cell=cell):
                _unit, rest = tables.read_work_group(cell)
                self.assertEqual(listparse.fate.classify(rest),
                                 listparse.fate.UNKNOWN)

    def test_a_dagger_and_a_date_are_left_unread(self):
        """"IX.b. + 25.VII.1944" is the roster's mark for a death on that date.

        Reading it would mean the parser deciding that a "+" means "died",
        which is a convention this corpus nowhere states.  The unit is taken and
        the rest is left where a reader can see it, in ``row_raw``.
        """
        unit, rest = tables.read_work_group("IX.b. + 25.VII.1944")
        self.assertEqual(unit, "IX.b")
        self.assertEqual(listparse.fate.classify(rest), listparse.fate.UNKNOWN)

    def test_a_spelling_the_vocabulary_does_not_carry_is_left_unread(self):
        """``Odpusten`` for ``Otpusten``, ``U bjekstvu``, ``Spasen``, ``Likv.``.

        Each states an outcome and none of them is in :mod:`linkkit.fate`'s
        lists, so each is withheld rather than guessed at here.  Widening those
        lists would move records in all ten sources at once and is a decision
        for that module, not for this column.
        """
        self.assertIsNone(_by_serial(_parse(), 226).fate)
        for word in ("U bjekstvu", "Spa\u0161en", "Likv. 5.XI.44"):
            with self.subTest(word=word):
                self.assertEqual(listparse.fate.classify(word),
                                 listparse.fate.UNKNOWN)


class OneVocabularyForTheColumn(unittest.TestCase):
    """The units are the roster's own, and the same list does both jobs."""

    def test_the_units_the_roster_prints(self):
        for cell in ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX",
                     "X", "IX.a", "IX.b", "IX-b", "IXa", "IXb", "E", "K",
                     "U.B", "B.S", "I.B.S", "VII.B.S"):
            with self.subTest(cell=cell):
                self.assertEqual(tables.read_work_group(cell)[0], cell)

    def test_the_two_lettered_units_are_the_ones_the_roster_expands(self):
        """"U.B. (Ustaska bolnica" and "I.B.S. (Brzi sklop)" -- the roster
        itself says what the abbreviations are, once each, and those are the
        only lettered codes admitted."""
        self.assertEqual(tables.read_work_group("U.B. (Usta\u0161ka bolnica")[0],
                         "U.B")
        self.assertEqual(tables.read_work_group("I.B.S. (Brzi sklop)")[0],
                         "I.B.S")

    def test_a_letter_that_is_not_one_of_them_is_not_a_unit(self):
        for cell in ("Z", "O", "L", "Y", "J", "H", "CK"):
            with self.subTest(cell=cell):
                self.assertIsNone(tables.read_work_group(cell)[0])

    def test_the_same_list_votes_the_column_and_reads_its_cells(self):
        """Two lists for one field drift apart -- see the head of `fate.py` for
        what that cost the last time it happened."""
        self.assertEqual(tables.cell_type("grupa IX."), "group")
        self.assertEqual(tables.cell_type("IX.b"), "group")
        self.assertEqual(tables.read_work_group("IX.b")[0], "IX.b")

    def test_an_empty_cell_states_nothing(self):
        self.assertEqual(tables.read_work_group(""), (None, ""))
        self.assertEqual(tables.read_work_group("   "), (None, ""))


if __name__ == "__main__":
    unittest.main()
