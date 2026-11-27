# -*- coding: utf-8 -*-
"""``wordcount.py`` follows ``\\input`` -- but not one quoted in a comment.

main.tex carries a build hint, ``% pdflatex "\\def\\floatsinplace{}\\input{main}"``;
followed, it splices main.tex into any other file being counted, so a draft
beside it reports the paper's count instead of its own.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

from analysis.paths import CODE_ROOT

_ROOT = os.path.normpath(os.path.join(CODE_ROOT, ".."))
if not os.path.isfile(os.path.join(_ROOT, "wordcount.py")):
    raise unittest.SkipTest(f"wordcount.py is not at {_ROOT}: it counts the "
                            f"manuscript, which is not part of the released code")
sys.path.insert(0, _ROOT)

import wordcount  # noqa: E402  (needs the path insertion above)


class AnInputInACommentIsNotFollowed(unittest.TestCase):

    def test_commented_and_live_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "main.tex"), "w", encoding="utf-8") as fh:
                fh.write("PAPER TEXT\n")
            with open(os.path.join(tmp, "table.tex"), "w", encoding="utf-8") as fh:
                fh.write("TABLE TEXT\n")
            draft = os.path.join(tmp, "draft.tex")
            with open(draft, "w", encoding="utf-8") as fh:
                fh.write('% pdflatex "\\def\\x{}\\input{main}"\n'
                         "draft text\n\\input{table}\n"
                         "a 5\\% share % \\input{main}\n")
            text = wordcount.read_with_inputs(draft)
        self.assertNotIn("PAPER TEXT", text)
        self.assertIn("TABLE TEXT", text)
        self.assertIn("5\\% share", text)


if __name__ == "__main__":
    unittest.main()
