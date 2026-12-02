---
name: foto-kamera-schaetzen
description: Schätzt für reale Haus- und Renovierungsfotos in homes/<id>/house/photos/ die passende 3D-Kameraperspektive (pos, focus, zoom) anhand des Fotos und der Raum-/Wand-/Öffnungsgeometrie des DigitalTwin4PrivateHomes-Modells und schreibt das Ergebnis sauber mit source="ai" in photos.json. Aktivieren, wenn der Nutzer 3D-Kameraperspektiven für Fotos per KI vorab berechnen lassen möchte.
---

# Foto-Kameraperspektive für Haus 3D per KI schätzen

Dieser Skill berechnet für Fotos in `homes/<home>/house/photos/` eine plausible 3D-Kameraperspektive (`pos`, `focus`, `zoom`) im Koordinatensystem von `Haus 3D` (`/haus3d`), sodass der Nutzer sie dort direkt anspringen und bei Bedarf feinjustieren kann.

## Koordinatensystem (WICHTIG)

- **Grundriss (`house/storeys/*.json`):** `plan_x` nach Osten (+X), `plan_y` nach Süden (+Y), `plan_z` nach oben (+Z), Einheit **Meter**.
- **Haus 3D (`three.js` & `photos.json`):**
  ```
  [x, y_up, z] = [plan_x, plan_z, plan_y]
  ```
  - `pos`: Kamerastandort in Metern (typische Augenhöhe im Raum: `z_floor + 1.45` bis `1.65`; bei Boden-/Decken-/Dachfotos entsprechend tiefer/höher).
  - `focus`: Blickzielpunkt in Metern (z. B. Mitte der fotografierten Wand, Fenster, Tür oder TGA-Installation).
  - `zoom`: Optischer Zoom (Standard `1.0`; Weitwinkel-Handyfoto oft `0.7–0.9`, Tele/Detailaufnahme `1.3–2.5`).

## Ablauf

### 1. Kontext abrufen
Führe das Hilfsskript aus, um alle unverorteten Fotos (oder ein einzelnes Foto) zusammen mit Raum-Bounding-Boxes, Wänden und Öffnungen zu erhalten:

```powershell
& .env\Scripts\python.exe scripts/photo_camera_helper.py context --home original --missing
```
*(Für ein einzelnes Foto: `--photo <photo-id>`; für ein anderes Home: `--home <id>`.)*

### 2. Foto visuell analysieren
Lies jedes zu bearbeitende Foto über `read_file` anhand seines `abs_path` ein und bestimme:
- **Raum / Bereich:** Prüfe die bereits zugeordneten `rooms`/`areas` und den `comment` des Fotos.
- **Visuelle Anker:** Welche Wände, Ecken, Fenster, Türen, Dachschrägen, Treppen oder TGA-Leitungen sind sichtbar?
- **Standort (`pos`):** Wo stand die fotografierende Person im Raum (bzw. außerhalb des Hauses bei Fassaden-/Dachfotos)? Achte darauf, dass `pos` bei Innenaufnahmen **innerhalb** der Raum-Bounding-Box liegt (mind. ~0,25 m Abstand zur Wand, damit die Kamera nicht in einer Wand steckt).
- **Blickrichtung (`focus`):** Worauf zeigt die Bildmitte?
- **Sinnvolle 3D-Layer (`--layers-json`, optional):** Zeigt das Foto verdeckte Technik (z. B. Stromleitungen, Rohre, Wandheizung)? Dann kann optional `{"transp": true, "technik": {"elektrik": true}}` mitgegeben werden.

### 3. Kamera validiert speichern
Speichere die geschätzte Kamera immer über das Hilfsskript (niemals `photos.json` von Hand kaputtformatieren):

```powershell
& .env\Scripts\python.exe scripts/photo_camera_helper.py set-camera `
  --home original `
  --id p-a1b2c3d4e5 `
  --pos 4.10 1.55 8.80 `
  --focus 2.20 1.40 4.50 `
  --zoom 0.85 `
  --source ai `
  --confidence 0.78 `
  --note "Wohnzimmer: Blick von Südostecke Richtung Nordwestwand mit Fenster"
```

### 4. Abschlussbericht
Gib dem Nutzer eine kompakte Tabelle mit:
- Foto-ID & Titel/Datei
- Geschätzter Standort & Blickziel (`pos` → `focus`, `zoom`)
- Konfidenz (`0..1`) und kurze Begründung
- Hinweis, dass die Positionen in `/haus3d` im Tab **Fotos** (Badge `KI`) direkt geprüft und per **„Sicht aktualisieren“** bei Bedarf nachjustiert werden können.
