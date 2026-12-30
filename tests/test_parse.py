"""Test di lettura dei file XML del GME, senza accesso alla rete.

Gli archivi ZIP di esempio sono costruiti in memoria con la stessa
struttura dei file reali pubblicati dal GME.
"""

import io
import unittest
import zipfile
from datetime import date

from pun_psv_monitor import gme


def make_zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


MGP_XML = """<?xml version="1.0" standalone="yes"?>
<NewDataSet>
  <Prezzi>
    <Data>20261229</Data>
    <Mercato>MGP</Mercato>
    <Ora>1</Ora>
    <PUN>150,50</PUN>
    <NORD>148,00</NORD>
  </Prezzi>
  <Prezzi>
    <Data>20261229</Data>
    <Mercato>MGP</Mercato>
    <Ora>2</Ora>
    <PUN>170,50</PUN>
    <NORD>169,00</NORD>
  </Prezzi>
  <Prezzi>
    <Data>20261229</Data>
    <Mercato>MI1</Mercato>
    <Ora>1</Ora>
    <PUN>999,99</PUN>
    <NORD>999,99</NORD>
  </Prezzi>
</NewDataSet>
"""

GAS_XML = """<?xml version="1.0" standalone="yes"?>
<NewDataSet>
  <negoziazione_continua>
    <DataSessione>20261227</DataSessione>
    <NomeProdotto>MGP-2026-12-28</NomeProdotto>
    <PrimoPrezzo>67</PrimoPrezzo>
    <PrezzoMedio>68.675613</PrezzoMedio>
    <PrezzoControllo>68.1</PrezzoControllo>
  </negoziazione_continua>
  <negoziazione_continua>
    <DataSessione>20261227</DataSessione>
    <NomeProdotto>MGP-2026-12-30</NomeProdotto>
    <PrezzoControllo>64.208</PrezzoControllo>
  </negoziazione_continua>
</NewDataSet>
"""


class ParseNumberTest(unittest.TestCase):
    def test_comma_decimal(self):
        self.assertAlmostEqual(gme._parse_number("150,50"), 150.50)

    def test_dot_decimal(self):
        self.assertAlmostEqual(gme._parse_number("68.675613"), 68.675613)

    def test_empty_and_missing(self):
        self.assertIsNone(gme._parse_number(""))
        self.assertIsNone(gme._parse_number(None))
        self.assertIsNone(gme._parse_number("abc"))


class ParseMgpTest(unittest.TestCase):
    def test_hourly_pun_only_mgp_rows(self):
        payload = make_zip(
            {
                "20261229MGPPrezzi.xml": MGP_XML,
                "20261229MGPPrezzi15.xml": "<NewDataSet />",
            }
        )
        values = gme.parse_mgp_hourly_pun(payload)
        self.assertEqual(values, [150.50, 170.50])

    def test_missing_file_raises(self):
        payload = make_zip({"altro.xml": "<NewDataSet />"})
        with self.assertRaises(gme.SourceError):
            gme.parse_mgp_hourly_pun(payload)


class ParseGasTest(unittest.TestCase):
    def test_session_rows(self):
        payload = make_zip({"20261227MGPGASSintesiScambio.xml": GAS_XML})
        rows = gme.parse_mgpgas_session(payload)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].session_date, date(2026, 12, 27))
        self.assertEqual(rows[0].product, "MGP-2026-12-28")
        self.assertAlmostEqual(rows[0].avg_price_eur_mwh, 68.675613)
        # Il secondo prodotto non ha PrezzoMedio: deve risultare None.
        self.assertIsNone(rows[1].avg_price_eur_mwh)


if __name__ == "__main__":
    unittest.main()
