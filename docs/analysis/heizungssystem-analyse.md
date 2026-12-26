# Heizungssystem-Analyse Weingärten 8 – Soll/Ist-Abgleich & Gesamtplan

> **Stand:** 2026-12-26 (aktualisiert nach TGA-Bereinigung Δ1, Δ3–Δ6, Δ8) · **Objekt:** Weingärten 8, Göppingen  
> **Datenbasis:** DigitalTwin TGA-Modell ([homes/original](file:///d:/develop/weingaerten/homes/original)) inkl. `weingaerten_core`-Validierung (**`0` TGA-Fehler, `0` Heizungs-Warnungen**) · Weishaupt Hydraulikplan ([2025-05-26-weishaupt-hydraulikplan-waermepumpe.json](file:///d:/develop/weingaerten/homes/original/catalog/documents/2025-05-26-weishaupt-hydraulikplan-waermepumpe.json) & PDF [2025-05-26 Hydraulikplan CCE26052025_0003.pdf](file:///d:/develop/weingaerten/homes/original/imported_documents/2025-05-26%20Hydraulikplan%20CCE26052025_0003.pdf)) · Angebote/Rechnungen Böhringer ([25-0023](file:///d:/develop/weingaerten/homes/original/catalog/documents/2025-04-14-boehringer-25-0023-angebot-waermepumpe.json), [26-0015](file:///d:/develop/weingaerten/homes/original/catalog/documents/2026-03-20-boehringer-26-0015-wandheizung-dg.json), [26-0150](file:///d:/develop/weingaerten/homes/original/catalog/documents/2026-04-07-boehringer-26-0150-1-abschlag-fbh.json)) · Naturbo ([Verlegeskizze S03806](file:///d:/develop/weingaerten/homes/original/catalog/documents/2026-05-08-naturbo-s03806-verlegeskizze-wandheizung-dg.json), [Rechnung 13202600675](file:///d:/develop/weingaerten/homes/original/catalog/documents/2026-06-16-naturbo-13202600675-lehmplatten-wandhzg.json), [Datenblatt Klima-Dämmplatte](file:///d:/develop/weingaerten/homes/original/catalog/documents/2026-02-20-naturbo-datenblatt-klima-daemmplatte.json)) · Weishaupt Betriebsanleitung ([83327901](file:///d:/develop/weingaerten/homes/original/catalog/documents/2023-09-01-weishaupt-83327901-anleitung-wsb-6-10-a-rme-i.json)) · Bau-Fotos ([HKV EG](file:///d:/develop/weingaerten/homes/original/house/photos/20261124_122804.jpg), [HKV DG](file:///d:/develop/weingaerten/homes/original/house/photos/20261225_hkv_dg_angeschlossen.jpg), [HOTMOBIL Keller](file:///d:/develop/weingaerten/homes/original/house/photos/20251105_184518.jpg)).

---

## 0. Kurzfassung & Status nach Bereinigung (26.12.2026)

| Prüffrage | DigitalTwin TGA-Modell (`homes/original` – **bereinigt**) | Realer Bauzustand (Fotos & Belege) |
|---|---|---|
| **1. Identisch zum Weishaupt Hydraulikplan (`15 00 0 4 01 03 0 0 0`)?** | **JA (vollständig bereinigt · `0` Fehler · `0` Heizungs-Warnungen):** `Δ1` (KM 1/4"), `Δ4` (Vorlauffühler `B6.2`), `Δ5` (alle Fühler/Wächter/Pumpen/Mischer/LIYCY/230 V außen + `WP-EM HK` Verbindungsdaten), `Δ6` (Schlauchhahn-T-Abzweig + Aqua-Gruppe + VE-T-Abzweig) und `Δ8` (DG RL-Medium & explizite `connections`) sind **korrigiert**. **`Δ3` (`wp-waechter-f51`) ist im TGA-Modell ROT als Nachrüst-Komponente angelegt & verdrahtet.** `Δ2` (gespiegelte Balken-Anordnung) bleibt als ok, `Δ7` (16 mm DG-Steigleitung) unverändert. | Wärmepumpe + Keller-Hydraulik (`wp-*`) sind **noch nicht physisch installiert** (`planned: true`). **Wichtig für Bauausführung:** Zweiten Temperaturwächter **`F51`** (HK 1 DG) bei Fa. Böhringer **nachbestellen**! |
| **2. Sind die 2 Heizkreisverteiler (EG & DG) angeschlossen?** | **JA (alle Hydraulik-Ports explizit & 0,0 mm `connected`, 230 V `pwr` bewusst `open_ok`):** `hk-eg-hkv` an `wp-hk2-eg-vl/rl` (HK 2 gemischt); `wh-dg-hkv` explizit an `wh-dg-wp-vl/rl` → `wp-uebergang-hk1-vl/rl` → `wp-hk1-dg-vl/rl` (HK 1 ungemischt). | **NEIN (Primärseite noch offen):** Beide Verteiler sind montiert, Primär-Kugelhähne sind noch nicht an die WP angeschlossen (EG: abgeklebt mit Frostschutzheizkabel; DG: Abdrückmanometer ~2,2 bar). |
| **3. Sind die Heizkreise an die Verteiler angeschlossen?** | **JA (vollständig & explizit):** **EG:** alle 7 Kreise (`ground.hk1`–`hk7`) an `hk-eg-hkv.hk1vl..hk7rl` (0,0 mm, `connected`); **DG:** alle 4 Kreise (32 Naturbo-Platten, 91 `wh-dg-*`-Teile) als 4 geschlossene Reihenschaltungen (`closed_loop = True`, 0,0 mm, **alle mit expliziten `connections` & korrektem `heating_return`-Medium**). | **JA (vollständig montiert):** **EG:** 7 FBH-Kreise am 7-fach Verteiler angeschlossen & aufgeheizt; **DG:** 4 Naturbo-Kreise am 4-fach Kermi-Verteiler angeschlossen & mit ~2,2 bar abgedrückt. |

### Umsetzungsstatus der 8 Prüfpunkte (`Δ1`–`Δ8`)
| Nr. | Thema | Entscheidung | Status im TGA-Modell (`homes/original`) |
|---|---|---|---|
| **Δ1** | Kältemittel 1/4" (`km1`) | Korrigieren | **Erledigt ✓** – `wp-km-liq-aussen` + `wp-km-liq-innen` über `wp-hrd-150.km1in/km1out` verbunden (`open_ok` entfernt) |
| **Δ2** | HK 1 / HK 2 auf Balken (4) gespiegelt | Belassen (ok) | **Ok ✓** – HK 2 links / HK 1 rechts beibehalten |
| **Δ3** | Temperaturwächter `F51` (HK 1 DG) | **Nachrüsten & ROT markieren** | **Erledigt ✓ (ROT)** – `wp-waechter-f51` (`weishaupt-pumpenabschaltung-fbh-nachruesten`, Gehäuse leuchtend rot `#DC2626`) angelegt & über `wp-el-waechter-f51` an `wp-innengeraet.f51` verdrahtet |
| **Δ4** | Vorlauffühler `B6.2` (HK 2 EG) | Korrigieren | **Erledigt ✓** – `wp-fuehler-b6-2` über `F52` angelegt & via `wp-el-fuehler-b6-2` an `wp-em-hk.b62` angeschlossen |
| **Δ5** | Fühler, Wächter, Pumpen, Mischer, LIYCY, 230 V außen, `WP-EM HK` | Korrigieren | **Erledigt ✓** – alle Steuer-/Fühlerkabel (`B1`, `B2`, `B3`, `B6.2`, `F51`, `F52`, `M1`, `M2.2`, `MM2`, `LIYCY`, `230 V außen` ab `AK 56.nym311` durch `HRD 150`) verbunden; `connection`-Block in `weishaupt-em-hk` ergänzt (Core-Warnung behoben!) |
| **Δ6** | Aqua-Gruppe, Schlauchhahn-Abzweig & VE-Zulauf | Korrigieren | **Erledigt ✓** – `wp-tw-kw-t-abzweig` (3/4" → 2× Cu 22) an `tw-kg-schlauchhahn.b`, `wp-aqua-gruppe` in KW-Zulauf `WAS 200` eingeschleift, `wp-ve-t-abzweig` (Cu 22×18×22) speist `wp-ve-zulauf → wp-easyfil-ve` |
| **Δ7** | HK 1 Steigleitung DG (16 mm Alu-VBR) | Belassen | **Unverändert ○** – wie gewünscht belassen |
| **Δ8** | DG RL-Medium + explizite `connections` | Korrigieren | **Erledigt ✓** – `wh-dg-hk01..04-rl` + `wall_heating_dg_topology.py` auf `heating_return` umgestellt; explizite `connections` auf allen 57 fehlenden `wh-dg-*`-Teilen (inkl. `wh-dg-hkv`) geschrieben |

---

## 1. Gesamtplan des Heizungssystems (Außen · Keller · EG · DG)

![Heizungssystem Weingärten 8 – Gesamtplan (Hydraulik, Kältemittel, Warmwasser & Steuerung)](heizungssystem-gesamtplan.svg)

> **Ablage:** [heizungssystem-gesamtplan.svg](file:///d:/develop/weingaerten/docs/analysis/heizungssystem-gesamtplan.svg) · Alle Verbindungen sind mit **Strömungsrichtungspfeilen** dargestellt; die 8 Abweichungen zwischen Soll-Plan, TGA-Modell und Bauzustand sind über die Marker **`!Δ1`–`!Δ8`** direkt im Schema gekennzeichnet.

---

## 2. Detailvergleich: Aktuelle Installation vs. Weishaupt Hydraulikplan (`Plan 15 00 0 4 01 03 0 0 0`)

### 2.1 Grundstatus der Anlage (Bestand vs. Geplant)
- Das gesamte Weishaupt-Anlagenpaket im Keller und Außenbereich (`42` Bauteile `wp-*`, generiert u. a. über [equipment_layout.py](file:///d:/develop/weingaerten/scripts/waermepumpe_install/equipment_layout.py) und [line_layout.py](file:///d:/develop/weingaerten/scripts/waermepumpe_install/line_layout.py)) trägt im digitalen Hausmodell das Attribut **`"planned": true`**.
- Physisch montiert (`"planned": false`) sind aktuell:
  1. der **7-fach FBH-Verteiler EG** (`hk-eg-hkv`) inkl. der **7 Schlüter-Bekotec-Heizkreise** im EG (Foto [20261124_122804.jpg](file:///d:/develop/weingaerten/homes/original/house/photos/20261124_122804.jpg)),
  2. der **4-fach Kermi-x-net-Verteiler DG** (`wh-dg-hkv`) inkl. der **32 Naturbo-Klima-Dämmplatten** und der **4 DG-Wandheizkreise** (Foto [20261225_hkv_dg_angeschlossen.jpg](file:///d:/develop/weingaerten/homes/original/house/photos/20261225_hkv_dg_angeschlossen.jpg)).

### 2.2 Vollständige Komponenten- & Verbindungsmatrix (PDF vs. TGA-Modell)

| Pos. PDF | Komponente im Weishaupt-Hydraulikplan (PDF) | TGA-Bauteil(e) in `homes/original` | Technisch im TGA verbunden? | Abweichung / Befund |
|---|---|---|---|---|
| **(1)** | Außengerät Split WWP | `wp-aussengeraet` (`WSB 8-A-RME-A`), `wp-bodenkonsole`, `wp-schutzgitter` | **Teilweise:** nur `km2` (5/8") verbunden; `km1` (1/4") & `pwr` (230 V) sind `open_ok` | **`!Δ1`, `!Δ5`** |
| **(2)** | Hydraulikeinheit Split WWP-HE | `wp-innengeraet` (`WSB 8-A-RME-I`) | **Überwiegend JA:** `vl`, `rl`, `wwvl`, `wwrl`, `km2`, `pwr` (400 V), `bus` (CAN) alle 0,0 mm `connected`; `km1` `open_ok`; keine Fühler-/Pumpen-Ports | **`!Δ1`, `!Δ5`** |
| **(3)** | Trinkwasserspeicher WAS | `wp-speicher-was200` (`WAS 200 LE`, 202 l) | **Hydraulisch JA** (`wtvl`, `wtrl`, `kw`, `ww`, `flange` = 0,0 mm `connected`; `zirk` bewusst `open_ok`), aber KW-Zulauf ohne Aqua-Gruppe & ohne Anschluss an Hauswasser | **`!Δ6`** |
| **(4)** | Verteilerbalken mit integr. Weiche | `wp-verteilerbalken` (`WHI distri-comp 25-2`), `wp-whue-konsole` | **JA (alle 7 Ports 0,0 mm `connected`):** `invl`, `inrl`, `fill`, `hk1vl`, `hk1rl`, `hk2vl`, `hk2rl` | **`!Δ2`** (HK1/HK2 gespiegelt) |
| **(5)** | Mischermodul WHM (HK 2, gemischt: `M2.2`, `MM2`) | `wp-mischergruppe-eg` (`WHI mix 25-6-2,5`) | **Hydraulisch JA (4/4 Ports 0,0 mm)** · **Elektrisch NEIN** (keine Steuerports im Katalog) | **`!Δ2`, `!Δ5`** |
| **(6)** | Pumpengruppe WHP (HK 1, ungemischt: `M1`) | `wp-pumpengruppe-dg` (`WHI pump 25-6`) | **Hydraulisch JA (4/4 Ports 0,0 mm)** · **Elektrisch NEIN** (keine Steuerports im Katalog) | **`!Δ2`, `!Δ5`** |
| **WP-EM HK** | Wärmepumpen-Erweiterungsmodul | `wp-em-hk` (`weishaupt-em-hk`) | **Nur Netz + CAN-Bus verbunden** (`pwr`, `bus` 0,0 mm); **Core-Warnung** `Verbindungsdaten fehlen`; keine Ausgänge für `M2.2`, `MM2`, `B6.2`, `F52` | **`!Δ5`** |
| **EV** | Elektroverteiler | `el-sicherungskasten-kg` (Spelsberg AK 56) | **Teilweise JA:** `nym52→(2)`, `nym54→E9`, `nym304→WP-EM HK` alle 0,0 mm `connected`; **230 V → (1) Außengerät fehlt**; E9-Schütz-Steuerleitung ↔ (2) fehlt | **`!Δ5`** |
| **E9** | Flanschheizung Trinkwasser | `wp-speicher-e9` (`WEH F180 3,5 kW`) | **JA:** `flange` ↔ `was200.flange`, `pwr` ↔ `wp-el-speicher-e9.b` (0,0 mm) | Im PDF Steuerlinie zu (2), im TGA direkt an EV |
| **B1** | Außenfühler (NTC 2k) | `wp-fuehler-b1` (Nordwand außen EG) | **NEIN:** `bus` steht auf `open_ok` (kein Fühlerkabel zu `(2)`) | **`!Δ5`** |
| **B2** | Weichenfühler (NTC 5k) | `wp-fuehler-b2` (an Balken 4) | **NEIN:** `bus` steht auf `open_ok` (kein Fühlerkabel zu `(2)`) | **`!Δ5`** |
| **B3** | Trinkwasserfühler (NTC 5k) | `wp-fuehler-b3` (an Speicher 3) | **NEIN:** `bus` steht auf `open_ok` (kein Fühlerkabel zu `(2)`) | **`!Δ5`** |
| **B6.2** | Vorlauffühler HK 2 (gemischt) | **FEHLT als TGA-Bauteil** | **NEIN** | **`!Δ4`** |
| **F51** | Temperaturwächter Fußbodenh. HK 1 | **FEHLT komplett (weder im Angebot noch im TGA)** | **NEIN** | **`!Δ3`** (sicherheitsrelevant für DG-Lehmwand!) |
| **F52** | Temperaturwächter Fußbodenh. HK 2 | `wp-waechter-f52` (an HK2 VL) | **NEIN:** `pwr` steht auf `open_ok` (kein Kabel zu `WP-EM HK` / `M2.2`) | **`!Δ5`** |
| *Zusatz* | Kältemittel-Steuerleitung `(1)↔(2)` | `wp-bus-liycy` (`LIYCY 2×0,75`, 7,21 m) | **NEIN:** beide Enden `a` und `b` auf `open_ok` (30 mm neben `(2).bus`, 53 mm neben `(1).pwr`) | **`!Δ5`** |
| *Zusatz* | Wanddurchführung Außen/Keller | `wp-hrd-150` (`HRD 150`) | **JA für `km2`** (`in` ↔ `wp-km-aussen.b`, `out` ↔ `wp-km-innen.a`, 0,0 mm); keine Durchgangsports für `km1` / `LIYCY` | **`!Δ1`** |
| *Zusatz* | VE-Nachfüllstation (VDI 2035, Pos. 2.4) | `wp-easyfil-ve` (`BESTE easyfil VE`) | **Halb:** Ausgang `out` → `wp-ve-nachfuellung` → `wp-verteilerbalken.fill` ✓; **Eingang `wp-ve-zulauf.a` offen (`open_ok`, 49 mm neben Hauswasser)** | **`!Δ6`** |
| *Zusatz* | Aqua-Anschlussgruppe TW (Pos. 1.18) | `wp-aqua-gruppe` | **NEIN:** `in` und `out` beide `open_ok` (`wp-tw-kw-speicher` läuft im Modell an ihr vorbei!) | **`!Δ6`** |

---

### 2.3 Alle 8 Unterschiede im Detail (`!Δ1` – `!Δ8`)

#### `!Δ1` – Zweite Kältemittelleitung (`km1`, 1/4" Flüssigkeit) im TGA-Modell nicht verbunden
- **Hydraulikplan PDF:** Zwischen (1) Außengerät und (2) Innengerät verlaufen **zwei** Kältemittelleitungen (hellgrün = 1/4" Flüssigkeitsleitung `km1`, dunkelgrün = 5/8" Heißgas-/Saugleitung `km2`).
- **TGA-Modell:** Sowohl `wp-aussengeraet` als auch `wp-innengeraet` definieren beide Ports `km1` (DN 6) und `km2` (DN 16). Verbunden ist jedoch ausschließlich der 5/8"-Strang `km2` (`wp-aussengeraet.km2 ↔ wp-km-aussen ↔ wp-hrd-150 ↔ wp-km-innen ↔ wp-innengeraet.km2`, Gesamtlänge `3,81 + 2,88 = 6,69 m ≤ 10 m`). Der Port `km1` steht an beiden Geräten auf `open_ok: ["km1"]` (`connected_to: None`), sodass kältetechnisch im Modell nur ein „Einrohr-Halbkreis“ existiert.

#### `!Δ2` – Seitenanordnung HK 1 / HK 2 auf dem Verteilerbalken (4) gespiegelt
- **Hydraulikplan PDF:** Links auf dem Balken (4) sitzt **(6) Pumpengruppe WHP (HK 1, ungemischt)**, rechts sitzt **(5) Mischermodul WHM (HK 2, gemischt)**.
- **TGA-Modell:** An der Keller-Ostwand (`w-kg-ost`) sitzt **links (`u = 2,26 m`) die Mischergruppe (5) `wp-mischergruppe-eg` (HK 2 EG)** und **rechts (`u = 2,54 m`) die Pumpengruppe (6) `wp-pumpengruppe-dg` (HK 1 DG)**.
- **Bewertung:** Hydraulisch auf dem symmetrischen Weishaupt `WHI distri-comp 25-2` **völlig zulässig und räumlich sogar sinnvoller** (keine Rohkreuzung, da der HKV EG nach Norden/links und der DG-Schacht nach Süden/rechts liegen). Muss lediglich bei der Inbetriebnahme/Beschriftung beachtet werden, damit HK 1 und HK 2 nicht verwechselt werden.

#### `!Δ3` – Fehlender Maximal-Temperaturwächter `F51` für Heizkreis 1 (DG-Lehmwandheizung) – **sicherheitsrelevant!**
- **Hydraulikplan PDF:** Zeichnet **zwei** Anlege-Temperaturwächter ein: **`F51`** am Vorlauf HK 1 (mit Abschaltung/Signal zum Innengerät (2)) und **`F52`** am Vorlauf HK 2 (mit Abschaltung über `WP-EM HK`).
- **Ursache der Lücke:** Im ursprünglichen Böhringer-Angebot [25-0023](file:///d:/develop/weingaerten/homes/original/catalog/documents/2025-04-14-boehringer-25-0023-angebot-waermepumpe.json) (Pos. 4.1–4.8) waren im DG noch **3 Flachheizkörper (Brötje Typ 33)** vorgesehen, die keinen Temperaturwächter benötigen; daher enthält Pos. 1.12 nur **1× Pumpenabschaltung-Set** (`F52` für EG-FBH).
- **Ist-Zustand:** Durch den Wechsel im DG auf die **Naturbo Lehm-Wandheizung** (Auslegung 38/33 °C, 11,6-mm-Verbundrohr in 10 mm Lehmputz) ist jetzt **auch HK 1 ein Niedertemperatur-Flächenheizkreis**. Im TGA-Modell existiert jedoch weiterhin nur `wp-waechter-f52` (HK 2), **`F51` fehlt komplett** (in `wp-waechter-f52.json` bereits als Hinweis vermerkt).
- **Empfehlung:** Bei der WSB 8 (Vorlauftemperaturen bis 60 °C bei Warmwasserladung oder Regelungsfehler) ist **`F51` zwingend nachzurüsten**, um thermische Risse im Lehmputz und unzulässige Übertemperaturen im ungemischten HK 1 sicher auszuschließen!

#### `!Δ4` – Fehlender Vorlauffühler `B6.2` am gemischten Heizkreis 2 (EG)
- **Hydraulikplan PDF:** Am Vorlauf von HK 2 (über Mischergruppe (5) und `F52`) sitzt der **Vorlauffühler `B6.2`**, verdrahtet an **`WP-EM HK`** (zwingend erforderlich für die Mischerregelung `MM2`).
- **TGA-Modell:** `B6.2` existiert im Modell **nicht als eigenes TGA-Bauteil** (im Katalogtext von `weishaupt-em-hk` nur textuell als „inkl. Vorlauffühler“ erwähnt) und hat keine Verbindung zu `wp-hk2-eg-vl` oder `wp-em-hk`.

#### `!Δ5` – Regelungs-, Fühler- & Neben-Elektroverbindungen im TGA-Modell nicht hergestellt
Während die drei Haupt-Stromzuleitungen ab Sicherungskasten (`wp-el-innengeraet-400v`, `wp-el-speicher-e9`, `wp-el-em-hk`) und der `CAN-Bus` (`wp-bus-can`, `3,02 m` zwischen `wp-innengeraet.bus` und `wp-em-hk.bus`) technisch sauber (0,0 mm) verbunden sind, fehlen im TGA-Modell alle übrigen im PDF dargestellten Steuer-, Fühler- und Außen-Stromverbindungen (alle über `open_ok` maskiert, daher 0 Fehler in `check_connections.py`):
1. **Fühler `B1`, `B2`, `B3`:** Alle drei (`wp-fuehler-b1`, `wp-fuehler-b2`, `wp-fuehler-b3`) haben `open_ok: ["bus"]` und **keine** Fühlerleitungen zum Innengerät (2).
2. **Temperaturwächter `F52`:** `wp-waechter-f52.pwr` steht auf `open_ok: ["pwr"]` (keine Abschaltleitung zu `WP-EM HK` / Pumpe `M2.2`).
3. **Steuerleitung Außen ↔ Innen (`wp-bus-liycy`, `7,21 m`):** Beide Kabelenden `a` und `b` stehen auf `open_ok: ["a", "b"]` (`connected_to: None`, 30 mm Abstand zu `wp-innengeraet.bus` bzw. 53 mm zu `wp-aussengeraet.pwr`).
4. **230-V-Versorgung Außengerät (`wp-aussengeraet.pwr`):** Steht auf `open_ok: ["pwr"]` — es existiert kein separates Netzkabel von `el-sicherungskasten-kg` (`EV`) zum Außengerät (nur im Textkommentar von `wp-bus-liycy` mit erwähnt).
5. **Pumpen `M1`, `M2.2` & Mischer `MM2`:** Die Katalogkomponenten `weishaupt-whi-pump-25-6`, `weishaupt-whi-mix-25-6-2-5` und `weishaupt-em-hk` besitzen keine elektrischen Steuerports; zudem erzeugt `tga-component:weishaupt-em-hk` die **einzige Heizungs-Warnung** in `weingaerten_core` (`Verbindungsdaten fehlen`).
6. **Schütz-Steuerung `E9`:** Im PDF läuft die Steuerlinie der Flanschheizung `E9` vom Innengerät (2) (über externe Schütze im `EV`); im TGA-Modell existiert nur das 400-V-Leistungskabel `el-sicherungskasten-kg.nym54 → wp-speicher-e9.pwr`, nicht jedoch die Ansteuerleitung `(2) ↔ EV`.

#### `!Δ6` – Drei unterbrochene Schnittstellen in der Trinkwasser- & VE-Nachfüll-Hydraulik im Keller
Im Keller-TGA-Modell sind drei Zusatzkomponenten aus dem Böhringer-Angebot [25-0023](file:///d:/develop/weingaerten/homes/original/catalog/documents/2025-04-14-boehringer-25-0023-angebot-waermepumpe.json) hydraulisch nicht sauber in den Bestands-Hauswasserstrang eingebunden:
1. **Aqua-Anschlussgruppe (`wp-aqua-gruppe`, Pos. 1.18):** Beide Ports `in` und `out` stehen auf `open_ok` (`connected_to: None`). Die Kaltwasserleitung `wp-tw-kw-speicher` läuft im 3D-Modell direkt in `wp-speicher-was200.kw` an der Aqua-Gruppe **vorbei** (Sicherheitsventil / Absperrung im TGA nicht im Wasserweg).
2. **Hauswasser-Kaltwasserabzweig (`wp-tw-kw-speicher.a` / `wp-tw-kw-schacht.a`):** Beide Leitungen treffen sich zwar am Punkt `[6,651, 3,46, -1,52]` (untereinander verbunden), liegen aber **72 mm entfernt** von `tw-kg-schlauchhahn.b` (Bestand hinter SYR Drufi). Es fehlt das Verbindungs-/T-Stück vom Hauswasseranschluss — damit hängen sowohl der Kaltwasserzulauf des `WAS 200 LE` als auch die Kaltwasser-Steigleitung `tw-steig-eg-cold-u` im TGA-Graph ohne Quelle!
3. **VE-Nachfüllzulauf (`wp-ve-zulauf.a` → `wp-easyfil-ve`):** Die Ausgangsseite `wp-easyfil-ve.out → wp-ve-nachfuellung → wp-verteilerbalken.fill` ist sauber (0,0 mm) verbunden, aber der Eingang `wp-ve-zulauf.a` steht auf `open_ok` und endet **49 mm neben** `tw-kg-freistromventil.b` / `tw-kg-mepla-abgang.a` ohne T-Abzweig.

#### `!Δ7` – Querschnittsreduzierung HK 1 Steigleitung DG (`Cu 22 → Alu-Verbund 16×2 mm`)
- Von der Pumpengruppe `(6)` (`Rp 1"`, `Cu 22×1,5`, `wp-hk1-dg-vl/rl`) erfolgt im Keller über `wp-uebergang-hk1-vl` / `wp-uebergang-hk1-rl` eine Reduzierung auf **16×2 mm Alu-Verbundrohr** (`wh-dg-wp-vl` / `wh-dg-wp-rl`, Innendurchmesser **nur 12 mm**!) für die 3,90 m lange Steigleitung durch den SO-Schacht zum 4-fach HKV DG.
- **Hydraulische Prüfung:** Die 4 parallelen Naturbo-Kreise im DG (Auslegungsleistung `1.823 W` bei `ΔT = 5 K`) benötigen ca. **`314 l/h ≈ 5,2 l/min`** (Naturbo-Richtwert `1,0–2,0 l/min` pro Kreis → `4,0–8,0 l/min`). Bei `5,2 l/min` entstehen im `16×2 mm`-Rohr (`Di = 12 mm`) ca. **`0,77 m/s` Fließgeschwindigkeit** (~10 mbar/m → ~80 mbar über 2×3,9 m + Übergänge), bei Vollast (`7–8 l/min`) bereits `> 1,0 m/s` (Strömungsgeräuschgrenze). Die Pumpe `Grundfos Alpha2.2 25-60` schafft den Druckverlust zwar problemlos, aber **vor dem realen Anschluss im Schacht sollte geprüft werden, ob real ≥ 20×2 mm (oder Cu 22 bis in den HKV-Schrank DG, passend zum Kermi 1"×3/4"-Kugelhahnset) verlegt werden kann**, statt auf 16 mm zu verengen!

#### `!Δ8` – Modell-Hygiene & Abweichungen Angebot vs. Realität (EG & DG)
1. **Heizkreis-Anzahlen Angebot vs. Bauzustand:**
   - **HKV EG:** Angebot Böhringer `25-0023` Pos. 3.4 kalkulierte einen **5-fach** SKV-Verteiler; real montiert (Foto [20261124_122804.jpg](file:///d:/develop/weingaerten/homes/original/house/photos/20261124_122804.jpg)) und im Modell ist ein **7-fach Edelstahl-Verteiler**.
   - **HKV DG:** Angebot Böhringer `26-0015` Pos. 1.3 kalkulierte einen **5-fach** Kermi-Verteiler; real montiert (Foto [20261225_hkv_dg_angeschlossen.jpg](file:///d:/develop/weingaerten/homes/original/house/photos/20261225_hkv_dg_angeschlossen.jpg)) und im Modell ist ein **4-fach Kermi-x-net-Verteiler** (passend zur Naturbo-Verlegeskizze `S03806`).
2. **Medium-Tag der DG-Rücklaufrohre:** In den Dateien `wh-dg-hk01-rl.json` bis `wh-dg-hk04-rl.json` steht `"medium": "heating_supply"` statt `"heating_return"` (aus [wall_heating_dg_topology.py](file:///d:/develop/weingaerten/scripts/wall_heating_dg_topology.py), um die realen roten Schutzrohre orange darzustellen — semantisch jedoch falsch als Vorlauf getaggt; bei `wh-dg-wp-rl.json` wurde es bereits auf `"heating_return"` korrigiert).
3. **Asymmetrische Verbindungspflege im DG:** Alle 32 Platten, 22 geraden Plattenkupplungen und `wh-dg-wp-vl/rl` tragen explizite `connections`-Blöcke im JSON; die übrigen **35 DG-Teile** (`wh-dg-hkv`, `wh-dg-hk01..04-vl/rl`, `-ad-vl/rl`, `-l1/l2`, `-e1/e2`) sind **nur über geometrisches 0,0-mm-Snapping** verbunden (`weingaerten_core` erkennt sie als `connected`, im JSON fehlt jedoch der `connections`-Block).
4. **Stücklisten-Abgleich Naturbo-Rechnung `13202600675` vs. Modell:** Die **32 Klima-Dämmplatten** (`7×D, 2×E, 1×F, 3×G, 8×I, 8×K, 3×L`) und die **8× 90°-Übergänge 11,6/16 mm** stimmen **100 % exakt** überein. Bei den **90°-Presskupplungen 11,6 mm** verwendet das Modell **12 Stück** (2 je Wand-zu-Wand-Brücke), während auf Rechnung `13202600675` Pos. 18 nur **10 Stück** geliefert wurden (bei 30× geraden 11,6-mm-Kupplungen im Lieferumfang vs. 22 im Modell).

---

## 3. Detailprüfung der 2 Heizkreisverteiler (EG & DG)

### 3.1 Heizkreisverteiler EG (`hk-eg-hkv` – Keller Nordwand unter Decke)
- **Komponente & Montageort:** `tga-component:skv-heizkreisverteiler-7`, offen auf Wandkonsolen an `w-kg-nord` (`u = 3,66 m`, `z = 1,575 m` bzw. OK `-0,45 m` unter Kellerdecke).
- **Balken-Orientierung (Foto [20261124_122804.jpg](file:///d:/develop/weingaerten/homes/original/house/photos/20261124_122804.jpg) & Modell):**
  - **Oberer Balken (rot markiert) = Vorlauf (VL)** mit 7 Glas-Durchflussmessern (Topmetern), Primär-Kugelhahn **rechts oben** (`wpvl`, `z = -0,60 m`).
  - **Unterer Balken (blau markiert) = Rücklauf (RL)** mit 7 Thermostat-Ventileinsätzen (aktuell weiße Bauschutzkappen, geplant `HmIP-VDMOT`), Primär-Kugelhahn **rechts unten** (`wprl`, `z = -0,75 m`).
- **Primär-Anschlussprüfung:**
  - **TGA-Modell:** **Korrekt & explizit verbunden (0,0 mm):** `wp-mischergruppe-eg.vltop` → `wp-hk2-eg-vl` (`Cu 22×1,5`, `4,92 m`) → `hk-eg-hkv.wpvl` (oben) und `hk-eg-hkv.wprl` (unten) → `wp-hk2-eg-rl` (`Cu 22×1,5`, `5,11 m`) → `wp-mischergruppe-eg.rltop`. Keine VL/RL-Vertauschung!
  - **Realität:** Primär-Kugelhähne rechts sind noch **nicht an die WP angeschlossen** (abgeklebt, temporäres Frostschutz-Heizkabel).
  - **230-V-Anschluss (`pwr`):** Im Modell bewusst `open_ok: ["pwr"]` (für geplante smarte Regelleiste `HmIP-FALMOT-C12`).

### 3.2 Heizkreisverteiler DG (`wh-dg-hkv` – Bad DG)
- **Komponente & Montageort:** `tga-component:kermi-x-net-verteiler-4` im weißen Aufputz-Verteilerschrank an `iw-dg-durchgang-schlaf` (`face: left`, Bad DG, `u = 6,3975 m`, `z = 0,72 m`).
- **Balken-Orientierung (Foto [20261225_hkv_dg_angeschlossen.jpg](file:///d:/develop/weingaerten/homes/original/house/photos/20261225_hkv_dg_angeschlossen.jpg) & Modell – umgekehrt zum HKV EG!):**
  - **Oberer Balken (blau markiert) = Rücklauf (RL)** mit 4 Ventileinsätzen M30×1,5 (weiße Bauschutzkappen, geplant `HmIP-VDMOT`), Primär-Kugelhahn **links oben** (`wprl`).
  - **Unterer Balken (rot markiert) = Vorlauf (VL)** mit 4 Topmetern, 90°-Eck-Kugelhahn **links unten** (`wpvl`).
- **Primär-Anschlussprüfung:**
  - **TGA-Modell:** **Hydraulisch durchgängig (0,0 mm `connected`), aber gemischt modelliert:**
    - `wp-pumpengruppe-dg.vltop` → `wp-hk1-dg-vl` (`Cu 22×1,5`, `1,45 m`) → `wp-uebergang-hk1-vl` (`Cu 22 → Alu 16`) → `wh-dg-wp-vl` (`3,90 m` im SO-Schacht) → `wh-dg-hkv.wpvl` (am HKV geometrisch 0,0 mm, ohne expliziten `connections`-Block).
    - Rücklauf analog: `wh-dg-hkv.wprl` → `wh-dg-wp-rl` (`3,90 m`) → `wp-uebergang-hk1-rl` → `wp-hk1-dg-rl` (`1,28 m`) → `wp-pumpengruppe-dg.rltop`.
    - **VL/RL-Zuordnung im Modell korrekt** (keine Vertauschung; beim realen Anschluss auf **VL = unten links** und **RL = oben links** achten!).
  - **Realität:** Am unteren linken VL-Eckkugelhahn sitzt noch das **Abdrückmanometer (~2,2 bar)**; Primär-Steigleitungen sind noch **nicht** an den HKV DG angeschlossen.
  - **230-V-Anschluss (`pwr`):** Im Modell `open_ok: ["pwr"]` (367 mm neben AP-Dose `el-dg-bad-dose`; Steuerungskonzept siehe [hkv-dg-steuerung-leitungslogik.md](file:///d:/develop/weingaerten/docs/analysis/hkv-dg-steuerung-leitungslogik.md)).

---

## 4. Detailprüfung der Heizkreise & Technische Daten (EG & DG)

### 4.1 Erdgeschoss – Schlüter Bekotec EN 23F Fußbodenheizung (HK 2 gemischt)

- **System:** Schlüter Bekotec EN 23F Dünnschicht-Heizestrich, Rohr `PE-RT 14 × 2,0 mm` (`Di = 10 mm`, Wasserinhalt `~0,0785 l/m`), Auslegung ca. **32/27 °C** (`ΔT = 5 K`), `estimated: true` in [ground.json](file:///d:/develop/weingaerten/homes/original/house/storeys/ground.json).
- **Anschluss-Prüfung:**
  - **Im Core (`weingaerten_core`):** Alle 14 Ports (`hk1vl`..`hk7rl`) an `hk-eg-hkv` sind **`status = connected`** (`connected_to = ground.hk1..hk7`). `feed_supply` startet exakt am vorderen/oberen VL-Port (`y = 2,47`, `z = -0,435`, `dist = 0,0 mm`), `feed_return` am hinteren/unteren RL-Port (`y = 2,442`, `z = -0,435`, `dist = 0,0 mm`).
  - **Realität:** Alle 7 Heizkreise sind physisch am 7-fach Verteiler angeschlossen und wurden bereits per HOTMOBIL aufgeheizt.

| HK | Bezeichnung | Raum (Raumfläche) | Verlegemuster | Verlegeabstand (VA) | Beheizte Fläche | Feldlänge | Anbindelänge (VL+RL) | Gesamtlänge (Modell) | Wasserinhalt (ca.) | Verteiler-Ports |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| **HK 1** | HK1 Wohnzimmer Nord | Wohnzimmer (29,95 m²) | Spirale | 15 cm | 6,76 m² | 42,75 m | 9,84 m | **52,59 m** | 4,13 l | `hk1vl` / `hk1rl` |
| **HK 2** | HK2 Wohnzimmer Südwest | Wohnzimmer (29,95 m²) | Mäander | 15 cm | 5,65 m² | 33,75 m | 12,42 m | **46,17 m** | 3,62 l | `hk2vl` / `hk2rl` |
| **HK 3** | HK3 Wohnzimmer Süd | Wohnzimmer (29,95 m²) | Mäander | 15 cm | 5,65 m² | 33,75 m | 10,92 m | **44,67 m** | 3,51 l | `hk3vl` / `hk3rl` |
| **HK 4** | HK4 Wohnzimmer Ost | Wohnzimmer (29,95 m²) | Spirale | 15 cm | 5,48 m² | 34,23 m | 12,41 m | **46,64 m** | 3,66 l | `hk4vl` / `hk4rl` |
| **HK 5** | HK5 Küche | Küche (7,08 m²) | Spirale (m. Schacht) | 15 cm | 6,59 m² | 39,75 m | 2,93 m | **42,68 m** | 3,35 l | `hk5vl` / `hk5rl` |
| **HK 6** | HK6 Bad | Bad EG (4,11 m²) | Spirale (m. Dusche) | **10 cm** | 3,09 m² | 27,38 m | 3,56 m | **30,94 m** | 2,43 l | `hk6vl` / `hk6rl` |
| **HK 7** | HK7 Flur | Flur (8,34 m²) | Spirale | 15 cm | 4,51 m² | 24,27 m | 2,41 m | **26,68 m** | 2,09 l | `hk7vl` / `hk7rl` |
| **Summe** | **7 Heizkreise EG** | **49,48 m²** *(+13,20 m² unbeheizt)* | — | 10 / 15 cm | **37,74 m²** | **235,88 m** | **54,48 m** | **290,36 m** | **~22,8 l** | 14/14 `connected` |

> **Hinweise EG:**
> - **Unbeheizte EG-Räume (ohne FBH):** Winterraum (`7,96 m²`), Treppe (`2,96 m²`), Kammer (`2,28 m²`).
> - **Längenvergleich Angebot vs. Modell:** Das Modell summiert **290,36 m** (`estimated: true`); im Angebot Böhringer `25-0023` Pos. 3.1 wurden **500 m** Bekotec-Rohr kalkuliert. Alle 7 Kreise liegen weit unter dem typischen 14-mm-Hydrauliklimit (~80–90 m/Kreis) und sind sehr ausgeglichen (`26,7–52,6 m`).

---

### 4.2 Dachgeschoss – Naturbo Lehm-Wandheizung (HK 1 ungemischt)

- **System:** `naturbo Klima-Dämmplatte` (ehem. `therm 70`, 60 mm Holzweichfaser `λ = 0,041 W/(m·K)` + 10 mm Lehmputz mit integriertem `11,6 × 1,5 mm` Alu-Verbundrohr, lichter Rohrabstand 90 mm, `30,6 kg/m²`), Sockelleisten-Anbindung `16 × 2,0 mm` Alu-Verbundrohr, Auslegung laut MEER / Verlegeskizze `S03806`: **38/33 °C** (`ΔT = 5 K`), spezifisch **50 W/m²** (bzw. MEER ~86,8 W/m² bei voller Heizleistung).
- **Plattentypen (Datenblatt [2026-02-20-naturbo-datenblatt-klima-daemmplatte.json](file:///d:/develop/weingaerten/homes/original/catalog/documents/2026-02-20-naturbo-datenblatt-klima-daemmplatte.json)):**
  - **Typ D / E / F:** `625 × 1050 × 70 mm` · `0,656 m²` · `19,9 kg` · `5,8 m` Rohr (`11,6 mm`) · `0,34 l` Wasser
  - **Typ G / I:** `625 × 1250 × 70 mm` · `0,781 m²` · `23,9 kg` · `7,0 m` Rohr (`11,6 mm`) · `0,41 l` Wasser
  - **Typ K / L:** `425 × 1250 × 70 mm` · `0,531 m²` · `16,2 kg` · `4,8 m` Rohr (`11,6 mm`) · `0,28 l` Wasser
- **Anschluss- & Schleifenprüfung (alle 91 `wh-dg-*`-Bauteile):**
  - **Jeder der 4 Heizkreise bildet im TGA-Modell eine lückenlose, geschlossene Reihenschaltung (`closed_loop = True`, Port-Abweichung `0,0 mm`)** von `wh-dg-hkv.vl{1..4}` über alle Platten bis zurück zu `wh-dg-hkv.rl{1..4}`.
  - **Realität:** Alle 4 Kreise sind physisch am 4-fach Kermi-Verteiler angeschlossen und auf Dichtheit abgedrückt (~2,2 bar).

| HK | Raum (Raumfläche) | Durchfluss-Reihenfolge (VL → Platten & Wände → RL) | Platten-Stückliste | Heizfläche | Leistung (MEER 38/33 °C) | Rohr 11,6 mm (Platten + Brücken) | Zuleitung 16 mm (VL + RL) | Gesamt-Kreislänge | Wasser (ca.) | Masse | Soll-Durchfluss (ΔT=5 K) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **HK 01** | Schlafzimmer West (27,86 m²) | `vl1` → **W01 Süd-West** (`L→G→K→I`) → `1,98 m` → **W02 West G1** (`D→K→I`) → `1,74 m` → **W02 West G2** (`D→K→I`) → `rl1` | **10 Pl.** (2×D, 1×G, 3×I, 3×K, 1×L) | 6,56 m² | **570 W** | 58,8 + 3,72 = **62,52 m** | 19,28 + 15,03 = **34,30 m** | **96,82 m** | 7,53 l | 200,2 kg | ~1,6 l/min |
| **HK 02** | Schlafzimmer Ost (27,86 m²) | `vl2` → **W01 Süd-Ost** (`D→F→E` gedr.) → `1,30 m` → **W03 Ost G2** (`I→K→D`) → `1,74 m` → **W03 Ost G1** (`I→K→D`) → `rl2` | **9 Pl.** (3×D, 1×E, 1×F, 2×I, 2×K) | 5,90 m² | **513 W** | 52,6 + 3,03 = **55,63 m** | 8,27 + 1,81 = **10,09 m** | **65,72 m** | 4,40 l | 179,7 kg | ~1,5 l/min |
| **HK 03** | Bad DG (6,19 m²) | `vl3` → **W04 Nord** (`D→K→I`) → `2,69 m` → **W05 Ost** (`L→G→K→I`) → `rl3` | **7 Pl.** (1×D, 1×G, 2×I, 2×K, 1×L) | 4,59 m² | **399 W** | 41,2 + 2,69 = **43,89 m** | 5,31 + 2,28 = **7,59 m** | **51,47 m** | 3,42 l | 140,2 kg | ~1,1 l/min |
| **HK 04** | Treppenzimmer (13,83 m²) | `vl4` → **W07 West** (`L→G→K→I`) → `2,08 m` → **W08 Nord** (`D→E`) → `rl4` | **6 Pl.** (1×D, 1×E, 1×G, 1×I, 1×K, 1×L) | 3,94 m² | **342 W** | 35,2 + 2,08 = **37,28 m** | 11,79 + 9,51 = **21,30 m** | **58,58 m** | 4,59 l | 120,0 kg | ~1,0 l/min |
| **Summe** | **3 beheizte Räume** *(+7,05 m² Balkonz. unbeheizt)* | 4 geschlossene Reihenschaltungen (`closed_loop = True`) | **32 Pl.** (7D,2E,1F,3G,8I,8K,3L) | **21,00 m²** | **1.823 W** | **199,32 m** | **73,28 m** | **272,60 m** | **~19,9 l** | **640,1 kg** | **~5,2 l/min** (~314 l/h) |

> **Hydraulik-Check HK 01:** Das Naturbo-Datenblatt begrenzt Reihenschaltungen auf **max. 10 Platten und < 67 m** (11,6 mm). HK 01 liegt mit **10 Platten und 62,52 m (11,6 mm)** exakt innerhalb des Datenblatt-Limits; die zusätzlich lange 16-mm-Sockelleisten-Zuleitung (`34,30 m`, im Modell entlang der Außenwand Nord statt direkt durch die Innenwand verlegt) führt zu ~`96,8 m` Gesamtlänge und erfordert beim hydraulischen Abgleich die volle Öffnung am Topmeter HK 01 (Führungskreis) sowie eine Pumpenförderhöhe ≥ 2,5 m (durch `WHI pump 25-6` mit Grundfos Alpha2.2 25-60 problemlos erfüllt).

---

## 5. Empfohlene Maßnahmen (Priorisiert)

### A. Bau- & Anlagensicherheit (vor Montage/Inbetriebnahme der Wärmepumpe mit Fa. Böhringer klären)
1. **Hoch – Zweiten Temperaturwächter `F51` für HK 1 (DG-Lehmwandheizung) nachbestellen (`!Δ3`):** Schützt die Naturbo-Lehmwandheizung am ungemischten Kreis vor Übertemperaturen (z. B. nach WW-Ladung).
2. **Hoch – Dimension der HK 1-Steigleitung im SO-Schacht prüfen (`!Δ7`):** Statt Verengung auf `16×2 mm` Alu-Verbundrohr möglichst **`20×2 mm` Verbundrohr oder `Cu 22×1,5`** bis an die 1"-Kugelhähne des Kermi-Verteilers DG führen.
3. **Mittel – Balkenorientierung beim Primär-Anschluss beachten:** HKV EG = **VL oben / RL unten (rechts)** · HKV DG = **VL unten / RL oben (links)** · Balken (4) = **HK 2 (EG) links / HK 1 (DG) rechts**.
4. **Mittel – Abtauwasservolumen prüfen (Weishaupt WSB 8):** Die Anleitung `83327901` fordert **mind. 60 l** Abtauwasservolumen; im reinen Flächenheiznetz liegen EG (~23 l) + DG (~20 l) + Kellerleitungen (~8–10 l) bei ca. **51–53 l** — bei geschlossenen Einzelraumventilen reduziert sich das aktive Volumen weiter! Mit Böhringer klären, ob ein kleiner **Rücklauf-Reihenpuffer** (z. B. 50–100 l) oder mindestens offene Überström-/Führungszonen vorgesehen werden.

### B. DigitalTwin TGA-Modell (`homes/original`, erst nach Freigabe umsetzen)
1. **Kältemittel `km1` (`!Δ1`):** Zweite 1/4"-Kältemittelleitung zwischen `wp-aussengeraet.km1` und `wp-innengeraet.km1` (durch `wp-hrd-150`) ergänzen.
2. **Fehlende Regelungsbauteile & Verkabelung (`!Δ3`, `!Δ4`, `!Δ5`):** `wp-waechter-f51` (HK1) und `wp-fuehler-b6-2` (HK2) anlegen; Fühler-/Steuerleitungen (`B1`, `B2`, `B3`, `B6.2`, `F51`, `F52`, `wp-bus-liycy`, `230 V` Außengerät) anschließen und `connection`-Block in `tga-component:weishaupt-em-hk` ergänzen (beseitigt die letzte Heizungs-Warnung im Core).
3. **Trinkwasser- & VE-Schnittstellen schließen (`!Δ6`):** `wp-aqua-gruppe` in `wp-tw-kw-speicher` einschleifen, T-Stück von `tw-kg-schlauchhahn` zu `wp-tw-kw-speicher`/`-schacht` (72 mm Lücke) und T-Abzweig für `wp-ve-zulauf` (49 mm Lücke) setzen.
4. **DG-Modellhygiene (`!Δ8`):** `"medium": "heating_return"` für `wh-dg-hk01..04-rl` korrigieren und explizite `connections`-Blöcke für die 35 nur geometrisch verbundenen DG-Teile ergänzen.
