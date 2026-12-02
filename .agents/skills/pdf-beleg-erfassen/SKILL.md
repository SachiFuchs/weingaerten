---
name: pdf-beleg-erfassen
description: >-
  Erfasst neue Belege (Rechnungen, Angebote, Auftragsbestätigungen, Gutschriften, Pläne) aus PDF-Dokumenten oder Bildern, legt die JSON-Datei unter catalog/documents/ an, verknüpft oder erstellt zugehörige Materialien/Bauteile sowie Hersteller und Lieferanten unter catalog/companies/ und prüft das Modell über die Core-Validierung. Aktivieren, wenn der Nutzer eine Rechnung oder ein Dokument im Katalog erfassen oder ablegen möchte.
---

# PDF-Belege im Katalog erfassen (`catalog/documents`)

Dieser Skill beschreibt den Standard-Workflow, um einen neuen Beleg (PDF/Bild) in das Weingärten-Datenmodell aufzunehmen.

## 1. Belegdaten analysieren

Aus dem PDF/Scan folgende Angaben extrahieren:
- **Belegtyp (`doc_type`)**:
  - `"invoice"` (Rechnung)
  - `"quote"` (Angebot)
  - `"order_confirmation"` (Auftragsbestätigung / Bestellbestätigung)
  - `"credit_note"` (Gutschrift)
  - `"plan"` (Hydraulikplan / Bauplan)
- **Belegnummer (`number`)**, **Datum (`date` im Format `YYYY-MM-DD`)**, **Kundennummer (`customer_number`)**.
- **Lieferant (`supplier`)** und ggf. **Hersteller (`manufacturer`)** der Artikel.
- **Kategorie (`category`)**: Eine der etablierten Kategorien verwenden:
  - `anschluss-elektrik-strom`
  - `dachdecker-aussenwaende`
  - `garten-baustoffe`
  - `heizung-kamin`
  - `innenausbau`
  - `tueren-fenster-rollladen`
  - `wasser-abwasser`
- **Objekt (`object`)**: Standardmäßig `"weingaerten-8"`.
- **Positionen (`items`)**: Position, Artikelnummer + Bezeichnung, Menge (`quantity`), normierte Einheit (`unit`: `"Stk"`, `"m"`, `"m²"`, `"m³"`, `"Sack"`, `"Paket"`, `"Std"`, `"psch"`, `"t"`; abweichende Originaleinheit in `unit_raw`), Einzelpreis (`unit_price`) und Gesamtpreis (`total_price`).
- **Preise & Summen**:
  - Prüfen, ob Positionspreise netto (`"prices_are_net": true`) oder brutto (`"prices_are_net": false`, `"items_gross": true`) ausgewiesen sind.
  - `subtotal_net`, `discount_net`, `shipping_net`, ggf. `deductions_net` (für Abschläge/Abzüge ohne eigenes Feld), `total_net`, `vat_rate`, `vat_amount`, `total_gross`, `currency` (`"EUR"`).

## 2. Lieferant und Hersteller anlegen oder ergänzen (`catalog/companies/<id>.json`)

Schema: `catalog/schema/company.schema.json`

1. Prüfen, ob die Firma bereits unter `catalog/companies/` existiert.
2. Falls nicht vorhanden, neue JSON-Datei `catalog/companies/<slug>.json` anlegen:
   ```json
   {
     "id": "<slug>",
     "name": "<Offizieller Firmenname>",
     "roles": ["supplier"],
     "description": "<Kurzbeschreibung>",
     "address": "<Straße, PLZ Ort, Land>",
     "web": "<URL>"
   }
   ```
3. **Rollen beachten** (`DocumentValidator` & `ProductValidator`):
   - Der Rechnungssteller (`document.supplier` und `offer.supplier`) **muss** die Rolle `"supplier"` in `roles` besitzen.
   - Ein Hersteller (`product.manufacturer`) **muss** die Rolle `"manufacturer"` in `roles` besitzen. Ist der Lieferant zugleich Hersteller, erhält er `["manufacturer", "supplier"]`.

## 3. Materialien / Katalogelemente anlegen oder aktualisieren (`catalog/materials/<id>.json`)

Schema: `catalog/schema/material.schema.json`

