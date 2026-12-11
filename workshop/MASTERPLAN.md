# Masterplan: Backcast DE 2025 – Ziel: gewinnen

Stand: 11.12.2026 (Review eingearbeitet). Ein lebendes Dokument. Jeder Hebel
bekommt eine Zeile im Experiment-Log (unten) mit Score vorher/nachher auf dem
**Tuning-Set**; das Holdout-Set wird erst beim Freeze angesehen (siehe 2.).

## 0. Worum es geht (Kurzfassung)

- Bewertet wird nur die **Testwoche 15.–21.09.2025** (`price_mae` in EUR/MWh,
  `curtailment_daily_mae_gwh` in GWh/Tag). Die Trainingswochen sind nur Hilfsmittel.
- Gewinnen heißt: ein Modell, das **für jede Woche 2025** strukturell stimmt.
  Jeder Hebel braucht eine physikalische oder ökonomische Begründung und Daten,
  die vor der Day-Ahead-Auktion bekannt waren.
- **Tabu:** jede beobachtete Größe vom 15. bis 21.09.2025, also Preise jeder Zone,
  Redispatch, Erzeugung, Flüsse sowie Monats- oder Wochenaggregate, die diese
  Tage enthalten. Abrufe immer mit `end <= 2025-09-14` oder `start >= 2025-09-22`.
  Monatsmittel September (z. B. TTF der Weltbank) enthalten die Testwoche, also
  nicht verwenden; stattdessen Tageswerte bis D−1 oder den Augustwert.
- Die Vorhersage muss aus dem Modell kommen (Definition in
  `scripts/backcast/compute_metrics.py`); keine statistische Nachbearbeitung
  der Preis- oder Abregelungsreihe.

## 1. Diagnose der Baseline (eigene Analyse, Skripte in `analysis/`)

### 1.0 Wo der Preisfehler herkommt (Zerlegung der Baseline)

| | Jan | Jun |
|---|---|---|
| MAE / Bias | 22.2 / **+3.0** | 18.7 / **−4.3** |
| MAE nach Abzug des Bias | 22.4 | 18.7 |
| Streuung Modell / real (Std.) | **15 / 40** | **32 / 50** |
| Fehleranteil: Stunden mit realem Preis ≤ 50 € | 38 % (Modell +45 € zu hoch) | 30 % (Modell +16 bis +19 € zu hoch) |
| Fehleranteil: Stunden mit realem Preis > 90 € | 43 % (Modell zu niedrig) | 48 % (Modell −23 bis −85 € zu niedrig) |

**Folgerung:** Auf den Trainingswochen ist das Preisniveau praktisch richtig.
Der Fehler ist die **Form**: Das Modell ist viel zu flach, in windigen und
sonnigen Stunden zu teuer und in den Spitzen zu billig. Priorität haben deshalb
Hebel, die die Streuung erhöhen (D1, C5, C6, B3, C2). Brennstoffpreise nach
Datum (B1) bleiben wichtig für das Niveau im September, ihren Gewinn sieht man
aber erst auf den Validierungswochen, nicht auf den Trainingswochen.

### 1.1 Preis

