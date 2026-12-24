import unittest

import numpy as np
import pandas as pd
import shapely as sh
from grid08 import compare
from model08 import balanced
from monthly08 import validate
from orleans08 import exclusive, unique
from range08 import FULL
from recalibrate08 import split


class Checks(unittest.TestCase):
    def test_partial_or_reordered(self):
        for ids in [[1], [2, 1], [1, 1]]:
            with self.assertRaises(ValueError):
                validate([{"objectid": i} for i in ids], [1, 2])

    def test_extra_field(self):
        with self.assertRaises(ValueError):
            validate([{"objectid": 1, "owner": "x"}], [1])

    def test_letters_and_repeats(self):
        ids = pd.Series(
            ["ABC000003", "123456782", "123456782", "123", "000000000", None]
        )
        self.assertEqual(
            unique(ids, "(?!0{9})[0-9A-Z]{9}").tolist(),
            [True, False, False, False, False, False],
        )

    def test_both_precisions(self):
        f = pd.DataFrame(
            dict(
                x=[0.1, 0.5, 0.9],
                y=[0.1, 0.6, 0.9],
                lon_e6=[100000, 500000, 900000],
                lat_e6=[100000, 600000, 900000],
            )
        )
        g = np.array(
            [
                sh.box(0, 0, 1, 1),
                sh.box(0.2, 0.2, 0.5, 0.6),
                sh.box(0.9000001, 0.8, 1, 1),
            ]
        )
        f.loc[2, "x"] = 0.9000002
        self.assertEqual(exclusive(g, f, [0, 0, 0]).tolist(), [True, False, False])

    def test_support(self):
        g = pd.DataFrame(
            dict(
                cell_x=[1, 2, 3],
                cell_y=[2] * 3,
                block_id=["220710", "220710", "220510"],
            )
        )
        a = g.iloc[[0, 0, 0, 0]]
        r = compare(g, a, {"22071"})
        self.assertEqual(
            (
                r["trial_pairs"],
                r["trial_cells"],
                r["unmatched_inside"],
                r["unmatched_outside"],
            ),
            (4, 1, 1, 1),
        )

    def test_paired(self):
        t = pd.DataFrame(
            dict(
                block_id=["a"] * 3,
                way=[1, 2, 3],
                lon_e6=[1000001, 1000002, 1000003],
                lat_e6=[1000000] * 3,
                clinic_seconds=[40, 20, 30],
                accredited_seconds=[80, 60, 70],
                clinic_meters=[500, 200, 300],
                accredited_meters=[1100, 1400, 1200],
            )
        )
        c = balanced(t)
        self.assertEqual(c.loc["a", "way"], 3)
        for k in t.columns[1:]:
            self.assertEqual(c.loc["a", k], t.loc[2, k])
        self.assertEqual(balanced(t.iloc[::-1]).loc["a", "way"], 3)

    def test_no_reference_predictors(self):
        self.assertFalse(
            set(FULL)
            & {
                "controls",
                "range_resid",
                "refs_per_unit",
                "census_resid",
                "miss_set",
                "miss_census",
            }
        )

    def test_tract_split(self):
        x = pd.DataFrame(
            index=[str(i).zfill(11) + str(j) for i in range(50) for j in range(3)]
        )
        a, b = split(x)
        self.assertTrue(len(a) and len(b) and len(a) + len(b) == len(x))
        self.assertTrue(set(a.index.str[:11]).isdisjoint(b.index.str[:11]))
