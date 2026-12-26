# Heizkreisverteiler DG – Aufbau, Smarte Einzelraumregelung & Leitungslogik

> **Stand:** 2026-12-25 · **Objekt:** Weingärten 8 (Dachgeschoss)  
> **Modell-Referenzen:** `wh-dg-hkv` ([kermi-x-net-verteiler-4.json](file:///d:/develop/weingaerten/homes/original/catalog/tga-components/kermi-x-net-verteiler-4.json)), `el-dg-bad-dose` ([el-dg-bad-dose.json](file:///d:/develop/weingaerten/homes/original/house/tga/parts/el-dg-bad-dose.json)), Foto [20261225_hkv_dg_angeschlossen.jpg](file:///d:/develop/weingaerten/homes/original/house/photos/20261225_hkv_dg_angeschlossen.jpg) (`p-92ad2fccca`)

---

## 1. Übersicht & Maßstabsnahe Skizze

![Heizkreisverteiler DG – Aufbau-, Hydraulik- & Steuerungsschema](hkv-dg-schema.svg)

### Räumlicher Ist-Zustand im Bad DG
- **Montageort:** Innenwand `iw-dg-durchgang-schlaf` (`face: left`, Blick nach Süden), unmittelbar rechts neben der Lehm-Wandheizung an der Ostwand (`w-dg-east`) und ca. 35 cm links neben dem Aufputz-WC-Spülkasten.
- **Verteiler & Schrank:** Kermi x-net 4-fach Edelstahl-Heizkreisverteiler (50 mm Achsabstand) im weißen Aufputz-Verteilerschrank (`535 × 550 × 110 mm`, UK ~0,45 m / OK ~1,00 m OKFF).
- **Balken-Belegung (laut Foto `p-92ad2fccca`):**
  - **Oberer Balken (blau markiert) = Rücklauf (RL):** 4× Thermostat-Ventileinsätze mit **M30 × 1,5 Gewinde** (Heimeier-/Kermi-Standard), aktuell mit weißen Bauschutzkappen/Handrädern bestückt; links Messing-Kugelhahn (roter Flügelgriff), rechts Entlüfter/KFE-Hahn.
  - **Unterer Balken (rot markiert) = Vorlauf (VL):** 4× Glas-Durchflussmesser (Topmeter mit rotem Schwebekörper), 4× Klemmringverschraubungen (16 mm Xtraconnect-Rohre im roten Schutzrohr); links 90°-Eck-Kugelhahn (aktuell noch mit Abdrückmanometer ~2,2 bar zur Dichtheitsprüfung), rechts Entlüfter/KFE-Hahn.
- **Stromversorgung in direkter Nachbarschaft:** Aufputz-Abzweigdose `el-dg-bad-dose` (230 V, `z = 0,70 m`) an der Ostwand `w-dg-east`, ca. 10 cm links vor der Schrankecke.

---

## 2. Hydraulik- & Heizkreis-Zuordnung (HK 1 – HK 4)

Die 4 Heizkreise speisen die **Naturbo Lehm-Wandheizung** im Dachgeschoss (16-mm-Sockelleisten-Anbindung ab HKV, 11,6-mm-Plattenverbindungen laut [wall_heating_dg_topology.py](file:///d:/develop/weingaerten/scripts/wall_heating_dg_topology.py) und Naturbo-Verlegeskizze `S03806`):

| HK | Verteiler-Abgang | Raum / Regelzone | Angeschlossene Naturbo-Wände | FALMOT-Kanal | Zugeordneter Wandthermostat |
|---|---|---|---|---|---|
| **HK 1** | `vl1` / `rl1` (ganz links) | **Schlafzimmer** (Zone 1) | `W01` (Nord-West) + `W02` (Kniestock West, G1/G2) | Kanal 1 (`VD1`) | `HmIP-WTH-1` Schlafzimmer (gekoppelt mit K2) |
| **HK 2** | `vl2` / `rl2` | **Schlafzimmer** (Zone 1) | `W01` (Nord-Ost) + `W03` (Kniestock Ost, G1/G2) | Kanal 2 (`VD2`) | `HmIP-WTH-1` Schlafzimmer (gekoppelt mit K1) |
| **HK 3** | `vl3` / `rl3` | **Bad DG** (Zone 2) | `W04` + `W05` (Bad DG) | Kanal 3 (`VD3`) | `HmIP-WTH-1` Bad DG |
| **HK 4** | `vl4` / `rl4` (ganz rechts) | **Treppenzimmer** (Zone 3) | `W07` + `W08` (Treppenzimmer) | Kanal 4 (`VD4`) | `HmIP-WTH-1` Treppenzimmer |

### Primäranbindung an die Wärmepumpe (Weishaupt Split WWP)
- **Hydraulik laut [2025-05-26-weishaupt-hydraulikplan-waermepumpe.json](file:///d:/develop/weingaerten/homes/original/catalog/documents/2025-05-26-weishaupt-hydraulikplan-waermepumpe.json):**
  - Die Weishaupt Split-Luft/Wasser-Wärmepumpe arbeitet über einen **Verteilerbalken mit integrierter hydraulischer Weiche** (`wp-verteilerbalken`, Weichenfühler `B2`).
  - **Heizkreis 1 (DG, ungemischt):** Eigene Pumpengruppe `WHP` (`wp-pumpengruppe-dg`, Pumpe `M1`, Temperaturwächter `F51`) fördert über die Steigleitungen `wh-dg-wp-vl` / `wh-dg-wp-rl` durch den Installationsschacht direkt zu den linken Kugelhähnen (`wpvl` / `wprl`) des Kermi-Verteilers im Bad DG.
  - **Heizkreis 2 (EG, gemischt):** Mischermodul `WHM` (`wp-mischergruppe-eg`) speist den 7-fach FBH-Verteiler EG (`hk-eg-hkv`) im Keller.
- **Offener Montageschritt vor Heizbetrieb:** Abdrückmanometer am linken VL-Kugelhahn entfernen, Primärleitungen `wh-dg-wp-vl` (unten links) und `wh-dg-wp-rl` (oben links) anschließen, Anlage spülen und über die rechten KFE-/Entlüftungsventile entlüften.

---

## 3. Leitungs-, Elektro- & Steuerungslogik

```mermaid
flowchart LR
  subgraph Keller["Keller · Wärmeerzeugung"]
    WP["Weishaupt Split WWP<br/>+ hydr. Weiche (B2)"]
    WHP["Pumpengruppe WHP (HK1)<br/>Pumpe M1 · Wächter F51"]
    WP --> WHP
  end

  subgraph BadDG_El["Bad DG · Elektrik (230 V)"]
    DOSE["AP-Dose el-dg-bad-dose<br/>230 V / 16 A (FI/LS Bad DG)"]
  end

  subgraph BadDG_HKV["Bad DG · HKV + Smart-Controller"]
    FALMOT["HmIP-FALMOT-C12<br/>(oberhalb Schrank · IP20 · 868 MHz)"]
    VD1["HmIP-VDMOT #1<br/>VA80 M30×1,5"]
    VD2["HmIP-VDMOT #2<br/>VA80 M30×1,5"]
    VD3["HmIP-VDMOT #3<br/>VA80 M30×1,5"]
    VD4["HmIP-VDMOT #4<br/>VA80 M30×1,5"]
    HKV["Kermi x-net 4-fach<br/>VL unten (Topmeter) / RL oben"]

    DOSE -- "NYM-J 3×1,5 mm²<br/>(L / N / PE)" --> FALMOT
    FALMOT -- "K1 · 3,3 V SELV (RJ10)" --> VD1
    FALMOT -- "K2 · 3,3 V SELV (RJ10)" --> VD2
    FALMOT -- "K3 · 3,3 V SELV (RJ10)" --> VD3
    FALMOT -- "K4 · 3,3 V SELV (RJ10)" --> VD4
    VD1 & VD2 & VD3 & VD4 --> HKV
  end

  subgraph Zonen["DG Räume · 868 MHz Direct-Link"]
    WTH1["HmIP-WTH-1<br/>Schlafzimmer (Temp + rF)"]
    WTH2["HmIP-WTH-1<br/>Bad DG (Temp + rF)"]
    WTH3["HmIP-WTH-1<br/>Treppenzimmer (Temp + rF)"]
    HCU["HmIP-HCU1 Zentrale<br/>(LAN/WLAN · Hue · EEBUS · App)"]
  end

  WHP == "VL / RL 16 mm (Schacht)" ==> HKV
  WTH1 -. "868 MHz → K1 + K2" .-> FALMOT
  WTH2 -. "868 MHz → K3" .-> FALMOT
  WTH3 -. "868 MHz → K4" .-> FALMOT
  HCU -. "Zeitprofile / Monitoring / Hue" .-> FALMOT
  HCU -. "Config / Status" .-> WTH1 & WTH2 & WTH3
```

### 3.1 Elektrische Zuleitung & Montageposition (`HmIP-FALMOT-C12`)
- **Montageort:** Direkt **oberhalb des weißen Metall-Verteilerschranks** an der Innenwand `iw-dg-durchgang-schlaf` (ca. `1,55–1,65 m` OKFF, mittig oder leicht linksbündig über dem Schrank).
  - **Warum oberhalb statt im Schrank?**
    1. **868-MHz-Funkqualität:** Der geschlossene Kermi-Stahlblechschrank dämpft Funksignale spürbar; oberhalb des Schranks besteht freie Funkausbreitung zu allen 3 DG-Thermostaten und zur `HmIP-HCU1`.
    2. **Platz & Wärme:** Über dem RL-Balken verbleiben im Schrank nur ~4 cm Höhe, unten belegen die 8 Rohre den Querschnitt. Oberhalb ist der `HmIP-FALMOT-C12` (`242 × 85 × 52 mm`) frei zugänglich (LC-Display + Systemtaste ablesbar).
    3. **Kabellänge:** Die 4 fest angeschlossenen `HmIP-VDMOT`-Kabel sind **90 cm** lang (3,3 VDC SELV, RJ10) – bei ca. 55–65 cm Weg von oberhalb des Schranks bis zu den 4 oberen Rücklaufventilen reicht die Länge sauber mit Zugentlastung und Einführung durch die obere Kante/Kabeltülle des Schranks.
- **230-V-Anschluss:**
  - Kurze Aufputz-Zuleitung (**NYM-J 3×1,5 mm²** im schmalen weißen Kabelkanal) von der bestehenden AP-Dose `el-dg-bad-dose` (links vom Schrank, `z = 0,70 m`) nach oben rechts in den 230-V-Anschlussraum des `HmIP-FALMOT-C12`.
  - Leistungsaufnahme: **< 2 W im Ruhebetrieb**, max. 500 mA Spitzenstrom beim gleichzeitigen Verfahren der Motoren – der bestehende 16-A-Stromkreis „DG Bad“ (FI/LS 30 mA) reicht problemlos.
  - **DIN VDE 0100-701 (Schutzbereiche Bad):** Der `HmIP-FALMOT-C12` besitzt Schutzart **IP20**. Er darf ausschließlich **außerhalb der Schutzbereiche 0, 1 und 2** (d. h. > 60 cm horizontaler Abstand zu Badewannen-/Duschrand) montiert werden. Im Bad DG liegt der Bereich zwischen Ostwand (`w-dg-east`) und WC an der Südwand außerhalb der Duschzone – vor Bohren/Montage den Abstand zur finalen Duschabtrennung nochmals am Bau verifizieren!

### 3.2 Regelungs- & Leistungslogik (Stetige Regelung + Wärmepumpe)
1. **Stetige Ventilöffnung (0–100 %) statt Auf/Zu-PWM:**
   - Die `HmIP-VDMOT` fahren den Ventilstift per Schrittmotor gezielt auf die berechnete Zwischenstellung (z. B. 35 %, 62 %, 100 %).
   - **Vorteil Lehm-Wandheizung:** Kein thermisches Überschwingen, konstante milde Oberflächentemperatur der Lehmwände, kein Relaisklicken, vernachlässigbarer Dauerstrom (~0,2 W pro Antrieb statt ~1,5–2 W/Antrieb bei thermischen Wachsdehnelementen).
2. **Automatischer hydraulischer Abgleich im `HmIP-FALMOT-C12`:**
   - Der Controller erkennt das thermische Reaktionsverhalten jedes Heizkreises und drosselt zu schnelle Kreise dynamisch ein (TÜV-zertifiziert).
   - **Wichtig für die Topmeter am unteren VL-Balken:** Alle 4 Durchflussmesser am Kermi-Vorlaufbalken beim Start **vollständig öffnen** (bzw. nur grobe Grundbegrenzung nach Naturbo-Auslegung belassen), damit der motorische Abgleich am Rücklaufventil sauber regeln kann.
3. **Zonen-Kopplung Schlafzimmer (HK 1 + HK 2):**
   - Beide Schlafzimmer-Kreise (`VD1` = Westwand, `VD2` = Ostwand) werden in der `HmIP-HCU1` / App **demselben Raum „Schlafzimmer“** und damit demselben `HmIP-WTH-1` zugeordnet. Der `FALMOT-C12` regelt beide Kanäle synchron auf den gemeinsamen Sollwert.
4. **Autarker Betrieb (Direct-Link) & Schutzfunktionen:**
   - Die Verknüpfungen `HmIP-WTH-1 ↔ HmIP-FALMOT-C12` laufen direkt auf 868-MHz-Geräteebene. Selbst bei Ausfall von WLAN, Internet oder `HmIP-HCU1` heizen alle 3 Räume normal weiter.
   - **Entkalkungs-/Ventilschutzfahrt:** Der `FALMOT-C12` fährt alle Ventile regelmäßig kurz auf/zu (kein Festsetzen der Kermi-Ventile im Sommer).
   - **Notbetrieb / Frostschutz:** Bei Verbindungsverlust zu einem Thermostat schaltet der Kanal in ein sicheres Notbetriebs-Profil.
5. **Abstimmung mit der Weishaupt-Wärmepumpe (hohe JAZ):**
   - Durch die **hydraulische Weiche** im Keller wird die Wärmepumpe auch bei geschlossenen DG-Ventilen hydraulisch nicht abgewürgt.
   - Dennoch gilt für maximale Effizienz: **Heizkurve der WP (HK 1) so flach wie möglich** einstellen (z. B. 30–35 °C Vorlauf bei Auslegungstemperatur), sodass im Normalbetrieb mindestens ein Führungsraum (z. B. Bad DG oder Schlafzimmer) weit geöffnet (`> 70–80 %`) läuft und die Einzelraumregelung vorrangig **Fremdwärme** (Sonne, Personen) und **Raumdifferenzen** (Bad wärmer als Schlafzimmer) ausregelt.
   - **Keine starke Nachtabsenkung:** Wegen der großen Lehm-Speichermasse maximal 1–2 K absenken (oder durchheizen), um unnötige Vorlauf-Spitzen morgens zu vermeiden.

---

## 4. Vergleich mit Kermi x-net & Auswertung Datenblatt `x-net Regelleiste pro plus 8R 230 V`

Das Kermi-Datenblatt **DIS Nr. `D00023671_1` (Stand April 2022, Art.-Nr. `SFERL001230`)** wurde im Katalog unter [2022-04-01-kermi-d00023671-datenblatt-regelleiste-pro-plus-8r-230v.json](file:///d:/develop/weingaerten/homes/original/catalog/documents/2022-04-01-kermi-d00023671-datenblatt-regelleiste-pro-plus-8r-230v.json) aufgenommen.

### Technische Untersuchung der Kermi `x-net Regelleiste pro plus 8R 230 V` (`SFERL001230`)
- **Architektur:** Rein **kabelgebundene 230-V-Anschlusseinheit** (kein Funk, kein WLAN/Zigbee/868 MHz, keine App, keine Smart-Home-Schnittstelle). Erfordert fest verlegte **NYM-J/NYM-O-Leitungen (bis 5×1,5 mm²)** von den Raumtemperaturreglern (`SFEER001230`–`SFEER006230`) bis zum Verteiler.
- **Automatischer hydraulischer Abgleich (TÜV Rheinland ID `0000072544`):** Funktioniert über zeitversetztes Takten (Lastausgleich) von bis zu 17 thermischen 230-V-Stellantrieben (`SFESA230000`, max. 24 W gesamt). **Wichtige Einschränkung laut S. 3:** *„Bei verwendeten Reglern ohne Pulsweitenmodulation wird das Ausgangssignal beim automatischen Abgleich nicht berücksichtigt.“* Normale Ein/Aus-Schaltkontakte (z. B. vorgeschaltete Smart-Relais) schalten den automatischen Abgleich also ab!
- **Starke Zusatzfunktionen (Verdrahtungsoptionen 1–4):** Integriertes Pumpenrelais (2 A / 200 VA, Pumpenabschaltung bei 0 % Wärmebedarf), Wärmeerzeuger-Anforderung, potentialfreier **Change-Over-Eingang** (Heizen/Kühlen mit Wirksinnumkehr + DIP-Kühlsperre pro Zone) sowie Eingang für **Sicherheitstemperaturwächter / Taupunktwächter**; schraublose Klemmen und werkzeuglose **Magnet-Schnellfixierung** (grüne Hutschienenbügel).
- **Einbaumaße vs. realer Schrank im Bad DG (S. 5):**
  - Gehäuse: `327 × 80 × 52 mm`
  - **Mit Magnet-Schnellfixierungsset: `404 × 90 × 81 mm`!**
  - Im 550 mm hohen Kermi-Schrank im Bad DG (`wh-dg-hkv`) liegen über dem oberen Rücklaufbalken laut Foto nur ca. 5–6 cm Luft — die 90 mm hohe / 81 mm tiefe Regelleiste kollidiert dort oben im Schrank und müsste ohnehin außerhalb oder stark gequetscht montiert werden.
- **Bewertung für Weingärten 8:**
  - **Für DG (und smartes EG) nicht ideal**, weil (1) keine Raumthermostat-Kabel in Schlafzimmer, Bad DG und Treppenzimmer liegen, (2) kein Smart-Home-/App-Zugriff vorhanden ist und (3) `HmIP-FALMOT-C12 + HmIP-VDMOT` ebenfalls TÜV-zertifizierten automatischen Abgleich bietet – aber **kabellos (868 MHz)**, **stetig motorisch (0–100 %)** statt PWM-Taktung, sparsamer (~2–3 W statt 8–10 W) und kompakter (`242 × 85 × 52 mm`).

| Kriterium | **Gewählt: Homematic IP `FALMOT-C12` + `VDMOT`** | Kermi `x-net Regelleiste pro plus 8R 230 V` (`SFERL001230`) | Homematic IP `FAL230-C6` + Kermi `SFESA230000` |
|---|---|---|---|
| **Raumregler-Anbindung** | **Kabellos (868 MHz Direct-Link)** | **Kabelgebunden 230 V (NYM bis 5×1,5)** | Kabellos (868 MHz Direct-Link) |
| **Mechanik am Kermi-Verteiler** | Direkt passend (VA80 M30×1,5 liegt bei) | Direkt passend (Kermi Original `SFESA230000`) | Direkt passend (Kermi Original `SFESA230000`) |
| **Regelungsart** | **Motorisch stetig (0–100 %)** | Thermisch PWM / zeitversetztes Takten | Thermisch PWM (Auf/Zu) |
| **Autom. hydr. Abgleich** | **Ja (integriert, TÜV-geprüft)** | **Ja (TÜV ID `0000072544`, nur mit PWM-Reglern)** | Nein (manuell über Topmeter) |
| **Abmessungen (B × H × T)** | **242 × 85 × 52 mm** | 327 × 80 × 52 mm (**404 × 90 × 81 mm** mit Magnetset) | 225 × 75 × 52 mm |
| **Eigenverbrauch (4 Kreise)** | **~2–3 W gesamt** | < 1 W Leerlauf + ~6–8 W Antriebe | ~8–10 W bei offenen Ventilen |
| **Smart Home / Lokalität** | **Lokal + App + Hue + EEBUS + API (`HCU1`)** | **Kein Smart Home / keine App** | Lokal + App + Hue + EEBUS (`HCU1`) |
| **Pumpe / C/O / Taupunkt** | Optional via `HmIP-MIOB` / `HmIP-WHS2` | **Direkt integriert (Relais 2 A, C/O, STW/TPW)** | Optional via `HmIP-WHS2` |
| **Erweiterung EG (7 Kreise)** | **Optimal** (1× 2. `FALMOT-C12` + 7× `VDMOT`) | Nur falls 230-V-Reglerkabel im EG liegen | Möglich (`FAL230-C10`) |

---

## 5. Stückliste & Katalog-Referenzen (DG + Ausblick EG)

Alle geplanten Komponenten sind bereits als **geplante Artikel (`planned: true`)** im Projektkatalog unter `homes/original/catalog/` angelegt:

### Paket Dachgeschoss (4 Heizkreise, 3 Räume)

| Pos. | Komponente | Art.-Nr. | Menge | Katalog-ID | Richtpreis (brutto)* |
|---|---|---|---|---|---:|
| 1 | Homematic IP Home Control Unit (`HmIP-HCU1`) | `160322A0` | 1 Stk | `tga-component:hmip-hcu1` | ca. 270–300 € |
| 2 | Homematic IP FBH-Controller 12-fach motorisch (`HmIP-FALMOT-C12`) | `153621A0` | 1 Stk | `tga-component:hmip-falmot-c12` | ca. 180–210 € |
| 3 | Homematic IP Stellantrieb motorisch inkl. VA80 (`HmIP-VDMOT`) | `153309A0` | 4 Stk | `tga-component:hmip-vdmot` | ca. 4 × 35–42 € (140–168 €) |
| 4 | Homematic IP Wandthermostat + Luftfeuchte (`HmIP-WTH-1`) | `156669A0` | 3 Stk | `tga-component:hmip-wth-1` | ca. 3 × 50–60 € (150–180 €) |
| 5 | Installationsmaterial (NYM-J 3×1,5 mm² ~1,5 m, Mini-Kabelkanal weiß, WAGO 221) | — | 1 Psch | Bestand / Baumarkt | ca. 15–25 € |
| | **Summe DG (Richtwert)** | | | | **ca. 755–883 €** |

*\*Hinweis: Unverbindliche Markt-Richtwerte; die `HmIP-HCU1` ist eine einmalige Investition für das gesamte Haus (inkl. Philips-Hue-Kopplung & späterem EG).*

### Ausblick: Erweiterung Erdgeschoss (`hk-eg-hkv`, 7 Heizkreise im Keller)
Später lässt sich der 7-fach Edelstahl-Verteiler im Keller (`skv-heizkreisverteiler-7`) nahtlos an derselben `HmIP-HCU1` nachrüsten:
- 1× `HmIP-FALMOT-C12` (7 von 12 Kanälen belegt, 5 Reserve)
- 7× `HmIP-VDMOT` (ebenfalls M30 × 1,5 / VA80 prüfen)
- 1× `HmIP-WTH-1` pro EG-Raumzone (Wohnzimmer, Küche, Bad EG, Flur)
- Optional: 1× `HmIP-MIOB` (Multi-IO-Box) oder EEBUS-Kopplung, falls zusätzlich eine direkte Wärmebedarfs-/Pumpenfreigabe an die Weishaupt-Wärmepumpe gewünscht wird.

---

## 6. Checkliste Inbetriebnahme (Reihenfolge)

1. **Hydraulik fertigstellen:** Druckprüfung abschließen, Manometer entfernen, Primärleitungen `wh-dg-wp-vl`/`rl` an linke Kugelhähne anschließen, alle 4 Kreise spülen und entlüften.
2. **Topmeter öffnen:** Alle 4 Durchflussmesser am unteren VL-Balken vollständig öffnen.
3. **Elektro-Vorbereitung (spannungsfrei schalten!):** FI/LS DG Bad abschalten, NYM-J 3×1,5 mm² ab `el-dg-bad-dose` sauber im Kanal oberhalb des HKV-Schranks zum Montageort des `HmIP-FALMOT-C12` führen.
4. **Mechanische Montage:** Die 4 weißen Bauschutzkappen am oberen RL-Balken abschrauben, beiliegende **VA80-Adapter** handfest auf die M30×1,5-Ventile schrauben und `HmIP-VDMOT` #1–#4 aufrasten.
5. **Verkabelung:** 4× RJ10-Stecker von oben in den Schrank führen und an `FALMOT-C12` Kanal 1 (`HK1`), Kanal 2 (`HK2`), Kanal 3 (`HK3`), Kanal 4 (`HK4`) einstecken; 230 V anklemmen und zuschalten (Controller führt automatische Adaptierfahrt aller 4 Ventile durch).
6. **Anlernen & Verknüpfen:** `HmIP-HCU1` einrichten, `FALMOT-C12` + 3× `HmIP-WTH-1` anlernen, Zonen zuweisen (Schlafzimmer → K1+K2, Bad DG → K3, Treppenzimmer → K4), automatischen hydraulischen Abgleich aktivieren und Heizkurve HK 1 an der Weishaupt-WP abstimmen.
