import unittest
import numpy as np
import pandas as pd
import shapely as sh
from distribution18 import veto
from interior18 import centers, exclusive
from brazos18 import admissible


class DistributionTest(unittest.TestCase):
    def check_case(self, xy, gap, units):
        base = pd.DataFrame(
            dict(road_gap_m=[gap], housing_units=[units], lon_e6=[0], lat_e6=[0]),
            index=["b"],
        )
        t = pd.DataFrame(dict(block_id="b", lon_e6=xy, lat_e6=0))
        return bool(veto(t, base).iloc[0])

    def test_one_side(self):
        self.assertTrue(self.check_case([10, 20, 30], 50, 6))
        self.assertTrue(self.check_case([10, 20, 30], 51, 7))
        self.assertFalse(self.check_case([10, 20, 30], 51, 6))

    def test_opposite(self):
        self.assertFalse(self.check_case([10, 20, -30], 49, 8))

    def test_inadequate(self):
        self.assertFalse(self.check_case([10, 20], 49, 8))
        self.assertFalse(self.check_case([0, 0, 0], 49, 8))


class LocationTest(unittest.TestCase):
    def test_exclusive(self):
        g = np.array([sh.box(0, 0, 4, 4), sh.box(3, 0, 6, 4)])
        p = sh.points([[2, 2], [3.5, 2], [0, 1], [5, 3], [8, 8]])
        self.assertEqual(
            exclusive(p, g, np.zeros(5, dtype=int)).tolist(),
            [True, False, False, False, False],
        )

    def test_symmetric(self):
        for t in centers(np.array([sh.box(-20, -30, 20, 30)])).values():
            self.assertLess(sh.distance(t[0], sh.Point(0, 0)), 1e-6)

    def test_screen(self):
        a = pd.DataFrame(
            dict(
                PROP_ID=[1, 2, 2, 3, 4, 5, 6],
                prop_id_1=[1, 2, 2, 3, 4, 8, 6],
                state_cd=["A1"] * 6 + ["C1"],
                yr_blt=1978,
                yr_built="1978",
                ImpCnt="1",
                living_are=1000,
                Imprv_Val=100,
                geo_id=[str(i).zfill(16) for i in range(7)],
            )
        )
        g = np.array([sh.box(0, 0, 1, 1)] * 7)
        g[3] = None
        a.loc[4, "ImpCnt"] = "2"
        self.assertEqual(admissible(a, g).tolist(), [True] + [False] * 6)
