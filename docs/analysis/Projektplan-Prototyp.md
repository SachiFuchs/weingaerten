# Projektplan mit Ressourcen – Prototyp „Haus Weingärten"

Basis: [Aufwandsschaetzung-Prototyp.md](Aufwandsschaetzung-Prototyp.md) (≈ 2.350 PT) · Annahme Start: 04.01.2027

## 1. Dauer

**23 Monate** mit durchschnittlich 6 Vollzeitkräften (VZÄ): Start Januar 2027, Abnahme November 2028.

Die Dauer hängt von der Teamgröße ab. Aufwand ÷ (VZÄ × 17,5 PT/Monat):

| Team (Ø VZÄ) | Dauer | Bewertung |
|---|---:|---|
| 1 | 134 Monate | nicht sinnvoll |
| 3 | 45 Monate | möglich, aber lange |
| 4 | 34 Monate | untere Grenze für diesen Scope |
| **6** | **23 Monate** | **empfohlen** (Core, Frontend und Daten laufen parallel) |
| 8 | 17 Monate (real eher 20) | Abstimmungsaufwand steigt, Module hängen vom Core ab |

Die Dauer lässt sich nicht beliebig verkürzen. Frontend-Module brauchen die Core-Ergebnisse (`compute`), und der Core ist der längste Pfad.

## 2. Termine und Meilensteine

| Nr. | Abschnitt | Zeitraum | Monate | Meilenstein am Ende |
|---|---|---|---:|---|
| 0 | Vorlauf: Konzept, Architektur, Spike | Jan–Feb 2027 | 2 | **M1** Fachkonzept und Architektur freigegeben (28.02.2027) |
| 1 | Inkrement 1 „Wand und Katalog" | Mär–Sep 2027 | 7 | **M2** Wände, Öffnungen, Grundriss, Katalog, Mengen laufen (30.09.2027) |
| 2 | Inkrement 2 „Ganzes Haus" | Okt 2027–Mai 2028 | 8 | **M3** Decken, Dach, Treppen, TGA, 3D-Haus (31.05.2028) |
| 3 | Inkrement 3 „Abrunden" | Jun–Nov 2028 | 6 | **M4** IFC, Fotos, Kosten, Daten, Abnahme (30.11.2028) |

Entscheidungspunkte:

- **Nach M1**: Prototyp bleibt Wegwerf-Prototyp oder wird Basis für ein Produkt (Folge: Version 1 mit ≈ 6.330 PT).
- **Nach M2**: gemessene Zeilen je Personentag mit der Annahme vergleichen; Restschätzung anpassen.

## 3. Ressourcen

### 3.1 Rollen und Auslastung (VZÄ je Abschnitt)

| Rolle | Vorlauf (2 Mon.) | Inkr. 1 (7) | Inkr. 2 (8) | Inkr. 3 (6) | Personenmonate |
|---|---:|---:|---:|---:|---:|
| Projektleitung / Scrum | 0,5 | 0,5 | 0,5 | 0,5 | 11,5 |
| Fachexperte Bau | 0,5 | 0,5 | 0,5 | 0,25 | 10,0 |
| Lead / Architekt | 1,0 | 1,0 | 1,0 | 0,75 | 21,5 |
| Python-Entwickler Core/Web | 0,5 | 1,5 | 1,5 | 1,0 | 29,5 |
| Geometrie-/IFC-Entwickler | 0,5 | 0,5 | 0,5 | 1,0 | 14,5 |
| Frontend-/3D-Entwickler | 0,5 | 1,5 | 2,0 | 1,5 | 36,5 |
| QA / Datenpflege | – | 0,5 | 0,5 | 1,0 | 13,5 |
| **Summe VZÄ** | **3,5** | **6,0** | **6,5** | **6,0** | **137** |
| Kapazität (PT bei 17,5 PT/Monat) | 122 | 735 | 910 | 630 | **2.397** |
| Geplanter Aufwand (PT) | 140 | 750 | 900 | 560 | 2.350 |

Kapazität und Aufwand passen innerhalb 2 %. Die Projektleitung und der Fachexperte tragen weniger Produktivlast, das deckt die Differenz im Vorlauf ab.

### 3.2 Reale Personen (Besetzungsvorschlag)

| Person | Rolle | Anteil |
|---|---|---|
| 1 | Projektleitung (Teilzeit) | 50 % |
| 1 | Architekt/Bauphysiker (extern oder Teilzeit) | 50 % |
| 1 | Lead-Entwickler | 100 % |
| 2 | Python-Entwickler | 100 % + 50 % |
| 1 | Geometrie/IFC-Entwickler | 50 %, in Inkrement 3 100 % |
| 2 | Frontend/3D-Entwickler | 100 % + 50 %, in Inkrement 2 100 % + 100 % |
| 1 | QA/Daten | 50 %, in Inkrement 3 100 % |

Insgesamt 8–9 Personen, davon 4 Vollzeit.

## 4. Arbeitspakete im Zeitplan

Module (M1–M21) aus der Aufwandsschätzung; Monate fortlaufend (1 = Jan 2027).

