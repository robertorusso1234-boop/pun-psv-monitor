"""Test della stima di confronto indicizzata contro fisso."""

import unittest

from pun_psv_monitor.bill import estimate_bill

CONFIG = {
    "consumo_elettrico_kwh_anno": 2700,
    "consumo_gas_smc_anno": 1100,
    "luce": {
        "spread_eur_kwh": 0.020,
        "quota_fissa_indicizzata_eur_mese": 10.0,
        "prezzo_fisso_eur_kwh": 0.250,
        "quota_fissa_fisso_eur_mese": 10.0,
    },
    "gas": {
        "spread_eur_smc": 0.050,
        "quota_fissa_indicizzata_eur_mese": 10.0,
        "prezzo_fisso_eur_smc": 0.850,
        "quota_fissa_fisso_eur_mese": 10.0,
    },
}


class BillEstimateTest(unittest.TestCase):
    def test_monthly_consumption_split(self):
        estimate = estimate_bill(CONFIG, pun_eur_kwh=0.20, psv_eur_smc=0.80)
        self.assertAlmostEqual(estimate.luce.monthly_consumption, 225.0)
        self.assertAlmostEqual(estimate.gas.monthly_consumption, 1100 / 12)

    def test_indexed_cheaper(self):
        # PUN 0,18764 e PSV 0,73414 sono i valori reali del 29/12/2026 (PUN)
        # e del 28/12/2026 (PSV): con gli spread di esempio vince
        # l'indicizzata su entrambe le forniture.
        estimate = estimate_bill(CONFIG, pun_eur_kwh=0.18764, psv_eur_smc=0.73414)
        self.assertEqual(estimate.luce.cheaper, "indicizzata")
        self.assertEqual(estimate.gas.cheaper, "indicizzata")
        self.assertEqual(estimate.cheaper, "indicizzata")
        # Luce: 225 * 0,20764 + 10 = 56,72 circa.
        self.assertAlmostEqual(estimate.luce.indexed_monthly, 56.72, places=2)
        # Luce fissa: 225 * 0,25 + 10 = 66,25.
        self.assertAlmostEqual(estimate.luce.fixed_monthly, 66.25, places=2)
        self.assertAlmostEqual(
            estimate.saving_yearly, estimate.saving_monthly * 12
        )

    def test_fixed_cheaper_when_index_high(self):
        estimate = estimate_bill(CONFIG, pun_eur_kwh=0.40, psv_eur_smc=1.20)
        self.assertEqual(estimate.cheaper, "fissa")
        self.assertGreater(estimate.saving_monthly, 0)

    def test_equal_offers(self):
        config = {
            "consumo_elettrico_kwh_anno": 1200,
            "consumo_gas_smc_anno": 1200,
            "luce": {
                "spread_eur_kwh": 0.0,
                "quota_fissa_indicizzata_eur_mese": 5.0,
                "prezzo_fisso_eur_kwh": 0.20,
                "quota_fissa_fisso_eur_mese": 5.0,
            },
            "gas": {
                "spread_eur_smc": 0.0,
                "quota_fissa_indicizzata_eur_mese": 5.0,
                "prezzo_fisso_eur_smc": 0.80,
                "quota_fissa_fisso_eur_mese": 5.0,
            },
        }
        estimate = estimate_bill(config, pun_eur_kwh=0.20, psv_eur_smc=0.80)
        self.assertEqual(estimate.cheaper, "pari")
        self.assertAlmostEqual(estimate.saving_monthly, 0.0)


if __name__ == "__main__":
    unittest.main()
