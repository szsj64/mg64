# -*- coding: utf-8 -*-
"""That the multi-source view is the one this study means, and not the easy one.

:mod:`analysis.person_resolution` exists because the obvious implementation --
load every pairwise link, take connected components, call each component a
person -- produces output that looks entirely reasonable and is wrong.  These
tests hold that judgment in place.

Three things are guarded, and they are different in kind.

*The chaining is demonstrated, not asserted.*  ``test_two_links_make_a_chain``
builds A~B and B~C out of nothing and shows the closure asserting A~C.  The
module docstring says the closure chains; this is the smallest possible proof
of it, and it will keep saying so after everybody who read the docstring has
gone.

*The study has one notion of a person, not two.*  :mod:`analysis.triangulate`
and this module compute the same ``(compared name, birth year)`` key by
different routes.  A test compares them record by record on constructed inputs,
and the module itself compares the resulting counts on every run.  Belt and
braces, deliberately: the test catches a change to either function, the run-time
check catches a change to anything *upstream* of them that moves one count and
not the other.

*The refusals stay refused.*  Two of them are decisions rather than code -- no
population estimate, and the closure is not the identity -- and both are
recorded in the stats file as explicit ``False`` values with a reason beside
them.  A test asserts they are still there, because a decision that lives only
in a docstring is one refactor away from being reversed by accident.

The corpus-dependent tests skip without a build.  That is the usual arrangement
in this package: the data is not redistributable.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import json
import os
import unittest

from analysis import corpus as corpus_module
from analysis import link_all
from analysis import person_resolution, triangulate
from analysis.paths import Paths

STATS = os.path.join(Paths().analysis, "person_resolution_stats.json")


def _stats():
    with open(STATS, "r", encoding="utf-8") as handle:
        return json.load(handle)


class TheClosureChains(unittest.TestCase):
    """The failure the module exists to refuse, shown rather than described."""

    def test_two_links_make_a_chain(self):
        """A~B and B~C put A and C in one component, having never been compared.

        Written against :func:`analysis.person_resolution._find` and the union
        step directly, because the point is the algebra of the closure and not
        the file format the edges arrive in.
        """
        parent = {name: name for name in "ABC"}
        for left, right in (("A", "B"), ("B", "C")):
            root_l, root_r = (person_resolution._find(parent, left),
                              person_resolution._find(parent, right))
            parent[root_r] = root_l
        self.assertEqual(person_resolution._find(parent, "A"),
                         person_resolution._find(parent, "C"))

    def test_path_compression_does_not_change_the_answer(self):
        """A long chain resolves to one root, and twice to the same one.

        The implementation is iterative because a recursive one overflows the
        interpreter's stack on this data.  That is a fact about how deep the
        real components are, so a chain long enough to have broken the
        recursive version is the right length to test at.
        """
        chain = [f"n{i}" for i in range(5000)]
        parent = {name: name for name in chain}
        for left, right in zip(chain, chain[1:]):
            parent[person_resolution._find(parent, right)] = \
                person_resolution._find(parent, left)
        first = person_resolution._find(parent, chain[-1])
        self.assertEqual(first, person_resolution._find(parent, chain[-1]))
        self.assertEqual(first, person_resolution._find(parent, chain[0]))


class TheIdentityIsTriangulatesIdentity(unittest.TestCase):
    """One notion of a person in this study, computed two ways, kept equal."""

    CASES = (
        {"surname": "Popović", "name": "Velibor", "birth_year": "1912"},
        {"surname": "Popovic", "name": "Velibor", "birth_year": 1912},
        {"surname": "Velibor", "name": "Popović", "birth_year": "1912"},
        {"surname": "Popović", "name": "Velibor", "birth_year": ""},
        {"surname": "", "name": "", "birth_year": "1912"},
        {"surname": "Ђурић", "name": "Стево", "birth_year": "1901"},
    )

    def test_the_two_person_keys_agree_on_every_case(self):
        for rec in self.CASES:
            with self.subTest(record=rec):
                self.assertEqual(triangulate.person_key(rec),
                                 person_resolution.person_key(rec))

    def test_a_record_without_a_birth_year_has_no_key(self):
        """Stated because it is the module's largest single cost: five sixths
        of the Miletić rosters are excluded by exactly this rule."""
        self.assertIsNone(person_resolution.person_key(
            {"surname": "Popović", "name": "Velibor", "birth_year": ""}))

    def test_a_record_without_a_name_has_no_key(self):
        self.assertIsNone(person_resolution.person_key(
            {"surname": "", "name": "", "birth_year": "1912"}))

    def test_the_name_part_is_order_free(self):
        """The linkage sorts name parts, so this key must too, or a source that
        prints surname-first and one that prints given-name-first would be two
        people wherever they agree."""
        first = person_resolution.person_key(
            {"surname": "Popović", "name": "Velibor", "birth_year": "1912"})
        second = person_resolution.person_key(
            {"surname": "Velibor", "name": "Popović", "birth_year": "1912"})
        self.assertEqual(first, second)


class TheDeclaredThresholds(unittest.TestCase):
    """Both caps are declared with a reason; neither may become a tuned number."""

    def test_the_component_maximum_is_the_number_of_datasets(self):
        """Structural, not fitted: beyond it a component must repeat a source."""
        self.assertEqual(person_resolution.MAX_COMPONENT,
                         len(corpus_module.ALL_SOURCES))

    def test_the_block_cap_is_declared_and_every_block_it_drops_is_named(self):
        """The cap may cost time; it may never cost a name silently."""
        if not os.path.exists(STATS):
            self.skipTest("no build")
        blocking = _stats()["blocking"]
        self.assertEqual(blocking["max_block"], person_resolution.MAX_BLOCK)
        for entry in blocking["blocks_over_the_cap"]:
            with self.subTest(block=entry["name"]):
                self.assertGreater(entry["records"], blocking["max_block"])


class TheRefusalsAreRecorded(unittest.TestCase):
    """Two decisions that live in the stats file so they cannot be lost."""

    def setUp(self):
        if not os.path.exists(STATS):
            self.skipTest("no build")
        self.stats = _stats()

    def test_no_population_estimate_is_made(self):
        """The k-source profile is MSE's input. Producing it is safe; turning
        it into a total for Jasenovac is the most contested number in this
        historiography and is not this module's to make."""
        block = self.stats["population_estimate"]
        self.assertFalse(block["computed"])
        self.assertTrue(block["why_not"].strip())

    def test_the_closure_is_not_the_identity(self):
        block = self.stats["transitive_closure"]
        self.assertFalse(block["adopted"])
        self.assertTrue(block["why_not"].strip())

    def test_the_closure_is_still_measured_even_though_it_is_refused(self):
        """Refusing it is only defensible while the evidence is republished on
        every run. A silent refusal is an opinion."""
        block = self.stats["transitive_closure"]
        self.assertGreater(block["components"], 0)
        self.assertTrue(block["size_distribution"])


