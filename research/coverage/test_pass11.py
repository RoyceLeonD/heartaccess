import unittest

import numpy as np
import pandas as pd
import shapely as sh
from abstain11 import decide
from ambiguity11 import flag
from county11 import housing, keys, qualify
from holdout11 import SPEC
from transfer11 import scale


class Tests(unittest.TestCase):
    def row(self):
        return dict(
            PPN_TEXT="410000000001",
            PPN=410000000001,
            PNUM="41-00-00-000-001",
            PROPERTYCLASS="401  ",
            PROPADDRESSSTATE_ZIPCODE="MI49505 ",
            INROW_FLAG="No",
            CONDO_FLAG="No",
            HYDRO_FLAG="No",
            RAILRDROW_FLAG="No",
            COMMONELEMENT_FLAG="No",
            TAXPARCEL_FLAG="Yes",
        )

    def test_keys(self):
        r = self.row()
        self.assertEqual(
            keys(pd.DataFrame([r, r | {"PPN": 0}, r | {"PNUM": "41"}])).tolist(),
            [True, False, False],
        )

    def test_housing(self):
        r = self.row()
        self.assertEqual(
            housing(
                pd.DataFrame(
                    [
                        r,
                        r | {"PROPERTYCLASS": "402"},
                        r | {"PROPERTYCLASS": "407"},
                        r | {"PROPADDRESSSTATE_ZIPCODE": "MI"},
                        r | {"INROW_FLAG": "Yes"},
                    ]
                )
            ).tolist(),
            [True, False, False, False, False],
        )

    def test_duplicate_tax(self):
        r = self.row()
        v = qualify(pd.DataFrame([r, r]), np.array([sh.box(0, 0, 1, 1)] * 2), {})
        self.assertTrue(v.empty)

    def test_separate_road(self):
        r = self.row()
        v = qualify(
            pd.DataFrame([r, r | {"TAXPARCEL_FLAG": "No"}]),
            np.array([sh.box(0, 0, 1, 1)] * 2),
            {},
        )
        self.assertEqual(len(v), 1)

    def test_warning(self):
        r = dict(status=0, d1=10, d2=20, alt_status=0, diff_s=60, dest_diff=False)
        a = pd.DataFrame(
            [
                r,
                r | {"status": 12},
                r | {"d2": -1},
                r | {"d2": 21},
                r | {"diff_s": 0},
                r | {"diff_s": 0, "dest_diff": True},
            ]
        )
        self.assertEqual(flag(a).tolist(), [True, False, False, False, False, True])

    def test_gate(self):
        from unittest.mock import Mock

        from support11 import C

        m = Mock()
        m.predict.return_value = [1, 2, 2, 2]
        x = pd.DataFrame({k: [1] * 4 for k in C}).assign(
            strict=True,
            support=[True, True, False, True],
            same_dest=[True, True, True, False],
            spatial_width=12,
        )
        b = pd.DataFrame(dict(time=[1] * 4, distance=[4] * 4))
        v = decide(pd.concat(dict(info=x, census=b, medoid=b * 3), axis=1), m)
        self.assertEqual(v.learned.time.tolist(), [1, 3, 1, 1])
        self.assertEqual(v.learned.distance.tolist(), [4, 12, 4, 4])
        self.assertTrue(scale(v).eq(6).all())

    def test_fips(self):
        self.assertEqual(SPEC["union"][0], "13291")
        self.assertEqual(len(set(v[0] for v in SPEC.values())), 3)
