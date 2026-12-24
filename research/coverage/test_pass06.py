import unittest

import numpy as np
import pandas as pd
from county06 import ep_keys, pin_keys
from intake06 import validate
from local06 import calibration, local_scale
from point06 import joint
from transfer06 import sample, train


class PassSix(unittest.TestCase):
    def test_joint_keeps_pair(self):
        t = pd.DataFrame(
            {
                "way": [1, 2, 3],
                "block_id": "a",
                "clinic_seconds": [10, 11, 12],
                "accredited_seconds": [60, 61, 62],
                "clinic_meters": [300, 2900, 300],
                "accredited_meters": [900, 4100, 900],
            }
        )
        pred = joint(t)
        self.assertEqual(pred.loc["a", "way"], 1)
        self.assertEqual(pred.loc["a", "accredited_meters"], 900)

    def test_local_order_statistic(self):
        self.assertEqual(local_scale(np.arange(10), pd.Series([2] * 10)), 4.5)
        with self.assertRaises(ValueError):
            local_scale(np.arange(5), pd.Series([1] * 5))

    def test_tract_groups(self):
        ids = ["123456789012222", "123456789013333"]
        self.assertEqual(*[calibration(x[:11]) for x in ids])

    def test_sample_ignores_outcome(self):
        d = pd.DataFrame(
            {"feature_id": [45, 99, 2, 4], "block_id": ["a", "a", "b", "b"]}
        )
        q = sample(d)
        d["status"] = np.where(d.feature_id.isin(q.feature_id), "failure", "both")
        self.assertEqual(set(sample(d.iloc[::-1]).feature_id), set(q.feature_id))

    def test_small_group_fallback(self):
        a = pd.DataFrame(
            {
                "units": [3] * 12 + [88] * 12 + [300] * 12,
                "dense": [True, False] * 18,
                "census_resid": 2,
                "range_resid": 12,
            }
        )
        for r in train([a, a]).values():
            self.assertEqual((r["low"], r["high"]), (12, 12))

    def test_ep_screen(self):
        a = pd.DataFrame(
            {
                "prop_id": [10, 10, 20, 30, 40],
                "prop_id_text": ["10", "10", "20", "30", "42"],
                "geo_id": [c * 15 for c in "abcde"],
                "imprv_val": [1, 1, 0, 15, 1],
                "situs_zip": "11111",
                "owner_tax_yr": 2027,
            }
        )
        self.assertEqual(ep_keys(a, {}).tolist(), [False, False, False, True, False])

    def test_postal_conflict(self):
        a = pd.DataFrame(
            {
                "PIN": [11111111111, 22222222222, 33333333333],
                "TMS": ["1000000001", "1000000002", "1000000003"],
                "GlobalID": ["{" + c * 36 + "}" for c in "abc"],
                "PARCELTYPE": [1, 1, 1],
            }
        )
        a["EffectiveDate"] = None
        b = a.copy()
        b["MarketImprv"] = [33, 20, 0]
        c = a.iloc[[0, 0, 1, 2]].copy()
        c["ZIPCODE"] = [11111, 22222, 11111, 33333]
        self.assertEqual(pin_keys(a, b, c, {}).tolist(), [False, True, False])

        a["PIN"] = a.PIN.astype(float)
        a.loc[1, "PIN"] = 22222222222.25
        stats = {}
        self.assertFalse(pin_keys(a, b, c, stats).any())
        self.assertEqual(stats["lots_invalid_pin"], 1)

    def test_unexpected_field(self):
        with self.assertRaises(ValueError):
            validate(
                {"features": [{"properties": {"oid": 7, "extra": "unexpected"}}]},
                [7],
                ["oid"],
            )


class CountyFootprints(unittest.TestCase):
    def test_containment_and_conflicts(self):
        import shapely as sh
        from foot06 import intersect

        lots = sh.box(np.arange(5), 0, np.arange(5) + 1, 1)
        b = sh.box(
            [0.1, 1.2, 1.6, 2.9, 4.1],
            [0.1, 0.1, 0.1, 0.1, 0.0],
            [0.9, 1.4, 1.8, 3.2, 4.7],
            0.9,
        )
        r = {}
        i, j, xy = intersect(lots, b, np.array([True, True, False, True, True]), r)
        self.assertEqual(list(i), [0])
        self.assertEqual(list(j), [0])
        self.assertEqual(xy.tolist(), [[500000, 500000]])
        self.assertEqual(r["multiple_lots"], 1)
        self.assertEqual(r["multiple_buildings"], 1)
        self.assertEqual(r["not_strictly_contained"], 1)

    def test_factors(self):
        from area06 import size_factor

        a = size_factor(pd.Series([0, 32000, 250000]), pd.Series([1, 2, 1]))
        self.assertEqual(list(a), [0.5, 2.0, 3.0])
