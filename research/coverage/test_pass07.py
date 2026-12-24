import unittest

import numpy as np
import pandas as pd
import shapely as sh
from bands07 import fit
from chatham07 import key, link, screen
from envelope07 import test as evaluate_envelope
from grid07 import support
from model07 import gap_choice, scale


def lots():
    return pd.DataFrame(
        {
            "PIN": [
                "10000 01001",
                "10000 01002",
                "10000 01003",
                "10000 01004",
                "10000 01005",
            ],
            "Property_Use": "R3",
            "FMV_Building": 15,
            "YearBuilt": 2000,
            "PropAddress_Zip": "00001",
        }
    )


class PassSeven(unittest.TestCase):
    def test_key(self):
        x = key(
            pd.Series(["1-0000 -01-001", "10000 01001", "10000A01001", "10000 01001B"])
        )
        self.assertEqual(x.nunique(), 3)
        self.assertEqual(x[0], x[1])

    def test_bad_records(self):
        x = lots()
        x.loc[1, "YearBuilt"] = 2025
        x.loc[2, "Property_Use"] = "C3"
        x.loc[3, "FMV_Building"] = 0
        x.loc[4, "PropAddress_Zip"] = None
        self.assertEqual(
            screen(x, 2024, {}).tolist(), [True, False, False, False, False]
        )

    def test_repeats(self):
        x = lots()
        x.loc[1, "PIN"] = x.loc[0, "PIN"]
        self.assertFalse(screen(x, 2025, {})[:2].any())

    def test_contradictory_buildings(self):
        d = lots()
        b = pd.DataFrame(
            {
                "key": key(d.PIN),
                "outline_id": [1, 2, 3, 4, 4],
                "status": ["existing", "unknown", "changed", "existing", "new"],
            }
        )
        b.loc[2, "key"] = "other"
        a = np.arange(5)
        s = link(
            d, sh.box(a, 0, a + 1, 1), b, sh.box(a + 0.1, 0.1, a + 0.8, 0.8), 2025, {}
        )
        self.assertEqual(s.outline_id.tolist(), [1])

    def test_concentrated(self):
        g = pd.DataFrame({"cell_x": [0, 1], "cell_y": [0, 1]})
        r = support(g, g.iloc[[0, 0, 0]])
        self.assertGreater(r["trial_pairs"], r["grid_paired"])
        self.assertEqual(r["unmatched_grid"], 1)

    def test_pair(self):
        x = pd.DataFrame(
            {
                "block_id": "b",
                "way": [4, 2, 3],
                "clinic_seconds": 10,
                "accredited_seconds": 11,
                "clinic_meters": 20,
                "accredited_meters": 21,
                "road_gap_m": [1, 5, 70],
            }
        )
        self.assertEqual(gap_choice(x).way.item(), 2)

    def test_gap_bound(self):
        t = pd.DataFrame({"span_s": [0, 900, 0], "road_gap_m": [0, 300, 50]})
        np.testing.assert_allclose(scale(t, t), [1, 3, 2**0.5])

    def test_sparse_band(self):
        t = pd.DataFrame(
            {
                "units": [12] * 41 + [65] * 5,
                "range_resid": [1] * 43 + [3] * 3,
                "risk": 1,
            }
        )
        q, b = fit(t, "risk")
        self.assertEqual(b["50to199"], q)

    def test_combination(self):
        t = pd.DataFrame(
            {
                "prior": [1, 3],
                "stratified": [3, 1],
                "range_resid": [2, 2],
                "span_s": 0,
                "units": 20,
                "dense": True,
            },
            index=["10000000001", "10000000002"],
        )
        for k in ("prior", "stratified", "census"):
            t[k + "_width"] = 4
            t[k + "_hit"] = 50
        self.assertEqual(evaluate_envelope(t)["all"]["pct"][0], 100)


class Withholding(unittest.TestCase):
    def test_outcome_blind(self):
        from availability07 import partition

        d = lots()
        d["key"] = key(d.PIN)
        d["outline_id"] = d.index + 1
        d["block_id"] = ["a", "a", "b", "b", "c"]
        d["status"] = 0
        train, held = partition(d)
        d.loc[d.key.isin(held.key), "status"] = 2
        _, again = partition(d.iloc[::-1])
        self.assertEqual(set(held.key), set(again.key))
        self.assertFalse(set(train.key) & set(held.key))
        self.assertEqual(len(held), 3)
