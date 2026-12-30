"""Test delle funzioni di calcolo degli indici (matematica pura)."""

import unittest

from pun_psv_monitor import indices


class PctChangeTest(unittest.TestCase):
    def test_positive_change(self):
        # Valori reali GME: PUN 29/12/2026 contro 28/12/2026.
        self.assertAlmostEqual(
            indices.pct_change(187.64, 180.35), 4.0421, places=3
        )

    def test_negative_change(self):
        self.assertAlmostEqual(indices.pct_change(90.0, 100.0), -10.0)

    def test_not_computable(self):
        self.assertIsNone(indices.pct_change(10.0, None))
        self.assertIsNone(indices.pct_change(10.0, 0.0))


class DailyPunTest(unittest.TestCase):
    def test_average(self):
        self.assertAlmostEqual(
            indices.daily_pun_eur_mwh([100.0, 200.0, 300.0]), 200.0
        )

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            indices.daily_pun_eur_mwh([])


class ConversionTest(unittest.TestCase):
    def test_eur_mwh_to_eur_smc(self):
        # Valore reale GME del prodotto MGP-2026-12-28 (sessione 27/12/2026):
        # 68,675613 EUR/MWh convertiti danno 0,734 EUR/Smc, il PSV del
        # 28/12/2026 pubblicato dagli osservatori.
        self.assertAlmostEqual(
            indices.eur_mwh_to_eur_smc(68.675613), 0.734, places=3
        )

    def test_custom_factor(self):
        self.assertAlmostEqual(
            indices.eur_mwh_to_eur_smc(100.0, kwh_per_smc=10.0), 1.0
        )


if __name__ == "__main__":
    unittest.main()