| Befund | Zahlen | Folge |
|---|---|---|
| **Merit Order falsch herum** | Grenzkosten im Modell: Steinkohle ≈ 90, Braunkohle ≈ 119, CCGT ≈ 112, OCGT ≈ 148 EUR/MWh (Braunkohle-Brennstoff 7.9 EUR/MWh_th, η 0.33) | Modell Jan: Kohle 11.4 GW, Braunkohle 3.0 GW, Gas 0.5 GW. Real: Braunkohle 8.4, Kohle 4.7, Gas 7.9 GW |
| **Steinkohle zu billig** | Brennstoff 7.8 EUR/MWh_th; API2 2025 entspricht ≈ 11–12 EUR/MWh_th frei Kraftwerk | Kohle liegt in der Merit Order vor Gas, obwohl CCGT 2025 oft günstiger war |
| **Gas läuft fast nie** | Gas 0.5 GW im Modell (Jan) gegenüber 7.9 GW real, im Juni 0.0 gegenüber 2.1 GW | KWK-Must-run fehlt, Gas setzt nie den Preis, die Spitzen fehlen |
| **Kein Must-run, keine negativen Gebote** | Preis-Untergrenze im Modell 0 €, real 32 h negativ im Juni (bis −33 €) | Braunkohle läuft real auch bei 5–10 €/MWh mit 3–4 GW; viele EE bieten unter 0 € |
| **Biomasse zu hoch** | Modell 9.0 GW gegenüber 4.4 GW real (Jan) bzw. 7.7 gegenüber 3.8 GW (Jun) | verdrängt 4 GW, die im Modell sonst andere Kraftwerke liefern müssten |
| **Abfall als Spitzenlast** | 3.1 GW mit 125 EUR/MWh, η 0.21 | läuft im Modell nur in den Spitzen, real Must-run mit ≈ 1 GW |
| **Brennstoffpreise statisch** | Gas 42.9 EUR/MWh_th fürs ganze Jahr. TTF (Weltbank): Jan ≈ 47, Jun ≈ 37; für September nur Tageswerte bis D−1 bzw. Augustwert verwenden (siehe 0.) | Für die Testwoche ist das Niveau sonst vermutlich zu hoch |
| **Zu starke Kopplung an die Nachbarn** | DE-Preis in 212 von 216 h (Jan) gleich dem eines Nachbarn; Grenzkapazität = physische Leitungen × 0.7 (z. B. CH–DE 14 GW, NL–DE 9.5 GW) | Französische Kernkraft und Wasserkraft in AT/CH glätten alles. Real gelten deutlich kleinere Flow-Based/NTC-Grenzen |
| **Wasserspeicher AT/CH/FR mit 0 €/MWh**, zyklisch über 9 Tage | 2–5 GW Speicherwasser pro Land, optimal auf die Spitzen verteilt | Spitzen werden zu perfekt abgeflacht |
| **Kein Ausland jenseits der 9 Nachbarn** | NO, SE, GB, IT fehlen (NordLink, NorNed, Viking, COBRAcable, Baltic Cable usw.) | DK1 wirft Lastabwurf ab (0.6 GWh Jan) |
| **Wind zu hoch / zu spitz** | Jan 6.: Onshore verfügbar 45–55 GW im Modell, real erzeugt 36–44 GW. Offshore 8.4 gegenüber 0.4–6.5 GW | Preis am windigen 6. Jan um 40–60 € zu hoch (Modell 70–90 €, real 5–35 €), obwohl dort zu viel Wind ist. Das Modell exportiert den Überschuss über zu große Grenzkapazitäten und übernimmt das Preisniveau der Nachbarn |
| **Solar-Leistung als Jahresmittel** | 109.5 GW fürs ganze Jahr; 2025 kamen ≈ 17 GW dazu | Jan ≈ 8 GW zu viel, Sep ≈ 3–4 GW zu wenig |

### 1.2 Abregelung (Curtailment)

| Befund | Zahlen | Folge |
|---|---|---|
| **Solar-Spitzen viel zu hoch** | verfügbar max. 83 GW (Jun), real erzeugt max. 40 GW, Mittel 21.7 gegenüber 13.2 GW | Grid-Run regelt mittags bis zu 23 GW ab. Größter Einzelfehler im Juni (736 gegenüber 230 GWh) |
| **Offshore an falschen Knoten** | 4.9 GW an Ostsee-Knoten (real ≈ 1.6 GW), 4.6 GW Nordsee (real ≈ 7.9 GW); CF 0.48 gegenüber 0.32 | 50 % der Modell-Abregelung an einem Knoten (DE0 37, Lubmin, 13.3°E / 53.9°N). Real liegt sie in SH/Niedersachsen (TenneT) |
| **Onshore zu spitz** | ≈ 78 % CF im Modell, wenn real 55–60 % | zu hohe Spitzen, Abregelung in kurzen hohen Blöcken statt flach und lang |
| Leitungsgrenzen | `s_max_pu = 0.7` pauschal, 9–18 von 221 Leitungen erreichen die Grenze | Hebel zum Feinjustieren, aber erst **nach** den Fixes der Einspeisung |

