---
name: shop-bestellungen-erfassen
description: >-
  Liest Einkäufe und Bestellungen aus OBI (Online & heyOBI Markt), HORNBACH, VEVOR und
  AgriEuro (Euro Agri) über den internen Browser ein, prüft zuerst bereits importierte
  Belege in homes/original/catalog/documents/ und legt fehlende Materialien, Produktbilder
  und Dokumente über die Import-Skripte in scripts/ an. Aktivieren, wenn der Nutzer
  Einkäufe aus OBI, Hornbach, Vevor oder AgriEuro/Euro Agri abrufen oder importieren möchte.
---

# Shop-Bestellungen im Katalog erfassen (OBI, Hornbach, VEVOR, AgriEuro)

Für **Amazon.de** weiterhin den spezialisierten Skill `amazon-bestellungen-erfassen` mit
`scripts/import_amazon_orders.py` verwenden.

## 1. Vorhandene Einkäufe & High Water Mark zuerst prüfen

Vor jedem Browser-Aufruf den aktuellen Stand im Katalog (`homes/original/catalog/documents/`)
abfragen, damit keine bereits importierten Bestellungen doppelt erfasst werden:

```powershell
python scripts/import_obi_orders.py --show-hwm
python scripts/import_hornbach_orders.py --show-hwm
python scripts/import_vevor_orders.py --show-hwm
python scripts/import_agrieuro_orders.py --show-hwm
```

Alle bereits importierten Belege eines Shops lassen sich mit `--list-existing` ausgeben:

```powershell
python scripts/import_vevor_orders.py --list-existing
```

## 2. Portal-URLs & Login im internen Browser

| Shop | Skript | Portal-URLs |
| --- | --- | --- |
| **OBI** | `scripts/import_obi_orders.py` | Online: `https://www.obi.de/customer-account/orders`<br>Markt (heyOBI): `https://www.obi.de/heyobi/customer-center/orders/store#/` |
| **HORNBACH** | `scripts/import_hornbach_orders.py` | `https://www.hornbach.de/customer/` |
| **VEVOR** | `scripts/import_vevor_orders.py` | `https://www.vevor.de/user/myorder?index=0` |
| **AgriEuro** | `scripts/import_agrieuro_orders.py` | `https://www.agrieuro.de/account/my_orders` |
| **Amazon** | `scripts/import_amazon_orders.py` | `https://www.amazon.de/your-orders/orders` |

1. Portal im `browser`-Subagent (`Model: "flash"`) öffnen.
2. Erscheint eine **Login-Seite, 2FA oder ein CAPTCHA**, **sofort stoppen** und den Nutzer
   bitten, sich direkt im internen Browser anzumelden. Danach denselben Subagent per
   `send_message` fortsetzen.

## 3. Bestellungen extrahieren & importieren

1. Nur Bestellungen ab der High Water Mark (bzw. mit neuer `order_number`) auslesen.
   Bei OBI sowohl Online-Bestellungen (`channel: "online"`) als auch heyOBI-Markt-Einkäufe
   (`channel: "store"`) erfassen.
2. Bei Mehrpositions-Bestellungen die Detailseite / den digitalen Bon öffnen, um Einzelpreise,
   Versandkosten und Rabatte zu übernehmen.
3. Als JSON-Array speichern (`order_number`, `date`/`date_iso`, `total_gross`, `channel`,
   `items` mit `name`, `quantity`, `unit_price_gross`, `total_price_gross`, `article_number`,
   `url`, `image_urls`).
4. Prüfen, Dry-Run und Schreiben mit Validierung:
   ```powershell
   python scripts/import_<shop>_orders.py --input <orders.json> --list
   python scripts/import_<shop>_orders.py --input <orders.json> --dry-run
   python scripts/import_<shop>_orders.py --input <orders.json> --write --validate
   ```
