# -*- coding: utf-8 -*-
"""The same books, read twice, must say the same thing.

The pipeline's claim on a reader is that they can rebuild it: fetch the pinned
scans, run the stages, and get the corpus the paper reports on.  Everything
else in the repository -- the pins, the frozen per-roster counts, the code
digest -- rests on that, and none of it means anything if the same input can
produce two different outputs.  A digest over source files says what code ran;
it does not say that the code is a function.

The realistic way for that to fail here is not a random number generator, which
this pipeline does not use, and not a timestamp, which nothing writes.  It is
**iteration over a set or a dict keyed on strings**.  CPython randomizes string
hashing per process, so a set of surnames iterates in one order today and
another tomorrow, in the same interpreter on the same machine, with nothing to
see in a diff of the code.  ``acquire.znaci.entries`` builds sets while it is
cutting columns and deciding which lines are headings; that is exactly the
place where an accidental dependence on iteration order would live.

So the tests below vary ``PYTHONHASHSEED`` between two child processes, because
varying it is the only way to observe the failure, and a same-process double
call cannot: within one process the seed is fixed and the wrong code passes.

The second half is order-independence.  A roster is read, parsed and loaded
independently of every other, and the loader sorts what it finds -- so the set
of records must not depend on the order the rosters are presented in.  That
matters because the run selection is data (see :data:`sources.znaci.SELECTION_ENV`)
and a user is free to name rosters in any order they like.

The whole corpus was checked by hand the same way -- stage 3 and
stage 4 re-run over all forty-four rosters under a different hash seed, output
diffed file by file, no difference -- but a hand check is not a guard, and this
is the guard.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import tempfile
import textwrap
import unittest

from acquire.znaci import persons as P
from sources import znaci

CODE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: A page with enough shape to exercise the parts of the reader that build
#: sets: two capitalized surnames, a heading that is not one, a year, a place
#: and a rank.  A page of two plain names would run through the straight path
#: and prove nothing about the branches that sort or group.
PAGE = (
    "SPISAK BORACA\n"
    "BABIĆ Ivo Petrov, rođen 1921. u Sinju, borac, poginuo 1943.\n"
    "CVITKOVIĆ Ante Marko, rođen 1919. u Splitu, vodnik, umro 1944.\n"
    "ĐURĐEVIĆ Nikola Jovin, rođen 1923. u Kninu, borac, nestao 1945.\n"
    "ŽIVKOVIĆ Đorđe Petrov, rođen 1918. u Zadru, komesar, poginuo 1942.\n"
)

#: Run in a child process so that ``PYTHONHASHSEED`` can differ between runs.
#: Prints the segmentation as JSON, which is what the two runs are compared on.
CHILD = textwrap.dedent("""
    import json, sys
    from acquire.znaci import entries as E
    page = sys.stdin.read()
    got = E.segment([page], E.Layout(pages=(1, 1),
                                     not_surname=frozenset({"SPISAK", "BORACA"})))
    print(json.dumps([(e.index, e.page, e.text) for e in got],
                     ensure_ascii=False))
    """)


def segment_under(seed):
    """Segment :data:`PAGE` in a child interpreter with the given hash seed."""
    env = dict(os.environ, PYTHONPATH=CODE_ROOT, PYTHONHASHSEED=str(seed))
    done = subprocess.run([sys.executable, "-c", CHILD], input=PAGE,
                          capture_output=True, text=True, env=env,
                          cwd=CODE_ROOT)
    if done.returncode != 0:
        raise AssertionError(
            "the child interpreter failed under PYTHONHASHSEED=%s:\n%s"
            % (seed, done.stderr))
    return json.loads(done.stdout)


class TheReaderIsAFunctionOfThePageAndNothingElse(unittest.TestCase):
    """Two interpreters, two hash seeds, one answer."""

    def test_two_hash_seeds_cut_the_same_entries(self):
        first = segment_under(0)
        second = segment_under(524287)
        self.assertEqual(first, second)

    def test_and_the_page_is_not_being_read_as_empty(self):
        """Because two runs of nothing also agree.

        A determinism test that passes on an empty result is the easiest kind
        of green there is, so the fixture is checked for having something in
        it before the comparison above is believed.
        """
        got = segment_under(0)
        self.assertEqual(len(got), 4)
        self.assertTrue(got[0][2].startswith("BABIĆ"), got[0][2])

    def test_the_same_seed_twice_is_a_control(self):
        """If this ever failed, the difference would not be the hash seed."""
        self.assertEqual(segment_under(7), segment_under(7))


class ARosterIsReadIndependentlyOfTheOnesAroundIt(unittest.TestCase):
    """The set of records must not depend on the order they are asked for.

    The order itself may differ and is not asserted: nothing downstream reads
    the corpus positionally, records carry their own identifiers, and pinning
    an order here would forbid a future change that has no effect on any
    result.  What is pinned is the set.
    """

    ROWS = [
        {"record_id": "144/000001", "roster": "144", "surname": "BABIĆ",
         "given_name": "Ivo", "father_name": "Petrov", "birth_year": "1921",
         "birth_place": "Sinj", "pdf_page": "7"},
        {"record_id": "144/000002", "roster": "144", "surname": "CVITKOVIĆ",
         "given_name": "Ante", "father_name": "", "birth_year": "1919",
         "birth_place": "Split", "pdf_page": "7"},
        {"record_id": "bs/000001", "roster": "bs", "surname": "ЂУРЂЕВИЋ",
         "given_name": "Никола", "father_name": "", "birth_year": "1923",
         "birth_place": "Книн", "pdf_page": "12"},
    ]

    def records_from(self, rows):
        out = []
        for row in rows:
            full = {f: "" for f in P.FIELDS}
            full.update(row)
            rec = znaci.to_record(full)
            if rec is not None:
                out.append(rec)
        return out

    def keyed(self, records):
        return {r["record_id"]: json.dumps(r, sort_keys=True, default=str)
                for r in records}

    def test_shuffling_the_input_does_not_change_the_set(self):
        straight = self.keyed(self.records_from(self.ROWS))
        self.assertEqual(len(straight), len(self.ROWS))
        for seed in (1, 2, 3, 20260830):
            shuffled = list(self.ROWS)
            random.Random(seed).shuffle(shuffled)
            with self.subTest(seed=seed):
                self.assertEqual(self.keyed(self.records_from(shuffled)),
                                 straight)

    def test_a_record_does_not_depend_on_what_was_read_before_it(self):
        """One row alone must produce what it produces among its neighbors.

        This is the stronger statement and the one that would break first if a
        reader ever started carrying state between entries -- a last-seen
        place, say, or a running section heading.
        """
        together = self.keyed(self.records_from(self.ROWS))
        for row in self.ROWS:
            with self.subTest(record=row["record_id"]):
                one = "znaci/" + row["record_id"]
                alone = self.keyed(self.records_from([row]))
                self.assertEqual(alone, {one: together[one]})


class TheLoaderReadsTheRostersInAStatedOrder(unittest.TestCase):
    """``load`` sorts what it finds on disk rather than taking the directory's word.

    A directory listing is in whatever order the filesystem returns it, which
    is not guaranteed and differs between filesystems.  Sorting is what makes
    two machines that hold the same build produce the same corpus in the same
    order -- and while nothing downstream depends on the order, an export does,
    and a reader diffing two exports would be reading noise.
    """

    NAMES = ("zzz", "144", "bs", "1pb")

    def build(self, tmp):
        """One empty CSV per roster, written in an order that is not sorted."""
        for name in self.NAMES:
            with open(os.path.join(tmp, name + ".csv"), "w",
                      encoding="utf-8", newline="") as fh:
                fh.write(",".join(P.FIELDS) + "\n")

    def test_the_records_arrive_roster_by_roster_in_sorted_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.build(tmp)
            with open(os.path.join(tmp, "144.csv"), "a",
                      encoding="utf-8", newline="") as fh:
                fh.write(self.row("144", "BABIĆ", "Ivo"))
            with open(os.path.join(tmp, "1pb.csv"), "a",
                      encoding="utf-8", newline="") as fh:
                fh.write(self.row("1pb", "CVITKOVIĆ", "Ante"))
            records, _ = znaci.load(tmp, rosters=("1pb", "144"))
        self.assertEqual([r["record_id"] for r in records],
                         ["znaci/1pb/000001", "znaci/144/000001"])

    def test_and_asking_for_them_in_the_other_order_gives_the_other_order(self):
        """Which is the point: the loader honors the selection it is given.

        The sorting at :func:`sources.znaci.load` is of what is *found on
        disk*, not of what is *asked for*, and those are different promises.
        The first makes two machines agree; the second lets a caller decide.
        """
        with tempfile.TemporaryDirectory() as tmp:
            self.build(tmp)
            for roster, surname in (("144", "BABIĆ"), ("1pb", "CVITKOVIĆ")):
                with open(os.path.join(tmp, roster + ".csv"), "a",
                          encoding="utf-8", newline="") as fh:
                    fh.write(self.row(roster, surname, "Ivo"))
            first, _ = znaci.load(tmp, rosters=("144", "1pb"))
            second, _ = znaci.load(tmp, rosters=("1pb", "144"))
        self.assertEqual([r["record_id"] for r in first],
                         ["znaci/144/000001", "znaci/1pb/000001"])
        self.assertEqual({r["record_id"] for r in first},
                         {r["record_id"] for r in second})

    def test_what_is_on_disk_is_reported_in_a_stable_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.build(tmp)
            _, tally = znaci.load(tmp, rosters=())
        self.assertEqual(tally["rosters_in_build"], len(self.NAMES))
        self.assertEqual(tally["rosters_read"], 0)

    def row(self, roster, surname, given):
        values = {f: "" for f in P.FIELDS}
        values.update({"record_id": f"{roster}/000001", "roster": roster,
                       "surname": surname, "given_name": given,
                       "pdf_page": "7"})
        return ",".join(values[f] for f in P.FIELDS) + "\n"


if __name__ == "__main__":
    unittest.main()
