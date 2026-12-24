import unittest

import pandas as pd
from allegheny09 import housing, keep
from guard09 import floor, select
from inventory09 import RESOURCE, TOTAL, validate
from paired09 import sample


class Tests(unittest.TestCase):
    def test_duplicate_pin(self):
        k = "0000X00000000001"
        self.assertEqual(
            keep(pd.Series([k, k, k[:-1] + "2", "UNASSIGNED", None])).tolist(),
            [False, False, True, False, False],
        )

    def test_short_page(self):
        a = dict(
            resource_id=RESOURCE,
            total=TOTAL,
            records=[dict(_id=1, pin="", municode="")],
        )
        validate(a, TOTAL - 1)
        with self.assertRaises(ValueError):
            validate(a, TOTAL - 2)
        a["records"][0]["address"] = ""
        with self.assertRaises(ValueError):
            validate(a, TOTAL - 1)

    def test_improvement_evidence(self):
        seed = dict(
            CLASS="R",
            CLASSDESC="RESIDENTIAL",
            USECODE="010",
            USEDESC="SINGLE FAMILY",
            CARDNUMBER="1",
            PROPERTYSTATE="PA",
            PROPERTYZIP="00000",
            YEARBLT="1970",
            FINISHEDLIVINGAREA="1000",
            FAIRMARKETBUILDING="1",
            BEDROOMS="2",
            FULLBATHS="1",
        )
        d = pd.DataFrame(
            [
                seed,
                seed | dict(USEDESC="VACANT LAND"),
                seed | dict(USECODE="100"),
                seed | dict(CARDNUMBER="2"),
                seed | dict(YEARBLT="2027"),
                seed | dict(FULLBATHS="0"),
                seed | dict(FINISHEDLIVINGAREA=None),
            ]
        )
        self.assertEqual(housing(d).tolist(), [True] + [False] * 6)

    def test_floor(self):
        t = pd.DataFrame(
            dict(tract_support=[0.24, 0.25, 0.3], prior=[9, 9, 9], spatial=[5, 5, 10])
        )
        self.assertEqual(floor(t, "sparse").tolist(), [9, 5, 10])
        self.assertEqual(floor(t, "all").tolist(), [9, 9, 10])

    def test_blind(self):
        t = pd.DataFrame(
            dict(
                block_id=["a", "a", "b"],
                way=[3, 8, 1],
                key=["x", "y", "z"],
                status=[0, 2, 0],
            )
        )
        v = sample(t)
        self.assertTrue(v.key.equals(sample(t.iloc[::-1].assign(status=12)).key))
        with self.assertRaises(ValueError):
            sample(t.assign(way=1))

    def test_gap_tie(self):
        f = pd.DataFrame(
            dict(
                block_id=["x"] * 3,
                way=[1, 2, 3],
                clinic_seconds=[15, 15, 15],
                accredited_seconds=[60, 60, 60],
                clinic_meters=[13, 14, 15],
                accredited_meters=[33, 34, 35],
                road_gap_m=[25, 70, 14],
            )
        )
        b = pd.DataFrame(dict(accredited_seconds=[70]), index=["x"])
        a = select(f, b, 0)
        self.assertEqual(a.loc["x", "way"], 1)
        self.assertEqual(a.loc["x", "accredited_meters"], 33)
