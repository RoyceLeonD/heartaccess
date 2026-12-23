import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import shapely as sh
from macomb03 import matches
from macomb_intake import page
from model03 import switch
from oakland03 import tie_break
from test_coverage import locations
from validate import select


class PassThree(unittest.TestCase):
    def test_equal_threshold_uses_comparator(self):
        c = pd.DataFrame({"way": [1, 2]}, index=["a", "b"])
        g = pd.DataFrame({"way": [3, 4]}, index=["b", "a"])
        pred = switch(c, g, pd.Series({"b": 31, "a": 30}))
        self.assertEqual(pred.way.tolist(), [4, 2])

    def test_joint_distance_tie(self):
        f = locations().assign(
            clinic_seconds=150,
            accredited_seconds=250,
            clinic_meters=[99, 100, 130],
            accredited_meters=[180, 190, 230],
        )
        old, _ = select(f)
        self.assertEqual(old.way.item(), 1)
        self.assertEqual(tie_break(f, old).way.item(), 2)
        f.loc[1, "accredited_seconds"] = 251
        self.assertEqual(tie_break(f, select(f)[0]).way.item(), 1)

    @patch("macomb_intake.query")
    def test_partial_page_rejected(self, q):
        q.return_value = {"features": []}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.gz"
            with self.assertRaises(ValueError):
                page(p, [1])
            self.assertFalse(p.exists())

    def test_overlap_and_rounding(self):
        d = pd.DataFrame(
            {
                "TAX_ID": ["11-12-345-678", "22-22-222-222"],
                "GlobalID": [
                    "1" * 8 + "-1234-1234-1234-" + "A" * 12,
                    "2" * 8 + "-1234-1234-1234-" + "B" * 12,
                ],
            }
        )
        g = np.array([sh.box(0, 0, 2, 2), sh.box(1, 0, 3, 2)])
        w = pd.DataFrame(
            {
                "x": [0.0000001, 1.5, 2.4, 2.5],
                "y": [1.0] * 4,
                "lon_e6": [0, 1500000, 2400000, 2500000],
                "lat_e6": [1000000] * 4,
                "way": [10, 11, 14, 13],
            }
        )
        self.assertEqual(matches(d, g, w, {}).way.tolist(), [13])
        d.loc[1, "TAX_ID"] = d.loc[0, "TAX_ID"]
        self.assertTrue(matches(d, g, w, {}).empty)


class Allegheny(unittest.TestCase):
    def test_residential_evidence(self):
        from allegheny03 import residential

        f = pd.DataFrame(
            {
                "CLASSDESC": ["RESIDENTIAL"] * 5,
                "USEDESC": [
                    "ROWHOUSE",
                    "SINGLE FAMILY",
                    "VACANT LAND",
                    "SINGLE FAMILY",
                    "TWO FAMILY",
                ],
                "YEARBLT": [1920, 1801, 1950, None, 2012],
                "FINISHEDLIVINGAREA": [890, 0, 980, 990, 400],
                "has_number": [True, True, True, True, False],
            }
        )
        self.assertEqual(residential(f).tolist(), [True, False, False, False, False])
