import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import shapely as sh
from county10 import homes
from cross10 import score
from erie10 import collect
from grid08 import total
from paired10 import sample
from risk10 import calibration, choose, gate
from screen10 import home, unique, valid


class Tests(unittest.TestCase):
    def test_repeat_either_key(self):
        d = pd.DataFrame(dict(a=[1, 1, 2, 3], b=[1, 2, 2, 4]))
        self.assertEqual(unique(d, ["a", "b"]).tolist(), [False, False, False, True])

    def test_empty_geometry(self):
        self.assertEqual(
            valid(
                np.array([sh.box(0, 0, 1, 1), sh.Point(0, 0), None, sh.box(0, 0, 0, 1)])
            ).tolist(),
            [True, False, False, False],
        )

    def test_fort(self):
        d = pd.DataFrame(
            dict(
                Land_State_Code=["A1"] * 3,
                Building_SPTB_Code=["A1", "A1", "A3"],
                Building_Class=["RG2"] * 3,
                Year_Built=[2006] * 3,
                Total_Living_Area_SqFT=[1000, 0, 1000],
                Improvement_Value=[1] * 3,
            )
        )
        self.assertEqual(home(d).tolist(), [True, False, False])

    def test_erie(self):
        d = pd.DataFrame(
            {
                "class": ["R"] * 3,
                "luc": ["R-10", "R-00", "R-10"],
                "lucdesc": ["SINGLE FAMILY", "RES VACANT", "SINGLE FAMILY"],
                "sqft": [3000] * 3,
                "bldgval": [1, 1, 0],
            }
        )
        self.assertEqual(homes(d).tolist(), [True, False, False])

    def test_inventory_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "ids.json").write_text("[{},[1]]")
            with patch(
                "erie10.fetch",
                side_effect=[
                    {"editingInfo": {"rev": 1}},
                    {"objectIds": [1]},
                    {"count": 1},
                ],
            ):
                with self.assertRaisesRegex(ValueError, "fresh staging"):
                    collect(p, expected=1)
            self.assertEqual((p / "ids.json").read_text(), "[{},[1]]")

    def test_preserve_pair(self):
        d = pd.DataFrame(
            dict(
                block_id=["a"] * 3,
                way=[3, 1, 2],
                clinic_seconds=[1, 10, 100],
                accredited_seconds=[2, 20, 200],
                clinic_meters=[10, 100, 1000],
                accredited_meters=[20, 200, 2000],
            )
        )
        a = choose(d, 15)
        self.assertEqual(
            a.loc["a"].tolist(),
            d.set_index("block_id").iloc[1].tolist() + [198.0, 297.0],
        )

    def test_boundary(self):
        c = pd.DataFrame(dict(gap_m=[50, 51], clinic_s=[1, 2], accredited_s=[3, 4]))
        b = c * 10
        d = gate(c, b)
        self.assertEqual(d.clinic_s.tolist(), [1, 20])
        self.assertEqual(score(d).tolist(), [3, 40])

    def test_repeated_county(self):
        d = pd.DataFrame(index=["123450000000001"])
        with self.assertRaisesRegex(ValueError, "leakage"):
            calibration(d, d)

    def test_stable_sample(self):
        d = pd.DataFrame(
            dict(key=["A", "B", "C"], block_id=["K", "K", "M"], way=[3, 2, 1])
        )
        self.assertTrue(sample(d).equals(sample(d.iloc[::-1])))

    def test_grid_count(self):
        d = pd.DataFrame(
            dict(
                grid_paired=[3],
                trial_pairs=[50],
                trial_cells=[2],
                unmatched_grid=[1],
                unmatched_inside=[0],
                unmatched_outside=[1],
            )
        )
        self.assertEqual(total(d)["hidden_loss"], 1)
