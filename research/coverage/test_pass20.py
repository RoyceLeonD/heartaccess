"""Fail closed on uncertain roll keys. Test the held-out rule and interval construction."""

import unittest
import numpy as np
import pandas as pd
from smith20 import homes
from envelope20 import edges
from compare20 import remote
from validate import DEST


class Pass20(unittest.TestCase):
    def setUp(self):
        self.p = pd.DataFrame(
            [
                dict(
                    PIN="R000123",
                    ACCOUNT="1" * 18,
                    gis="1" * 18,
                    code="A00",
                    use="RESIDENCE",
                    heated="1500",
                    total="2000",
                    year="1990",
                    val="125000",
                )
            ]
        )

    def test_roll(self):
        self.assertTrue(homes(self.p).item())
        for k, v in dict(
            PIN="",
            ACCOUNT="2" * 18,
            gis="",
            code="A60",
            use="OTHER",
            heated="0",
            total="5",
            year="2026",
            val="0",
        ).items():
            self.assertFalse(homes(self.p.assign(**{k: v})).item())

    def test_duplicate_interest(self):
        p = self.p
        for row in (
            p,
            p.assign(PIN="R009999"),
            p.assign(gis="3" * 18, ACCOUNT="3" * 18),
        ):
            self.assertFalse(homes(pd.concat([p, row], ignore_index=True)).any())

    def test_switch(self):
        q = pd.DataFrame(
            dict(
                learned_use=[False] * 4 + [True],
                gap_m=[51, 50, 100, 110, 10],
                ways=[4, 4, 3, 4, 4],
            )
        )
        m = pd.DataFrame([[1, 2]] * 5, columns=DEST)
        g = m.copy()
        g.iloc[3, 1] = 4
        self.assertEqual(remote(q, m, g).tolist(), [True, False, False, False, True])

    def test_mask(self):
        c = np.array([100.0, 120.0, 300.0])
        n = np.array([[42.0, 999.0], [1.0, 170.0], [555.0, 777.0]])
        a, b = edges(
            c,
            n,
            np.array([[True, False], [False, True], [False, False]]),
            np.array([5.0, 8.0, 12.0]),
        )
        np.testing.assert_array_equal(a, [37.0, 112.0, 288.0])
        np.testing.assert_array_equal(b, [105.0, 178.0, 312.0])

    def test_inclusion(self):
        rng = np.random.default_rng(1226)
        c = rng.uniform(0, 5000, 2000)
        n = rng.uniform(0, 5000, (2000, 10))
        mask = rng.random(n.shape) < 0.3
        a, b = edges(c, n, mask, 50)
        self.assertTrue(((a <= c - 50) & (b >= c + 50)).all())
        self.assertTrue(
            (~mask | ((a[:, None] <= n - 50) & (b[:, None] >= n + 50))).all()
        )