| Zeitraum (Monat) | Arbeitspaket | Module | Ressourcen | PT |
|---|---|---|---|---:|
| 1–2 | Initiierung, Fachkonzept, Architektur, Spike (Wandschnitt, three.js) | A, B (Teil), C | PL, Lead, Fachexperte, 1 Dev | 140 |
| 3–5 | Datenmodell, Schemas, Geometrie-Basis, Server-Gerüst | M1, M2, M7 | Lead, Python, Geometrie | 190 |
| 3–9 | Berechnung Wände, Öffnungen, Schichten | M3 (Teil) | Python, Geometrie | 200 |
| 4–9 | Abfragen, Stückliste, Editieren | M4, M5 | Python | 85 |
| 4–9 | Seiten, Grundriss, Basis-UI | M8, M9, M13, M19 | Python, Frontend | 100 |
| 4–9 | Katalog- und Wand-Editor | M11, M12 | Frontend | 150 |
| 5–9 | Smoke-Tests Basis | M21 (Teil) | QA | 25 |
| 10–17 | Berechnung Decken, Dach, Treppen, TGA | M3 (Rest) | Python, Geometrie | 230 |
| 10–17 | Decken/Holzbau, 3D-Haus, TGA-Katalog | M14, M15, M16 | 2 Frontend | 205 |
| 10–17 | Doku-Viewer, Importwerkzeuge (Teil), Tests | M10, M20 (Teil), M21 (Teil) | Python, QA | 180 |
| 10–17 | Datenerfassung Geschosse, Aufbauten | H (Teil) | Fachexperte, QA | 85 |
| 18–23 | IFC-Export | M6 | Geometrie | 87 |
| 18–23 | Fotos 3D, IFC-Seite, Kosten | M17, M18 | Frontend | 84 |
| 18–23 | Werkzeuge, Datenerfassung Rest, Doku, Betrieb | M20, H, G, I | QA, Fachexperte | 270 |
| 18–23 | Abschlusstest und Fehlerbehebung | M21, Test | alle | 119 |
| – | Projektmanagement (laufend, 8 %) | – | PL | 169 |

Summen der Zeilen entsprechen den Inkrementen des Plans (Rundung ±2 %). Die Spalte PT ist hier grob je Paket verteilt; verbindlich bleiben die Modulwerte in der Aufwandsschätzung.

## 5. Zeitplan als Balkenplan

| Arbeitspaket | J-F | M-A-M | J-J-A | S-O-N | D-J-F | M-A-M | J-J-A | S-O-N |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| *Jahr* | *2027* | *2027* | *2027* | *2027* | *2027/28* | *2028* | *2028* | *2028* |
| Konzept, Architektur, Spike | ███ | | | | | | | |
| Modell, Geometrie, Server | | ███ | ██ | | | | | |
| Core Wände, Öffnungen | | ██ | ███ | █ | | | | |
| Core Decken, Dach, TGA | | | | ██ | ███ | ███ | | |
| Frontend Katalog, Wände | | ██ | ███ | █ | | | | |
| Frontend Decken, 3D, TGA | | | | ██ | ███ | ███ | | |
| IFC, Fotos, Kosten | | | | | | | ███ | ███ |
| Werkzeuge und Tests | | █ | ██ | ██ | ██ | ██ | ███ | ███ |
| Datenerfassung | | | █ | ██ | ██ | ██ | ███ | ███ |
| Doku, Abnahme | | | | | | | █ | ███ |

## 6. Kritischer Pfad und Abhängigkeiten

```mermaid
flowchart LR
    K["Konzept und Architektur"] --> D["Modell und Schemas"]
    D --> G["Geometrie"]
    G --> C1["Core Wände und Öffnungen"]
    C1 --> C2["Core Decken, Dach, TGA"]
    C2 --> I["IFC-Export"]
    C1 --> U1["UI Wände, Grundriss, Katalog"]
    C2 --> U2["UI Decken, 3D, TGA"]
    U2 --> U3["UI Fotos, Kosten"]
    I --> A["Abnahme"]
    U3 --> A
```

Kritischer Pfad: Konzept → Modell → Geometrie → Core Wände → Core Decken/Dach/TGA → IFC → Abnahme (≈ 21 von 23 Monaten). Verzögerungen in `compute` verschieben das Projektende 1:1; Frontend-Verzug hat etwa 2 Monate Puffer.

## 7. Risiken im Plan

| Risiko | Wirkung auf Termin | Gegenmaßnahme |
|---|---|---|
| Geometrie schwieriger als geschätzt | + 2–4 Monate | Geometrie-Spike im Vorlauf; früh am echten Haus testen |
| Bauexperte nicht verfügbar | + 1–2 Monate | Vertretung festlegen, Entscheidungen bündeln (wöchentlicher Termin) |
| Schlüsselperson fällt aus (Lead, Geometrie) | + 2 Monate | Wissen im Zweierteam teilen, kurze Modulbeschreibung |
| Faktor 0,7 auf Codemenge zu niedrig | + 30 % Aufwand, ≈ + 6 Monate | Messung nach M2 |
| Scope-Wachstum (neue Bauteile) | + Monate | Änderungen nur per Inkrement-Planung |

Pufferempfehlung: 2–3 Monate auf das Enddatum, also Zusage **Februar 2029** statt November 2028.