Die Abregelung ist definiert als `grid` minus `market`. Wenn sich die Abregelung
im Market-Run ändert (z. B. durch negative Gebote oder Exportgrenzen), ändert
sich auch der Score. Deshalb gehört jede Preisänderung immer auch auf die
Abregelung geprüft. Der Grid-Run ist kein Redispatch auf das Marktergebnis,
sondern ein eigenes Optimum mit allen Leitungsgrenzen: Er darf auch den
Austausch mit dem Ausland frei neu wählen.

## 2. Strategie

1. **Tuning-Set und Holdout trennen.**
   - **Tuning-Set:** die zwei Trainingswochen plus **6–8 weitere Wochen 2025**
     über das Jahr verteilt (z. B. Feb, Mär, Apr, Mai, Jul, Aug, Okt, Nov).
     Darauf werden Hebel ausgewählt und Parameter gefittet.
   - **Holdout:** **2–3 Wochen**, die bis zum Freeze niemand ansieht, darunter
     mindestens eine nah an der Testwoche: **8.–14.09.** (Vorlauf 6.–7.09., endet
     vor der Testwoche) und/oder **22.–28.09.** Sie liefern die ehrliche
     Schätzung, wie gut das Modell auf einer unbekannten Woche ist.
   - Wochen mit Zeitumstellung (31.03., 27.10.) meiden (167/169 h).
   - Observed-Dateien bauen wir mit `scripts/backcast/build_observed.py` aus
     Energy-Charts (Preis) und netztransparenz.de (Redispatch).
2. **Ein festes Ziel, vorab definiert.** Score einer Konfiguration =
   Mittel über das Tuning-Set von `price_mae / price_mae_baseline` und
   `curt_mae / curt_mae_baseline` (je Woche relativ zur Baseline, dann
   gemittelt, Gewicht 50/50). **Offene Frage an die Organisatoren:** Wie werden
   die beiden Scores zum Ranking verrechnet? Die Antwort legt die Gewichte fest.
3. **Struktur vor Parametern.** Reihenfolge: (a) Einspeisung (Wind/Solar)
   physikalisch korrigieren, (b) Merit Order und Brennstoffpreise, (c)
   Streuung der Preise (Grenzkapazitäten, Verfügbarkeit, Wasserwert,
   Wirkungsgrade), (d) Must-run und negative Gebote, (e) zum Schluss wenige
   globale Feinparameter (s_max_pu, Verfügbarkeit) über das Tuning-Set.
4. **Alles in `calibrate()`, modular und schaltbar.** Jeder Hebel ist eine
   Funktion mit einem Schalter in einem Dict. So können wir A/B-Tests fahren und
   die Ablation sauber dokumentieren. Workflow-Änderungen (15 min) nur, wenn ein
   `calibrate()`-Ersatz nicht reicht.
5. **Datengetrieben, nur mit erlaubten Daten**, alles zeitabhängig nach Datum
   der Woche, damit es automatisch für September gilt:
   - Gas: TTF Day-ahead (Tageswerte bis D−1), EUA-Preis, API2-Kohle. Für
     September keine Monatsmittel, die die Testwoche enthalten.
   - Installierte Leistung nach Datum (Solar, Batterien), aus Zubaustatistik.
   - Kraftwerksverfügbarkeiten (REMIT/ENTSO-E-Unavailability, angekündigt),
     französische Kernkraft-Verfügbarkeit.
   - JAO Flow-Based/NTC-Grenzen: **nur Ex-ante-Daten** (FB-Domain, maxNP,
     maxBEX). Das Publication Tool zeigt in derselben Oberfläche auch Ex-post-
     Ergebnisse (Net Positions, Flüsse, Schattenpreise); die sind für die
     Testwoche tabu.
   - Wind/Solar-Korrekturkurven nur aus Monaten ≠ September.
