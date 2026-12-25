"""Regression checks on synthetic data. No private inputs needed."""

import unittest
from unittest.mock import patch

import aligned15
import brazoria15
import choice13
import direction15
import lot15
import numpy as np
import pandas as pd
import shapely as sh
import transfer15
from blind13 import FEATURES


class Tests(unittest.TestCase):
    def test_id(self):
        a = pd.DataFrame(
            dict(
                PID=[1, 2, 2, 3, 4, 5, 0, 2.7, 9],
                GlobalID=["a", "b", "c", "d", "d", None, "e", "f", "g"],
            )
        )
        self.assertEqual(
            brazoria15.stable(a).tolist(),
            [True, False, False, False, False, False, False, False, True],
        )

    def test_house(self):
        d = pd.DataFrame(
            dict(
                kind=["MA"] * 4,
                description=["MAIN AREA"] * 4,
                built=["2010", "2030", "2010", "2010"],
                value=["100", "101", "0", "102"],
                area=["10", "11", "10", "0"],
            )
        )
        self.assertEqual(brazoria15.house(d).tolist(), [True, False, False, False])

    def test_misc(self):
        i = pd.DataFrame(
            dict(
                pid=[1, 1, 2, 2, 3, 3, 4, 4, 5],
                kind=list("RIRRRIRC" + "R"),
                code=["A1"] * 5 + ["F1"] + ["A1"] * 3,
                omitted="N",
                value="100",
            )
        )
        i["description"] = i.kind.map(
            {"R": "Residential", "I": "Misc Imp", "C": "Commercial"}
        )
        self.assertEqual(brazoria15.residential(i, True).pid.tolist(), [1, 5])
        self.assertEqual(brazoria15.residential(i, False).pid.tolist(), [5])

    def test_footprint(self):
        a = sh.box(0, 0, 0.0002, 0.0002)
        for d, ok in [(0, True), (1e-10, True), (1e-7, False)]:
            self.assertEqual(
                bool(brazoria15.same_footprint(a, sh.box(d, 0, 0.0002, 0.0002))), ok
            )

    def test_lot(self):
        a = pd.DataFrame(
            dict(
                LEGALTYPE=["LOT", "BLK", "LOT", "LOT", "LOT"],
                SUBTYPECOD=[0, 0, 0, 1, 0],
                DATE_MOD=["2026-06-01", "2026-01-01", None, "2026-02-01", "2026-09-01"],
            )
        )
        self.assertEqual(lot15.typed(a).tolist(), [True, False, False, False, False])

    def test_direction(self):
        with patch("direction15.subprocess.run") as run:
            direction15.build(2)
            code = run.call_args.kwargs["input"]
            self.assertIn("roads[skip2].b!=roads[sg.e].b", code)
            self.assertIn("p.alt.status=2", code)
            self.assertIn("decide(xy[i],first,second,third", code)

    def test_budget(self):
        a = pd.DataFrame(
            [
                [True, 14, 15, 1, 2, False, 1],
                [True, 14, 15, 0.6, 0, False, 2],
                [False, 14, 27, 1, 0, False, 3],
            ],
            columns=FEATURES,
        )
        c = a.copy()
        c.loc[2, "ratio"] = 0.05
        x = transfer15.compare(a, a, c)
        self.assertEqual(x.direction.tolist(), [True, False, True])
        self.assertTrue(x.sum().eq(2).all())
        with self.assertRaises(ValueError):
            transfer15.compare(a, a, c.assign(wrong=True))

    def test_intact(self):
        base = pd.DataFrame(
            dict(
                block_id=["a", "b"],
                clinic_id=2,
                accredited_id=3,
                clinic_seconds=200,
                accredited_seconds=300,
                clinic_meters=2000,
                accredited_meters=3000,
                road_gap_m=14,
            )
        ).set_index("block_id")
        t = base.loc[["a", "a", "a", "b"]].reset_index()
        t["way"] = [1, 2, 3, 4]
        t["lon_e6"] = -95000000
        t["lat_e6"] = 29000000
        t["clinic_seconds"] = [100, 105, 130, 300]
        t["accredited_seconds"] = [400, 400, 230, 400]
        t["clinic_meters"] = [800, 900, 1200, 1300]
        t["accredited_meters"] = [3100, 3200, 2200, 2300]
        t.loc[3, "clinic_id"] = 4
        before, mask = choice13.pick(t, base)
        after, used = aligned15.pick(t, base)
        self.assertTrue(np.array_equal(mask, used))
        for k in before:
            pd.testing.assert_frame_equal(before[k], after[k])
        r = after["aligned"]
        self.assertEqual(
            r.loc[
                "a",
                [
                    "clinic_seconds",
                    "accredited_seconds",
                    "clinic_meters",
                    "accredited_meters",
                ],
            ].tolist(),
            [130, 230, 1200, 2200],
        )
        self.assertTrue(r.loc["b"].equals(base.loc["b"]))
