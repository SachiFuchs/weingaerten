# Aufwandsschätzung „Haus Weingärten" – Entwicklung ohne AI

Stand: 2026-12-20 · Basis: `weingaerten-techdoku.md` und Messung des Ist-Codes (`code\`, `scripts\`, `tests\`, `homes\original\`)

## 1. Ergebnis auf einen Blick

| Kennzahl | Wert |
|---|---|
| **Erwarteter Aufwand (PERT)** | **≈ 6.300 Personentage (PT)** ≈ 29 Personenjahre |
| Bandbreite | 4.600 PT (optimistisch) – 9.100 PT (pessimistisch) |
| Kreuzprüfung COCOMO II | 5.100–5.500 PT (Abweichung −13 % bis −19 %, innerhalb der Bandbreite) |
| Laufzeit | 36 Monate, 3 Releases |
| Team | Ø 10 VZÄ, Spitze 13 VZÄ |
| Annahme PT | 1 PT = 8 h; produktiv 17,5 PT je Person und Monat |

Gilt für die Neuentwicklung vom leeren Blatt durch ein menschliches Team, mit den Regeln aus `AGENTS.md` (Funktion ≤ 80 Zeilen, Datei ≤ 256 Zeilen, eine Klasse je Datei, Logging, Docstrings). Reine Katalogdaten (Preise, Belege) sind nur als Erfassungsaufwand enthalten, nicht als Beschaffung.

## 2. Gewählte Methode

Es gibt drei gängige Verfahren. Ich nutze zwei davon, damit sich die Schätzung gegenseitig prüft.

| Methode | Eignung hier | Einsatz |
|---|---|---|
| **Bottom-up (WBS) mit Dreipunktschätzung (PERT)** | Der Code existiert als Mengengerüst. Je Baustein lässt sich Größe × Produktivität rechnen. | **Hauptschätzung** |
| **COCOMO II** (Post-Architecture, größenbasiert nach KLOC) | Standardmodell, unabhängig von der WBS. | **Plausibilisierung** |
| Function Points (IFPUG) | Im Core nur schwer zählbar (Geometrie-Algorithmen sind keine Ein-/Ausgaben). | nicht genutzt |

PERT: \(E = (O + 4M + P)/6\) mit O = 0,75 · M und P = 1,5 · M (Erfahrungswerte für Projekte mit Geometrie und 3D, hohe Unsicherheit nach oben).
COCOMO II: \(PM = 2{,}94 \cdot KLOC^{1{,}10}\) (nominale Skalenfaktoren).

## 3. Mengengerüst (aus Technischer Doku und Messung)

### 3.1 Code

| Bereich | Dateien | Zeilen | Quelle in der Techdoku |
|---|---:|---:|---|
| Core `compute` (Geometrie je Bauteilart) | 72 | 9.779 | Core → Bausteine |
| Core `ifc` (IFC4-Export) | 17 | 2.496 | Datenmodell, IFC |
| Core `editing` (11 Schreibbefehle) | 13 | 1.435 | Befehle |
| Core `queries` (Lesebefehle, BOM) | 19 | 1.363 | Befehle |
| Core `validation` (Schema + Regeln) | 14 | 1.317 | Core |
| Core `geometry` | 11 | 1.239 | Core |
| Core `model` (Laden, Cache) | 7 | 413 | Core |
| Core Rest | – | 275 | – |
| **Core gesamt** | **157** | **18.317** | |
| Web `pages` (30 Seitenklassen) | 30 | 2.787 | HTML-Seiten |
| Web `server` (HTTP, POST-API, Sicherheit) | 17 | 2.248 | Web |
| Web `doc` (Markdown, Code-Doku) | 17 | 1.668 | Web |
| Web `plan` (Grundriss-SVG) | 17 | 1.149 | Web |
| Web `rendering` + Rest | – | 857 | Web |
| **Web Python (ohne `vendor\pygments`)** | **97** | **8.709** | |
| Browser-JS (`static\*.js`, 3D, Editoren) + CSS | 51 | 12.712 | Web Parts |
| **Produktcode gesamt** | | **≈ 39.700** | |
| Hilfs-, Prüf-, Importskripte `scripts\` | 181 | 20.784 | Scripte |
| Tests `tests\` | 28 | 3.974 | Testen |
| JSON-Schemas `catalog\schema\` | 17 | 5.213 | Datenmodell |
| **Gesamt** | | **≈ 69.700** | |

Nicht geschätzt, weil Fremdcode: three.js und Pygments (340 Dateien, `vendor\`). Aufwand nur für Einbindung und Hash-Prüfung.

### 3.2 Funktionsumfang und Daten

| Größe | Menge |
|---|---:|
| Core-Befehle (Lesen 7, Schreiben 11) | 18 |
| HTML-Seiten (URLs) | 22 |
| Katalog-Typen / Schemas | 11 / 17 |
| Klassen im Produktcode | 237 (Skripte: 22) |
| Pläne (Änderungswünsche) als Historie | 40 |
| Geschosse | 3 (Keller, EG, DG; plus Dach) |
| Materialien | 1.123 |
| TGA-Komponenten | 407 |
| Dokumente (Belege) | 243 |
| Firmen | 159 |
| Aufbauten / Bauteile / Klassen | 35 / 50 / 5 |
| Doku (Zeilen): Techdoku 821, Handbuch 338, Fachdoku 138 | ≈ 1.300 |

## 4. Phasen und Aufwand

Die Phasen laufen als Mischform: Konzept vorab (V-Modell-nah), Umsetzung in drei iterativen Releases.

| Nr. | Phase | Inhalt | Größe × Produktivität | PT |
|---|---|---|---|---:|
| 0 | Initiierung | Ziele, Machbarkeit, Team, Werkzeuge, Prototyp Wandschnitt | Pauschale | 60 |
| 1 | Fachkonzept | Bauteilmodell, Referenzkette, KG 300/400, Öffnungen, Regeln, 17 Schemas fachlich, UX-Konzept für 22 Seiten | Experteninterviews, Workshops | 220 |
| 2 | Architektur und Design | Schichten Core/Web, 18 Befehle, API, Cache, Sicherheit, Coding-Regeln | Pauschale | 120 |
| 3 | Core-Entwicklung | siehe 4.1 | 18,3 kLOC | 1.760 |
| 4 | Web-Backend | siehe 4.2 | 8,7 kLOC | 480 |
| 5 | Frontend | 3D (three.js), Editoren, SVG, Tooltips | 12,7 kLOC @ 14 LOC/PT | 910 |
| 6 | Hilfs- und Importwerkzeuge | Importer (Shops, PDF-Belege, IFC), Prüfskripte | 20,8 kLOC @ 25 LOC/PT | 830 |
| 7 | Test und Qualitätssicherung | 28 Testskripte, Golden Master, Architektur-Check, System-/Abnahmetest, Fehlerbehebung | 4 kLOC @ 20 + 12 % der Entwicklung | 680 |
| 8 | Dokumentation | Handbuch, Techdoku, Fachdoku, Betriebshinweise | ≈ 1.300 Doku-Zeilen plus Abbildungen | 150 |
| 9 | Katalogerstbefüllung | Ersterfassung der Daten (ohne Importautomatik) | siehe 4.3 | 175 |
| 10 | Rollout und Betrieb | `start.cmd`, Windows-Service, Git, Backup | Pauschale | 40 |
| | **Zwischensumme** | | | **5.425** |
| | Projektmanagement 12 % | Steuerung, Reporting, Risiko, Abstimmung | | 651 |
| | **Summe (Modus M)** | | | **6.076** |
| | **PERT-Erwartungswert** | O = 4.560 · M = 6.076 · P = 9.114 | \((4.560 + 4 \cdot 6.076 + 9.114)/6\) | **≈ 6.330** |

### 4.1 Core im Detail (Phase 3)

| Paket | Zeilen | LOC/PT | PT | Begründung der Produktivität |
|---|---:|---:|---:|---|
| `compute` | 9.779 | 10 | 978 | Bauteil-Geometrie mit Ecken, Schichten, Öffnungen, Dach, Treppen; viele Randfälle |
| `geometry` | 1.239 | 8 | 155 | Polygon- und Prismenalgorithmen, schwer zu testen |
| `ifc` | 2.496 | 12 | 208 | Fremdnorm IFC4, Mapping |
| `editing` | 1.435 | 14 | 103 | Kopie rechnen, Fehler vergleichen, atomar schreiben |
| `queries` | 1.363 | 15 | 91 | überwiegend Aggregation |
| `validation` + Schemas | 1.317 + 5.213 JSON | 15 / 60 | 88 + 87 | eigener Schema-Validator, 17 Schemas |
| `model` + Rest | 688 | 15 | 46 | |
| **Summe** | | | **1.756 ≈ 1.760** | |

### 4.2 Web-Backend im Detail (Phase 4)

| Paket | Zeilen | LOC/PT | PT |
|---|---:|---:|---:|
| `pages` | 2.787 | 20 | 139 |
| `server` (Sicherheit: Host/Origin, 64-KB-Limit, Allowlist) | 2.248 | 18 | 125 |
| `doc` | 1.668 | 18 | 93 |
| `plan` (SVG) | 1.149 | 15 | 77 |
| `rendering` + Rest | 857 | 20 | 43 |
| **Summe** | | | **477 ≈ 480** |

### 4.3 Katalogerstbefüllung (Phase 9)

| Datenart | Menge | PT je Stück | PT |
|---|---:|---:|---:|
| Materialien (Nachpflege nach Import) | 1.123 | 0,05 | 56 |
| Dokumente/Belege | 243 | 0,15 | 36 |
| TGA-Komponenten | 407 | 0,05 | 20 |
| Firmen | 159 | 0,03 | 5 |
| Aufbauten | 35 | 0,5 | 18 |
| Bauteile | 50 | 0,2 | 10 |
| Geschosse modellieren | 3 | 10 | 30 |
| **Summe** | | | **≈ 175** |

## 5. Begründung

1. **Größe**: ≈ 40 kLOC Produktcode plus 25 kLOC Werkzeuge und Tests. Der Werkzeugteil ist ungewöhnlich groß (Import aus Shops, PDF-Belegen, IFC, Prüfungen). Er wurde deshalb als eigene Phase mit höherer Produktivität geschätzt, weil er schematischer ist.
2. **Produktivität**: 8–15 LOC/PT im Kern, 14–20 in Web und Frontend, 25 in Skripten. Das sind „All-in"-Werte inklusive Entwurf, Unit-Test, Review und Fehlerbehebung. Marktübliche Spanne für mittlere bis komplexe Software: 10–30 LOC/PT.
3. **Komplexitätstreiber**:
   - Geometrie von Wänden mit Schichten, Ecken, Öffnungen, Innendämmung und Dach (Core `compute`).
   - 3D im Browser ohne Framework-Build.
   - Strenge Coding-Regeln erhöhen den Strukturaufwand (237 Klassen, je eine Datei, viele kleine Funktionen), senken aber Folgekosten.
   - „Core kennt kein HTML": zwei saubere Schichten, Architektur-Check (0 Zyklen).
   - Schreiben mit Prüfung an einer Kopie („nur neue Fehler zählen").
4. **Unsicherheit**: Die Fachlogik (Bauphysik, DIN, IFC) entsteht erst im Projekt. Deshalb ist die Bandbreite nach oben breiter (+50 %) als nach unten (−25 %).
5. **Kreuzprüfung**: COCOMO II ergibt bei 39,7 kLOC 168 PM, bei 64,5 kLOC 290 PM (≈ 5.100 PT bei 17,5 PT/PM, ≈ 5.500 PT bei 19 PT/PM). Das liegt 13–19 % unter der Bottom-up-Summe, innerhalb der Bandbreite. Ein Teil der Differenz erklärt sich durch Python (kompakter als der COCOMO-Referenzcode) und durch den hohen Anteil der Fachanalyse in Phase 1.
6. **Nicht enthalten**: Lizenzen, Hardware, Schulung der Endnutzer, laufender Betrieb, die Beschaffung der Rohdaten (Preise, Belege), Rechts-/Datenschutzprüfung der Belege.

### Annahmen und Risiken

| Risiko | Wirkung | Maßnahme |
|---|---|---|
| Fachwissen Bau fehlt im Team | + 15 % Phase 1 und 3 | Architekt/Bauphysiker als Fachexperte einplanen |
| Geometrie-Fehler spät entdeckt | Nacharbeit im Core | früh Golden-Master-Tests an echtem Haus |
| 3D-Performance im Browser | Mehraufwand Frontend | Prototyp in Phase 0, Leistungsbudget |
| Teamgröße (Brooks'sches Gesetz) | Laufzeit länger als gerechnet | Spitze 13 VZÄ nicht überschreiten, 3 Releases staffeln |
| IFC-Mapping unvollständig | Rework | IFC erst in Release 3, Austausch mit Zielsystem klären |

## 6. Benötigte Skills

| Rolle | VZÄ (Spitze) | Kernskills |
|---|---:|---|
| Projektleitung | 1 | Planung, Risiko, Stakeholder, hybrides Vorgehen |
| Fachexperte Bau (Architekt/Bauphysiker) | 1 | Wandaufbau, Dämmung, DIN 276 (KG 300/400), GEG, TGA-Grundlagen |
| Business Analyst / UX | 1 | Anforderungen, Prozessmodell, Bedienkonzept, Handbuch |
| Software-Architekt | 1 | Schichtenarchitektur, API, Sicherheit, Clean Code |
| Senior Python-Entwickler Core | 3–4 | Python 3, Datenmodellierung, JSON Schema, Unit-Test, Logging |
| Geometrie-/CAD-Entwickler | 1–2 | Computational Geometry (Polygone, Prismen), IFC4 (ifcopenshell-Wissen), Koordinatensysteme |
| Web-Backend-Entwickler | 1 | `http.server`/HTTP, CSRF/Origin-Schutz, SVG-Erzeugung |
| Frontend-Entwickler | 2 | JavaScript ohne Framework, three.js (WebGL), SVG, Barrierefreiheit |
| Test-/QA-Ingenieur | 1–2 | Testautomatisierung, Golden Master, Regression, Abnahme |
| DevOps | 0,5 | Git, CI, Windows-Service, Backup |
| Technischer Redakteur | 0,5 | Technische Doku, Handbuch, Diagramme |
| Datenpfleger (Bauingenieur/Fachkraft) | 1 | Katalogpflege, Belege, Lieferanten, Preise |

## 7. Projektplan

### 7.1 Meilensteine und Releases

```mermaid
flowchart LR
    M0["M0 Start (Monat 0)"] --> M1["M1 Fachkonzept und Architektur freigegeben (Monat 3)"]
    M1 --> R1["R1 Basis (Monat 14)"]
    R1 --> R2["R2 Vollständiges Haus (Monat 26)"]
    R2 --> R3["R3 Produktiv (Monat 36)"]
    R3 --> M4["M4 Abnahme und Übergabe (Monat 36)"]
```

| Release | Monate | Inhalt (Seiten/Befehle) | PT (inkl. PM) | Ø VZÄ |
|---|---|---|---:|---:|
| Vorlauf | 1–3 | Phasen 0–2: Konzept, Architektur, Prototyp | 400 | 7,6 |
| **R1 Basis** | 4–14 | Core-Grundgerüst (model, validation, geometry), Wände, Öffnungen, Grundriss, Katalog, Mengen/BOM, Schreibbefehle `OPENING`, `WALLS`, Testrahmen, Golden Master | 2.100 | 10,9 |
| **R2 Vollständiges Haus** | 15–26 | Decken, Dach, Treppen, Fassade, Räume, TGA (Heizung, Elektro, Wasser), 3D-Haus, Kosten, Innendämmung | 2.300 | 11,0 |
| **R3 Produktiv** | 27–36 | IFC-Export, Importwerkzeuge (Shops, PDF, Amazon), Fotos, Homes, Handbuch, Datenerstbefüllung, Rollout, Abnahme | 1.530 | 8,7 |
| | | **Summe** | **6.330** | |

### 7.2 Phasenplan (Monate)

| Phase | 1–3 | 4–8 | 9–14 | 15–20 | 21–26 | 27–31 | 32–36 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 0–2 Konzept, Architektur | ███ | | | | | | |
| 3 Core | | ███ | ███ | ███ | ███ | ██ | |
| 4 Web-Backend | | ██ | ███ | ██ | ██ | ██ | |
| 5 Frontend | | ██ | ███ | ███ | ███ | ██ | |
| 6 Importwerkzeuge | | | ██ | ██ | ██ | ███ | ██ |
| 7 Test/QS | | ██ | ███ | ███ | ███ | ███ | ███ |
| 8 Doku | | | ██ | ██ | ██ | ███ | ███ |
| 9 Katalogbefüllung | | | ██ | ██ | ██ | ███ | ██ |
| 10 Rollout | | | | | | | ███ |

### 7.3 Steuerung

- Sprints von 2 Wochen, Review je Release, Quality-Gate nach jedem Merge (Architektur-Check, Smoke-Tests, Golden Master).
- Puffer: 10 % je Release in den PT bereits eingerechnet (PERT-Aufschlag).
- Neubewertung nach R1: Ist-Produktivität (LOC/PT) mit den Annahmen vergleichen und die Restschätzung anpassen.
