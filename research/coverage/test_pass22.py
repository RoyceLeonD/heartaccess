"""Fail closed on inventory, cross-vintage keys, missing evidence and unsupported routes."""

import unittest
import pandas as pd, numpy as np
from valley22 import check
from hidalgo22 import homes, good_id, consistent
from switch22 import sparse, tails
from adaptive22 import features
import shapely as sh


class Pass22(unittest.TestCase):
    def test_order(self):
        p = {"features": [{"properties": {"id": i}} for i in (8, 18)]}
        check(p, "id", [8, 18])
        for k in [[8], [18, 8], [8, 8], [8, 9, 18]]:
            with self.assertRaises(ValueError):
                check(p, "id", k)

    def test_keys(self):
        a = pd.DataFrame(
            dict(
                prop_id=[1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 0],
                geo_id=pd.Series([str(i).zfill(20) for i in range(13)], dtype="string"),
                prop_type_cd="R",
                state_cd="A1",
                imp_sqft=1600,
                yr_blt=1992,
            )
        )
        a.loc[3, "geo_id"] = a.loc[4, "geo_id"]
        a.loc[5, "imp_sqft"] = 0
        a.loc[6, "prop_type_cd"] = "P"
        a.loc[7, "state_cd"] = "A10"
        a.loc[8, "state_cd"] = None
        a.loc[9, "geo_id"] = ""
        a.loc[10, "yr_blt"] = 2024
        a.loc[11, "geo_id"] = pd.NA
        self.assertEqual(a[homes(a)].index.tolist(), [2])

    def test_shift(self):
        a = sh.box(-98, 26, -97.9999, 26.0001)
        self.assertTrue(consistent(a, a))
        self.assertFalse(consistent(a, sh.box(-98, 26, -97.99989, 26.0001)))

    def test_strict_switch(self):
        self.assertFalse(sparse(3, 6))
        self.assertTrue(sparse(3, 7))

    def test_no_labels(self):
        a = pd.DataFrame(
            dict(
                ways=[4],
                units=[9],
                gap_m=[33],
                strict=[True],
                competition=[False],
                controls=[20],
                loss=[99],
            )
        )
        self.assertEqual(
            set(features(a)), {"ways", "units", "ratio", "gap", "strict", "competition"}
        )

    def test_disjoint(self):
        cols = [
            "clinic_id",
            "accredited_id",
            "clinic_seconds",
            "accredited_seconds",
            "clinic_meters",
            "accredited_meters",
        ]
        b = pd.DataFrame(
            [[1, 1, 10, 10, 100, 100], [2, 1, 110, 10, 1100, 100]], columns=cols
        )
        c = b.iloc[:1]
        r = c.assign(block_id=0, clinic_seconds=55)

        def test():
            return tails(
                c, r, b, np.array([[0, 1]]), np.array([[0, 350]]), np.ones(1), [5, 15]
            )

        e = test()
        self.assertEqual(e.hit.item(), 0)
        self.assertEqual(e.envelope.item(), 100)
        self.assertEqual(e.width_seconds.item(), 15)
        r.loc[0, "clinic_seconds"] = 110
        self.assertEqual(test().hit.item(), 100)
        r.loc[0, "accredited_meters"] = 84
        self.assertEqual(test().low_accredited_meters.item(), 100)
        r.loc[0, "block_id"] = 99
        with self.assertRaises(ValueError):
            test()

    def test_same_budget(self):
        from risk22 import rank

        t = pd.DataFrame(
            dict(
                key=list("bcda"),
                d1=[70, 80, 90, 70],
                status=[0, 0, 2, 0],
                warn=[True, True, False, False],
            )
        )
        self.assertEqual(rank(t).tolist(), [False, True, False, True])

    def test_risk_holdout(self):
        from risk22 import eligible

        t = pd.DataFrame(
            dict(
                key=list("abcd"),
                block_id=[
                    "482150000011000",
                    "482150000021001",
                    "482150000031002",
                    "482150000041003",
                ],
                lon_e6=[0, 0, 0, 0],
                lat_e6=0,
            )
        )
        p = t.assign(lon_e6=[63, 64, 90, 100])
        self.assertEqual(
            eligible(p, t, t.iloc[[2]], t.iloc[[3]]).tolist(),
            [False, True, False, False],
        )


if __name__ == "__main__":
    unittest.main()
