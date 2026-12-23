import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from model02 import choices, interval
from sf02 import load
from test_coverage import locations


class PassTwo(unittest.TestCase):
    def test_short_gap_cannot_rescue_incomplete_pair(self):
        x = locations().assign(road_gap_m=[1, 30, 25], lon_e6=[1, 2, 3], lat_e6=5)
        x.loc[0, "status"] = 12
        self.assertTrue(all(v.empty for v in choices(x).values()))

    def test_tied_times_prefer_near_road_and_keep_whole_pair(self):
        x = locations().assign(
            road_gap_m=[60, 15, 40],
            lon_e6=[1, 2, 3],
            lat_e6=5,
            clinic_seconds=30,
            accredited_seconds=40,
            accredited_meters=[180, 230, 210],
        )
        m = choices(x)
        self.assertEqual(m["central"].way.item(), 1)
        self.assertEqual(m["gap"].way.item(), 2)
        self.assertEqual(m["gap"].accredited_meters.item(), 230)

    def test_cluster_weight(self):
        x = pd.Series([2.0, 2.0, 2.0], index=["01001a", "01001b", "01002a"])
        self.assertEqual(
            interval(x, 5), {"clusters": 2, "delta_s": 2.0, "ci95_s": [2.0, 2.0]}
        )

    def test_page_replacement_and_repeat(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            for f in ["source.json", "after.json"]:
                (folder / f).write_text(
                    json.dumps(
                        {
                            "id": "source",
                            "rowsUpdatedAt": 1,
                            "license": {"name": "test"},
                        }
                    )
                )
            for data in ["id,key\nB,2\nA,1\n", "id,key\nA,1\nA,1\n"]:
                (folder / "keys.csv").write_text(
                    "id,key\nA,1\nB,2\n" if "B" in data else data
                )
                (folder / "page0.csv").write_text(data)
                with self.assertRaises(ValueError):
                    load(folder, "source", "page", 1, ["id", "key"], 2)