6. **Offen, Entscheidung der Gruppe:** EEX-Terminpreise (Woche/Monat
   September, gehandelt vor dem 15.09.) waren vor der Auktion bekannt und sind
   nach dem Wortlaut erlaubt. Sie wären ein starker Anker für das Preisniveau
   (z. B. für die Preisstufen der fehlenden Länder in D2). Ob das zum Geist
   der Aufgabe passt (Fundamentalmodell), ist eine Grauzone: **vorher die
   Organisatoren fragen.**

## 3. Hebel im Detail (priorisiert nach erwartetem Gewinn / Aufwand)

### A. Einspeisung (vor allem Abregelung, aber auch Preis)
- **A1 Solar-Derating:** Modulleistung → AC-Einspeisung. DC/AC-Verhältnis
  (≈ 1.2–1.3), Ausrichtung Ost/West, Verluste. Umsetzung:
  `p_max_pu_neu = min(a·p_max_pu, cap)` bzw. eine Kennlinie.
  - **Nicht** auf die Energy-Charts-Solarreihe fitten, ohne sie zu bereinigen:
    Sie ist öffentliche Nettoeinspeisung, also nach Eigenverbrauch, nach
    Abregelung durch Verteilnetzbetreiber und nach §51-Abschaltungen. Ein Fit
    darauf entfernt die Abregelung, die der Grid-Run erzeugen soll.
  - Fit nur auf Stunden mit positivem Preis und ohne gemeldete Abregelung;
    Kappung physikalisch begründen (Wechselrichter).
  - **Vorher klären:** Enthält die ENTSO-E-Last im Modell den Eigenverbrauch?
    Nur wenn nicht, ist ein zusätzlicher Abschlag für Eigenverbrauch auf Solar
    begründet (Last und Erzeugung müssen gleich definiert sein).
  - Erwartung: Juni-Abregelung deutlich kleiner, Mittagspreise realistischer.
- **A2 Offshore:** Kapazität von den Ostsee-Knoten auf die Nordsee-Netzanschluss-
  knoten umverteilen (Ostsee ≈ 1.6 GW, Rest Nordsee, nach realen Anschlusspunkten
  Diele/Dörpen/Büttel/Cloppenburg/Emden). CF auf ≈ 0.32 mit einer Wake-/
  Leistungskurven-Abbildung (nichtlinear, Sättigung früher). Nicht auf Erzeugung
  nach Abregelung fitten, Abregelung muss drin bleiben.
- **A3 Onshore:** Mapping-Kurve vom Modell-CF auf eine Flotten-Kennlinie (glätten:
  oben runter, unten leicht hoch), ohne September.
  - „Energy-Charts plus Redispatch“ ist **nicht** die Leistung vor Abregelung:
    Der Redispatch von netztransparenz deckt nur die Übertragungsnetzbetreiber
    ab (≈ 2/3); Abregelung durch Verteilnetzbetreiber und durch den Markt
    (negative Preise) fehlt. Die Kurve würde zu stark nach unten gezogen.
  - Deshalb nur auf Stunden ohne gemeldete Abregelung und mit positivem Preis
    fitten (z. B. Quantil-Mapping auf diesen Stunden).
- **A4 (optional, 15 min):** `renewable:` im Workflow mit anderer Turbine bzw.
  `smooth: true` als sauberere Alternative zu A2/A3. Lohnt sich nur, wenn die
  Mapping-Kurve nicht reicht.
- **A5 Solar-Leistung nach Datum (neu):** `p_nom` der Solaranlagen linear
  zwischen Ende 2024 und Ende 2025 interpolieren (Zubau ≈ 17 GW). Jan ≈ −8 GW,
  Sep ≈ +3–4 GW gegenüber dem Jahresmittel. Installierte Leistung ist erlaubt,
  billig umzusetzen und sauber begründet. Dasselbe für Batterien (C4).

