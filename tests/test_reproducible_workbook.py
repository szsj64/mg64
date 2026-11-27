# -*- coding: utf-8 -*-
"""Workbooks written from the same rows are the same bytes."""

from __future__ import annotations

import hashlib
import os
import tempfile
import time
import unittest
from unittest import mock

from export.htmlkit import reproducible_workbook


def _write(path):
    import xlsxwriter
    wb = reproducible_workbook(xlsxwriter, path, {"constant_memory": False})
    wb.add_worksheet("pairs").write(0, 0, "Ražokrak Ilija")
    wb.close()
    with open(path, "rb") as fh:
        return hashlib.md5(fh.read()).hexdigest()


class SameRowsSameBytes(unittest.TestCase):

    def test_two_writes_seconds_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = _write(os.path.join(tmp, "a.xlsx"))
            time.sleep(1.1)
            b = _write(os.path.join(tmp, "b.xlsx"))
        self.assertEqual(a, b)

    def test_source_date_epoch_is_honored(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = _write(os.path.join(tmp, "a.xlsx"))
            with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "1759104000"}):
                dated = _write(os.path.join(tmp, "b.xlsx"))
        self.assertNotEqual(plain, dated)


if __name__ == "__main__":
    unittest.main()
