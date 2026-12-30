# pun-psv-monitor

Monitor da terminale per i due indici che decidono il prezzo delle offerte
indicizzate in Italia: il PUN per la luce e il PSV per il gas. I dati sono
quelli pubblici del GME (Gestore dei Mercati Energetici), scaricati al
momento della richiesta. Ogni valore viene stampato con la data del dato,
mai presentato come "di oggi" se e di un giorno precedente.

Oltre agli indici, il programma stima il costo mensile di un'offerta
indicizzata e di un'offerta a prezzo fisso per una famiglia tipo, usando i
consumi e le condizioni scritti in un file di configurazione.

Progetto di Casa Full-Electric (https://www.casafullelectric.com).

## Cosa fa

- Legge l'ultimo PUN giornaliero disponibile dagli esiti MGP del GME e lo
  mostra in EUR/kWh, con la data e la variazione percentuale sul giorno
  precedente.
- Legge l'ultimo PSV giornaliero disponibile dagli esiti MGP-GAS del GME e
  lo mostra in EUR/Smc (e in EUR/MWh, l'unita nativa del GME), con data e
  variazione percentuale.
- Confronta il costo mensile stimato di un'offerta indicizzata (indice piu
  spread) con quello di un'offerta a prezzo fisso, per luce e gas, e dice
  quale conviene e di quanto.
- Stampa un riepilogo leggibile oppure, con `--json`, un JSON completo.

## Fonti e metodo

Fonte unica: il sito del GME, sezione Download degli esiti
(mercatoelettrico.org). Il programma scarica gli stessi archivi ZIP con
file XML che il sito offre ai visitatori, dall'endpoint pubblico usato
dalla pagina di download:

```
https://gme.mercatoelettrico.org/DesktopModules/GmeDownload/API/ExcelDownload/downloadzipfile
```

La richiesta porta gli header del modulo di download della pagina
(moduleid, tabid, userid, referer): senza quegli header il server
risponde 401. Se il GME cambia la struttura del sito, questi valori sono
da aggiornare nelle costanti in cima a `src/pun_psv_monitor/gme.py`.

PUN: dal file `YYYYMMDDMGPPrezzi.xml` si prendono i valori orari della
colonna PUN e se ne fa la media aritmetica. E il PUN giornaliero che
pubblicano gli osservatori di mercato: il 30 dicembre 2026 il ricalcolo
dagli esiti GME ha dato 187,64 EUR/MWh per il 29/12 e 180,35 EUR/MWh per
il 28/12, identici ai valori pubblicati.

PSV: dal file `YYYYMMDDMGPGASSintesiScambio.xml` (sintesi della
negoziazione continua MGP-GAS) si prende il campo PrezzoMedio, in
EUR/MWh, del prodotto giornaliero con consegna nel giorno cercato, nella
sessione piu recente prima della consegna (di norma la sessione del
giorno prima). La conversione in EUR/Smc usa 10,69 kWh per Smc. Con
questo fattore la serie ricalcolata riproduce i valori giornalieri
pubblicati: verifica del 30 dicembre 2026 sui giorni dal 24 al 28/12,
tutti coincidenti dopo l'arrotondamento a tre decimali (per esempio
0,734 EUR/Smc il 28/12, da 68,68 EUR/MWh). La data del PSV e il giorno di
consegna del gas.

## Requisiti

- Python 3.10 o successivo.
- Nessuna dipendenza esterna: solo la libreria standard.
- Connessione a internet per raggiungere mercatoelettrico.org.

## Installazione

```bash
git clone <url-del-repository>
cd pun-psv-monitor
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Uso

```bash
# Riepilogo completo con la stima di confronto
pun-psv-monitor --config config.example.json

# Solo gli indici
pun-psv-monitor --no-bill

# Uscita JSON
pun-psv-monitor --json

# Senza installazione, dalla cartella del progetto
PYTHONPATH=src python3 -m pun_psv_monitor --config config.example.json
```

Esempio di uscita reale (30 dicembre 2026, mattina):

```
Indici PUN e PSV, dati GME
PUN del 2026-12-30: 0.19018 EUR/kWh (190.18 EUR/MWh) | variazione +1.36% sul 2026-12-29
   fonte: GME, esiti MGP (media dei PUN orari)
PSV del 2026-12-30: 0.688 EUR/Smc (64.33 EUR/MWh) | variazione -6.39% sul 2026-12-29
   fonte: GME, MGP-GAS negoziazione continua (PrezzoMedio del prodotto giornaliero)