### B. Merit Order und Kostenniveau
- **B1 Brennstoff- und CO2-Preise datumsabhängig:** TTF, API2, EUA als Tages-
  oder Wochenwerte, die vor der Woche bekannt waren. In `calibrate()` per Datum
  der Snapshots. Wichtig für das Niveau im September; auf den Trainingswochen
  ist der Bias aber schon klein (siehe 1.0), also dort kein großer Gewinn erwartet.
- **B2 Braunkohle korrekt:** Brennstoff ≈ 1.5–4 EUR/MWh_th (Grenzkosten Tagebau),
  η ≈ 0.35–0.43 je Block (BoA-Blöcke effizienter). Dann liegt Braunkohle in der
  Merit Order vor Steinkohle.
- **B2b Steinkohlepreis:** 7.8 → ≈ 11–12 EUR/MWh_th (API2 2025 plus Transport),
  datumsabhängig über B1.
- **B3 Steinkohle- und Gas-Wirkungsgrade** plausibilisieren (Spreizung nach
  Baujahr, Teillast-Abschlag). Eine steilere Angebotskurve liefert mehr
  Preisvarianz. **Hohe Priorität** (Streuung, siehe 1.0).
- **B4 Biomasse und Abfall als Must-run:** Biomasse p_min_pu ≈ p_max_pu ≈ 0.5
  (EEG-Festvergütung, KWK, läuft unabhängig vom Preis), nicht nur gedeckelt.
  Abfall ≈ 1 GW Must-run statt 3.1 GW zu 125 EUR/MWh.

### C. Flexibilität, Must-run, negative Preise, Spitzen (Preis-Form)
- **C1 Wärmegeführte KWK als Must-run:** Gas, Steinkohle und Müll, abhängig
  von der Außentemperatur (Temperatur aus dem Cutout bzw. Heizgradtage, für jede
  Woche bekannt). Winter ≈ 5–8 GW, Sommer ≈ 1–2 GW.
- **C2 Braunkohle-Mindestlast / Inflexibilität:** p_min_pu ≈ 0.3–0.4 der
  verfügbaren Flotte, Rampen. Alternativ linearisiertes Unit Commitment
  (`unit_commitment.csv`; prüfen, ob die Preise als Duale damit noch sinnvoll
  sind). Wirkt gegen die zu hohen Preise in Stunden mit viel Wind.
- **C3 Negative Gebote der EE (einfache Version):** Im Juni kommen 21 % des
  Preisfehlers aus Stunden mit negativen Preisen, im September eher weniger.
  Lohnt sich trotzdem, weil es die Abregelung im Market-Run verändert und die
  Entartung bei Preis 0 auflöst. Eine einfache Aufteilung reicht:
  - nicht steuerbar (Kleinanlagen/Feste Vergütung, ≈ 30–40 % Solar): Grenzkosten
    stark negativ (praktisch Must-take),
  - Direktvermarktung mit Marktprämie: ein Gebot ≈ −(Marktprämie), z. B. −20 €,
  - §51-EEG-Anlagen: 0.
- **C4 Fehlende Flexibilität ergänzen:** Batterien in DE 2025 (≈ 2–3 GW Groß-,
  ≈ 10+ GWh Heimspeicher, teils preis-unelastisch), Leistung nach Datum (A5);
  preiselastische Nachfrage (Industrie) als Lastabwurf-Stufen bei 150–500 €.
- **C5 Spitzenpreise:** Verfügbarkeit thermischer Kraftwerke < 100 % (Revisionen,
  Ausfälle ≈ 10–20 %, im Sommer mehr), Startkosten-Aufschlag bzw. Teillast-
  Abschlag, Ölanlagen und Reservekraftwerke nicht am Markt (Netzreserve raus!).
  Das macht die Angebotskurve oben steiler. **Hohe Priorität.**
