"""Synthetic failure and invariance cases. No live records required."""

import unittest

import numpy as np
import pandas as pd
import shapely as sh
from choice13 import pick
from extent13 import order, ratio
from jefferson13 import ids, linked
from lojic13 import FIELDS, check
from screen13 import eligible, identity, reconcile


class Test13(unittest.TestCase):
    def test_destination_gate_and_pair(self):
        cols = "block_id way lon_e6 lat_e6 clinic_id accredited_id clinic_seconds accredited_seconds clinic_meters accredited_meters road_gap_m".split()
        a = pd.DataFrame(
            [
                [k, i, 3000 * i, 10, c, d, 10 * i, 20 * i, 50 * i, 90 * i, i]
                for k in ["a", "b"]
                for i, c, d in [(1, 4, 7), (2, 3, 8), (3, 4, 8)]
            ],
            columns=cols,
        )
        b = a.drop_duplicates("block_id").set_index("block_id").copy()
        b.loc["a", "accredited_id"] = 8
        b.loc["b", "clinic_id"] = 3
        out, used = pick(a, b)
        self.assertEqual(used.tolist(), [True, False])
        for v in out.values():
            self.assertEqual(v.loc["a", cols[4:]].tolist(), a.loc[2, cols[4:]].tolist())
            self.assertTrue(v.loc["b"].equals(b.loc["b"]))

    def test_locked_and_missing(self):
        a = pd.DataFrame(
            dict(
                lon_e6=0,
                lat_e6=0,
                x1=0,
                y1=0,
                x2=10,
                y2=0,
                d1=0,
                d2=[10, -1, 10],
                alt_status=0,
                dest_diff=[False, True, False],
                diff_s=[60, 60, 59],
                key=list("abc"),
                warn=[False, True, False],
            )
        )
        a["ratio"] = ratio(a, [sh.box(-1, -1, 10 / 111320, 1)] * 3)
        np.testing.assert_allclose(a.ratio, [0.5, np.inf, np.inf])
        self.assertEqual(order(a, a).tolist(), [1, 0, 2])

    def test_total(self):
        d = pd.DataFrame(dict(cd=["a"], pid=[1]))
        reconcile(d, dict(a=1, b=0))
        with self.assertRaises(ValueError):
            reconcile(d, dict(a=1, b=1))
        with self.assertRaises(ValueError):
            reconcile(pd.concat([d, d]), dict(a=2))
        with self.assertRaises(ValueError):
            reconcile(d, dict(b=1))

    def test_tx(self):
        t = pd.DataFrame(
            dict(
                PROP_ID=1,
                prop_id_1=[1, 2, 1],
                geo_id="1234-5678-9000",
                TAXID="123456789000",
                simple_geo=["123456789000"] * 2 + ["123456789001"],
            )
        )
        self.assertEqual(identity(t).tolist(), [True, False, False])
        v = pd.DataFrame(
            dict(
                kind="R",
                description="RESIDENTIAL",
                code=["A1", "A1", "A1", "A2"],
                omitted=list("NNYN"),
                value=[1, 0, 2, 3],
            )
        )
        self.assertEqual(eligible(v).tolist(), [True, False, False, False])

    def test_ky(self):
        t = pd.DataFrame(
            dict(
                STATE="KY",
                ZIPCODE="40000",
                PARCEL_TYPE=0,
                LRSN=[1, 1, 2, 3, 4],
                PARCELID=[str(i) * 12 for i in [1, 2, 3, 3, 4]],
                GLOBALID=list("abcde"),
            )
        )
        self.assertEqual(ids(t).tolist(), [False] * 4 + [True])
        self.assertEqual(linked(t).tolist(), [False] * 4 + [True])
        doc = dict(
            features=[dict(attributes={k: 1 for k in FIELDS["ky"].split(",")})],
            spatialReference=dict(latestWkid=2246),
        )
        check(doc, "ky", [1])
        with self.assertRaises(ValueError):
            check(doc, "ky", [2])
        doc["spatialReference"]["latestWkid"] = 4326
        with self.assertRaises(ValueError):
            check(doc, "ky", [1])

    def test_no_control_leakage(self):
        from blind13 import FEATURES, score, select

        d = pd.DataFrame(
            dict(
                warn=[True, False],
                d1=[1.0, 5.0],
                d2=[3.0, 7.0],
                ratio=[1.0, 0.2],
                alt_status=[0, 0],
                dest_diff=[True, False],
                key=["a", "b"],
                error_s=[None, 61.0],
                block_id=["0", "1"],
                wrong=[False, False],
                ref_status=[2, 0],
            )
        )
        with self.assertRaises(ValueError):
            select(d, d)
        p = select(d[FEATURES], d[FEATURES])
        z = score(d, p, d.d1.gt(0))["methods"]
        self.assertEqual(z["direction"]["unavailable"], 1)
        self.assertEqual(z["direction"]["events"], 0)
        self.assertEqual(z["gap"]["events"], 1)
