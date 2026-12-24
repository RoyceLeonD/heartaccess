import unittest

import numpy as np
import pandas as pd
import shapely as sh
from intake05 import validate
from interval05 import abs_total, medoid, radius, scores
from paired05 import reconcile
from transfer05 import bands
from will05 import overlap


class PassFive(unittest.TestCase):
    def test_missing_page_member(self):
        r = {"features": [{"properties": {"oid": 8}}]}
        with self.assertRaises(ValueError):
            validate(r, [7, 8], ["oid"])
        with self.assertRaises(ValueError):
            validate(r | {"exceededTransferLimit": True}, [8], ["oid"])
        with self.assertRaises(ValueError):
            validate(r, [8], ["oid", "pin"])

    def test_identifiers(self):
        ids = ["000000000" + str(i) for i in [1, 2, 3, 4, 4]]
        a = pd.DataFrame({"PROP_ID": [1, 2, 3, 4, 5], "PID_10": ids})
        b = pd.DataFrame(
            {
                "PROP_ID": [1, 2, 2, 3, 4, 5],
                "geo_id": [ids[0], ids[1], ids[1], "0000000123", ids[3], ids[4]],
            }
        )
        self.assertEqual(
            reconcile("tcad", a, b, {}).tolist(), [True, False, False, False, False]
        )

    def test_building_required(self):
        keys = ["01 111 11 111", "01 111 11 112", "01 111 11 113"]
        a = pd.DataFrame(
            {
                "ParcelID": keys,
                "TAXYR": "2025",
                "PROPERTY_CLASS": "R3",
                "STATUS": "7",
                "BLDG_VALUE": [1, 0, 2],
            }
        )
        b = pd.DataFrame(
            {
                "PARCELID": keys,
                "CLASSDSCRP": ["R3", "R3", "C3"],
                "STATUS": "7",
                "ZIP": "12345",
            }
        )
        self.assertEqual(reconcile("dk25", a, b, {}).tolist(), [True, False, False])

    def test_intersection_over_union(self):
        a = sh.box(0, 0, 3, 3)
        self.assertEqual(overlap(a, a), 1)
        self.assertAlmostEqual(overlap(a, sh.box(1, 0, 4, 3)), 0.5)

    def test_rank_cost(self):
        t = pd.DataFrame({"block_id": ["x", "y", "x", "x", "y"], "v": [5, 5, 1, 1, -1]})
        self.assertEqual(abs_total(t).sort_index().tolist(), [8, 6, 4, 4, 6])

    def test_paired_medoid(self):
        t = pd.DataFrame(
            {
                "way": [4, 2, 3],
                "block_id": "x",
                "clinic_seconds": [3, 4, 6],
                "accredited_seconds": [4, 6, 9],
                "clinic_meters": [3, 4, 6],
                "accredited_meters": [4, 6, 9],
            }
        )
        self.assertEqual(medoid(t).loc["x", "way"], 2)

    def test_bands_and_rounding(self):
        self.assertEqual(radius(np.arange(10) + 0.2), 10)
        with self.assertRaises(ValueError):
            radius(np.arange(6))
        self.assertEqual(
            [
                len(a)
                for a in bands(pd.DataFrame({"units": [49, 50, 199, 200]})).values()
            ],
            [1, 2, 1],
        )

    def test_joint_no_marginal_mix(self):
        t = pd.DataFrame(
            {
                "block_id": "x",
                "housing_units": 4,
                "clinic_id": [1, 2],
                "accredited_id": [3, 4],
                "clinic_seconds": [40, 50],
                "accredited_seconds": [70, 80],
            }
        )
        r = pd.DataFrame(
            {
                "block_id": "x",
                "clinic_id": [1, 1],
                "accredited_id": [4, 3],
                "route_status": "both",
                "clinic": [0.75, 0.5],
                "accredited": [1.2, 1.3],
            }
        )
        z = scores(t, r, t.iloc[:1].set_index("block_id"))
        self.assertEqual(z.loc["x", "miss_set"], 0.5)
        self.assertEqual(z.loc["x", "range_resid"], 10)