Stima mensile (solo componente energia + quota fissa da configurazione):
  Luce: consumo medio 225 kWh/mese | indicizzata 57.29 EUR/mese | fissa 66.25 EUR/mese
  Gas: consumo medio 92 Smc/mese | indicizzata 77.63 EUR/mese | fissa 87.92 EUR/mese
  Totale: indicizzata 134.92 EUR/mese | fissa 154.17 EUR/mese
  Conviene l'offerta indicizzata: 19.25 EUR/mese, 231.01 EUR/anno.
  La stima non include oneri di rete, imposte e IVA: non e il totale della bolletta.
```

Se per un giorno non ci sono ancora esiti, il programma scala indietro
fino a 7 giorni e riporta la data vera del dato trovato.

## Configurazione

Il confronto usa un file JSON. `config.example.json` contiene valori di
esempio per una famiglia tipo (2.700 kWh e 1.100 Smc all'anno): sono
valori di partenza, vanno sostituiti con quelli della propria offerta.

| Campo | Significato |
| --- | --- |
| `consumo_elettrico_kwh_anno` | Consumo annuo di luce in kWh |
| `consumo_gas_smc_anno` | Consumo annuo di gas in Smc |
| `luce.spread_eur_kwh` | Spread dell'offerta indicizzata luce, in EUR/kWh |
| `luce.quota_fissa_indicizzata_eur_mese` | Quota fissa mensile dell'offerta indicizzata luce |
| `luce.prezzo_fisso_eur_kwh` | Prezzo bloccato dell'offerta fissa luce, in EUR/kWh |
| `luce.quota_fissa_fisso_eur_mese` | Quota fissa mensile dell'offerta fissa luce |
| `gas.*` | Gli stessi quattro valori per il gas, in EUR/Smc |

Senza `--config`, il programma usa `config.json` nella cartella corrente
se esiste, altrimenti i valori di esempio incorporati.

## Cosa copre la stima, e cosa no

La stima mensile e: consumo medio mensile (consumo annuo diviso 12) per
il prezzo unitario, piu la quota fissa mensile. Nell'offerta indicizzata
il prezzo unitario e l'indice di oggi piu lo spread da configurazione.

Non include oneri di rete e di sistema, imposte, IVA e altre voci: a
parita di consumo quelle voci sono uguali nelle due offerte, quindi non
cambiano il confronto, ma il totale stampato non e il totale della
bolletta reale. La stima usa l'indice di un solo giorno come se restasse
costante per un mese: serve a capire l'ordine di grandezza della
differenza tra le due offerte, non a prevedere la spesa.

## Test

I test non usano la rete: verificano la lettura dei file XML, le
conversioni, le variazioni percentuali e la matematica della stima.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

## Limiti noti

- Gli header del modulo di download del sito GME (moduleid e tabid)
  possono cambiare se il GME riorganizza il sito: in quel caso il
  download risponde 401 e i valori vanno ripresi dalla pagina di
  download attuale, come spiegato in `src/pun_psv_monitor/gme.py`.
- Il PUN del giorno di flusso si conosce dal pomeriggio del giorno
  prima; la mattina presto l'ultimo dato puo essere quello di ieri.
- Il PSV giornaliero qui calcolato e il prezzo del mercato del giorno
  prima del gas al punto di scambio virtuale. Le offerte indicizzate al
  PSV in bolletta spesso usano la media mensile dell'indice: il valore
  giornaliero serve a seguire l'andamento, non sostituisce la media di
  bolletta.

## Licenza

MIT. Vedi il file `LICENSE`.

---

## English summary

Command line monitor for the two indices behind Italian indexed energy
offers: PUN (electricity) and PSV (natural gas). Data comes from the
public market results published by GME, the Italian energy markets
operator, downloaded at run time from the same ZIP/XML archives offered
on mercatoelettrico.org. Every value is printed with its own data date.

The tool also compares the estimated monthly cost of an indexed offer
(index plus a configurable spread) against a fixed-price offer for a
typical household, using a JSON config file. The estimate covers only
the energy component plus the configured monthly fee: no network
charges, taxes or VAT, so it is a comparison tool, not a bill total.

Python 3.10+, standard library only. Run the tests with
`PYTHONPATH=src python3 -m unittest discover -s tests`.
MIT license.
