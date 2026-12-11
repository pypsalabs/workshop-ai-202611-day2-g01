# Handover

Stand: 11.12.2026, nach dem Daten-Download. Plan und Hebel: `workshop/MASTERPLAN.md`.

## Ziel

Modell für DE 2025 so kalibrieren, dass Day-Ahead-Preis und TSO-Abregelung
für **jede** Woche stimmen. Abgabe: Testwoche 15.–21.09.2025 (`backcast_test`).
**Tabu:** jede beobachtete Größe der Testwoche (AGENTS.md).

## Datenbasis (fertig, geprüft, gepusht: e93ad57, 5645c0e)

- Externe Daten in `analysis/data/external/` (Quellen, Lizenzen und Prüfungen in der dortigen
  `README.md`). Erzeugt mit `analysis/fetch/*.py`; `guard.py` sperrt die Testwoche
  (2025-09-14 22:00 bis 2025-09-21 22:00 UTC) vor jeder Anfrage und vor jedem Schreiben.
  - Energy-Charts: Preise von 15 Zonen, Erzeugung DE und der 9 Nachbarn, Total Power DE,
    Handel/Flüsse DE, Day-Ahead-Prognosen DE, installierte Leistung pro Monat
    (Solar DC/AC, Batterien, Wind)
  - netztransparenz: alle Redispatch-Maßnahmen 2025
  - Brennstoffe: `fuel/fuel_prices_by_delivery_day.csv` (TTF, API2 in EUR/MWh_th, EUA;
    Wert für Liefertag D = Schlusskurs ≤ D−2, also vor der Auktion bekannt). In `calibrate()`
    nur diese Datei verwenden.
  - JAO Core ex ante: `maxNetPos`, `maxExchanges` (maxBEX), ganzes Jahr inkl. Testwoche
    (erlaubt: Handelsgrenzen der Auktion)
- Observed-Dateien: `data/backcast/observed_tuning/` (11 Wochen), `data/backcast/observed_holdout/`
  (09-08, 09-22; **erst beim Freeze ansehen**). Methode der Organisatoren, Trainingswochen auf
  0.000 reproduziert.
- `config/config.tuning.yaml`: 11 Tuning-Wochen.

## Parallel gelaufen (andere Session)

`analysis/run_experiment.py`, `config/config.screen.yaml`, Baseline auf dem Tuning-Set
(c975677). Uncommittete Arbeit dieser Session lag beim Schreiben noch im Workspace
(`workshop/calibration.py`, `analysis/levers_draft.py`, `analysis/fits/`,
`analysis/build_inputs/`, `data/backcast/inputs/`).

## Noch nicht da / offene Punkte

- **ENTSO-E-Token** (kostenlose Registrierung) für: angekündigte Kraftwerksausfälle (REMIT),
  französische Kernkraft-Verfügbarkeit 2025, NTC für DK–DE und CH–DE, Speicherfüllstände.
  Die API antwortet ohne Token mit 401.
- Day-Ahead-Prognosen der Testwoche wären als Information vor der Auktion erlaubt, sind aber
  bewusst nicht geladen. Die Gruppe muss entscheiden, ob sie sie nutzt.
- Yahoo-Finance-Daten (TTF, API2) sind für Forschung und privaten Gebrauch; Front-Month-Futures
  sind ein Proxy für Spotpreise.
- Holdout 09-08: Maßnahmen, die die Grenze zur Testwoche überschreiten, wurden verworfen;
  die letzten Stunden können leicht zu wenig Abregelung zeigen.

## Nächste Schritte

MASTERPLAN 6, Schritte 2–4: A2/A1/A5 (Einspeisung, installierte Leistung nach Monat aus
`installed_power_de_monthly.csv`), B1/B2 (Brennstoffpreise nach Liefertag), D1 (JAO-Grenzen).
Vor jedem Solve prüfen, ob schon ein anderer Snakemake-Prozess läuft (`ps`, `.snakemake/locks`).
