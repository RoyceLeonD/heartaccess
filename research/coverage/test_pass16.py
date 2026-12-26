"""Regression tests for the non-production filters and review budget."""

import unittest

import numpy as np
import pandas as pd
from blind13 import FEATURES
from consensus16 import EXTRA, agreement, rank
from lubbock16 import eligible, summarize
from rescue16 import pick


class Coverage(unittest.TestCase):
    def test_off_roll(self):
        d = pd.DataFrame(
            dict(
                PIN=list("12345678"),
                APN=list("aabcdefg"),
                LCADID=list("abcdefgh"),
                GlobalID=list("abcdefgh"),
                SPTB_CODE="A1",
                IMPVALUE=10,
                last_edited_date=1640995200000,
            )
        )
        d.loc[2, "SPTB_CODE"] = "C1"
        d.loc[3, "IMPVALUE"] = 0
        d.loc[4, "last_edited_date"] = None
        d.loc[5, "last_edited_date"] = 2051222400000
        d.loc[6, "LCADID"] = None
        self.assertEqual(eligible(d).tolist(), [False] * 7 + [True])

    def test_grid(self):
        self.assertEqual(summarize(pd.DataFrame())["areas"], 0)

    def test_lock(self):
        a = pd.DataFrame(
            [
                [True, 14, 15, 0.9, 2, False, 1],
                [True, 14, 15, 0.6, 0, False, 2],
                [False, 14, 27, 0.85, 0, False, 3],
            ],
            columns=FEATURES,
        )
        b = a.copy()
        for k in EXTRA:
            b[k] = 10
        b.loc[2, "dest_diff"] = True
        p = rank(a, b, b)
        self.assertEqual(p.direction.tolist(), [True, False, True])
        self.assertTrue(p.sum().eq(2).all())
        self.assertFalse(agreement(b, b.assign(alt_clinic_id=11)).any())
        self.assertFalse(agreement(b, b.assign(ratio=1.01)).any())
        with self.assertRaises(ValueError):
            rank(a, b, b.assign(wrong=True))

    def test_no_fill(self):
        b = pd.DataFrame(
            dict(
                block_id=["a", "b"],
                clinic_id=2,
                accredited_id=3,
                clinic_seconds=200,
                accredited_seconds=300,
                clinic_meters=2000,
                accredited_meters=3000,
                road_gap_m=14,
            )
        ).set_index("block_id")
        t = b.reset_index()
        t["way"] = [1, 2]
        t["lon_e6"] = -95000000
        t["lat_e6"] = 29000000
        t.loc[
            0,
            [
                "clinic_seconds",
                "accredited_seconds",
                "clinic_meters",
                "accredited_meters",
            ],
        ] = [100, 400, 1000, 5000]
        t.loc[1, "clinic_id"] = 4
        v, mask = pick(t, b)
        self.assertTrue(np.array_equal(mask, [True, False]))
        self.assertTrue(v["aligned"].equals(b))
        self.assertTrue(v["rescue"].equals(v["joint"]))
        self.assertTrue(v["rescue"].loc["b"].equals(b.loc["b"]))
        self.assertEqual(
            v["rescue"]
            .loc[
                "a",
                [
                    "clinic_seconds",
                    "accredited_seconds",
                    "clinic_meters",
                    "accredited_meters",
                ],
            ]
            .tolist(),
            [100, 400, 1000, 5000],
        )
