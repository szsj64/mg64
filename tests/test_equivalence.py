# -*- coding: utf-8 -*-
"""``tools.equivalence`` -- the refactor gate -- must fail on any real change
and on nothing else."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from tools import equivalence

D1 = "1111111111111111aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
D2 = "2222222222222222bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"


class TheGate(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.golden = os.path.join(self.tmp, "golden")
        self.build = os.path.join(self.tmp, "build")
        self._write(os.path.join(self.golden, "build"), D1)
        self._write(self.build, D2)

    def _write(self, root, digest):
        a = os.path.join(root, "analysis")
        os.makedirs(os.path.join(a, "pairs"))
        with open(os.path.join(a, "x_stats.json"), "w") as fh:
            json.dump({"n": 5, "rate": 1.25,
                       "_provenance": {"code_digest": digest, "build_root": root,
                                       "sources": {"jms": 3}}}, fh)
        with open(os.path.join(a, "x_report.txt"), "w") as fh:
            fh.write(f"digest {digest[:16]}\nn 5\n")
        with open(os.path.join(a, "pairs", "a__b.jsonl"), "w") as fh:
            fh.write(json.dumps({"_format": "jrl-pairs/1", "rows": 2}) + "\n")
            fh.write('{"l": "a/1", "r": "b/1"}\n{"l": "a/2", "r": "b/2"}\n')

    def run_gate(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = equivalence.main([self.golden, "--build", self.build])
        return code, out.getvalue()

    def test_only_the_digest_differs(self):
        self.assertEqual(self.run_gate()[0], 0)

    def test_row_order_is_free(self):
        path = os.path.join(self.build, "analysis", "pairs", "a__b.jsonl")
        with open(path, "w") as fh:
            fh.write(json.dumps({"_format": "jrl-pairs/1", "rows": 2}) + "\n")
            fh.write('{"l": "a/2", "r": "b/2"}\n{"l": "a/1", "r": "b/1"}\n')
        self.assertEqual(self.run_gate()[0], 0)

    def test_a_changed_pair_fails(self):
        path = os.path.join(self.build, "analysis", "pairs", "a__b.jsonl")
        with open(path, "w") as fh:
            fh.write(json.dumps({"_format": "jrl-pairs/1", "rows": 2}) + "\n")
            fh.write('{"l": "a/1", "r": "b/1"}\n{"l": "a/2", "r": "b/3"}\n')
        code, out = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("a__b.jsonl: rows differ", out)

    def test_a_changed_statistic_fails(self):
        path = os.path.join(self.build, "analysis", "x_stats.json")
        with open(path) as fh:
            data = json.load(fh)
        data["rate"] = 1.26
        with open(path, "w") as fh:
            json.dump(data, fh)
        code, out = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn(".rate: 1.25 -> 1.26", out)

    def test_a_changed_source_count_in_the_provenance_fails(self):
        path = os.path.join(self.build, "analysis", "x_stats.json")
        with open(path) as fh:
            data = json.load(fh)
        data["_provenance"]["sources"]["jms"] = 4
        with open(path, "w") as fh:
            json.dump(data, fh)
        self.assertEqual(self.run_gate()[0], 1)

    def test_a_changed_report_line_fails(self):
        with open(os.path.join(self.build, "analysis", "x_report.txt"), "w") as fh:
            fh.write(f"digest {D2[:16]}\nn 6\n")
        code, out = self.run_gate()
        self.assertEqual(code, 1)
        self.assertIn("x_report.txt: differs from line 2", out)

    def _add_key(self):
        path = os.path.join(self.build, "analysis", "x_stats.json")
        with open(path) as fh:
            data = json.load(fh)
        data["new_total"] = 7
        with open(path, "w") as fh:
            json.dump(data, fh)

    def test_an_added_key_fails_by_default(self):
        self._add_key()
        self.assertEqual(self.run_gate()[0], 1)

    def test_an_added_key_is_listed_when_allowed(self):
        self._add_key()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = equivalence.main([self.golden, "--build", self.build, "--allow-added"])
        self.assertEqual(code, 0)
        self.assertIn("+ .new_total", out.getvalue())

    def test_allowing_additions_still_fails_a_change(self):
        self._add_key()
        path = os.path.join(self.build, "analysis", "x_stats.json")
        with open(path) as fh:
            data = json.load(fh)
        data["n"] = 6
        with open(path, "w") as fh:
            json.dump(data, fh)
        self.assertEqual(equivalence.main([self.golden, "--build", self.build,
                                           "--allow-added"]), 1)

    def test_a_missing_file_fails(self):
        os.remove(os.path.join(self.build, "analysis", "x_report.txt"))
        self.assertEqual(self.run_gate()[0], 1)



class VerbosityIsNotAResult(unittest.TestCase):
    """A quiet and a verbose build write the same pair files, so --reuse
    can cross between them."""

    def test_describe_leaves_it_out(self):
        from linkkit.config import LinkConfig
        self.assertNotIn("verbose", LinkConfig(verbose=True).describe())
        self.assertEqual(LinkConfig(verbose=True).describe(),
                         LinkConfig(verbose=False).describe())

    def test_every_other_setting_is_still_recorded(self):
        import dataclasses
        from linkkit.config import LinkConfig
        names = {f.name for f in dataclasses.fields(LinkConfig)} - {"verbose"}
        self.assertEqual(set(LinkConfig().describe()), names)


if __name__ == "__main__":
    unittest.main()
