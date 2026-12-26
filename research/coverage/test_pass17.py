"""Regression tests for the two district projections and the frozen decision rules."""

import unittest
import pandas as pd
from bell17 import corroborated
from galveston17 import agreed
from review17 import rank, FEATURES, EXTRA
from shift17 import veto, pick


class Candidate(unittest.TestCase):
    def test_bell(self):
        t = pd.DataFrame(
            dict(
                area=[120, 99, 120, 120, 120],
                heat=100,
                hs=["", "100", "NA", "", "100"],
                nh=["100", "", "100", "", ""],
                value=100,
                built=["2001"] * 4 + ["0"],
                roll_year="2001",
            )
        )
        self.assertEqual(corroborated(t).tolist(), [True, False, False, False, False])

    def test_duplicate_and_secure(self):
        t = pd.DataFrame(
            dict(
                PID=["123456", "123456", "654321", "102034"],
                GEOID=[str(k).zfill(18) for k in range(4)],
                SECURE=["F", "F", "T", "F"],
                LANDUSE="RL",
                VAL26IMP="200",
            )
        )
        self.assertEqual(agreed(t, t.copy()).tolist(), [False, False, False, True])
        with self.assertRaises(ValueError):
            agreed(t, t.iloc[::-1])

    def test_review(self):
        a = pd.DataFrame(
            [
                [True, 10, 12, 0.99, 2, False, 1],
                [True, 10, 12, 0.2, 0, False, 2],
                [False, 10, 13, 0.8, 0, False, 3],
            ],
            columns=FEATURES,
        )
        for k in EXTRA:
            a[k] = 0
        b = a.copy()
        b.loc[2, "diff_s"] = 60
        self.assertEqual(rank(a, b, a).direction.tolist(), [True, False, True])
        b.loc[2, "ratio"] = 1.1
        self.assertEqual(rank(a, b, a).direction.tolist(), [True, True, False])

    def test_shift(self):
        b = pd.DataFrame(
            dict(
                block_id=["a", "b"],
                clinic_id=1,
                accredited_id=2,
                clinic_seconds=100,
                accredited_seconds=150,
                clinic_meters=1000,
                accredited_meters=2000,
                road_gap_m=[50, 51],
            )
        ).set_index("block_id")
        f = b.loc[["a"] * 3 + ["b"] * 3].reset_index()
        f["way"] = range(6)
        f["lon_e6"] = -95000000
        f["lat_e6"] = 29000000
        f[["clinic_seconds", "accredited_seconds"]] += 30
        self.assertEqual(veto(f, b).tolist(), [True, False])
        out, _ = pick(f, b)
        self.assertEqual(out["rescue"].clinic_seconds.tolist(), [100, 130])
        f.loc[0, "accredited_seconds"] = 179
        self.assertFalse(veto(f, b).any())
        f.loc[0, "accredited_seconds"] = 180
        f.loc[1, "clinic_id"] = 2
        self.assertFalse(veto(f, b).any())
        self.assertFalse(veto(f.drop(index=1), b).any())
