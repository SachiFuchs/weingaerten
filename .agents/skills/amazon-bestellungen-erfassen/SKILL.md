---
name: amazon-bestellungen-erfassen
description: >-
  Liest Amazon.de-Bestellungen (einzeln oder für mehrere Jahre, z. B. die letzten 5 Jahre)
  über den internen Browser ein, filtert relevante Bestellungen für das Projekt Weingärten
  (Elektro/Elektronik, Farben, Werkzeuge, Baumarkt, Garten, Gewerbe/Industrie; ohne Blumen,
  Filme, Bücher, Gesundheit) und legt Materialien inkl. Bruttopreisen und Produktbildern sowie
  Belege über scripts/import_amazon_orders.py an. Aktivieren, wenn der Nutzer Amazon-Bestellungen
  abrufen, filtern oder in den Katalog übernehmen möchte.
---

# Amazon-Bestellungen im Katalog erfassen

Dieser Skill beschreibt den Standard-Workflow zum Einlesen von Amazon.de-Bestellungen über den
internen Browser und zur Übernahme relevanter Positionen in `catalog/materials/`, `catalog/photos/`
und `catalog/documents/`.

## 1. Voraussetzungen, High Water Mark & Zeitraum abfragen

1. **Anmeldung prüfen:** Der Nutzer muss im **internen Browser** bereits bei `amazon.de` angemeldet sein.
   Erscheint eine Anmeldeseite, 2FA oder ein CAPTCHA, **sofort stoppen** und den Nutzer bitten, sich
   direkt im Browser anzumelden (niemals Login oder CAPTCHA umgehen).
2. **High Water Mark (Default) & Zeitfilter prüfen:**
   Vor dem Browser-Scan die aktuelle High Water Mark (neueste bereits unter `catalog/documents/`
   importierte Amazon-Bestellung) abfragen:
   ```powershell
   python scripts/import_amazon_orders.py --show-hwm
   ```
   Unterstützte Scope-Argumente der CLI:
   - **Default (`--since-last`)**: ab der High Water Mark (`date >= high_water_mark_date`; bereits
     importierte Bestellnummern werden automatisch als Duplikat übersprungen)
   - `--since-year <YYYY>`: alle Bestellungen ab Jahr `<YYYY>` (z. B. letzte 5 Jahre)
   - `--year <YYYY>`: genau ein einzelnes Jahr
   - `--date <YYYY-MM-DD|TT.MM.JJJJ>`: genau ein Datum
   - `--all`: ohne Zeitgrenze
3. **Zeitraum abfragen:** Vor einem größeren Lauf kurz mit dem Nutzer klären, ob ab der
   High Water Mark (Standard) oder für einen expliziten Zeitraum (`--since-year`, `--year`, `--date`)
   eingelesen werden soll.

## 2. Bestellungen je Jahr auslesen & paginieren

1. Bestehende `browser`-Subagent-Session über `send_message` wiederverwenden (sonst neu mit `Model: "flash"` starten).
2. Für jedes Zieljahr aus `target_years` (absteigend) öffnen:
   `https://www.amazon.de/your-orders/orders?timeFilter=year-<year>`
3. Auf jeder Seite alle Bestellkarten (`.order-card.js-order-card`) auslesen:
   - `date`: 1. `.order-header__header-list-item` -> `.a-row span.a-size-base.a-color-secondary.aok-break-word`
   - `total`: 2. `.order-header__header-list-item` -> `.a-row span.a-size-base.a-color-secondary.aok-break-word`
   - `order_number`: `.yohtmlc-order-id span[dir="ltr"]`
   - `details_url`: Href von `"Bestelldetails anzeigen"` (`.yohtmlc-order-level-connections a`)
   - `items`: je `.item-box`:
     - `name` + `url` (mit `/dp/<ASIN>`) aus `.yohtmlc-product-title a.a-link-normal`
     - `image_url` aus `.item-box .product-image img` (`src`)
     - `quantity` aus `.item-box .product-image .product-image__qty` (Fallback `1`)
4. **Paginierung (`ul.a-pagination > li`) & Frühstopp:**
   - Sichtbare Elemente (`←Zurück`, `1`, `2`, …, `Weiter→`) prüfen.
   - Sobald die älteste Bestellung auf der aktuellen Seite älter als die Untergrenze des aktiven
     Scopes (`high_water_mark_date`, `--since-year`, `--year` oder `--date`) ist, **nicht weiter
     blättern**.
   - Andernfalls, falls `li.a-last > a` (`Weiter→`) vorhanden ist, anklicken (0-indizierter URL-Parameter
     `page=<n-1>`), auf aktualisierte `li.a-selected` warten und weiter auslesen.

## 3. Weingärten-Relevanzfilter & Chat-Übersicht

Die extrahierten Bestellungen vorab mit `AmazonRelevanceFilter` (oder `--list --relevant-only`) prüfen:
- **Relevant für `weingaerten-8`:**
  - Elektro/Elektronik (Haus/Bau: Hohlwanddosen, Lampen, Kabel, Schalter, Messgeräte sowie **Computer, TV, Monitor, Audio & Peripherie**)
  - Farben, Lacke, Folien, Kleber, Putze
  - Werkzeuge & Befestigung
  - Amazon-Pfade / Kategorien: `"Baumarkt"`, `"Garten"`, `"Gewerbe, Industrie & Wissenschaft"`
- **Ausschließen:** Blumen (`Blumenpresse`, etc.), Filme (`Prime Video`, `DVD`/`Blu-ray`), Bücher
  (`Kindle+`, `D01-...`, Taschenbuch), Gesundheit (Apotheke, Drogerie, Kosmetik, Arznei) sowie rein private Konsumartikel.
- **Im Chat auflisten:** Relevante Bestellungen (Datum, Betrag, Bestellnummer, Positionen, Filtergrund)
  und verworfene Bestellungen kurz getrennt darstellen, damit der Nutzer die Auswahl freigeben kann.

## 4. Bestelldetails & Produktbilder/Kategorie nachladen

- **Mehrpositions-Bestellungen / Versand / Rabatte:** Bei allen ausgewählten Bestellungen mit mehr als
  einer Position automatisch die `details_url` (`orderID=<bestellnummer>`) im Browser öffnen und
  Einzelpreise (`unit_price_gross`, `total_price_gross`), `shipping_gross` und `discount_gross` ergänzen.
- **Produktbilder & Pfad:** Das Skript lädt `image_urls` automatisch in voller Auflösung (`._SL1000_.`)
  nach `catalog/photos/<material-id>/<asin>_1.jpg` herunter und verknüpft sie in `material.photos`.
  Bei unklarer Kategorie oder fehlendem `category_path` die Produktseite (`/dp/<ASIN>`) öffnen, um
  `category_path` (z. B. `Baumarkt > ...`), Hersteller (`manufacturer`) und ggf. weitere Galerie-Bilder auszulesen.

## 5. Import über `scripts/import_amazon_orders.py` & Validierung

1. **Auflisten / Filtern prüfen:**
   ```powershell
   python scripts/import_amazon_orders.py --input <orders.json> --list --relevant-only
   ```
2. **Dry-Run prüfen:**
   ```powershell
   python scripts/import_amazon_orders.py --input <orders.json> --relevant-only --dry-run
   ```
3. **Schreiben & Core-Validierung ausführen:**
   ```powershell
   python scripts/import_amazon_orders.py --input <orders.json> --relevant-only --write --validate
   ```
   Alternativ einzelne freigegebene Bestellnummern gezielt über `--order <bestellnr>` übergeben.
   `validate` darf keine `errors` und keine `Belegsumme weicht ab`-Warnungen melden.