- **C6 Wasserkraft-Speicher mit Wasserwert** (Opportunitätskosten statt 0 €)
  bzw. begrenzte Leistung; Pumpspeicher DE auf 9.9 GW (Referenz) prüfen.
  **Hohe Priorität.**

### D. Ausland
- **D1 Grenzkapazitäten auf Marktwerte, in beiden Varianten:** Für den
  Market-Run gelten die Handelsgrenzen (JAO Flow-Based/NTC, nur ex ante), nicht
  70 % der Leitungsleistung. Pro Grenze die Leistung auf typische NTC/Max-Net-
  Position setzen. **Die gleichen Grenzen auch im Grid-Run**: Sonst kann sich
  der Grid-Run über die größeren physischen Grenzleitungen aus Engpässen
  „herausexportieren“, seine Abregelung sinkt, und die Differenz grid − market
  verzerrt sich. Reale Redispatch-Maßnahmen übernehmen den Austausch aus dem
  Markt weitgehend. **Höchste Priorität** (Jan: 38 % des Preisfehlers in
  Stunden mit viel Wind, in denen das Modell das Preisniveau der Nachbarn
  übernimmt).
- **D2 Fehlende Länder als Preis-Randbedingungen:** NO, SE, GB, IT usw. als
  Generator/Last mit Preisstufen aus Fundamentaldaten (bzw. Terminpreisen, falls
  erlaubt, siehe 2.6), nicht aus beobachteten Preisen der Testwoche.
  Kapazitäten: NordLink 1.4 GW (DE–NO2), Baltic Cable 0.6 GW (DE–SE4), Kontek
  (DK2–DE), NorNed 0.7, COBRA 0.7, BritNed 1.0, Viking (DK1–GB) 1.4,
  Skagerrak/Konti-Skan …
- **D3 Französische Kernkraft-Verfügbarkeit 2025** (REMIT), statt 2024 kopiert.

### E. Netz (Abregelung, erst nach A)
- **E1 `s_max_pu`** global bzw. getrennt für 380 kV und 220 kV, und nach
  Wind-/Temperaturlage (Freileitungsmonitoring im Winter höher). Nur eine bis
  zwei globale Zahlen, über das Tuning-Set gefittet.
- **E2 Redispatch-Reihenfolge:** In der Realität wird erst konventionell
  redispatcht, EE nur mit Kostenfaktor (Redispatch 2.0). Im Grid-Run ist das
  über die Grenzkosten schon so; prüfen, ob die EE-Gebote aus C3 die
  Grid-Market-Differenz verzerren. Falls ja, im Grid-Run eigene Kosten setzen
  (`variant == "grid"`).
- **E3 Netzbooster / Phasenschieber / HGÜ** sind im Netz 2025 nicht enthalten,
  aber auch nicht entscheidend. Nur ansehen, wenn die Abregelung danach
  systematisch daneben liegt.

## 4. Infrastruktur (zuerst bauen, Tag 1)

1. **Tuning-Set und Holdout:** `analysis/fetch_observed.py` lädt Energy-Charts-
   Preise und netztransparenz-Redispatch für die gewählten Wochen und ruft
   `build_observed.py` auf. Eingebaute Sperre: wirft einen Fehler, wenn der
   abgefragte Zeitraum den 15.–21.09.2025 berührt (auch beim Download, nicht
   erst beim Filtern). Holdout-Dateien in einen eigenen Ordner, der im Runner
   nur mit einem expliziten Schalter gelesen wird.
2. **Messdaten zur Diagnose** (nur Nicht-Testwochen): Energy-Charts
   `public_power` für Erzeugung pro Technologie; liegt bereits für die
   Trainingswochen in `analysis/data/`.
3. **Experiment-Runner:** `config/config.validate.yaml` mit
   `backcast.weeks: [Tuning-Set]` → ein Befehl, `metrics_summary.csv` plus der
   Zielwert aus 2.2. Auf 4 CPUs bzw. 15 GB: ≈ 1 min pro Woche (2 Solves) →
   ≈ 10 min pro Vollvalidierung.
