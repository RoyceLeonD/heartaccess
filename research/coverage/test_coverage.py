"""Boundary cases for the research estimators. No private input required."""

import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import shapely as sh
from blocks import ROUTE_DTYPE, compare_original, residential_points, validate_routes
from crosscheck import sensitivity
from parcels import screen
from validate import compare, select, split


def locations(n=3):
    return pd.DataFrame(
        dict(
            block_id=["01001test"] * n,
            way=range(1, n + 1),
            housing_units=n,
            clinic_seconds=[60, 90, 150, 100][:n],
            accredited_seconds=[3500, 3540, 3599, 3560][:n],
            clinic_meters=500,
            accredited_meters=41000,
            clinic_id=1,
            accredited_id=2,
            status=0,
        )
    )


class Origins(unittest.TestCase):
    def test_representative_is_a_single_pair(self):
        df = locations()
        central, first = select(df.iloc[::-1])
        self.assertEqual((central.way.item(), first.way.item()), (2, 1))
        self.assertEqual((central.clinic_seconds.item(), central.accredited_seconds.item()), (90, 3540))
        self.assertEqual(central.extra_seconds.item(), 3450)

    def test_eligibility_boundaries(self):
        df = locations()
        df["housing_units"] = 6
        df.loc[0, "clinic_seconds"] = 390
        df.loc[0, "accredited_seconds"] = 3840
        df.loc[0, "clinic_meters"] = 5328
        self.assertEqual(len(select(df)[0]), 1)
        for column, value in [
            ("housing_units", 7),
            ("housing_units", 2),
            ("status", 8),
            ("status", 12),
            ("status", 2),
            ("clinic_id", 2),
            ("accredited_id", 5),
            ("clinic_meters", 5329),
            ("clinic_seconds", 391),
            ("accredited_seconds", 3841),
        ]:
            with self.subTest(column=column, value=value):
                changed = df.copy()
                changed.loc[0, column] = value
                self.assertTrue(select(changed)[0].empty)
        self.assertTrue(select(df.iloc[:2])[0].empty)

    def test_scattered_extra_minutes(self):
        df = locations()
        df["clinic_seconds"] = [60, 300, 90]
        df["accredited_seconds"] = [3900, 3600, 3700]
        self.assertTrue(select(df)[0].empty)

    def test_holdout_is_deterministic_and_missing_kept_separate(self):
        df = locations(4)
        train, ref = split(df)
        self.assertEqual(len(train), 3)
        self.assertFalse(train.way.isin(ref.way).any())
        df.loc[df.way == ref.way.item(), "status"] = 2
        again, miss = split(df.iloc[::-1])
        self.assertEqual(ref.way.item(), miss.way.item())
        central, _ = select(again)
        self.assertEqual(len(central), 1)
        self.assertTrue(compare(central, miss).empty)
        self.assertEqual(len(compare(central, ref)), 1)
        with self.assertRaisesRegex(ValueError, "Leaked"):
            compare(central, central)

    def test_strict_interior_and_ambiguous_polygons(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "test.npz"
            np.savez(archive, x=[0, 0.5, 0.5, 1.5], y=[1.0, 1.0, 1.0, 1.0], ids=[1, 2, 3, 4])
            points = residential_points(
                np.array(["a", "b"]), np.array([sh.box(0, 0, 2, 2), sh.box(1, 0, 3, 2)]), archive
            )
            self.assertEqual(points.way.tolist(), [2])

    def test_county_sensitivity(self):
        idx = ["01001001", "01001002", "02002001", "02003001"]
        model = pd.DataFrame({"accredited_minutes": [1.0, 0.0, 3.0, 2.0]}, index=idx)
        base = pd.DataFrame({"accredited_minutes": [1.0, 1.0, 1.0, 4.0]}, index=idx)
        results = sensitivity(model, base)
        self.assertEqual(results["counties"], 3)
        self.assertEqual(results["blocks_tied"], 1)
        self.assertEqual(results["blocks_higher"], 1)
        self.assertEqual(results["mae_delta_minutes"], -0.25)
        self.assertEqual(sensitivity(model, base), results)


class Routing(unittest.TestCase):
    def setUp(self):
        self.clinics = pd.DataFrame(
            dict(
                clinic_id=[1, 2, 3],
                analysis_eligible=[True, True, False],
                accredited_site=[False, True, True],
            )
        )
        self.routes = np.array(
            [
                (1, 2, 300, 0, 200, 500, 30, 40),
                (0, 0, 0, 2, 0, 0, 0, 0),
                (1, 0, 80, 8, 350, 0, 35, 0),
                (0, 0, 45, 12, 0, 0, 0, 0),
            ],
            dtype=ROUTE_DTYPE,
        )

    def test_replay_and_failures(self):
        validate_routes(self.routes, self.clinics)
        original = pd.DataFrame(self.routes)
        original["route_status"] = ["both", "no_road_300m", "clinic_only", "no_path"]
        compare_original(original, self.routes)
        original.loc[0, "clinic_seconds"] += 1
        with self.assertRaisesRegex(ValueError, "Baseline"):
            compare_original(original, self.routes)

    def test_bad_destinations_gaps_and_speeds(self):
        for key, value in [
            ("road_gap_m", 301),
            ("clinic_id", 3),
            ("accredited_id", 1),
            ("accredited_id", 0),
            ("status", 4),
            ("clinic_meters", 5000),
            ("accredited_seconds", 29),
        ]:
            with self.subTest(key=key):
                altered = self.routes.copy()
                altered[key][0] = value
                with self.assertRaises(ValueError):
                    validate_routes(altered, self.clinics)


class ParcelScreen(unittest.TestCase):
    def test_exclude_unstable_ids_shared_and_wrong_area(self):
        raw = pd.DataFrame(
            dict(
                feature_id=range(9),
                parcel_id=["good", "0", "a", "a", None, "b", "c", "d", "e"],
                valid_geometry=True,
                way=[10, 11, 12, 13, 14, 15, 15, -1, 17],
                kind="house",
                x=[0.1] * 8 + [1.5],
                y=0.1,
            )
        )
        out, stats = screen(raw, "Bell", sh.box(0, 0, 1, 1))
        self.assertEqual(out.parcel_id.tolist(), ["good"])
        self.assertEqual(stats["missing_id"], 2)
        self.assertEqual(stats["repeated_id"], 2)
        self.assertEqual(stats["shared_building"], 2)
        self.assertEqual(stats["missing_or_outside"], 1)

    def test_improvement_and_class(self):
        raw = pd.DataFrame(
            dict(
                feature_id=range(6),
                parcel_id=list("abcdef"),
                pYear=[2025] * 5 + [2024],
                stateCd=list("ABCAAA"),
                lvgArea=[15, 25, 50, 0, 20, 30],
                impNHS=0,
                impHS=[1, 1, 1, 1, 0, 1],
                yrBuilt=2001,
                x=0.5,
                y=0.5,
            )
        )
        out, _ = screen(raw, "Cameron", sh.box(0, 0, 1, 1))
        self.assertEqual(out.parcel_id.tolist(), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