class WhatTheBuildActuallySays(unittest.TestCase):
    """Properties of the real corpus, frozen because each one is load-bearing."""

    def setUp(self):
        if not os.path.exists(STATS):
            self.skipTest("no build")
        self.stats = _stats()

    def test_the_closure_is_measurably_unusable(self):
        """The refusal rests on this and on nothing else. If a future change
        made the closure well behaved, this test would fail and the refusal
        would have to be argued again rather than inherited."""
        block = self.stats["transitive_closure"]
        self.assertGreater(block["largest_component"],
                           person_resolution.MAX_COMPONENT * 10)
        self.assertGreater(block["records_in_those_pct"], 10.0)

    def test_the_hub_and_spoke_gap_is_real_and_is_quantified(self):
        """28 of the 45 source pairs have no linkage. The cost of that is the
        number of people no linkage can see, and it must be a number, not an
        adjective."""
        shape = self.stats["hub_and_spoke"]
        self.assertEqual(
            shape["unordered_pairs_possible"],
            shape["linkages_configured"] + shape["source_pairs_with_no_linkage"])
        self.assertGreater(shape["source_pairs_with_no_linkage"], 0)
        self.assertGreater(
            self.stats["attestation"]["no_configured_linkage_can_see_them"], 0)

    def test_name_collision_outnumbers_linked(self):
        """The finding that makes this a methods contribution rather than a
        lookup table: in this material a shared name is overwhelmingly two
        people. If this ever reversed, every figure in the module would need
        re-reading."""
        cats = self.stats["categories"]
        self.assertGreater(cats["name_collision"], cats["linked"])

    def test_the_attestation_profile_sums_to_the_people(self):
        att = self.stats["attestation"]
        self.assertEqual(
            sum(att["named_by_k_datasets"].values()),
            att["distinct_people_with_a_name_and_a_birth_year"])
        self.assertEqual(
            sum(count for k, count in att["named_by_k_datasets"].items()
                if int(k) >= 2),
            att["named_by_two_or_more"])

    def test_no_person_is_attested_by_more_datasets_than_exist(self):
        for k in self.stats["attestation"]["named_by_k_datasets"]:
            with self.subTest(k=k):
                self.assertLessEqual(int(k), len(corpus_module.ALL_SOURCES))

    def test_it_agrees_with_triangulate_to_the_unit(self):
        """The run enforces this too and stops if it fails. Tested as well
        because the run-time check only fires when the whole suite is run, and
        a drift found in a unit test is found sooner and cheaper."""
        path = os.path.join(Paths().analysis, "triangulate_stats.json")
        if not os.path.exists(path):
            self.skipTest("triangulate has not run")
        with open(path, "r", encoding="utf-8") as handle:
            stated = json.load(handle)["people"][
                "distinct_people_with_a_name_and_a_birth_year"]
        self.assertEqual(
            stated,
            self.stats["attestation"][
                "distinct_people_with_a_name_and_a_birth_year"])

    def test_the_placeholder_blocks_are_not_names(self):
        """The largest blocks in the corpus are ``N N muškarac`` and ``N N
        žena`` -- "unknown man", "unknown woman". They are recorded here so
        that if a real surname ever grows past the cap it is noticed, because
        that would be a different situation entirely.
        """
        names = {entry["name"]
                 for entry in self.stats["blocking"]["blocks_over_the_cap"]}
        for name in names:
            with self.subTest(block=name):
                self.assertTrue(
                    all(token in {"n", "n.", "nn", "muskarac", "sena", "zena",
                                  "dete", "dijete", "nepoznat"}
                        for token in name.split()),
                    f"{name!r} is over the block cap and looks like a real "
                    f"name; the cap is dropping comparisons it should not")

    def test_every_configured_linkage_is_a_real_source_pair(self):
        """Guards the ``configured`` set the structural/declined split rests
        on: if a linkage named a source that is not in the corpus, every
        co-named pair involving it would be misfiled as structural."""
        for link in link_all.linkages():
            with self.subTest(linkage=link.name):
                self.assertIn(link.left, corpus_module.ALL_SOURCES)
                self.assertIn(link.right, corpus_module.ALL_SOURCES)


if __name__ == "__main__":
    unittest.main()
