"""Regression checks for private parcel intake, uncertainty and route selection."""

import unittest
import numpy as np
import pandas as pd
from bands21 import width, score, factor
from mont21 import eligible
from houston21 import valid
from anchor21 import anchor, COLS


class Pass21(unittest.TestCase):
    def test_inventory_order(self):
        data = {"features": [{"properties": {"OBJECTID": i}} for i in [7, 10]]}
        valid(data, [7, 10])
        for ids in [[10, 7], [7], [7, 7], [7, 10, 11]]:
            with self.assertRaises(ValueError):
                valid(data, ids)

    def test_id_and_evidence(self):
        t = pd.DataFrame(
            dict(
                PARCEL_ID=[1, 1, 2, 3, 4, 5, 6, 7, 8.5, 0, 9],
                STATECLASS="A1",
                YEAR_BUILT=2007,
                IMPR_SQ_FT=860,
                TAX_YEAR=2026,
            )
        )
        t.loc[3, "YEAR_BUILT"] = 2023
        t.loc[4, "IMPR_SQ_FT"] = 0
        t.loc[5, "STATECLASS"] = "A10"
        t.loc[6, "TAX_YEAR"] = 2024
        t.loc[7, "TAX_YEAR"] = np.nan
        t.loc[10, "PARCEL_ID"] = np.nan
        self.assertEqual(t[eligible(t, 2026)].index.tolist(), [2])

    def test_union(self):
        np.testing.assert_array_equal(
            width(np.array([[9, 9, 9], [8, 1, 0], [9, 5, 1]]), np.array([1, 1, 2])),
            [2, 5, 12],
        )

    def test_calibrate(self):
        self.assertEqual(factor(np.arange(19)[::-1]), 17)
        with self.assertRaises(ValueError):
            factor([1.0, 2.0, 3.0])

    def test_split(self):
        p = pd.DataFrame(
            [[1, 1, 60, 60, 800, 800, 20], [2, 1, 160, 60, 2800, 800, 10]], columns=COLS
        )
        b = p.iloc[:1].copy()
        y = pd.concat([b, b], ignore_index=True).assign(block_id=0)
        y.loc[1, "clinic_seconds"] = 110
        z = score(
            b,
            y,
            p,
            np.array([[0, 1]]),
            np.array([[0, 1200]]),
            np.ones(1),
            [10, 600],
            1.0,
        )
        self.assertEqual(z.envelope.item(), 100)
        self.assertEqual(z.split.item(), 0)
        self.assertEqual(z.cap.item(), 0)
        self.assertEqual(z.cap_meters.item(), 750)
        y.loc[1, "block_id"] = 2
        with self.assertRaises(ValueError):
            score(
                b,
                y,
                p,
                np.array([[0, 1]]),
                np.array([[0, 1200]]),
                np.ones(1),
                [10, 600],
                1.0,
            )

    def test_exact_route(self):
        t = pd.DataFrame(
            [[1, 1, 60, 60, 800, 800, 20], [1, 2, 160, 60, 2800, 800, 10]], columns=COLS
        ).assign(
            block_id="a", way=[11, 12], lon_e6=[-76000000, -76001234], lat_e6=38000000
        )
        b = t.iloc[:1].set_index("block_id").assign(housing_units=5, clinic_seconds=130)
        self.assertEqual(anchor(t, b, b).loc["a"].tolist(), t.loc[0, COLS].tolist())
        t["clinic_id"] = 99
        self.assertEqual(anchor(t, b, b).loc["a"].tolist(), b.loc["a", COLS].tolist())


if __name__ == "__main__":
    unittest.main()
