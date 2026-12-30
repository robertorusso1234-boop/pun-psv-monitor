"""Interfaccia a riga di comando di pun-psv-monitor.

Uso:
    pun-psv-monitor [--config config.json] [--json] [--no-bill]

Senza --config usa config.example.json accanto al progetto, se presente,
oppure i valori di esempio incorporati (gli stessi del file di esempio).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

from . import gme, indices
from .bill import BillEstimate, estimate_bill

DEFAULT_CONFIG: dict = {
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


def _load_config(path: str | None) -> dict:
    if path:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    candidate = Path.cwd() / "config.json"
    if candidate.exists():
        with open(candidate, encoding="utf-8") as fh:
            return json.load(fh)
    return DEFAULT_CONFIG


def _fmt_date(day: date | None) -> str:
    return day.isoformat() if day else "n.d."


def _quote_to_dict(quote: indices.IndexQuote) -> dict:
    data = asdict(quote)
    data["data_date"] = _fmt_date(quote.data_date)
    data["previous_date"] = _fmt_date(quote.previous_date)
    return data


def _print_quote(quote: indices.IndexQuote) -> None:
    if quote.name == "PUN":
        value = f"{quote.value:.5f} {quote.unit} ({quote.native_value_eur_mwh:.2f} EUR/MWh)"
    else:
        value = f"{quote.value:.3f} {quote.unit} ({quote.native_value_eur_mwh:.2f} EUR/MWh)"
    line = f"{quote.name} del {_fmt_date(quote.data_date)}: {value}"
    if quote.change_pct is not None and quote.previous_value is not None:
        sign = "+" if quote.change_pct >= 0 else ""
        line += (
            f" | variazione {sign}{quote.change_pct:.2f}%"
            f" sul {_fmt_date(quote.previous_date)}"
        )
    print(line)
    print(f"   fonte: {quote.source}")


def _print_bill(estimate: BillEstimate) -> None:
    print()
    print("Stima mensile (solo componente energia + quota fissa da configurazione):")
    for part in (estimate.luce, estimate.gas):
        label = "Luce" if part.utility == "luce" else "Gas"
        print(
            f"  {label}: consumo medio {part.monthly_consumption:.0f} "
            f"{part.consumption_unit}/mese | indicizzata "
            f"{part.indexed_monthly:.2f} EUR/mese | fissa "
            f"{part.fixed_monthly:.2f} EUR/mese"
        )
    print(
        f"  Totale: indicizzata {estimate.total_indexed_monthly:.2f} EUR/mese | "
        f"fissa {estimate.total_fixed_monthly:.2f} EUR/mese"
    )
    if estimate.cheaper == "pari":
        print("  Le due offerte si equivalgono, ai valori di oggi.")
    else:
        print(
            f"  Conviene l'offerta {estimate.cheaper}: "
            f"{estimate.saving_monthly:.2f} EUR/mese, "
            f"{estimate.saving_yearly:.2f} EUR/anno."
        )
    print(
        "  La stima non include oneri di rete, imposte e IVA: "
        "non e il totale della bolletta."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pun-psv-monitor",
        description=(
            "Ultimi valori di PUN e PSV dai dati pubblici del GME e stima "
            "di confronto tra offerta indicizzata e offerta a prezzo fisso."
        ),
    )
    parser.add_argument(
        "--config",
        help="file JSON di configurazione (default: config.json nella cartella corrente, se presente)",
    )
    parser.add_argument(
        "--json", action="store_true", help="stampa il risultato in formato JSON"
    )
    parser.add_argument(
        "--no-bill",
        action="store_true",
        help="mostra solo gli indici, senza la stima di confronto",
    )
    args = parser.parse_args(argv)

    quotes: dict[str, indices.IndexQuote | None] = {}
    errors: dict[str, str] = {}
    for name, fetcher in (("PUN", indices.fetch_pun), ("PSV", indices.fetch_psv)):
        try:
            quotes[name] = fetcher()
        except gme.SourceError as exc:
            quotes[name] = None
            errors[name] = str(exc)

    estimate: BillEstimate | None = None
    if not args.no_bill and quotes["PUN"] and quotes["PSV"]:
        config = _load_config(args.config)
        estimate = estimate_bill(config, quotes["PUN"].value, quotes["PSV"].value)

    if args.json:
        output = {
            "pun": _quote_to_dict(quotes["PUN"]) if quotes["PUN"] else None,
            "psv": _quote_to_dict(quotes["PSV"]) if quotes["PSV"] else None,
            "errori": errors,
            "stima_bolletta": asdict(estimate) if estimate else None,
        }
        print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        print("Indici PUN e PSV, dati GME")
        for name in ("PUN", "PSV"):
            quote = quotes[name]
            if quote is None:
                print(f"{name}: non disponibile ({errors.get(name, 'errore')})")
            else:
                _print_quote(quote)
        if estimate is not None:
            _print_bill(estimate)

    return 0 if (quotes["PUN"] or quotes["PSV"]) else 1


if __name__ == "__main__":
    sys.exit(main())
