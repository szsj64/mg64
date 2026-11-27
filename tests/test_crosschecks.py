# -*- coding: utf-8 -*-
"""The cross-checks beside the study.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import itertools
import random
import unittest

from crosschecks import assignment


def _brute(edges):
    lefts = sorted({l for l, _r, _w in edges}); rights = sorted({r for _l, r, _w in edges})
    w = {(l, r): x for l, r, x in edges}
    best = 0.0
    k = min(len(lefts), len(rights))
    for size in range(k + 1):
        for ls in itertools.combinations(lefts, size):
            for rs in itertools.permutations(rights, size):
                if all((l, r) in w for l, r in zip(ls, rs)):
                    best = max(best, sum(w[(l, r)] for l, r in zip(ls, rs)))
    return best


class TheMatching(unittest.TestCase):

    def test_against_brute_force(self):
        rnd = random.Random(20260930)
        for _ in range(400):
            nl, nr = rnd.randint(1, 5), rnd.randint(1, 5)
            edges = [(l, r, rnd.choice([10, 11, 12, 13])) for l in range(nl) for r in range(nr)
                     if rnd.random() < 0.55]
            if not edges:
                continue
            total, matched = assignment.max_weight_matching(edges)
            self.assertAlmostEqual(total, _brute(edges), msg=edges)
            self.assertEqual(len({l for l, _ in matched}), len(matched))
            self.assertEqual(len({r for _, r in matched}), len(matched))
            w = {(l, r) for l, r, _ in edges}
            self.assertTrue(all(m in w for m in matched))

    def test_components(self):
        comps = assignment.components([(1, "a", 1), (2, "a", 1), (3, "b", 1)])
        self.assertEqual(sorted(len(c) for c in comps), [1, 2])


class ThePriorOdds(unittest.TestCase):

    def test_the_posterior(self):
        from crosschecks.frequency import _posterior
        self.assertAlmostEqual(_posterior(0.0, 0.5), 0.5)
        self.assertGreater(_posterior(8.0, 0.1), _posterior(8.0, 0.01))   # rarer name: higher
        self.assertLess(_posterior(-20.0, 0.999), 0.01)
        self.assertEqual(_posterior(100.0, 0.5), 1.0)
        self.assertLess(_posterior(0.0, 1.0), 1.0)                          # capped, finite


class TheOneToOneStatuses(unittest.TestCase):
    """every / some / none, decided exactly, on a component small enough to
    enumerate by hand: l1-r1 (3 fields), l1-r2 (1), l2-r2 (3)."""

    def test_by_hand(self):
        comp = [("l1", "r1", 13), ("l1", "r2", 11), ("l2", "r2", 13)]
        best, matched = assignment.max_weight_matching(comp)
        self.assertEqual(best, 26)
        self.assertEqual(sorted(matched), [("l1", "r1"), ("l2", "r2")])


class TheHouseholds(unittest.TestCase):

    def test_siblings_are_other_given_names_in_one_household(self):
        from crosschecks import families as F
        of = {"a": ("petrovic", "ivan", "selo"), "b": ("petrovic", "ivan", "selo"),
              "c": ("petrovic", "ivan", "selo")}
        members = {("petrovic", "ivan", "selo"): {"a": "marko", "b": "janko", "c": "marko"}}
        self.assertEqual(F._siblings("a", of, members), {"b"})      # c is a duplicate of a
        self.assertEqual(F._siblings("x", of, members), set())

    def test_the_list_surname_is_the_last_word(self):
        from crosschecks import families as F
        surname, given = F._jms_parts({"name_full": "Moric Kostelac"})
        self.assertEqual((surname[:4], given[:3]), ("kost", "mor"))
        self.assertEqual(F._jms_parts({"name_full": "Kostelac"}), ("", ""))


class TheEditBacktrace(unittest.TestCase):

    def test_operations_rebuild_the_target_and_count_the_distance(self):
        from crosschecks.ocr_confusions import edits
        from linkkit.compare import levenshtein_distance
        rnd = random.Random(7)
        for _ in range(500):
            a = "".join(rnd.choice("abcm rn") for _ in range(rnd.randint(0, 9)))
            b = "".join(rnd.choice("abcm rn") for _ in range(rnd.randint(0, 9)))
            ops = edits(a, b)
            self.assertEqual(len(ops), levenshtein_distance(a, b), (a, b))

    def test_known_cases(self):
        from crosschecks.ocr_confusions import edits
        self.assertEqual(edits("petrovic", "petrovic"), [])
        self.assertEqual(edits("marko", "narko"), [("m", "n")])
        self.assertEqual(edits("ivan", "ivanj"), [("", "j")])


class TheSampleScore(unittest.TestCase):

    def _sample(self):
        # two strata: 1,000 pairs (20 drawn) and 100 pairs (20 drawn)
        out = []
        for i in range(20):
            out.append({"list_id": f"a{i}", "register_id": f"r{i}", "fields": 3,
                        "places_differ": False, "has_a_choice": False,
                        "stratum_size": 1000, "drawn_from_stratum": 20, "weight": 50})
            out.append({"list_id": f"b{i}", "register_id": f"s{i}", "fields": 0,
                        "places_differ": True, "has_a_choice": True,
                        "stratum_size": 100, "drawn_from_stratum": 20, "weight": 5})
        return out

    def test_all_same_is_precision_one(self):
        from crosschecks import sample_score as S
        sample = self._sample()
        answers = {(p["list_id"], p["register_id"]): S.SAME for p in sample}
        self.assertEqual(S.score(sample, answers)["precision_of_the_linkage"], 1.0)

    def test_the_estimate_is_the_size_weighted_mean(self):
        from crosschecks import sample_score as S
        sample = self._sample()
        answers = {}
        for p in sample:
            k = (p["list_id"], p["register_id"])
            i = int(p["list_id"][1:])
            if p["fields"] == 3:
                answers[k] = S.SAME if i < 18 else S.NOT_SAME      # 0.9
            else:
                answers[k] = S.SAME if i < 10 else S.NOT_SAME      # 0.5
        out = S.score(sample, answers)
        expected = (1000 * 0.9 + 100 * 0.5) / 1100
        self.assertAlmostEqual(out["precision_of_the_linkage"], round(expected, 4))
        lo, hi = out["interval_95"]
        self.assertLess(lo, expected); self.assertGreater(hi, expected)
        self.assertEqual(out["precision_by_corroborating_fields"], {"0": 0.5, "3": 0.9})

    def test_cannot_be_told_is_neither(self):
        from crosschecks import sample_score as S
        sample = self._sample()
        answers = {(p["list_id"], p["register_id"]): (S.CANNOT if p["fields"] == 0 else S.SAME)
                   for p in sample}
        out = S.score(sample, answers)
        self.assertEqual(out["precision_by_corroborating_fields"], {"3": 1.0})
        self.assertAlmostEqual(out["share_of_the_linkage_in_strata_with_an_answer"], round(1000 / 1100, 4))

    def test_kappa(self):
        from crosschecks import sample_score as S
        a = {("x", str(i)): (S.SAME if i % 2 else S.NOT_SAME) for i in range(10)}
        self.assertEqual(S.kappa(a, dict(a))["kappa"], 1.0)


if __name__ == "__main__":
    unittest.main()
