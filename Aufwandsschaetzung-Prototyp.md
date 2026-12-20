# Aufwandsschätzung „Haus Weingärten" – Prototyp ohne AI (Version 2)

Stand: 2026-12-20 · ersetzt die Produktivschätzung in [Aufwandsschaetzung-ohne-AI.md](Aufwandsschaetzung-ohne-AI.md) (Version 1, ≈ 6.330 PT)

## 1. Ergebnis

| Kennzahl | Wert |
|---|---|
| **Erwarteter Aufwand (PERT)** | **≈ 2.350 Personentage (PT)** ≈ 11 Personenjahre |
| Bandbreite | 1.830 PT (optimistisch) – 3.200 PT (pessimistisch) |
| Kreuzprüfung COCOMO II | 1.900–2.100 PT (−11 % bis −19 %) |
| Laufzeit / Team | 23 Monate, Ø 6 VZÄ |
| Annahme PT | 1 PT = 8 h; 17,5 produktive PT je Person und Monat |

Zum Vergleich: Allein arbeitend wären das rund 11 Jahre. Die Schätzung deckt den **heutigen Funktionsumfang** ab, aber als Prototyp.

## 2. Geänderte Annahmen gegenüber Version 1

| Thema | Version 1 (Produkt) | Version 2 (Prototyp) | Wirkung |
|---|---|---|---|
| Nutzer | mehrere, abgesichert | **ein Nutzer**, lokal (`127.0.0.1`) | Server ohne Härtung (Host/Origin-Prüfung, Größenlimits, Allowlist), kein Locking-Konzept |
| Objekt | beliebige Häuser (`homes\`, Home-Verwaltung) | **ein Haus**; Home-Verwaltung entfällt | Modul `homes` fällt weg, Katalog nur für dieses Haus |
| Codequalität | Clean-Code-Regeln, Logging, Docstrings, 237 Klassen | **Prototyp**: grobe Struktur, wenig Fehlerbehandlung | Codemenge ≈ 70 % der Produktivversion; höhere LOC/PT |
| Tests | 28 Testskripte, Golden Master, Architektur-Gate, Regression | **Smoke-Tests** (≈ 25 % des Bestands) | Phase Test deutlich kleiner |
| Werkzeuge | Importer für Shops, PDF, Amazon; Migrationen | **halbautomatisch**, Einmalskripte | 20,8 kLOC → ca. 7,4 kLOC |
| Doku | Handbuch, Techdoku, Fachdoku, Betrieb | **Kurzdoku** (README, Modellbeschreibung) | 150 → 20 PT |
| Projektmanagement | 12 % | 8 % (kleines Team) | |
| Betrieb | Windows-Service, Backup, Git-Prozess | `start.cmd` | 40 → 5 PT |
| Unsicherheit | O 0,75 / P 1,5 | O 0,8 / P 1,4 (Scope ist bekannt, Qualitätsziel niedrig) | |

Der Funktionsumfang bleibt: Wände, Öffnungen, Decken, Dach, Treppen, TGA, 3D, Katalog, IFC-Export, Fotos, Kosten. Das Haus wird fachlich vollständig modelliert; nur Absicherung und Aufbereitung entfallen.

## 3. Methode

- **Hauptschätzung**: Bottom-up je Modul. Aufwand = Prototyp-Zeilen ÷ Produktivität (LOC/PT). Prototyp-Zeilen = Zeilen des Ist-Codes × 0,7 (einfachere Struktur, keine Zusatzprüfungen). Bei Skripten und Tests nur der genannte Anteil.
- **Verteilung**: je Modul 15 % Entwurf, 65 % Implementierung, 20 % Test und Fehlerbehebung (all-in, siehe Faktor 0,7 und Produktivität).
- **Dreipunkt (PERT)**: \(E = (0{,}8 \cdot M + 4M + 1{,}4 \cdot M)/6 = 1{,}033 \cdot M\) mit M = 2.285 PT.
- **Kreuzprüfung COCOMO II**: \(PM = 2{,}94 \cdot KLOC^{1{,}10} \cdot EAF\) mit ≈ 35 kLOC Prototyp-Code, EAF = 0,82 (Zuverlässigkeit sehr niedrig) × 0,91 (Doku niedrig) = 0,75 → ≈ 110 PM ≈ 1.900–2.100 PT. Weil Function Points im Geometrie-Core schlecht zählbar sind, nicht genutzt.

## 4. Aufwand je Modul und Phase (PT)

Zeilen: Ist-Code aus der Messung (Core `code\weingaerten_core`, Web `code\weingaerten_web` ohne `vendor\`, JS in `static\`).

| Nr. | Modul | Ist-Zeilen | Proto-Zeilen | LOC/PT | Entwurf | Implem. | Test | **Summe** |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| | **Core** | **18.317** | | | **115** | **498** | **152** | **765** |
| M1 | Modell, Validierung, Schemas (`model`, `validation`, 17 Schemas) | 688 + 1.317 + 5.213 JSON | 482 + 922 + 3.000 | 25 / 25 / 80 | 14 | 61 | 19 | 94 |
| M2 | Geometrie (`geometry`) | 1.239 | 867 | 12 | 11 | 47 | 14 | 72 |
| M3 | Berechnung (`compute`: Wände, Decken, Dach, Treppen, TGA) | 9.779 | 6.845 | 16 | 64 | 278 | 86 | 428 |
| M4 | Abfragen, Stückliste (`queries`) | 1.363 | 954 | 25 | 6 | 25 | 7 | 38 |
| M5 | Editieren (`editing`, 11 Schreibbefehle) | 1.435 | 1.005 | 22 | 7 | 30 | 9 | 46 |
| M6 | IFC-Export (`ifc`) | 2.496 | 1.747 | 20 | 13 | 57 | 17 | 87 |
| | **Web-Backend** | **8.709** | | | **34** | **144** | **43** | **221** |
| M7 | Server und API (`server`) | 2.248 | 1.574 | 30 | 8 | 34 | 10 | 52 |
| M8 | Seiten und Rahmen (`pages`, `rendering`) | 3.640 | 2.551 | 30 | 13 | 55 | 17 | 85 |
| M9 | Grundriss-SVG (`plan`) | 1.149 | 804 | 22 | 6 | 24 | 7 | 37 |
| M10 | Doku-Viewer (`doc`) | 1.668 | 1.168 | 25 | 7 | 31 | 9 | 47 |
| | **Browser-Frontend** | **12.712** | | | **71** | **310** | **94** | **475** |
| M11 | Katalog-Editor (`katalog*`) | 2.880 | 2.016 | 24 | 13 | 55 | 16 | 84 |
| M12 | Wände, Einbauten, Innendämmung (`waende`, `wand`, `install`, `lining`, `parts3d`) | 1.730 | 1.211 | 18 | 10 | 44 | 13 | 67 |
| M13 | Grundriss-Editor, Räume (`plan`, `raum`) | 618 | 433 | 20 | 3 | 14 | 5 | 22 |
| M14 | Decken, Holzbau, Geländer (`decken`, `timber`, `railing3d`) | 2.164 | 1.515 | 15 | 15 | 66 | 20 | 101 |
| M15 | 3D-Haus und Detailansichten (`haus3d`, `detail3d`, `room3d`, Leitungen 3D) | 1.342 | 939 | 15 | 9 | 41 | 13 | 63 |
| M16 | TGA-Katalog 2D/3D (`tga*`) | 920 | 644 | 16 | 6 | 26 | 8 | 40 |
| M17 | Fotos mit 3D-Kamera (`fotos`, `photopanel3d`, `photos3d`) | 1.534 | 1.074 | 16 | 10 | 44 | 13 | 67 |
| M18 | IFC-Seite, Kosten (`ifc`, `kosten`) | 528 | 370 | 22 | 3 | 11 | 3 | 17 |
| M19 | Basis: `common`, `tip`, CSS | 504 + 398 CSS | 354 | 25 | 2 | 9 | 3 | 14 |
| – | *Home-Verwaltung (`homes`, 490 Zeilen)* | *entfällt* | – | – | – | – | – | – |
| | **Werkzeuge und Tests** | **24.758** | | | **50** | **218** | **67** | **335** |
| M20 | Import- und Datenwerkzeuge (Import 2.350 × 0,5, Einmalskripte 6.000 × 0,4, Rest 5.634 × 0,2) | 13.984 | ≈ 4.700 | 20–25 | 30 | 130 | 40 | 200 |
| M21 | Testskripte (`smoke`, `scen`, `check`, `tests\`: 10.774 × 0,25) | 10.774 | 2.700 | 20 | 20 | 88 | 27 | 135 |
| | **Summe Module M1–M21** | | | | **270** | **1.170** | **356** | **1.796** |

### Querschnitts- und Zusatzphasen

| Phase | Inhalt | PT |
|---|---|---:|
| A Initiierung | Ziele, Werkzeuge, technischer Spike (Wandschnitt, three.js) | 15 |
| B Fachkonzept | Bauteilmodell, Referenzkette, Öffnungen, Schichtaufbau, Hauserfassung (Aufmaß, Pläne) | 80 |
| C Architektur light | Core/Web-Trennung, Befehlsschnittstelle, Dateiablage | 25 |
| G Doku | README, Kurzbeschreibung Datenmodell | 20 |
| H Datenerfassung für dieses Haus | 1.123 Materialien (Nachpflege, 56), 243 Belege (36), 407 TGA-Komponenten (20), 159 Firmen (5), 35 Aufbauten (18), 50 Bauteile (10), 3 Geschosse (30) | 175 |
| I Betrieb | `start.cmd` | 5 |
| | **Zwischensumme** (Module 1.796 + 320) | **2.116** |
| PM | 8 % | 169 |
| | **Summe (Modus M)** | **2.285** |
| | **PERT-Erwartungswert** (×1,033) | **≈ 2.360** |

### Verdichtet nach Phase

| Phase | PT |
|---|---:|
| Initiierung, Fachkonzept, Architektur (A–C) | 120 |
| Modulentwurf (M1–M21) | 270 |
| Implementierung (M1–M21) | 1.170 |
| Test und Fehlerbehebung (M1–M21) | 356 |
| Doku, Datenerfassung, Betrieb (G–I) | 200 |
| Projektmanagement | 169 |
| **Summe** | **2.285** (PERT ≈ 2.360) |

## 5. Begründung

1. **Core bleibt der größte Block (33 %)**: `compute` allein sind 428 PT. Die Geometrie von Wänden mit Schichten, Ecken, Öffnungen, Decken, Dach und Treppen ist fachlich schwierig; auch im Prototyp sind 16 LOC/PT eine realistische Spitze. Geometrie selbst ist mit 12 LOC/PT am langsamsten (Polygon- und Prismenalgorithmen).
2. **Frontend ist der zweitgrößte Block (21 %)**: Rund 12,7 kLOC JavaScript ohne Framework; die 3D-lastigen Module (M14–M17) laufen mit 15–16 LOC/PT. Der Katalog-Editor ist Standard-CRUD und schneller (24).
3. **Web-Backend wird mit 10 % günstig**: Ohne Sicherheit, Mehrbenutzer und Seitenvielfalt reichen 30 LOC/PT.
4. **Werkzeuge und Tests ≈ 14 %**: Im Ist-Stand sind 25 kLOC Skripte und Tests ein Drittel der Gesamtmenge. Im Prototyp übernimmt man nur den Teil, der für das eine Haus nötig ist.
5. **Faktor 0,7 auf die Codemenge** ist eine Annahme: Ohne Größenregeln (Funktion ≤ 80, Datei ≤ 256 Zeilen), Docstrings, Logging und defensive Prüfungen ist derselbe Funktionsumfang kürzer. Fällt der Faktor auf 1,0, steigt der Aufwand auf etwa 3.000 PT.
6. **Kreuzprüfung**: COCOMO II liegt 11–19 % unter der Bottom-up-Summe, innerhalb der Bandbreite. Ursache: COCOMO unterschätzt Fachanalyse und 3D-Komplexität.
7. **Nicht enthalten**: Lizenzen, Hardware, Schulung, Mehrbenutzerbetrieb, Betrieb, Sicherheitsprüfung, Wartung nach Abschluss.

### Risiken

| Risiko | Wirkung | Maßnahme |
|---|---|---|
| Fachwissen Bau fehlt | + 15 % in B und M3 | Bauexperte 0,5 VZÄ |
| Faktor 0,7 zu optimistisch | bis + 30 % | nach Inkrement 1 die Ist-Zeilen je PT messen |
| Prototyp wird später „Produkt" | Neuaufbau nötig (Version 1: 6.330 PT) | früh festlegen: Wegwerf-Prototyp oder Basis |
| 3D-Performance im Browser | Mehraufwand M14–M17 | Spike in Phase A |

## 6. Benötigte Skills (Ø 6 VZÄ)

| Rolle | VZÄ | Kernskills | Module |
|---|---:|---|---|
| Projektleitung / Scrum | 0,5 | Planung, Risiko, Priorisierung | alle |
| Fachexperte Bau | 0,5 | Wandaufbauten, Dämmung, DIN 276 (KG 300/400), TGA-Grundlagen, Aufmaß | B, H, M3 |
| Lead / Architekt | 1,0 | Schichtenarchitektur, Python, API-Design | C, M1, M7 |
| Python-Entwickler Core/Web | 1,5 | Python 3, JSON Schema, HTTP-Server, SVG | M1, M3–M5, M7–M10 |
| Geometrie-/IFC-Entwickler | 0,5 | Computational Geometry, IFC4, Koordinatensysteme | M2, M3, M6 |
| Frontend-/3D-Entwickler | 1,5 | JavaScript, three.js/WebGL, SVG, Formulare | M11–M19 |
| QA / Daten | 0,5 | Smoke-Tests, Katalogpflege, Belege | M20, M21, H |

## 7. Projektplan

### 7.1 Inkremente und Meilensteine

```mermaid
flowchart LR
    S["Start Monat 0"] --> V["Vorlauf A bis C Monat 2"]
    V --> I1["Inkrement 1 Wände, Katalog, Mengen Monat 9"]
    I1 --> I2["Inkrement 2 Decken, Dach, TGA, 3D Monat 17"]
    I2 --> I3["Inkrement 3 IFC, Fotos, Kosten, Daten Monat 23"]
    I3 --> E["Abnahme Prototyp Monat 23"]
```

| Abschnitt | Monate | Module / Phasen | PT | Ø VZÄ |
|---|---|---|---:|---:|
| Vorlauf | 1–2 | A, B (Teil), C, Spike | 140 | 4,0 |
| **Inkrement 1** „Wand und Katalog" | 3–9 | M1, M2, M3 (Wände, Öffnungen), M4, M5, M7–M9, M11–M13, M19, M21 (Basis) | 750 | 6,1 |
| **Inkrement 2** „Ganzes Haus" | 10–17 | M3 (Decken, Dach, Treppen, TGA), M14–M16, M10, M20 (Teil) | 900 | 6,4 |
| **Inkrement 3** „Abrunden" | 18–23 | M6, M17, M18, M20, H, G, I, Abschlusstest | 560 | 5,3 |
| | | **Summe** | **2.350** | |

### 7.2 Phasenplan nach Modulgruppen (Monate)

| Modulgruppe | 1–2 | 3–5 | 6–9 | 10–13 | 14–17 | 18–20 | 21–23 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| A–C Konzept, Architektur | ███ | | | | | | |
| M1/M2 Modell, Geometrie | | ███ | ██ | | | | |
| M3 Berechnung | | ██ | ███ | ███ | ███ | ██ | |
| M4/M5 Abfragen, Editieren | | ██ | ███ | ██ | | | |
| M6 IFC-Export | | | | | | ███ | ██ |
| M7–M10 Web-Backend | | ███ | ███ | ██ | ██ | ██ | |
| M11–M13 UI Katalog, Wände, Grundriss | | ██ | ███ | ██ | | | |
| M14–M16 UI Decken, 3D, TGA | | | | ███ | ███ | ██ | |
| M17–M18 UI Fotos, IFC, Kosten | | | | | | ███ | ███ |
| M20 Werkzeuge | | | | ██ | ██ | ███ | ██ |
| M21 Smoke-Tests | | ██ | ██ | ██ | ██ | ██ | ███ |
| H Datenerfassung | | | ██ | ██ | ██ | ███ | ███ |
| G, I Doku, Betrieb | | | | | | | ███ |

### 7.3 Steuerung

- Sprints à 2 Wochen, Demo am Ende jedes Inkrements.
- Nach Inkrement 1: gemessene LOC/PT mit der Annahme vergleichen und die Restschätzung korrigieren.
- Kein Qualitätsgate außer Smoke-Tests; Fehler werden nach Priorität behoben.
