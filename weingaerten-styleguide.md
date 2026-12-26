---
name: weingaerten-styleguide
description: Verbindlicher Web-Styleguide für Digital Twin 4 Private Homes (Haus Weingärten) – Standards (WCAG 2.2 AA, ISO 9241-110, WAI-ARIA APG, W3C Design Tokens, DIN 5008), Design-Tokens, Layout-Archetypen, Typografie, Komponenten, Ergonomie und Generierungsregeln für eine einheitliche Oberfläche aus weingaerten-core.md und weingaerten-web.md.
version: 1.0
applies_to: weingaerten-web.md
---

# Weingärten Web-Styleguide – Designsystem & Ergonomie

> **Verbindliche Gestaltungsgrundlage für die Code-Generierung.**
> Wird die Web-Anwendung (`code\weingaerten_web\`) aus `weingaerten-core.md` und `weingaerten-web.md` neu erzeugt oder erweitert, sorgt dieser Styleguide dafür, dass alle Seiten, Editoren, Kataloge, Tabellen und Dialoge **aus einem Guss** erscheinen und denselben ergonomischen und barrierefreien Regeln folgen.

---

## 1. Ziel, Geltungsbereich & Rangfolge

### 1.1 Zielbild
**Digital Twin 4 Private Homes (Haus Weingärten)** ist eine lokale, daten- und geometrieintensive Fachanwendung (3D-Modell, 2D-Grundrisse, Wand-/Decken-/Fundament-Editoren, Kataloge, TGA, Smart Home, Mengen, Kosten, Dokumentation). Die Oberfläche muss daher:

1. **Ruhig und präzise wirken:** Technische Pläne, 3D-Ansichten, Materialfarben und Tabellen stehen im Vordergrund; die UI-Oberfläche („Chrome“) bleibt klar, kontrastreich und zurückhaltend (BMW-inspirierte Ästhetik: Anthrazit `#262626`, Weiß `#FFFFFF`, Akzentblau `#1C69D4`).
2. **Aus einem Guss erscheinen:** Keine Seite darf eigene Farbpaletten, abweichende Eckenradien, eigene Button-Stile oder abweichende Bedienmuster einführen.
3. **Ergonomisch und fehlertolerant sein:** Lange Arbeitssitzungen in Planung und Katalogpflege erfordern geringe visuelle Ermüdung, Tastaturbedienbarkeit, konsistente Muster und Schutz vor Datenverlust.
4. **Lokal-only funktionieren:** Null externe CDNs, keine externen Webfonts, keine externen CSS-Frameworks. Alle Design-Tokens und Komponenten liegen in `static\style.css` und `static\page.html`.

### 1.2 Rangfolge bei der Code-Generierung
1. **Fachliche Funktionalität, Datenverträge & Sicherheit:** `weingaerten-core.md` und `weingaerten-web.md` (z. B. Pflicht-IDs, DOM-Anker für Tests, Routen, API-Formate).
2. **Visuelle Gestaltung, Komponenten, Tokens & Ergonomie:** `weingaerten-styleguide.md` (dieses Dokument).
3. **Bei Detail-Lücken in `weingaerten-web.md`:** Immer die Standards, Tokens und Archetypen dieses Styleguides anwenden – niemals ad-hoc Farben, Radien oder Layout-Muster erfinden.

---

## 2. Einbezogene Standards & Normen

Der Styleguide stützt sich auf anerkannte internationale und deutsche Standards, die gezielt auf eine lokale Desktop-first-Web-Fachanwendung zugeschnitten sind:

| Standard / Norm | Fokus | Konkrete Umsetzung in Weingärten |
|---|---|---|
| **WCAG 2.2 (W3C, Level AA)** & **EN 301 549 / BITV 2.0** | Barrierefreiheit, Kontraste, Fokus, Zielgrößen | Textkontrast ≥ 4,5:1, Großtext/UI-Rahmen ≥ 3:1; sichtbarer 2-px-Fokusring (`:focus-visible`); Mindest-Zielgröße ≥ 24×24 px (Standard 32–36 px); Status nie allein über Farbe; `prefers-reduced-motion`. |
| **DIN EN ISO 9241-110** & **ISO 9241-11** | Software-Ergonomie (7 Interaktionsprinzipien) | Aufgabenangemessenheit, Selbstbeschreibungsfähigkeit, Erwartungskonformität, Lernförderlichkeit, Steuerbarkeit, Fehlertoleranz, Individualisierbarkeit (Details in Abschnitt 7). |
| **WAI-ARIA Authoring Practices Guide (APG 1.2)** | Semantik & Tastaturmuster interaktiver Widgets | Verbindliche ARIA-Rollen und Tastatursteuerung für Tabs, `<dialog>`-Modale, Combobox-Filter, Dokumentations-Bäume und `aria-live`-Statusmeldungen. |
| **W3C Design Tokens (DTCG-Prinzip)** | Einheitliche, maschinenlesbare Design-Variablen | 3-stufige Token-Architektur (Primitiv → Semantisch → Komponente) als CSS Custom Properties (`--wg-*`) in `:root`. Keine verstreuten Hex-Werte in Komponenten-CSS. |
| **DIN 5008** & **ISO 8601** | Deutsche Schreib-, Zahlen- und Datumsregeln | Dezimalkomma (`32,8 cm`, `28,611 m³`), Währung `1.234,50 €`, geschütztes Leerzeichen vor Einheit, `tabular-nums` in Tabellen; `YYYY-MM-DD` für technische Sortierung/Logs, `DD.MM.YYYY` im UI-Fließtext. |
| **ISO 9241-125** & **4/8-pt-Raumraster** | Visuelle Informationsdarstellung & Raster | Abstände ausschließlich als Vielfache von `4px` (`4, 8, 12, 16, 24, 32 px`); klare Informationshierarchie; begrenzte Lesebreite (`max. 900 px` / `65–75 ch`) in Dokumentation. |
| **Ergonomie-Gesetze & Nielsen-Heuristiken** | Kognitive Last, Geschwindigkeit, Struktur | **Fitts's Law** (große Primärziele, direkte Nähe von Aktion und Objekt), **Hick's Law** (max. 1 Primärbutton pro Kontext), **Jakob's Law** (gewohnte Muster), **Doherty-Schwelle** (< 400 ms Feedback), **Gestaltprinzipien** (Nähe, Ausrichtung, Gruppierung). |

---

## 3. Design-Tokens (Single Source of Truth)

Alle UI-Farben, Schriften, Abstände, Radien, Schatten, Ebenen und Übergänge werden **zentral am Anfang von `static\style.css`** als CSS Custom Properties mit dem Präfix `--wg-` definiert.

### 3.1 Verbindlicher `:root`-Token-Block

```css
:root {
  /* --- 1. Marken- & Akzentfarben (UI Chrome) --- */
  --wg-brand: #1C69D4;            /* BMW Blue – Primäraktion, aktiver Zustand (5,22:1 auf Weiß) */
  --wg-brand-hover: #1553AA;      /* Hover / Fokus-Kontrast (7,37:1 auf Weiß) */
  --wg-brand-active: #10428A;     /* Gedrückter Zustand */
  --wg-brand-tint: #EEF4FC;       /* Zarte Hervorhebung (Hover-Zeile, Selektion) */
  --wg-brand-tint-strong: #E3EEFB;/* Aktive Pills, ausgewählte Listen/Tabs */
  --wg-brand-border: #A8C8F2;     /* Akzent-Rahmen für Selektionsleisten */

  --wg-chrome-bg: #262626;        /* Header & Sidebar Anthrazit (15,13:1 mit Weiß) */
  --wg-chrome-hover: #3A3A3A;     /* Hover in Sidebar / Gruppenzustand */
  --wg-chrome-border: #4A4A4A;    /* Trennlinien im dunklen Chrome */
  --wg-chrome-text: #FFFFFF;
  --wg-chrome-text-muted: #D0D4DC;

  --wg-accent-house: #E8542A;     /* Haus-Dach-Orange: NUR Grafik/Icon/4px-Akzentbalken (3,66:1 auf Weiß – nicht als Fließtext!) */

  /* --- 2. Neutrale Oberflächen, Texte & Rahmen (eine einheitliche Grauskala!) --- */
  --wg-bg: #FFFFFF;               /* Primäre Inhaltsfläche */
  --wg-surface-subtle: #F7F8FA;   /* Toolbars, Kartenköpfe, Baum-Hintergrund */
  --wg-surface-muted: #F0F2F5;    /* Tabellenköpfe, Code-Hintergrund, Disabled-Flächen */
  --wg-surface-canvas: #EEF2F6;   /* Hintergrund für 3D-Szene & 2D-Zeichenflächen */
  --wg-surface-dark: #1A1D21;     /* Lightbox / dunkle Medienbühne */

  --wg-text: #262626;             /* Primärtext (15,13:1 auf Weiß – AAA) */
  --wg-text-secondary: #4A4F55;   /* Sekundärtext, Labels, Untertitel (8,27:1 – AAA) */
  --wg-text-muted: #595F66;       /* Hilfetexte, Metadaten, Leerzustände (6,45:1 auf Weiß, 6,07:1 auf subtle – AA+) */
  --wg-text-disabled: #8B929B;    /* Deaktivierte Beschriftungen */

  --wg-border-subtle: #E2E5EA;    /* Tabellenzeilen, feine Trennlinien */
  --wg-border: #D0D5DD;           /* Karten, Panels, Container */
  --wg-border-input: #8B929B;     /* Interaktive Eingabefelder & Sekundärbuttons (3,14:1 auf Weiß – WCAG 1.4.11) */
  --wg-border-strong: #767D86;    /* Hover auf Eingabefeldern (4,16:1 auf Weiß) */

  /* --- 3. Semantische Statusfarben (alle WCAG 2.2 AA geprüft) --- */
  --wg-ok: #2E7D32;               /* Erfolg Solid / Icon / Balken (5,13:1 mit Weiß) */
  --wg-ok-text: #1E6022;          /* Erfolg Text auf Tint (6,79:1) */
  --wg-ok-bg: #E8F5E9;
  --wg-ok-border: #A5D6A7;

  --wg-warn: #B45309;             /* Warnung Icon / Balken */
  --wg-warn-text: #9A4700;        /* Warnung Text auf Tint (5,90:1) */
  --wg-warn-bg: #FFF4E5;
  --wg-warn-border: #F5C27A;

  --wg-danger: #C62828;           /* Fehler / Destruktive Aktion (5,62:1 mit Weiß) */
  --wg-danger-hover: #A61C1C;
  --wg-danger-text: #A61C1C;      /* Fehler Text auf Tint (6,55:1) */
  --wg-danger-bg: #FFEBEE;
  --wg-danger-border: #EF9A9A;

  --wg-info: #1C69D4;             /* Info Balken / Icon */
  --wg-info-text: #144EA3;        /* Info Text auf Tint (6,75:1) */
  --wg-info-bg: #EEF4FC;
  --wg-info-border: #A8C8F2;

  /* --- 4. Typografie --- */
  --wg-font-sans: "BMW Type Next", "BMWTypeNext", "Segoe UI", Arial, Helvetica, sans-serif;
  --wg-font-mono: Consolas, "Cascadia Mono", ui-monospace, monospace;

  --wg-text-xs: 0.75rem;          /* 12 px – Badges, Zähler, kompakte Tabellen */
  --wg-text-sm: 0.875rem;         /* 14 px – Toolbars, Formulare, Tabellen, Baum */
  --wg-text-base: 0.9375rem;      /* 15 px – Standard-Fließtext (kompakt & gut lesbar) */
  --wg-text-lg: 1.125rem;         /* 18 px – Modaltitel, H3, Panel-Titel */
  --wg-text-xl: 1.375rem;         /* 22 px – H2, Bereichstitel */
  --wg-text-2xl: 1.75rem;         /* 28 px – H1 Seitentitel */

  --wg-lh-tight: 1.25;
  --wg-lh-normal: 1.45;
  --wg-lh-relaxed: 1.55;

  /* --- 5. Raumraster (4px-Basis / 8pt-System) --- */
  --wg-space-1: 4px;
  --wg-space-2: 8px;
  --wg-space-3: 12px;
  --wg-space-4: 16px;
  --wg-space-5: 20px;
  --wg-space-6: 24px;
  --wg-space-8: 32px;

  /* --- 6. Eckenradien (harmonisiert – keine willkürlichen Werte!) --- */
  --wg-radius-none: 0px;          /* Globale Shell, Vollbild-Splits, Tabellenrahmen */
  --wg-radius-sm: 4px;            /* Buttons, Inputs, Selects, Inline-Hinweise, Chips */
  --wg-radius-md: 6px;            /* Karten, Panels, Modale Dialoge, Start-Kacheln */
  --wg-radius-pill: 999px;        /* Zähler-Badges, Instanz-Badges, runde Pills */

  /* --- 7. Schatten & Fokus --- */
  --wg-shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.08);
  --wg-shadow-md: 0 4px 12px rgba(0, 0, 0, 0.14);
  --wg-shadow-lg: 0 10px 28px rgba(15, 23, 42, 0.24);
  --wg-backdrop: rgba(15, 23, 42, 0.45);
  --wg-focus-ring: 0 0 0 2px #FFFFFF, 0 0 0 4px var(--wg-brand);

  /* --- 8. Layout & Z-Index-Skala --- */
  --wg-header-h: 56px;
  --wg-header-accent: 3px;
  --wg-sidebar-w: 200px;
  --wg-splitter-size: 6px;
  --wg-content-max: 1264px;
  --wg-prose-max: 900px;

  --wg-z-sticky: 10;              /* Sticky Tabellenköpfe, Sticky Toolbars */
  --wg-z-dropdown: 20;            /* Combobox-Listen, Menüs */
  --wg-z-tooltip: 30;             /* Tooltips (#tip) */
  --wg-z-toast: 40;               /* Status-Toasts (#kattoast) */
  --wg-z-overlay: 50;             /* Dropzones, Vollbild-Editoren */
  --wg-z-modal: 60;               /* Modale Dialoge (zusätzlich zu Top-Layer) */

  /* --- 9. Bewegung --- */
  --wg-ease: cubic-bezier(0.2, 0, 0, 1);
  --wg-dur-fast: 120ms;
  --wg-dur-base: 150ms;
}
```

### 3.2 Farbkontrast-Regeln (WCAG 2.2 AA)
- **Normaler Text (< 18 pt / < 24 px):** mindestens **4,5:1** Kontrast.
  - Verboten für Text auf Weiß: `#888888` (nur 3,54:1), `#999999` (2,85:1), `#AAAAAA` (2,32:1) oder `#E8542A` (3,66:1). Stattdessen immer `--wg-text-muted` (`#595F66`, 6,45:1) verwenden.
- **UI-Komponenten & Eingaberahmen (WCAG 2.2 SC 1.4.11):** mindestens **3,0:1** Kontrast gegen die umgebende Fläche. Deshalb nutzen Inputs und `.btn2` zwingend `--wg-border-input` (`#8B929B`, 3,14:1) statt blasser Linien.
- **Status nie nur über Farbe (WCAG 2.2 SC 1.4.1):** Jeder Status kombiniert Farbe mit Text oder Symbol (z. B. `✓ Gültig`, `⚠ Hinweis`, `✕ Fehler`, gestrichelte Linie für Bestand/Referenz, Muster/Schraffur in 2D-Plänen).

### 3.3 Strikte Trennung: UI-Chrome vs. Fach-/Modellfarben
Die Anwendung stellt reale Baustoffe, Gewerke und Gebäudeteile dar. Diese **Domänenfarben** sind klar von UI-Chrome-Farben getrennt:

| Kategorie | Zweck | Beispiele (aus Modell / TGA) | Regel |
|---|---|---|---|
| **UI-Chrome** | Navigation, Buttons, Formulare, Status | `--wg-brand`, `--wg-chrome-*`, `--wg-ok/warn/danger` | Nur aus `:root`-Tokens, nie für Materialfarben missbrauchen. |
| **Gebäude & Material** | Wände, Böden, Dächer, Dämmung, Beton, Holz | `material.color` aus dem Katalog, Schraffuren aus `hatch_defs.svg` | Kommen aus dem Core-Datenmodell; im UI nur in Swatches (`.sw`), 2D-SVG und 3D-Szene. |
| **TGA-Gewerke** | Leitungen & Systeme in 2D/3D | Heizung `#FF7A00`, Kaltwasser `#1B7F3B`, Warmwasser `#8BC34A`, Abwasser (Katalog), Schächte `#8E24AA`, Durchbrüche `#E5332A` | Nur in technischen Visualisierungen & zugehörigen Legenden verwenden. |
| **Bereichs-Akzente** | Orientierung auf der Startseite (`/`) | Dezente Pastell-Icons (`st-blue`, `st-teal`, `st-amber`, `st-orange`, `st-green`, `st-slate`, `st-indigo`) | Ausschließlich für Startseiten-Kacheln & kategoriale Tags; immer mit dunkler Textfarbe ≥ 4,5:1 Kontrast. |

---

## 4. Typografie & Zahlenformatierung

### 4.1 Schriftarten (Lokal-only, Zero-CDN)
- **Oberfläche & Fließtext:** `var(--wg-font-sans)` (`"BMW Type Next", "BMWTypeNext", "Segoe UI", Arial, Helvetica, sans-serif`).
- **Code, IDs, Refs, Koordinaten, Dateipfade:** `var(--wg-font-mono)` (`Consolas, "Cascadia Mono", ui-monospace, monospace`).
- **Keine externen Font-Imports** (`@import` / Google Fonts sind untersagt).

### 4.2 Typografische Hierarchie

| Element | Größe | Gewicht | Zeilenhöhe | Abstand | Verwendung |
|---|---|---|---|---|---|
| **Header-Titel** | `20px` | `300` | `1.2` | `0` | Produktname im Anthrazit-Header |
| **H1 (Seitentitel)** | `var(--wg-text-2xl)` (`28px`) | `300` | `1.2` | `0 0 8px 0` | Genau ein `<h1>` pro Seite (Ausnahme: kompakte Workbenches `22px`) |
| **Untertitel (`.sub`)** | `var(--wg-text-sm)` (`14px`) | `400` | `1.45` | `0 0 16px 0` | Kurze Einordnung unter `<h1>`, Farbe `--wg-text-muted` |
| **H2 (Abschnitt)** | `var(--wg-text-xl)` (`22px`) | `300` | `1.25` | `24px 0 10px 0` | Hauptabschnitte, Doku-Kapitel |
| **H3 (Unterabschnitt / Karte)** | `var(--wg-text-lg)` (`18px`) | `400` | `1.3` | `16px 0 8px 0` | Kartenköpfe, Modaltitel, Unterkapitel |
| **H4 / Panel-Kopf** | `var(--wg-text-xs)` (`12px`) | `600` | `1.3` | `12px 0 6px 0` | `text-transform: uppercase; letter-spacing: .04em`, Farbe `--wg-text-muted` |
| **Fließtext / Formular** | `var(--wg-text-base)` (`15px`) | `400` | `1.5` | `0 0 12px 0` | Prosa, Beschreibungen (max. `900px` Lesebreite) |
| **Kompakt-UI (Tabellen, Panels, Listen)** | `var(--wg-text-sm)` (`14px`) | `400` / `600` | `1.4` | – | Datenraster, Inspektoren, Filterleisten |
| **Metadaten / Badges** | `var(--wg-text-xs)` (`12px`) | `600` | `1.3` | – | Pills, Zähler, Zeitstempel, Bildunterschriften |

### 4.3 Zahlen-, Einheiten- & Datumsformatierung (DIN 5008 / ISO 8601)
- **Tabellenziffern:** Jede numerische Tabellenzelle, Summe, Koordinate und jeder Zähler erhält `font-variant-numeric: tabular-nums;`.
- **Ausrichtung:** Zahlen und Beträge in Tabellen sind **immer rechtsbündig** (`.n`), Text linksbündig.
- **Dezimaltrennzeichen:** Deutsches Komma (`32,8 cm`, `28,611 m³`).
- **Tausendertrennzeichen:** Punkt oder schmales geschütztes Leerzeichen bei großen Beträgen (`12.450,00 €`).
- **Einheitentrennung:** Geschütztes Leerzeichen (`&nbsp;` / `\u00A0`) zwischen Zahl und Einheit, damit Zahl und Einheit nie umgebrochen werden (`12,5&nbsp;m²`).
- **Währungen:** Immer 2 Nachkommastellen + `&nbsp;€` (`1.234,50 €`).
- **Mengen & Geometrie:** Längen/Maße im UI meist `m` (2–3 Nachkommastellen) oder `cm` (1 Nachkommastelle für Schichtdicken/Querschnitte), Volumen `m³` (3 Nachkommastellen) – konsistent über `GermanFormat`.
- **Daten:** Im Fließtext/UI `DD.MM.YYYY`, in Dateinamen/Logs/Sortierspalten `YYYY-MM-DD`.
- **Fehlende Werte:** Einheitlich Gedankenstrich `–` (En-Dash, nicht `-` oder leerer String bei wichtigen Zellen, außer explizit spezifiziert).

---

## 5. Anwendungsrahmen & Seiten-Archetypen

### 5.1 Globaler Rahmen (`PageLayout` / `page.html`)
Jede Seite der Anwendung (außer im Embed-Modus) teilt exakt denselben Rahmen:

```text
+-------------------------------------------------------------------------+
| [☰] [Haus-Icon] Digital Twin 4 Private Homes  [Instanz-Badge]           |  56px  #262626
+=========================================================================+   3px  #1C69D4
| Sidebar (200px) | [Globaler Fehler-Banner falls !HOUSE.valid]           |
| #262626         |                                                       |
|  Start          |  <main>                                               |
|  Haus 3D        |    Seiteninhalt nach einem der 6 Archetypen           |
|  Planung        |                                                       |
|    Grundriss    |                                                       |
|    Wände ...    |                                                       |
+-----------------+-------------------------------------------------------+
```

- **Header (`56px` + `3px` `#1C69D4`):**
  - Links: `navtoggle`-Button (`☰`, `aria-label="Menü ein-/ausklappen"`, mindestens `36×36px` Klickfläche), dann klickbarer Home-Link (`.hdr-home`) mit Haus-Icon (`32px`, `roundel.svg`) und Produktnamen `Digital Twin 4 Private Homes`.
  - Daneben: Instanz-Badge (`.hdr-inst`), visuell klar nach Typ unterschieden: `Original` (Anthrazit mit Rahmen), `Training` (BMW-Blau), `Extern/Klon` (Blaugrau `#455A64`), sodass versehentliche Änderungen am Originalhaus sofort auffallen.
- **Collapsible Sidebar (`200px`):**
  - Hauptpunkte: `padding: 10px 16px`, `14px`, Weiß auf `#262626`.
  - Unterpunkte (`.msub`): `padding: 7px 16px 7px 30px`, `13px`.
  - Zustände: Hover `#3A3A3A`, aktive Gruppe (`.grp`) `#3A3A3A` mit linkem `3px`-Indikator, aktive Seite (`.on`) `#1C69D4` mit `font-weight: 600`.
  - Zustand in `localStorage` (`weingaerten.nav`) vor dem First Paint angewendet (kein Layout-Flackern!). Unter `900px` Viewport-Breite standardmäßig eingeklappt.
- **Globaler Modellfehler-Banner (`.banner`):**
  - Erscheint nur bei `HOUSE.valid === false` direkt am oberen Rand von `<main>`.
  - Vollflächig `--wg-danger` (`#C62828`), weiße Schrift, direkter Link zu `/mengen` für Fehlerdetails.
- **Embed-Modus (`?embed=1` oder `window.top !== window`):**
  - Setzt `html.embed` vor First Paint: Header, Sidebar, Banner und linke Master-Listen werden ausgeblendet; `<main>` erhält `padding: 12px 16px` und `max-width: none`. Alle Formulare, Deep-Links und Speicheraktionen bleiben voll funktionsfähig.

### 5.2 Die 6 verbindlichen Seiten-Archetypen
Jede Seite in `weingaerten-web.md` **muss** genau einem der folgenden sechs Archetypen zugeordnet werden. Neue Seiten erfinden kein eigenes Grundlayout.

| # | Archetyp | `<main>`-Breite & Padding | Aufbau | Seiten in Weingärten |
|---|---|---|---|---|
| **A1** | **Übersicht / Launcher** | `max-width: 1280px`, `padding: 20px 24px` | Kompakter Kopfbereich (`h1` + 1-zeiliger Untertitel) + responsives Kachel-Grid (`4 → 3 → 2 → 1` Spalten) oder klare Übersichtstabelle. | `/`, `/planung`, `/katalog`, `/auswertungen`, `/about` |
| **A2** | **Master-Detail-Katalog** | `max-width: none`, Vollhöhe `calc(100vh - 59px - 48px)` | Links: Liste (`320–360px`) mit Such-/Filterleiste oben + scrollbarer Liste. Mitte: `6px` Col-Splitter. Rechts: Sticky Kopfzeile (Name + Aktionen) + scrollbarer Detail-/Bearbeitungsbereich. | `/katalog/materialien`, `aufbauten`, `bauteile`, `klassen`, `firmen`, `dokumente`, `/smarthome/*` |
| **A3** | **Planungs-Workbench** | `max-width: none`, Vollhöhe / flexible Spalten | Oben: kompakte Werkzeug-/Optionsleiste. Mitte: Haupt-Viewport (3D-Canvas oder 2D-SVG) + ggf. Aktenreiter-Tabs + unterer Querschnitt/Objektliste (`row-resize`). Rechts: `6px` Col-Splitter + Kontext-Inspektor (`320–380px`). | `/haus3d`, `/grundriss`, `/waende`, `/raeume`, `/decken`, `/planung/fundament`, `/katalog/tga` |
| **A4** | **Medien- & Galerie-Ansicht** | `max-width: none`, `padding: 20px 24px` | Seitenkopf + Primäraktion (Upload); Sticky Filterleiste + Größenregler; kontextuelle Multi-Select-Leiste; responsives Thumbnail-Grid (`auto-fill`); Modal & dunkle Lightbox. | `/fotos` |
| **A5** | **Auswertungs- & Verwaltungs-Tabellen** | `max-width: 1264px` (Pivot: `none`), `padding: 24px 32px` | Seitenkopf + Status-/Zusammenfassungs-Banner; Filter-/Aktions-Toolbar; ein oder mehrere Tabellenblöcke (horizontal scrollbar im Container, Summenzeilen); Detailbereich darunter. | `/mengen`, `/kosten`, `/homes`, `/ifc` |
| **A6** | **Dokumentations-Baum** | `max-width: none`, `padding: 0`, Vollhöhe `calc(100vh - 59px)` | Links: Navigationsbaum (`280–300px`, `--wg-surface-subtle`). Mitte: `6px` Col-Splitter. Rechts: Breadcrumb + Artikelbereich (`max-width: 900px` für Fließtext, scrollbare Tabellen/SVGs). | `/handbuch`, `/techdoku` |

### 5.3 Responsive Breakpoints
Die Anwendung ist **Desktop-first** (typisch `1280px–2560px`), bleibt aber auf kleineren Viewports sauber bedienbar:

- **`>= 1280px` (Standard-Desktop):** Sidebar offen, 2–3 Spalten in Workbenches, 4 Spalten im Start-Grid.
- **`900px – 1279px` (Kompakt-Desktop):** Start-Grid 3 Spalten; Inspektoren `300px`; Toolbars dürfen sauber umbrechen (`flex-wrap: wrap`).
- **`< 900px` (Tablet / schmales Fenster):** Sidebar startet automatisch eingeklappt (`html.navc`); Start-Grid 2 Spalten; 2-Spalten-Formulare und Side-by-Side-Layouts stapeln vertikal (`grid-template-columns: 1fr`).
- **`< 600px` (Schmal):** Start-Grid 1 Spalte; `.kf`-Formulare wechseln von `Label | Input` auf gestapelte Anordnung (`1fr`).

---

## 6. Komponenten-Spezifikation (UI-Baukasten)

Alle Komponenten nutzen ausschließlich die Tokens aus Abschnitt 3. Ein einheitliches Verhalten über alle Seiten hat Vorrang vor Sonderlösungen.

### 6.1 Buttons & Aktionshierarchie

| Klasse | Rolle | Darstellung | Einsatzregel |
|---|---|---|---|
| `.btn` | **Primary** | Hintergrund `--wg-brand`, Text `#FFF`, Rahmen `1px solid transparent`, Radius `4px`, `padding: 6px 14px`, `min-height: 32px` | **Max. 1 Primary-Button pro sichtbarem Kontext/Dialog** (z. B. `Speichern`, `+ Material`, `Exportieren`). |
| `.btn2` | **Secondary** | Hintergrund `#FFF`, Text `--wg-text`, Rahmen `1px solid --wg-border-input`, Radius `4px`, `padding: 6px 12px`, `min-height: 32px` | Standard für Nebenaktionen (`Abbrechen`, `Aktualisieren`, `Vorschau`, `Zurücksetzen`). |
| `.btn2.on` | **Toggle aktiv** | Hintergrund `--wg-brand-tint-strong`, Text `--wg-info-text`, Rahmen `1px solid --wg-brand`, `font-weight: 600` | Aktiver Werkzeug-/Ansichtsschalter (z. B. Zoom-Modus, Filter aktiv). Immer mit `aria-pressed="true"`. |
| `.btn-danger` | **Danger Solid** | Hintergrund `--wg-danger`, Text `#FFF`, Hover `--wg-danger-hover` | Endgültige Bestätigung einer destruktiven Aktion im Bestätigungs-Modal (`Endgültig löschen`). |
| `.btn-danger-outline` | **Danger Secondary** | Hintergrund `#FFF`, Text `--wg-danger`, Rahmen `1px solid --wg-danger-border`, Hover `--wg-danger-bg` | Auslöser einer Löschaktion in Toolbars/Kopfzeilen (öffnet Bestätigung). |
| `.btn-ghost` | **Ghost / Icon** | Transparenter Hintergrund, kein Rahmen, Hover `--wg-surface-muted`, `min-width: 28px; min-height: 28px` | Schließen-Icon (`×`), Navigations-Toggle, kompakte Zeilenaktionen. Immer mit `aria-label`. |
| `.btn-sm` | **Compact-Modifier** | `padding: 4px 10px`, `font-size: 0.84rem`, `min-height: 26px` | Kombinierbar mit allen Varianten in dichten Toolbars, Tabellenzeilen und Inspektoren. |

**Zustände (für alle Buttons verbindlich):**
- **Hover:** leichte Farbvertiefung (`--wg-brand-hover` bzw. `--wg-surface-subtle` + `--wg-border-strong`), Übergang `120ms`.
- **Active:** `transform: translateY(0.5px)` oder `--wg-brand-active`.
- **Focus-Visible:** `outline: none; box-shadow: var(--wg-focus-ring);` – immer deutlich sichtbar bei Tastaturnavigation!
- **Disabled:** `opacity: 0.5; cursor: not-allowed; pointer-events: none;` – wenn möglich mit `title`-Hinweis, warum deaktiviert (z. B. „Wird noch verwendet“).
- **Loading/Busy:** Button wird deaktiviert, Text wechselt aktivierend (z. B. `Speichere …`) – verhindert Doppel-POSTs.

**Button-Anordnung (Erwartungskonformität nach ISO 9241-110):**
- **Dialog-Fußzeilen (`.fdlg-foot` / `.sh-dlg-actions`):** Rechtsbündig; Sekundäraktion links (`Abbrechen`), Primäraktion ganz rechts (`Speichern` / `Löschen`). Destruktive Nebenaktionen (falls vorhanden) ganz links abgesetzt (`margin-right: auto`).
- **Kopfzeilen & Toolbars:** Such-/Filterfelder links, Aktionsbuttons rechts; `+ Neu` klar als Primary hervorgehoben.

### 6.2 Formulare & Eingabefelder
- **Anordnung:**
  - Hauptbereich (`.kf`): 2-Spalten-Grid `grid-template-columns: 210px minmax(0, 1fr); gap: 8px 12px; align-items: center;`.
  - Schmaler Inspektor (`< 380px`): `grid-template-columns: 125px minmax(0, 1fr)` oder vertikal gestapelt (`label` über `input`).
- **Einheitliches Styling für `input`, `select`, `textarea`:**
  - `min-height: 32px` (kompakt im Inspektor `28px`), `padding: 5px 8px`, `border: 1px solid var(--wg-border-input)`, `border-radius: var(--wg-radius-sm)`, `background: #FFF`, `color: var(--wg-text)`, `font: inherit`.
  - Fokus: `border-color: var(--wg-brand); box-shadow: 0 0 0 2px rgba(28, 105, 212, 0.2); outline: none;`.
  - Fehlerzustand (`.is-invalid` / `aria-invalid="true"`): `border-color: var(--wg-danger); background: #FFF8F8;`.
  - Readonly/Disabled: `background: var(--wg-surface-muted); color: var(--wg-text-muted);`.
- **Labels & Einheiten:**
  - Jedes Eingabefeld hat ein explizites `<label>` (`for`/`id` oder umschließend) – niemals nur `placeholder` als Ersatz für ein Label!
  - Physikalische Einheiten gehören direkt ins Label oder als gut lesbares Suffix (z. B. `Wanddicke (cm)`, `Höhe (m)`).
  - Pflichtfelder mit klarem Indikator (`*` mit Legende) oder umgekehrt optionale Felder mit `(optional)` kennzeichnen.
- **Comboboxen, Chips & Checkboxen:**
  - Mehrwertige Filter und Tags nutzen einheitlich Chips mit `border-radius: var(--wg-radius-pill)` (Auswahl/Filter) oder `var(--wg-radius-sm)` (kompakte Referenzen), aktiv in `--wg-brand-tint-strong` + `--wg-brand`-Rahmen.
  - Checkboxen/Radios: `accent-color: var(--wg-brand);` und immer mit klickbarem `<label>` (erhöht die Zielgröße nach Fitts's Law).

### 6.3 Tabellen & Auswertungen
- **Container:** Tabellen stecken immer in einem horizontal scrollbaren Wrapper (`overflow-x: auto; max-width: 100%; border: 1px solid var(--wg-border); border-radius: var(--wg-radius-sm);`) – eine breite Tabelle darf niemals die gesamte Seite verbreitern.
- **Zellen:** `padding: 6px 10px` (kompakt: `4px 8px`), Trennlinie `1px solid var(--wg-border-subtle)`, linksbündig für Text, rechtsbündig (`.n`) mit `tabular-nums` für Zahlen.
- **Kopfzeile (`thead th`):** Hintergrund `--wg-surface-muted`, `font-weight: 600`, `border-bottom: 2px solid var(--wg-border)`, bei scrollbaren Tabellen `position: sticky; top: 0; z-index: var(--wg-z-sticky);`.
- **Interaktion:** Klickbare Zeilen zeigen `cursor: pointer`, Hover `--wg-brand-tint`, Auswahl `--wg-brand-tint-strong` mit `3px` linkem Akzentbalken `--wg-brand`.
- **Summenzeilen (`tr.sum`):** `font-weight: 600`, `border-top: 2px solid var(--wg-text)`, Hintergrund `--wg-surface-subtle`.
- **Leerzustand:** Wenn eine Tabelle oder Liste keine Einträge hat, erscheint keine leere Fläche, sondern ein ruhiger Hinweisblock (`.empty-state`: `--wg-surface-subtle`, gestrichelter Rahmen `--wg-border`, Text `--wg-text-muted`) inkl. nächstem Schritt (z. B. „Noch keine Einträge – über ‚+ Material‘ anlegen“).

### 6.4 Tabs (Zwei klar getrennte Varianten)
Um visuelle Inkonsistenz zu vermeiden, gibt es genau **zwei** Tab-Muster:

1. **Aktenreiter-Tabs (`.wb-tabs` / `.wb-tab`)** – für Inhalts-, Ansichts- und Objektlisten-Wechsel in hellen Workbenches (`/waende`, `/decken`, `/raeume`, `/mengen`):
   - Leiste auf `--wg-surface-muted` mit unterer Trennlinie `1px solid --wg-border`.
   - Aktiver Reiter: weißer Hintergrund, oben `3px solid var(--wg-brand)`, unten nahtlos in den Inhalt übergehend, `font-weight: 600`, Text `--wg-brand`.
   - Zähler im Reiter als dezente Pill (`.wb-cnt`).
2. **Dunkle Panel-Tabs (`.panel-tabs` / `.ptab`)** – ausschließlich für dunkle Seitenpanel-Köpfe neben 3D-Ansichten (`/haus3d` Detail / Fotos):
   - Hintergrund `--wg-chrome-bg`, unten `2px solid var(--wg-brand)`, aktiver Tab `--wg-brand` mit weißer Schrift.

*Regel:* Beide Varianten setzen `role="tablist"`, `role="tab"`, `aria-selected="true|false"` und unterstützen Pfeiltasten (`ArrowLeft`/`ArrowRight`) nach WAI-ARIA APG.

### 6.5 Karten, Toolbars & Splitter
- **Karten (`.card`):** Hintergrund `--wg-bg`, Rahmen `1px solid var(--wg-border)`, Radius `--wg-radius-md` (`6px`), Innenabstand `16px 20px`. Keine unnötigen Schatten auf statischen Karten – Schatten (`--wg-shadow-sm`) nur bei interaktivem Hover (z. B. Start-Kacheln) oder schwebenden Overlays.
- **Toolbars (`.toolbar`):** Flex-Zeile mit `gap: 8px 12px`, `flex-wrap: wrap`, `align-items: center`, `padding: 8px 12px`, Hintergrund `--wg-surface-subtle`, Rahmen `1px solid --wg-border`, Radius `--wg-radius-sm`.
- **Splitter (`col-resize` / `row-resize`):**
  - Immer `6px` breit bzw. hoch, Ruhefarbe `--wg-border-subtle`, Hover und aktiver Drag `--wg-brand`.
  - Tastatur-/Reset-freundlich und mit `localStorage`-Persistenz pro Seite (`weingaerten.<seite>.split`), geklemmt auf sinnvolle Min-/Max-Grenzen (z. B. `min 220px`, `max 55%`).

### 6.6 Feedback, Tooltips & Modale Dialoge
- **Inline-Meldungen (4 einheitliche Typen):**
  - Struktur: `padding: 8px 12px; border-radius: var(--wg-radius-sm); border: 1px solid ...; border-left: 4px solid ...;`
  - Typen: `.msg-ok` (Grün), `.msg-info` (Blau), `.msg-warn` (Amber), `.msg-bad` (Rot) – jeweils mit den geprüften Token-Tripeln (`-bg`, `-border`, `-text`) aus Abschnitt 3.1.
- **Toast-Benachrichtigungen (`#kattoast`):**
  - Position: `fixed; right: 20px; bottom: 20px; z-index: var(--wg-z-toast);`, Radius `--wg-radius-sm`, Schatten `--wg-shadow-md`.
  - Semantik: `role="status"` + `aria-live="polite"` (Fehler: `role="alert"`). Auto-Ausblendung nach `3,5 s` bei Erfolg; Fehlermeldungen bleiben stehen bis zur Korrektur oder bewussten Schließung.
- **Tooltips (`.tip`):**
  - Weißer Hintergrund, `1px solid var(--wg-brand)`, Radius `--wg-radius-sm`, Schatten `--wg-shadow-md`, `max-width: 320px`, `font-size: 13px`.
  - Hover-Tooltips sind `pointer-events: none`; per Klick fixierte Tooltips (`#tip.live`) erlauben anklickbare Sprunglinks (z. B. `Material`, `Wand bearbeiten`) und schließen per `Esc` oder Klick außerhalb.
- **Modale Dialoge (`<dialog>`):**
  - Immer natives HTML `<dialog>` mit `showModal()`, `border: 1px solid var(--wg-brand)`, Radius `--wg-radius-md`, Schatten `--wg-shadow-lg`, `::backdrop { background: var(--wg-backdrop); }`.
  - Feste 3-teilige Struktur: **Header** (`--wg-surface-subtle`, Titel `h2` + Schließen-Button `×`), **Body** (scrollbar, `padding: 16px`), **Footer** (`--wg-surface-subtle`, Abbrechen links, Primäraktion rechts).
  - **Destruktive Hochrisiko-Aktionen** (z. B. Löschen einer Haus-Instanz): 2-Stufen-Schutz mit Kontext-Zusammenfassung, Bestätigungseingabe und Sicherheits-Countdown (wie unter `/homes`).

---

## 7. Ergonomie, Interaktion & Barrierefreiheit

### 7.1 Umsetzung der 7 Prinzipien nach DIN EN ISO 9241-110

| Prinzip | Konkrete verbindliche Regel in Weingärten |
|---|---|
| **1. Aufgabenangemessenheit** | Keine dekorativen Elemente ohne Informationswert. Editoren maximieren die Zeichen-/3D-Fläche; unwichtige Metadaten wandern in den Inspektor oder ausklappbare `<details>`-Abschnitte. |
| **2. Selbstbeschreibungsfähigkeit** | Klare Seitentitel (`<Seite> – <Instanz> – Digital Twin 4 Private Homes`), aktive Instanz permanent im Header sichtbar, Breadcrumbs in Doku, Einheiten an jedem Zahlenfeld, aussagekräftige Tooltips in 2D/3D. |
| **3. Erwartungskonformität** | Identische Bedienung auf allen Seiten: Primärbutton immer rechts, `Esc` schließt immer Overlays/Modale, aktive Listeneinträge haben immer den linken `3px`-BMW-Blue-Balken, Splitter verhalten sich überall identisch. |
| **4. Lernförderlichkeit** | Nur 6 feste Seiten-Archetypen; leere Zustände erklären den ersten Schritt; konsistente Fachbegriffe zwischen UI, `/handbuch` und `weingaerten-doku.md`. |
| **5. Steuerbarkeit** | Jede Ansicht lässt sich ohne Datenverlust abbrechen oder zurücksetzen (`Ansicht zurücksetzen` / `Pos1` in 3D, ausklappbare Sidebar, verschiebbare Splitter, Zoom-Controls). |
| **6. Fehlertoleranz** | Der Core prüft Änderungen atomar an einer Kopie und verweigert fehlerhafte Speicherungen ohne Dateischaden; die UI zeigt präzise Fehlerursachen (`where` + Meldung), behält Eingaben im Formular bei und sichert Löschungen gegen Verklicken ab. |
| **7. Individualisierbarkeit** | Persönliche Arbeitszustände (Sidebar-Zustand, Splitter-Breiten, 3D-Ansichtshöhe, Standard-Kameraperspektive, Geschoss-Filter, Thumbnail-Größe) werden automatisch im `localStorage` (`weingaerten.*`) gemerkt. |

### 7.2 Tastaturbedienung & Fokusmanagement
- **Vollständige Tastaturerreichbarkeit:** Jede Funktion (außer freies 3D-Ziehen, für das jedoch Presets/Reset per Tastatur existieren) muss per `Tab` / `Shift+Tab`, `Enter` und `Space` bedienbar sein.
- **Sichtbarer Fokus:** Globale Basisregel in `style.css`:
  ```css
  :is(a, button, input, select, textarea, summary, [tabindex]):focus-visible {
    outline: 2px solid var(--wg-brand);
    outline-offset: 2px;
  }
  ```
  `outline: none` ohne gleichwertigen `:focus-visible`-Ersatz ist **strikt verboten**.
- **Standard-Shortcuts:**
  - `Esc`: Schließt offene Modale (`<dialog>`), Dropdowns/Comboboxen, Lightbox oder fixierte Tooltips.
  - `ArrowUp` / `ArrowDown` / `Enter`: Navigation in Kataloglisten und Combobox-Dropdowns.
  - `ArrowLeft` / `ArrowRight`: Wechsel zwischen Tabs (`role="tab"`) sowie Vor/Zurück in der Foto-Lightbox.
  - `Pos1` / `R` (auf `/haus3d`): Kamera auf Standardansicht zurücksetzen.

### 7.3 Reaktionszeiten & Systemstatus (Doherty-Schwelle)
- **`< 100 ms` (sofort):** Visuelle Rückmeldung bei Hover, Klick, Auswahl und lokalen Filtern.
- **`100–400 ms`:** Übergänge kurz halten (`120–150 ms`). Keine trägen Animationen.
- **`> 300 ms` (z. B. Speichern, IFC-Export/-Prüfung, Foto-Upload):** Aktionsbutton deaktivieren + Statusanzeige (`.msg-info` / Busy-Banner), damit der Nutzer erkennt, dass das System arbeitet.
- **Bewegungsreduktion:** Verbindliche Medienabfrage am Ende von `style.css`:
  ```css
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      transition-duration: 0.01ms !important;
      scroll-behavior: auto !important;
    }
  }
  ```

### 7.4 Mikrocopy & Sprachkonventionen
- **Sprache:** Einheitliches, präzises Deutsch in der Oberfläche (technische Schlüssel/IDs im Core bleiben Englisch).
- **Button-Beschriftungen:** Immer konkrete Verb- oder Objekt-Verb-Form (`Speichern`, `+ Material`, `Öffnung löschen`, `IFC prüfen`) statt unspezifischer Labels (`OK`, `Ja`, `Absenden`).
- **Fehlermeldungen:** Immer **Was ist passiert?** + **Warum / wie beheben?** (z. B. `Öffnung ragt über die Wand (max. Versatz 8,40 m)` statt `Ungültige Eingabe`).
- **Bestätigungsfragen:** Benennen das konkrete Objekt (`Material „Hohlraumziegel“ löschen?`).

---

## 8. Regeln für die Generierung aus `core.md` & `web.md`

Dieser Abschnitt definiert den verbindlichen Vertrag für KI-Agenten und Entwickler, wenn `code\weingaerten_web\` aus den Spezifikationen erzeugt oder erweitert wird.

### 8.1 Verbindliche Generierungsregeln („Aus einem Guss“)
1. **Token-First-Pflicht:** `static\style.css` beginnt zwingend mit dem `:root`-Block aus Abschnitt 3.1. Jede Komponente referenziert `var(--wg-...)`. Hartcodierte UI-Hex-Werte außerhalb von `:root` und fachlichen Domänenfarben (3D/SVG/TGA) sind nicht erlaubt.
2. **Einheitlicher Aufbau von `static\style.css`:**
   1. `:root` Design-Tokens
   2. Reset, Basis-Typografie, globales `:focus-visible`, `prefers-reduced-motion`
   3. Globaler Rahmen (Header, Instanz-Badge, Sidebar, Embed-Modus, Fehler-Banner)
   4. Gemeinsame UI-Komponenten (Buttons, Formulare `.kf`, Tabellen, Tabs, Karten, Toolbars, Splitter, Feedback `.msg-*`, Toast, Tooltip, Dialoge)
   5. Seiten-spezifische Erweiterungen (mit kurzem, klarem Präfix – ausschließlich für fachliche Layout-Details, niemals als paralleles Designsystem).
3. **Keine parallelen Graupaletten oder Radien-Systeme:** Keine fremden Tailwind-Slate-Töne (`#e2e8f0`, `#cbd5e1`, `#64748b`, `#0f172a`, `#2563eb`, `#dc2626`) neben der Weingärten-Palette einführen. Radien ausschließlich aus `--wg-radius-{none,sm,md,pill}`.
4. **Archetyp-Zuordnung:** Jede neue Seite deklariert im Entwurf einen der 6 Archetypen (A1–A6) und übernimmt dessen bestehende CSS-Klassen und Splitter-Konventionen.
5. **Kompatibilität mit bestehenden Tests:** Bestehende DOM-IDs und Klassen, die in `weingaerten-web.md` (Step 5) und `scripts\check_web.py` geprüft werden (z. B. `#navtoggle`, `#tip`, `#katgrid`, `#kattoast`, `.btn`, `.btn2`, `.banner`, `.kf`), bleiben stets erhalten.

### 8.2 Abnahme-Checkliste (nach jeder Generierung / UI-Änderung)
- [ ] **Tokens:** Alle UI-Farben, Radien und Abstände nutzen `--wg-*`-Custom-Properties.
- [ ] **Kontrast:** Kein Fließtext oder Hilfetext unter 4,5:1 (insbesondere kein `#888`/`#999` auf Weiß); Eingabefelder ≥ 3:1 Rahmenkontrast.
- [ ] **Fokus & Tastatur:** Alle interaktiven Elemente sind per `Tab` erreichbar und zeigen einen klaren `:focus-visible`-Ring; `Esc` schließt Modale/Dropdowns.
- [ ] **Buttons:** Höchstens ein `.btn` (Primary) pro Kontext/Dialog; konsistente Reihenfolge (Abbrechen links, Primäraktion rechts).
- [ ] **Archetyp & Embed:** Seite passt in einen der 6 Archetypen, funktioniert bei `< 900px` und im `?embed=1`-Modus.
- [ ] **Tabellen & Zahlen:** Alle Zahlen rechtsbündig (`.n`) mit `tabular-nums`, deutschem Dezimalkomma und geschütztem Leerzeichen vor Einheiten; breite Tabellen scrollen im Container.
- [ ] **Status & Fehler:** Fehler/Erfolge kombinieren Farbe + Text/Symbol + `aria-live` bzw. `role="alert"`; Leerzustände sind freundlich und hilfreich formuliert.
- [ ] **Lokal-only:** Keine externen Fonts, Skripte oder Stylesheets.

### 8.3 Bekannte Bestands-Abweichungen (Migrations-Backlog für `static\style.css`)
Im historisch gewachsenen `code\weingaerten_web\static\style.css` bestehen derzeit folgende Abweichungen von diesem Styleguide, die bei der nächsten Neugenerierung oder einer gezielten CSS-Konsolidierung behoben werden sollten:

| Bereich im Bestand (`style.css`) | Aktuelle Abweichung | Zielzustand nach Styleguide |
|---|---|---|
| Global (`style.css` gesamt) | Keine `:root`-Design-Tokens; ~500 Zeilen mit hartcodierten Hex-Werten; fehlende globale `:focus-visible`- & `prefers-reduced-motion`-Regeln. | `:root`-Token-Block einführen; alle Komponenten auf `var(--wg-...)` umstellen; globale Fokus- & Motion-Regeln ergänzen. |
| Decken & Fundament (`.dk-*`, `.fd-*`) | Eigenes Tailwind-Slate-Farbsystem (`#e2e8f0`, `#cbd5e1`, `#64748b`, `#0f172a`, `#dc2626`, `#16a34a`, `#2563eb`). | Auf einheitliche `--wg-*`-Neutral- und Status-Tokens umstellen. |
| Smart Home (`.sh-*`) | Eigene Radien (`8px`/`20px`), abweichende Fokusfarbe (`#2563EB`) und Status-Grüntöne (`#1B6B33`, `#22A06B`). | Auf `--wg-radius-sm/md/pill`, `--wg-brand` und `--wg-ok*` vereinheitlichen. |
| Basis-Buttons & Katalog (`.btn`, `.btn2`, `.card`, `.foto-*`) | Mischung aus `0px` (Katalog/Buttons), `2px` (Fotos), `4px` (Decken) und `6px` (Start/SmartHome). | Einheitlich `--wg-radius-sm` (`4px`) für Controls/Buttons/Badges und `--wg-radius-md` (`6px`) für Karten/Modale. |
| Hilfstexte (`.note`, `.katcombo-cnt`, `.fdlg-empty`) | Verwenden `#888` auf Weiß (Kontrast 3,54:1 – unter WCAG 2.2 AA). | Auf `--wg-text-muted` (`#595F66`, 6,45:1) umstellen. |
| Z-Index-Werte | Uneinheitliche Werte (`10`, `15`, `20`, `50`, `60`, teils Überschneidung Sticky-Header vs. Tooltip). | Feste Z-Index-Leiter `--wg-z-{sticky,dropdown,tooltip,toast,overlay,modal}` nutzen. |
