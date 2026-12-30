"""Download e lettura dei file pubblici del GME (mercatoelettrico.org).

Il sito del GME pubblica gli esiti dei mercati in file XML dentro archivi ZIP,
scaricabili dall'endpoint che usa la sezione Download del sito stesso.
La richiesta deve portare gli header del modulo di download (moduleid, tabid,
userid e referer della pagina), altrimenti il server risponde 401.

Endpoint usato:
    https://gme.mercatoelettrico.org/DesktopModules/GmeDownload/API/
        ExcelDownload/downloadzipfile

Mercati usati:
    MGP     (elettricita, settore Prezzi)         per il PUN
    MGPGAS  (gas, settore SintesiScambio)        per il PSV
"""

from __future__ import annotations

import io
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date

BASE_URL = (
    "https://gme.mercatoelettrico.org/DesktopModules/GmeDownload/API/"
    "ExcelDownload/downloadzipfile"
)

# Header del modulo Download per la pagina MGP (elettricita).
HEADERS_MGP = {
    "moduleid": "12103",
    "tabid": "1749",
    "userid": "-1",
    "referer": (
        "https://gme.mercatoelettrico.org/en-us/Home/Results/Electricity/"
        "MGP/Download?valore=Prezzi"
    ),
    "User-Agent": "pun-psv-monitor/0.1 (+https://www.casafullelectric.com)",
}

# Header del modulo Download per la pagina MGP-GAS (negoziazione continua).
HEADERS_MGPGAS = {
    "moduleid": "12135",
    "tabid": "1874",
    "userid": "-1",
    "referer": (
        "https://gme.mercatoelettrico.org/en-us/Home/Results/Gas/MGP-GAS/"
        "Download/ContinuousTrading?valore=Prezzi"
    ),
    "User-Agent": "pun-psv-monitor/0.1 (+https://www.casafullelectric.com)",
}

TIMEOUT_SECONDS = 30


class SourceError(Exception):
    """Il GME non ha restituito dati utilizzabili."""


def _fmt(day: date) -> str:
    return day.strftime("%Y%m%d")


def download_zip(market: str, sector: str, day: date, headers: dict) -> bytes:
    """Scarica l'archivio ZIP degli esiti per un singolo giorno di flusso.

    Solleva SourceError se il server non risponde con uno ZIP valido
    (per i giorni senza esiti il GME risponde 404 con un messaggio JSON).
    """
    query = (
        f"?DataInizio={_fmt(day)}&DataFine={_fmt(day)}&Date={_fmt(day)}"
        f"&Mercato={market}&Settore={sector}&FiltroDate=InizioFine"
    )
    request = urllib.request.Request(BASE_URL + query, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as resp:
            payload = resp.read()
    except Exception as exc:  # HTTPError, URLError, timeout
        raise SourceError(f"download {market}/{sector} del {_fmt(day)}: {exc}") from exc
    if not zipfile.is_zipfile(io.BytesIO(payload)):
        raise SourceError(
            f"risposta non ZIP per {market}/{sector} del {_fmt(day)}"
        )
    return payload


def _read_xml_from_zip(payload: bytes, suffix: str) -> ET.Element:
    """Estrae in memoria il primo file XML il cui nome finisce con suffix."""
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = [n for n in archive.namelist() if n.endswith(suffix)]
        if not names:
            raise SourceError(f"file {suffix} assente nell'archivio GME")
        return ET.fromstring(archive.read(names[0]))


def _parse_number(text: str | None) -> float | None:
    """I file GME usano la virgola o il punto come separatore decimale."""
    if text is None:
        return None
    text = text.strip()
    if not text:
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


@dataclass
class GasSessionRow:
    """Una riga della sintesi di negoziazione continua MGP-GAS."""

    session_date: date
    product: str  # es. "MGP-2026-12-29"
    avg_price_eur_mwh: float | None  # campo PrezzoMedio


def parse_mgp_hourly_pun(payload: bytes) -> list[float]:
    """Valori orari del PUN (EUR/MWh) dal file XML dei prezzi MGP.

    Il file contiene una riga per ora e per zona; la colonna PUN e uguale
    in tutte le righe della stessa ora, qui si raccolgono le righe MGP
    in ordine di ora senza duplicare i valori.
    """
    root = _read_xml_from_zip(payload, "MGPPrezzi.xml")
    hourly: dict[int, float] = {}
    for row in root.iter("Prezzi"):
        if (row.findtext("Mercato") or "").strip() != "MGP":
            continue
        hour_text = row.findtext("Ora")
        pun = _parse_number(row.findtext("PUN"))
        if hour_text is None or pun is None:
            continue
        hourly[int(hour_text)] = pun
    if not hourly:
        raise SourceError("nessuna riga MGP nel file prezzi")
    return [hourly[h] for h in sorted(hourly)]


def parse_mgpgas_session(payload: bytes) -> list[GasSessionRow]:
    """Righe della sintesi di negoziazione continua MGP-GAS."""
    root = _read_xml_from_zip(payload, "MGPGASSintesiScambio.xml")
    rows: list[GasSessionRow] = []
    for row in root.iter("negoziazione_continua"):
        session_text = (row.findtext("DataSessione") or "").strip()
        product = (row.findtext("NomeProdotto") or "").strip()
        if len(session_text) != 8 or not product:
            continue
        session = date(
            int(session_text[0:4]), int(session_text[4:6]), int(session_text[6:8])
        )
        rows.append(
            GasSessionRow(
                session_date=session,
                product=product,
                avg_price_eur_mwh=_parse_number(row.findtext("PrezzoMedio")),
            )
        )
    if not rows:
        raise SourceError("nessuna riga nella sintesi MGP-GAS")
    return rows