Für gekaufte Baustoffe/Artikel (keine reinen Arbeitsstunden, Versandkosten oder Pauschalen):
1. Prüfen, ob das Material unter `catalog/materials/` (oder als `component:` / `tga-component:`) bereits existiert.
2. Falls es noch nicht existiert, unter `catalog/materials/<id>.json` anlegen:
   - `category`: Passende Materialkategorie wählen (`"Baustoffe"`, `"Belag"`, `"Beton"`, `"Dachdeckung"`, `"Dämmung"`, `"Entwässerung"`, `"Estrich"`, `"Farbe"`, `"Fliesen"`, `"Glas"`, `"Heizung"`, `"Holz"`, `"Kunststoff"`, `"Mauerwerk"`, `"Metall"`, `"Platten"`, `"Putz"`, `"Schüttgut"`, `"Trinkwasser"`).
   - `appearance`: Standard-Darstellung zur Kategorie setzen:
     - `Dämmung`: `{"color": "#C9B48A", "roughness": 0.9, "hatch": "insulation"}`
     - `Platten`: `{"color": "#E6E2D8", "roughness": 0.8, "hatch": "none"}`
     - `Putz`: `{"color": "#C8B79E", "roughness": 0.9, "hatch": "plaster"}`
     - `Baustoffe`: `{"color": "#B8B4AC", "roughness": 0.9, "hatch": "plaster"}`
     - `Belag`: `{"color": "#9A7650", "roughness": 0.6, "hatch": "wood"}`
     - `Holz`: `{"color": "#D8B991", "roughness": 0.7, "hatch": "wood"}`
     - `Fliesen`: `{"color": "#B5654A", "roughness": 0.3, "hatch": "none"}`
     - `Trinkwasser`: `{"color": "#1F1F1F", "roughness": 0.5, "hatch": "none"}`
     - `Schüttgut`: `{"color": "#A8A39A", "roughness": 1.0, "hatch": "concrete"}`
     - `Heizung`: `{"color": "#B87333", "roughness": 0.4, "hatch": "none"}`
     - `Kunststoff`: `{"color": "#D98C2B", "roughness": 0.5, "hatch": "none"}`
     - `Metall`: `{"color": "#5C4033", "roughness": 0.4, "hatch": "none"}`
   - `product`: `manufacturer` (falls bekannt, als `"company:<id>"`), `model`, `article_no` (falls angegeben) und `offers`-Eintrag mit Verweis auf das Dokument (`"document": "document:<doc_id>"`, `"price_basis": "net"` bzw. `"gross"` passend zu den Positionspreisen).
3. Falls das Material bereits existiert, in `product.offers` das neue Angebot aus dem Beleg ergänzen.

## 4. Beleg unter `catalog/documents/<id>.json` ablegen

Schema: `catalog/schema/document.schema.json`

- **Dateiname & `id`**: `<YYYY-MM-DD>-<lieferant-kurz>-<belegnr-slug>-<kurzthema>` (nur Kleinbuchstaben `a-z0-9` und Bindestriche).
- **`name`**: `"<Lieferant Kurzname> <Belegnummer> – <Kurzthema>"`
- **Summenregeln (`DocumentValidator`)**:
  - Die Summe aller `items[].total_price` (bei `items_gross: true` geteilt durch `1 + vat_rate/100`) muss `subtotal_net` entsprechen (Toleranz ±0,05 €).
  - Sind Versandkosten nicht als eigene Position in `items` enthalten, sondern separat ausgewiesen, gehören sie in `shipping_net` (sodass `subtotal_net - discount_net + shipping_net - deductions_net == total_net`). Sind Versandkosten bereits als Position in `items` enthalten, ist `shipping_net: 0.0`.
  - `total_net + vat_amount == total_gross`.
- Jede Materialposition erhält `"ref": "material:<material-id>"` (bzw. `component:` / `tga-component:`).

## 5. Validierung ausführen

Nach dem Anlegen aller Dateien immer die Core-Validierung prüfen:
```powershell
python -c "import json, os, sys; sys.path.insert(0, 'code'); os.environ['WEINGAERTEN_HOME'] = os.path.join(os.getcwd(), 'homes', 'original'); import weingaerten_core as c; v = json.loads(c.handle(json.dumps({'command': 'VALIDATE'}))); print('OK:', v['ok'], 'Errors:', v['errors'], 'Sum warnings:', [w for w in v['warnings'] if 'Belegsumme' in w['message']])"
```
Es dürfen keine Schema-/Referenzfehler (`errors`) und keine `Belegsumme weicht ab`-Warnungen auftreten.

## Freie Eigenschaften (Wissensschicht)
Technische Werte aus Belegen oder Datenblättern (z. B. λ, Rohdichte, Nennweite) als
`properties.<key> = {value, unit, source: "document:<beleg-id>", raw}` am Material/Bauteil ablegen.
Nur Schlüssel aus `catalog/reference/property-keys.json` verwenden (Wert in deren SI-Einheit); fehlt ein
Schlüssel, zuerst dort mit Alias eintragen statt eine Variante zu erfinden. Die Core-Validierung prüft
Schlüssel, Typ und Einheit.
