"""Pass 14 invariants, using synthetic records only."""

import unittest

import numpy as np
import pandas as pd
from core14 import inside
from jefferson14 import house, parcel_check
from lots14 import concordance, residential
from transfer14 import FEATURES, destination


class Test14(unittest.TestCase):
    def test_token_collision(self):
        a = pd.DataFrame(
            dict(
                GIS_Link=["1A-2-3", "1-A2-3", "2-1-B", "3-1-A", "4--2"],
                PIDN=["1A--2-3", "1-A2-3", "2---1-B", "3-1-B", "4--2"],
            )
        )
        self.assertEqual(concordance(a).tolist(), [False, False, True, False, False])

    def test_residential(self):
        a = pd.DataFrame(
            dict(
                GIS_Link="1-2-3",
                PIDN="1---2-3",
                Account_Num="4",
                RP="R",
                County="300042",
                Appraisal_Year="2026",
                Property_Class=["A", "C1", "A", "A", "A"],
                State_Use_Code="A",
                Living_Area=["225", "225", "", "225", "225"],
                Improvement_Value=["1", "1", "1", "0", "1"],
                Year_Built=["2010"] * 4 + ["2027"],
            )
        )
        self.assertEqual(residential(a).tolist(), [True] + [False] * 4)

    def test_third_key(self):
        a = pd.DataFrame(
            dict(Prop_ID=[1, 2, 3, 4, 5], Parcel_No=["1", None, "4", "4", "6"])
        )
        self.assertEqual(parcel_check(a).tolist(), [True] + [False] * 4)

    def test_improvement(self):
        a = pd.DataFrame(
            dict(
                kind=["HSE", "CVP", "HSE", "HSE"],
                description=["HOUSE", "PORCH", "HOUSE", "HOUSE"],
                area=["10", "10", "0", "10"],
                value="100",
                built=["2000", "2000", "2000", "0"],
            )
        )
        self.assertEqual(house(a).tolist(), [True, False, False, False])

    def test_joint_center(self):
        a = pd.DataFrame(
            dict(
                block_id=["a"] * 3 + ["b"] * 3,
                clinic_meters=[1, 3, 5] * 2,
                accredited_meters=[10, 20, 30] * 2,
            )
        )
        b = pd.DataFrame(
            dict(clinic_meters=[3, 3], accredited_meters=[20, 29]), index=["a", "b"]
        )
        self.assertEqual(inside(a, b).tolist(), [True, False])

    def test_destination_lock(self):
        a = pd.DataFrame(
            dict(
                warn=[True, True, False],
                d1=1,
                d2=10,
                ratio=[np.inf, 0.1, 0.2],
                alt_status=[2, 0, 0],
                dest_diff=[False, False, True],
                key=["a", "b", "c"],
            )
        )[FEATURES]
        self.assertEqual(destination(a, a).tolist(), [True, False, True])
        with self.assertRaises(ValueError):
            destination(a.assign(wrong=True), a)
