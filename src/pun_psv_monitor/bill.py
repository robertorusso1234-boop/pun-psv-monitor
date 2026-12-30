"""Stima del costo mensile: offerta indicizzata contro offerta a prezzo fisso.

La stima copre solo due voci, entrambe lette dal file di configurazione:

- la componente energia: consumo mensile medio (consumo annuo diviso 12)
  moltiplicato per il prezzo unitario. Nell'offerta indicizzata il prezzo e
  indice piu spread; in quella fissa e il prezzo bloccato dell'offerta.
- la quota fissa mensile indicata nel file per ciascuna offerta.

Non include oneri di rete e di sistema, imposte, IVA, canone TV o altre voci
di bolletta: quelle voci sono uguali nelle due offerte a parita di consumo,
quindi non cambiano il confronto, ma il totale NON e il totale della
bolletta reale. I numeri di esempio nel file di configurazione sono valori
di partenza da sostituire con quelli della propria offerta.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class UtilityBill:
    """Confronto mensile per una singola fornitura (luce o gas)."""

    utility: str  # "luce" o "gas"
    monthly_consumption: float
    consumption_unit: str  # "kWh" o "Smc"
    indexed_price: float  # EUR per unita di consumo
    fixed_price: float
    indexed_monthly: float  # EUR/mese, energia + quota fissa
    fixed_monthly: float
    cheaper: str  # "indicizzata", "fissa" o "pari"
    saving_monthly: float  # EUR/mese risparmiati con l'offerta piu economica
    saving_yearly: float


@dataclass
class BillEstimate:
    luce: UtilityBill
    gas: UtilityBill
    total_indexed_monthly: float
    total_fixed_monthly: float
    cheaper: str
    saving_monthly: float
    saving_yearly: float


def _compare(
    utility: str,
    annual_consumption: float,
    unit: str,
    index_value: float,
    spread: float,
    indexed_fee: float,
    fixed_price: float,
    fixed_fee: float,
) -> UtilityBill:
    monthly_consumption = annual_consumption / 12.0
    indexed_price = index_value + spread
    indexed_monthly = monthly_consumption * indexed_price + indexed_fee
    fixed_monthly = monthly_consumption * fixed_price + fixed_fee
    diff = indexed_monthly - fixed_monthly
    if abs(diff) < 0.005:
        cheaper = "pari"
    elif diff < 0:
        cheaper = "indicizzata"
    else:
        cheaper = "fissa"
    saving = abs(diff)
    return UtilityBill(
        utility=utility,
        monthly_consumption=monthly_consumption,
        consumption_unit=unit,
        indexed_price=indexed_price,
        fixed_price=fixed_price,
        indexed_monthly=indexed_monthly,
        fixed_monthly=fixed_monthly,
        cheaper=cheaper,
        saving_monthly=saving,
        saving_yearly=saving * 12.0,
    )


def estimate_bill(config: dict, pun_eur_kwh: float, psv_eur_smc: float) -> BillEstimate:
    """Costruisce la stima dal dizionario di configurazione e dagli indici.

    Struttura attesa del file di configurazione: vedi config.example.json.
    """
    luce_cfg = config["luce"]
    gas_cfg = config["gas"]
    luce = _compare(
        utility="luce",
        annual_consumption=float(config["consumo_elettrico_kwh_anno"]),
        unit="kWh",
        index_value=pun_eur_kwh,
        spread=float(luce_cfg["spread_eur_kwh"]),
        indexed_fee=float(luce_cfg["quota_fissa_indicizzata_eur_mese"]),
        fixed_price=float(luce_cfg["prezzo_fisso_eur_kwh"]),
        fixed_fee=float(luce_cfg["quota_fissa_fisso_eur_mese"]),
    )
    gas = _compare(
        utility="gas",
        annual_consumption=float(config["consumo_gas_smc_anno"]),
        unit="Smc",
        index_value=psv_eur_smc,
        spread=float(gas_cfg["spread_eur_smc"]),
        indexed_fee=float(gas_cfg["quota_fissa_indicizzata_eur_mese"]),
        fixed_price=float(gas_cfg["prezzo_fisso_eur_smc"]),
        fixed_fee=float(gas_cfg["quota_fissa_fisso_eur_mese"]),
    )
    total_indexed = luce.indexed_monthly + gas.indexed_monthly
    total_fixed = luce.fixed_monthly + gas.fixed_monthly
    diff = total_indexed - total_fixed
    if abs(diff) < 0.005:
        cheaper = "pari"
    elif diff < 0:
        cheaper = "indicizzata"
    else:
        cheaper = "fissa"
    saving = abs(diff)
    return BillEstimate(
        luce=luce,
        gas=gas,
        total_indexed_monthly=total_indexed,
        total_fixed_monthly=total_fixed,
        cheaper=cheaper,
        saving_monthly=saving,
        saving_yearly=saving * 12.0,
    )
