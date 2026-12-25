"""Synthetic regressions. No record-level study fixtures."""

import unittest

import numpy as np
import pandas as pd
from genesee12 import CLASS, FIELDS
from guard12 import guard
from holdout11 import SPEC as OLD
from holdout12 import SPEC
from lots12 import identity, improved
from reviews12 import compare, rank


class Tests(unittest.TestCase):
    def test_keys(self):
        x = dict(
            ParIDShort="01-02-333-444",
            ParcelID="25-01-02-333-444",
            PARIDPACK="0102333444",
        )
        a = pd.DataFrame(
            [
                x,
                x | {"PARIDPACK": "102333444"},
                x | {"ParcelID": "01-02-333-444"},
                x | {"ParIDShort": None},
            ]
        )
        self.assertEqual(identity(a).tolist(), [True, False, False, False])

    def test_filter(self):
        x = dict(
            PropClass=CLASS, ParcelType="Lot", ClassType="Residential", IsExempt="No"
        )
        rows = [
            x,
            x | dict(ParcelType="Tract"),
            x | dict(ParcelType="Condo"),
            x | dict(PropClass="402"),
            x | dict(ClassType="Commercial"),
            x | dict(IsExempt="Yes"),
        ]
        self.assertEqual(
            improved(pd.DataFrame(rows)).tolist(),
            [True, True, False, False, False, False],
        )
        self.assertFalse(
            any(
                i in FIELDS.lower()
                for i in ["name", "street", "own", "tax", "propcomb"]
            )
        )

    def test_agreement(self):
        a = pd.DataFrame(
            dict(
                clinic_wrong_pct=[0.0, 1.0, 2.0],
                accredited_wrong_pct=[0.0] * 3,
                clinic_s=[1.0, 2.0, 3.0],
                clinic_mi=[4.0, 5.0, 6.0],
            )
        )
        b = a.copy()
        b["clinic_s"] = 0
        b["clinic_mi"] = 2
        info = pd.DataFrame(
            dict(support=[True, True, False], same_dest=[True, False, True])
        )
        t = pd.concat(dict(census=a, balanced=b, info=info), axis=1)
        g = guard(t).guard
        self.assertEqual(g.clinic_s.tolist(), [0, 2, 3])
        self.assertEqual(g.clinic_mi.tolist(), [2, 5, 6])
        t.loc[0, ("balanced", "clinic_wrong_pct")] = 1
        with self.assertRaises(ValueError):
            guard(t)

    def test_tie(self):
        a = pd.DataFrame(
            dict(
                warn=[True, True, False, False],
                d1=[5] * 4,
                d2=[14, 7, 6, 7],
                key=["d", "c", "b", "a"],
            )
        )
        b = a.copy()
        b["warn"] = [True, False, True, True]
        self.assertEqual(rank(a, b).tolist(), [0, 2, 3, 1])
        a["error_s"] = [9, 1, 1, 500]
        self.assertEqual(rank(a, b).tolist(), [0, 2, 3, 1])

    def test_review_budget(self):
        a = pd.DataFrame(
            dict(
                key=["a", "b", "c"],
                block_id=["1", "2", "3"],
                status=[0, 0, 0],
                ref_status=[0, 0, 2],
                d1=[5, 15, 7],
                d2=[15, 26, 9],
                error_s=[60, 59, np.nan],
                wrong=[False, False, False],
                warn=[True, False, True],
                diff_s=[60] * 3,
                alt_status=[0] * 3,
                dest_diff=[False] * 3,
                road_gap_m=[5, 15, 7],
            )
        )
        z = compare(a, a.copy())
        self.assertEqual(z["common"], 2)
        self.assertEqual(z["vote"]["n"], 1)
        self.assertEqual(z["vote"]["captured"], 1)
        self.assertEqual(z["gap"]["captured"], 0)
        with self.assertRaises(ValueError):
            compare(a, a.assign(d2=[14, 26, 9]))

    def test_geography(self):
        self.assertFalse({v[0] for v in SPEC.values()} & {v[0] for v in OLD.values()})
        self.assertEqual(sum(v[2] for v in SPEC.values()), 59884)


class CityTests(unittest.TestCase):
    def test_city(self):
        import city12

        a = dict(
            PIN="0000 111",
            PIN_1="0000 111",
            RPIN="R0000 111",
            TAXPIN="R0000 111",
            LRSN=1,
            LRSN_1=1,
            LOCSTATE="GA",
            PARCELTYPE="P",
            PROPCLAS="101",
            PCDESC="Residential SFR",
            DWLGVAL1="2",
        )
        t = pd.DataFrame(
            [
                a,
                a | dict(LRSN_1=2),
                a | dict(RPIN="x"),
                a | dict(PCDESC="Residential Vacant"),
                a | dict(DWLGVAL1="0"),
            ]
        )
        self.assertEqual(city12.identity(t).tolist(), [True, False, False, True, True])
        self.assertEqual(city12.improved(t).tolist(), [True, True, True, False, False])