4. **`calibrate()` modular:** `LEVERS = {"solar_derate": True, ...}` plus
   Parameter-Dict; Datenquellen als CSV in `data/backcast/inputs/`.
5. **Diagnoseplots** (Workshop-Plotstyle): Erzeugungsmix Modell vs. real,
   Preis-Dauerlinie, Abregelung pro Region.

## 5. Arbeitsaufteilung (2 Personen)

**Zuerst gemeinsam:** A1, A2 und A5. Sie verändern Preis und Abregelung
gleichzeitig; erst danach lohnt die Aufteilung.

| Person A: **Preis** (Market-Run) | Person B: **Abregelung** (Grid-Run) |
|---|---|
| B1–B4, C1–C6, D1–D3 | A3, E1–E2, Tuning-Set/Holdout/Runner |

D1 betrifft beide Runs (siehe oben): A setzt es um, B prüft die Wirkung auf die
Abregelung. Gemeinsam: `calibrate()` in getrennten Funktionen, damit es kaum
Merge-Konflikte gibt; `git pull --rebase` vor jedem Push; kleine Commits.

## 6. Zeitplan

Jeder Schritt ist zeitlich begrenzt. Eine Ablation über 15 Hebel kostet
≈ 2.5 h Rechenzeit; deshalb auf **≈ 8 Kernhebel** beschränken und den Rest nur
angehen, wenn Zeit bleibt.

1. **Infrastruktur:** Tuning-Set und Holdout, Runner, Zielwert, modulare
   `calibrate()`. Frage an die Organisatoren: Verrechnung der beiden Scores,
   Terminpreise.
2. **Einspeisung:** A2, A1 (richtig gefittet, siehe oben), A5.
3. **Merit Order:** B2, B2b, B1, B4.
4. **Streuung:** D1 (beide Varianten), C5, C6, B3.
   Erwartung: Std. des Modellpreises deutlich näher am realen Wert, Preis-MAE
   −20 bis −30 %.
5. **Rest, falls Zeit:** C1, C3 (einfach), C2, E1, D2, A3, C4.
6. **Freeze:** Ablation auf dem Tuning-Set, **dann einmal** das Holdout
   ansehen. Nur wenn das Holdout nicht klar schlechter ist als das Tuning-Set,
   gilt das Modell als fertig. Dann `backcast_test`, Plausibilitätsblick auf
   die Testwochen-Vorhersage (nur Modelllinien!), committen und abgeben.

## 7. Regeln gegen Overfitting (verbindlich für uns)

- Kein Parameter wird auf eine einzelne Woche gefittet; Fits nur über das
  Tuning-Set bzw. über Jahresdaten ohne September.
- Das Holdout wird höchstens ein- bis zweimal angesehen und nie zum Auswählen
  von Hebeln oder Parametern benutzt.
- Jede Zahl hat eine Quelle oder eine physikalische Begründung (im Code
  kommentiert).
- Keine Wochen- oder Datums-Sonderfälle in `calibrate()`, außer echten
  Eingangsdaten (Brennstoffpreise, Temperatur, Verfügbarkeiten, installierte
  Leistung).
- Hebel, die nur auf den zwei Trainingswochen helfen, nicht aber auf dem
  Tuning-Set, kommen nicht rein.
- Ein physikalisch klar begründeter Hebel (z. B. Merit Order der Braunkohle)
  bleibt drin, solange er auf dem Tuning-Set nicht schadet. Hebel wirken
  zusammen; eine Ablation Hebel für Hebel unterschätzt das.

## 8. Experiment-Log

| # | Änderung | Preis-MAE Jan / Jun / Tuning-Mittel | Curt-MAE Jan / Jun / Tuning-Mittel | Zielwert (2.2) | Behalten? |
|---|---|---|---|---|---|
| 0 | Baseline | 22.2 / 18.7 / – | 20.4 / 72.5 / – | 1.00 | – |
