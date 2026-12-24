import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import shapely as sh
from destination04 import eligibility, vote
from fallback04 import fallback
from scc04 import matches, usable_keys
from scc_intake04 import ITEM, inventory, page
from will04 import keys


class PassFour(unittest.TestCase):
    def test_silent_id_truncation(self):
        responses = [
            {"serviceItemId": ITEM, "geometryType": "esriGeometryPolygon"},
            {"objectIds": [1]},
            {"objectIds": [250001]},
            {"count": 3},
        ]
        with (
            patch("scc_intake04.query", side_effect=responses),
            self.assertRaisesRegex(ValueError, "ID gap"),
        ):
            inventory()

    def test_no_partial_cache(self):
        with (
            tempfile.TemporaryDirectory() as td,
            patch(
                "scc_intake04.query",
                return_value={"features": [], "exceededTransferLimit": True},
            ),
        ):
            file = Path(td) / "part.gz"
            with self.assertRaises(ValueError):
                page(file, [3])
            self.assertFalse(file.exists())

    def test_santa_clara_keys(self):
        d = pd.DataFrame(
            {
                "APN": [
                    "00000000",
                    "01020304",
                    "01020304",
                    "03030303",
                    "04040404",
                    "05050505",
                    None,
                    "123",
                ],
                "Year_Built": [2000] * 4 + [2027, 2020, 2000, 2001],
            }
        )
        d["APNdashed"] = d.APN
        d.loc[3, "APNdashed"] = "other"
        d.loc[5, "APNdashed"] = "05-05-0505"
        self.assertEqual(
            usable_keys(d, {}).tolist(), [False] * 5 + [True, False, False]
        )

    def test_ambiguous_even_if_second_key_bad(self):
        d = pd.DataFrame(
            {
                "APN": ["11111111", "00000000"],
                "APNdashed": ["11111111", "00000000"],
                "Year_Built": [2015, 2016],
            }
        )
        g = sh.box([0, 0], [0, 0], [3, 1], [3, 1])
        w = pd.DataFrame({"x": [0.1, 0, 2], "y": [0.1, 1, 2], "way": [1, 2, 3]})
        w[["lon_e6", "lat_e6"]] = w[["x", "y"]] * 1e6
        self.assertEqual(matches(d, g, w, {}).way.tolist(), [3])

    def test_pin_repetition_excludes_both(self):
        d = pd.DataFrame({"PIN": [c * 16 for c in "11203"], "SUBTYPE": [0, 0, 0, 0, 1]})
        self.assertEqual(keys(d, {}).tolist(), [False, False, True, False, False])

    def test_joint_not_marginal_consensus(self):
        d = pd.DataFrame(
            {
                "block_id": ["x"] * 10,
                "way": range(10),
                "housing_units": 12,
                "clinic_id": [1] * 9 + [2],
                "accredited_id": [3] * 8 + [4, 3],
                "clinic_seconds": 20,
                "accredited_seconds": 35,
                "clinic_meters": 100,
                "accredited_meters": 200,
            }
        )
        self.assertFalse(eligibility(d).at["x", "strong"])
        self.assertTrue(vote(d).empty)
        d.loc[8, "accredited_id"] = 3
        self.assertTrue(eligibility(d).at["x", "strong"])
        self.assertFalse(eligibility(d).at["x", "unanimous"])
        self.assertEqual(vote(d).at["x", "way"], 0)
        d.loc[2, "accredited_seconds"] = 336
        self.assertFalse(eligibility(d).at["x", "spread_ok"])

    def test_abstain_never_expands(self):
        b = pd.DataFrame({"v": [1.0, 2.0]}, index=["a", "b"])
        self.assertEqual(fallback(b, b.loc[["b"]] * 2).v.tolist(), [1, 4])
        self.assertEqual(b.v.tolist(), [1, 2])
        with self.assertRaises(ValueError):
            fallback(b, b.rename(index={"a": "c"}))
