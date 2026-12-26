import unittest
import pandas as pd
import numpy as np
import shapely as sh
from gate19 import consensus, decide, concentration
from gregg19 import residential, identity


class Gate(unittest.TestCase):
    def test_concentration(self):
        t = pd.DataFrame(
            dict(block_id=["x"] * 4, lon_e6=[100, 100, -100, -100], lat_e6=0)
        )
        b = pd.DataFrame(dict(lon_e6=[0], lat_e6=[0]), index=["x"])
        self.assertAlmostEqual(concentration(t, b).iloc[0], 0)
        self.assertAlmostEqual(concentration(t.iloc[:2], b).iloc[0], 1)

    def test_threshold(self):
        v = pd.DataFrame(
            dict(
                gap_m=[50, 51, 50, 51, 51, 51],
                gain=[5.0, 0.1, 1.01, 0.0, 9.0, 9.0],
                support=[True] * 4 + [False, True],
                same_dest=[True] * 5 + [False],
            )
        )
        self.assertEqual(
            decide(v, pd.Series([0.8, 0.5, 0.79, 0.5, 0.3, 0.9])).tolist(),
            [False, True, True, False, False, False],
        )

    def test_full_pair(self):
        b = pd.DataFrame(dict(clinic_id=[1], accredited_id=[2]), index=["a"])
        m = b.assign(clinic_id=3)
        t = pd.DataFrame(
            dict(block_id="a", clinic_id=[3, 3, 3, 1, 3], accredited_id=[2] * 5)
        )
        self.assertTrue(consensus(t, b, m, m).item())
        self.assertFalse(consensus(t.iloc[:4], b, m, m).item())
        self.assertFalse(consensus(t.iloc[:3], b, m, m).item())
        self.assertFalse(consensus(t, b, m, m.assign(accredited_id=4)).item())
        self.assertFalse(consensus(t, m, m, m).item())
        t.loc[1, "accredited_id"] = 5
        self.assertFalse(consensus(t, b, m, m).item())


class District(unittest.TestCase):
    def test_class(self):
        p = pd.DataFrame(
            dict(
                pid=["1", "2", "3", "4", "5", "5"],
                strap=[str(i).zfill(10) for i in [1, 2, 3, 4, 5, 5]],
                entity="GREGG COUNTY",
                code="A1",
                desc="REAL - RESIDENTIAL, SINGLE FAMILY",
                val=11000,
                built="2000",
                heat=991,
            )
        )
        p.loc[1, "code"] = "C1"
        p.loc[2, "heat"] = 0
        p.loc[3, "entity"] = ""
        self.assertEqual(residential(p).tolist(), [True] + [False] * 5)

    def test_geometry(self):
        a = pd.DataFrame(
            dict(
                key=list("123456"),
                prop_id=[1, 2, 3, 4, 5, 7],
                geo_id=list("abccde"),
                county="GGG",
                situs_zip="75601",
                imprv_val=100,
            )
        )
        a.loc[1, "situs_zip"] = ""
        g = np.array([sh.box(0, 0, 1, 1)] * 6)
        g[4] = None
        self.assertEqual(identity(a, g).tolist(), [True] + [False] * 5)
