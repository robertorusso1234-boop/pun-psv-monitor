"""Calcolo degli indici giornalieri PUN e PSV dai dati GME.

PUN: media aritmetica dei valori orari della colonna PUN negli esiti MGP
del giorno di flusso. E il valore giornaliero pubblicato dai principali
osservatori (verifica del 30/12/2026: 29/12 = 187,64 EUR/MWh e
28/12 = 180,35 EUR/MWh, identici agli esiti GME ricalcolati).

PSV: prezzo medio (campo PrezzoMedio, in EUR/MWh) del prodotto giornaliero
"MGP-<data di consegna>" nella negoziazione continua MGP-GAS, preso dalla
sessione piu recente prima del giorno di consegna (di norma il giorno prima).
La conversione in EUR/Smc usa 10,69 kWh per Smc: con questo fattore la serie
ricalcolata riproduce i valori giornalieri pubblicati (verifica del
30/12/2026 su cinque giorni, dal 24 al 28/12/2026, scarto massimo 0,001
EUR/Smc dopo l'arrotondamento a tre decimali). Il valore nativo in EUR/MWh
viene sempre riportato accanto a quello convertito.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from . import gme

# Fattore di conversione da EUR/MWh a EUR/Smc (kWh contenuti in 1 Smc).
KWH_PER_SMC = 10.69

# Quanti giorni indietro cercare un dato prima di arrendersi.
MAX_LOOKBACK_DAYS = 7
# Quante sessioni MGP-GAS indietro cercare il prezzo di un prodotto.
MAX_SESSION_LOOKBACK = 4


@dataclass
class IndexQuote:
    """Un valore di indice con la sua data e la variazione sul dato prima."""

    name: str  # "PUN" o "PSV"
    value: float  # EUR/kWh per il PUN, EUR/Smc per il PSV
    unit: str  # "EUR/kWh" o "EUR/Smc"
    data_date: date
    previous_value: float | None
    previous_date: date | None
    change_pct: float | None
    native_value_eur_mwh: float  # valore nativo GME in EUR/MWh
    source: str  # descrizione breve della fonte


def pct_change(current: float, previous: float | None) -> float | None:
    """Variazione percentuale tra due valori; None se non calcolabile."""
    if previous is None or previous == 0:
        return None
    return (current - previous) / previous * 100.0


def eur_mwh_to_eur_smc(value_eur_mwh: float, kwh_per_smc: float = KWH_PER_SMC) -> float:
    """Converte un prezzo del gas da EUR/MWh a EUR/Smc."""
    return value_eur_mwh * kwh_per_smc / 1000.0


def daily_pun_eur_mwh(hourly_values: list[float]) -> float:
    """PUN giornaliero: media aritmetica dei valori orari."""
    if not hourly_values:
        raise ValueError("nessun valore orario")
    return sum(hourly_values) / len(hourly_values)


def _fetch_pun_day(day: date) -> float:
    payload = gme.download_zip("MGP", "Prezzi", day, gme.HEADERS_MGP)
    return daily_pun_eur_mwh(gme.parse_mgp_hourly_pun(payload))


def fetch_pun(today: date | None = None) -> IndexQuote:
    """Ultimo PUN giornaliero disponibile e variazione sul giorno prima.

    Gli esiti MGP del giorno si conoscono dal pomeriggio del giorno prima;
    se il giorno richiesto non ha ancora esiti si scala indietro.
    """
    today = today or date.today()
    found_day: date | None = None
    found_value: float | None = None
    for offset in range(0, MAX_LOOKBACK_DAYS + 1):
        day = today - timedelta(days=offset)
        try:
            found_value = _fetch_pun_day(day)
            found_day = day
            break
        except gme.SourceError:
            continue
    if found_day is None or found_value is None:
        raise gme.SourceError("PUN non disponibile negli ultimi giorni")

    previous_value: float | None = None
    previous_day: date | None = None
    for offset in range(1, MAX_LOOKBACK_DAYS + 1):
        day = found_day - timedelta(days=offset)
        try:
            previous_value = _fetch_pun_day(day)
            previous_day = day
            break
        except gme.SourceError:
            continue

    return IndexQuote(
        name="PUN",
        value=found_value / 1000.0,
        unit="EUR/kWh",
        data_date=found_day,
        previous_value=None if previous_value is None else previous_value / 1000.0,
        previous_date=previous_day,
        change_pct=pct_change(found_value, previous_value),
        native_value_eur_mwh=found_value,
        source="GME, esiti MGP (media dei PUN orari)",
    )


def _fetch_psv_for_delivery(delivery: date) -> float | None:
    """Prezzo medio MGP-GAS (EUR/MWh) per un giorno di consegna, o None.

    Cerca il prodotto giornaliero nelle sessioni precedenti la consegna,
    dalla piu recente alla piu vecchia.
    """
    product = f"MGP-{delivery.isoformat()}"
    for offset in range(1, MAX_SESSION_LOOKBACK + 1):
        session = delivery - timedelta(days=offset)
        try:
            payload = gme.download_zip(
                "MGPGAS", "SintesiScambio", session, gme.HEADERS_MGPGAS
            )
            rows = gme.parse_mgpgas_session(payload)
        except gme.SourceError:
            continue
        for row in rows:
            if row.product == product and row.avg_price_eur_mwh is not None:
                return row.avg_price_eur_mwh
    return None


def fetch_psv(today: date | None = None) -> IndexQuote:
    """Ultimo PSV giornaliero disponibile e variazione sul giorno prima.

    La data del dato e il giorno di consegna del gas.
    """
    today = today or date.today()
    found_day: date | None = None
    found_value: float | None = None
    for offset in range(0, MAX_LOOKBACK_DAYS + 1):
        day = today - timedelta(days=offset)
        value = _fetch_psv_for_delivery(day)
        if value is not None:
            found_day, found_value = day, value
            break
    if found_day is None or found_value is None:
        raise gme.SourceError("PSV non disponibile negli ultimi giorni")

    previous_value: float | None = None
    previous_day: date | None = None
    for offset in range(1, MAX_LOOKBACK_DAYS + 1):
        day = found_day - timedelta(days=offset)
        value = _fetch_psv_for_delivery(day)
        if value is not None:
            previous_day, previous_value = day, value
            break

    return IndexQuote(
        name="PSV",
        value=eur_mwh_to_eur_smc(found_value),
        unit="EUR/Smc",
        data_date=found_day,
        previous_value=(
            None if previous_value is None else eur_mwh_to_eur_smc(previous_value)
        ),
        previous_date=previous_day,
        change_pct=pct_change(found_value, previous_value),
        native_value_eur_mwh=found_value,
        source="GME, MGP-GAS negoziazione continua (PrezzoMedio del prodotto giornaliero)",
    )
