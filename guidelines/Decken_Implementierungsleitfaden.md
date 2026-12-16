# Implementierungsleitfaden: Decken

## 1. Ziel und Verwendung

Dieser Leitfaden spezifiziert die vollständige Funktion „Decken“ für Core und Web. Er ist eine eigenständige Arbeitsgrundlage für eine Weingärten-Version, in der diese Funktion noch nicht vorhanden ist. Zur Anwendung werden weder der Quellcode der hier beschriebenen Implementierung noch andere Markdown-Dateien oder die ursprünglich mitgelieferten Screenshots benötigt. Die Zielversion selbst darf und muss für die Integration bearbeitet werden.

Die drei unten enthaltenen textuellen Bildschirmvorlagen beschreiben die Screenshots einschließlich Anordnung, Beschriftungen, Farben und Bedienung. Sie sind bewusst ohne externe Bilddateien lesbar. Projektinterne Modulnamen dürfen an die Zielversion angepasst werden; Datenbedeutung, Verträge und Abnahmekriterien sind verbindlich.

**Ergebnis:** Eine Decke über einem Geschoss wird einmal als Tragkonstruktion geführt. Der getrennte Fußbodenaufbau des nächsthöheren Geschosses kann explizit zugeordnet werden. Der Benutzer kann Holz- und Betonbestand, mehrere Bereiche, Balken, Unterzüge, Aussparungen, Einschub und Schüttung bearbeiten, dauerhaft speichern und in Modell, 3D und Mengen auswerten.

**Sicherheit:** Geometrische Kontakte und Farben sind keine statischen Nachweise. Tragfähigkeit, zulässige freie Enden, Verbindungen, Bewehrung, Brandschutz und gegebenenfalls Schadstoffe sind fachlich gesondert zu prüfen.

## 2. Voraussetzungen und Grenzen

- Die Zielanwendung benötigt ein Haus mit Geschossen, Geschosshöhe und -lage, Wänden mit berechnetem Grundrisspolygon und Höhenbereich, Material- und Aufbaukatalog, JSON-Persistenz sowie eine Weboberfläche. Fehlt eine dieser Grundlagen, ist zunächst der entsprechende Adapter bereitzustellen.
- Falls noch kein Deckenmodell existiert, werden die in diesem Dokument beschriebenen Datenstrukturen und Berechnungen neu eingeführt. Bestehende Geschoss-, Boden-, Schacht-, Tragwerks- und Katalogdaten bleiben erhalten.
- Räumliche Werte werden in **Metern** gespeichert und berechnet; die Oberfläche zeigt Querschnitte, Abstände und Schichtdicken in **Zentimetern** an. Flächen sind m², Volumen m³. Koordinaten liegen im bestehenden Hauskoordinatensystem; es ist keine Ausrichtung nach Himmelsrichtungen erforderlich.
- Umriss und Bereiche sind rechtwinklig und achsparallel. Bereiche und neue Aussparungen sind Rechtecke; ein Deckenaußenumriss darf ein einfaches orthogonales, auch konkaves Polygon sein. Das Polygon enthält den Anfangspunkt nicht erneut als Schlusspunkt.
- Der Editor bearbeitet vorhandene Decken. Er erzeugt nicht automatisch eine neue Decke für ein leeres Geschoss. Abschnitt 4 beschreibt die einmalige Anlage einer Ausgangsdecke.
- Ein separates, abgehängtes Deckensystem lässt sich als nichttragende Bekleidung bzw. über das vorhandene Bekleidungssystem erfassen; dieser Editor berechnet keine eigenen Abhängungen oder Aufhänger.
- Gefachfüllung wird nur zwischen parallelen, rechteckigen Einzelbalken berechnet. Leisten für Einschubbretter werden nicht automatisch modelliert oder gezählt.
- Ein durchlaufender Balken kann über einem Unterzug liegen; ein Zwischenauflager wird nicht automatisch erkannt. Öffnungen erzeugen weder Wechsel noch Bewehrung oder automatisch getrennte Balken.
- Neue Konstruktionen dürfen nicht unvollständig als IFC exportiert werden. Der Export wird mit einem verständlichen Fehler gesperrt, solange die jeweiligen Objekte nicht vollständig unterstützt werden.

## 3. Fachliches Modell

### 3.1 Schichtenfolge und Zugehörigkeit

Von oben nach unten:

1. **Bodenaufbau:** eigenständiger Fußboden des nächsthöheren Geschosses, beispielsweise Estrich oder Belag. Keine zweite Tragkonstruktion erzeugen.
2. **Tragwerk:** Holzbalkenlage und gegebenenfalls Unterzüge oder eine Betonplatte. Eine Decke darf mehrere Bereiche unterschiedlicher Tragwerksart enthalten.
3. **Deckenaufbau:** Schichten bzw. Bekleidung an der Unterseite; beim Holzbalken beispielsweise Lattung und Gipskarton.

Die Decke gehört zum **unteren Geschoss**. Ein optionaler `floor_ref` verweist auf höchstens einen konkreten Fußboden im eindeutig nächsthöheren Geschoss. Mehrere Decken dürfen denselben Fußboden referenzieren; die Referenz erzeugt und verändert weder Fußboden noch Mengen. Kein nächsthöheres oder kein passender Boden: Zuordnung bleibt leer.

Alle Wände des unteren Geschosses – Außen- und Innenwände einschließlich Stirnseiten – sind mögliche geometrische Auflager. Ihre Anzeige behauptet keine Tragfähigkeit.

### 3.2 Bezugshöhen

- Geschosse besitzen `elevation` und `height`.
- `ceiling.z` ist relativ zum Geschossboden; fehlt sie, gilt `height`. Absolute Deckenbezugshöhe = `elevation + z`.
- Die Bezugshöhe ist Oberkante der untenliegenden Bekleidung und Unterkante der Deckenbalken bzw. der Betonplatte. Ein Bereich kann seine eigene geschossrelative `z` haben.
- `beam.z_offset` ist die Abweichung seiner Unterkante zur Deckenbezugshöhe. Ein dem Bereich zugeordneter Balken muss an dessen Bezugshöhe liegen.
- `girder.z_top` ist geschossrelativ. Seine absolute Oberkante muss für einen Balken-Endkontakt auf dessen Unterkante liegen.
- Bestandsschichten sind in `top_down`-Reihenfolge angegeben und werden ab ihrer jeweiligen Oberkante nach unten berechnet. Beton wächst von der Bezugshöhe um seine Dicke nach oben.

### 3.3 Bestand und neue Bereiche

Der nicht zugeordnete Rest ist ein eigener Bearbeitungskontext. Neue Bereiche ändern den Rest nicht implizit. Bestehende Balken bleiben erhalten und werden weder automatisch einem neuen Bereich zugeordnet noch kopiert. Sie bleiben beim Bearbeiten eines anderen Bereiches gestrichelt als Referenz sichtbar.

`base_structure` kann `existing` für unbestimmten Bestand, `wood` oder `concrete` sein. Ein ausdrücklicher Wechsel verändert nur die nicht anderweitig zugeordneten Flächen. In einem neuen Bereich ersetzt dessen Tragwerk dort das als `structure` klassifizierte Bestandstragwerk; `lining` bleibt bestehen und folgt der jeweiligen Bereichshöhe. Außerhalb dieser Flächen bleibt der Bestand unverändert. Unklare Schichtrollen müssen vor einem solchen Wechsel explizit festgelegt werden; `IfcCovering` gilt eindeutig als Bekleidung.

## 4. In eine Version ohne Deckenfunktion integrieren

1. Änderungen auf einer Kopie der Zielversion und mit einem isolierten Testhaus durchführen. Keine produktiven Hausdaten für Tests überschreiben.
2. Material- und Geschossschema um Abschnitt 5 ergänzen. Schema-, Referenz- und Geschäftsregelprüfung aktualisieren; unbekannte Eigenschaften nicht stillschweigend verwerfen.
3. Falls das Modell noch keine Decken kennt, `ceilings` als optionale Liste im unteren Geschoss hinzufügen. Fehlende Liste bedeutet keine Decke, nicht eine automatisch erstellte Decke. Bestehende Fußböden bleiben unverändert.
4. Für den ersten Test ein vorhandenes Geschoss mit geschlossenem Wandumriss und einen vorhandenen `slab`-Aufbau verwenden. Fehlt ein passender Aufbau, einen mit mindestens einer Schicht und einem existierenden Material in den Katalog aufnehmen. Eine Decke wie unten in `ceilings` des unteren Geschosses eintragen. Das Beispiel ist ein **Ausschnitt**, kein vollständiges Geschossdokument:

```json
{
  "id": "decke-eg",
  "name": "Decke EG",
  "assembly": "assembly:deckenbekleidung",
  "z": 2.75,
  "outline": [[0, 0], [6, 0], [6, 4], [0, 4]]
}
```

`assembly:deckenbekleidung` muss im Zielkatalog tatsächlich existieren; seine Schichten haben gültige Materialreferenzen und positive Dicken. Der Umriss muss zu den realen inneren Wandflächen passen. Alternativ `outline: "storey"` verwenden; dann muss der innere Wandring geschlossen und berechenbar sein. Ein ungültiger oder nicht geschlossener Umriss darf nicht erfunden werden.

5. Den Core so erweitern, dass Wände und bereits vorhandenes Geschosstragwerk vor den Decken berechnet werden. Danach Aussparungen, Schächte, Schichten, Bereiche, Balken, Unterzüge und Gefache berechnen.
6. Modellantwort, Materialverwendung, Mengen, 3D und Exportbegrenzung nach Abschnitt 9 ergänzen. Bereits vorhandene Geschossträger und Fußböden weiter nur an ihrer ursprünglichen Stelle zählen.
7. HTTP-Routen und Core-Kommandos aus Abschnitt 8 registrieren. Die bestehende Sperr-, Cache- und Datei-Infrastruktur verwenden oder gleichwertig implementieren.
8. Navigationseintrag und `/decken` mit Übersicht und Editor nach Abschnitt 10 ergänzen. Bei leerem Geschoss einen verständlichen Leerzustand anzeigen.
9. Tests nach Abschnitt 11 mit frischem isoliertem Modell ausführen. Erst danach die Zielanwendung neu starten und `/decken` aufrufen.

## 5. Persistenter Datenvertrag

### 5.1 Konventionen

IDs bestehen aus Kleinbuchstaben und Ziffern, optional durch einzelne Bindestriche getrennt: `^[a-z0-9]+(-[a-z0-9]+)*$`. Material- und Aufbaureferenzen sind `material:<id>` bzw. `assembly:<id>`. Referenzierte Objekte müssen existieren. IDs sind innerhalb ihrer jeweiligen Liste eindeutig.

Zahlen müssen endlich sein; keine booleschen Werte als Zahlen akzeptieren. Breiten, Höhen, Dicken, Abstände und Rohmateriallängen sind positiv. Ein Rechteckpolygon besteht aus vier eindeutigen Eckpunkten, geraden achsparallelen Kanten, positiver Fläche und ohne Selbstüberschneidung.

### 5.2 Geschoss und Decke

Ein Geschoss enthält `id`, `name`, `elevation`, `height`, `walls`, `rooms` und optional `ceilings`, `floors`, vorhandenes `structure` sowie die weiteren bereits existierenden Daten. Bestehende Pflichtfelder der Zielversion bleiben bestehen.

Jeder Eintrag in `ceilings` hat:

| Feld | Bedeutung |
|---|---|
| `id`, `assembly` | Pflicht; stabile ID und Referenz auf einen Aufbau der Kategorie `slab` |
| `name` | optionaler Anzeigename |
| `outline` | `\"storey\"` oder Polygon `[[x,y], ...]`; Standard ist innerer Umriss des Geschosses |
| `z` | optionale geschossrelative Bezugshöhe; Standard `height` |
| `floor_ref` | optional `{ \"storey\": \"...\", \"floor\": \"...\" }` |
| `joists` | optionale Balkenlage nach 5.3 |
| `openings` | optionale Liste von `{ \"id\", \"polygon\", \"area\"? }`; `area` ist eine Bereichs-ID |
| `layer_overrides` | optionale lokale Liste von `{ \"material\", \"thickness\", \"role\"? }`; Rolle `lining` oder `structure` |
| `base_structure` | optional `{ \"type\": \"existing\" }`, `{ \"type\": \"wood\" }` oder `{ \"type\": \"concrete\", \"material\", \"thickness\" }` |
| `areas` | optionale Bereichsliste nach 5.4 |
| `girders` | optionale Unterzugliste nach 5.5 |
| `infill` | optionale Gefachfüllung des nicht zugeordneten Restes nach 5.6 |

`floor_ref` enthält nur die zwei genannten IDs. `layer_overrides` ist nicht leer und hat dieselbe Anzahl und Reihenfolge wie der Katalogaufbau; Änderungen betreffen nur diese Decke, nie den gemeinsamen Katalogaufbau. Jede lokale Schicht braucht ein existierendes Material und positive Dicke. Betonmaterial muss im Katalog die Kategorie `Beton` haben. `existing` und `wood` enthalten keine Betonfelder.

### 5.3 Balkenlage und Einzelbalken

`joists` benötigt `material`, `width`, `height`, `spacing`, `direction`; optional `estimated`, `note`, `beams`. `direction` ist aus Kompatibilitätsgründen `west_east` oder `south_north` und bezeichnet die Modellachsen, nicht die tatsächliche Himmelsrichtung.

**Wichtige Unterscheidung:**

- `joists` fehlt: keine separate Balkenlage vorhanden.
- `joists` vorhanden, aber `beams` fehlt: bisherige automatisch verteilte Balkenlage berechnen.
- `beams: []`: ausdrücklich null Einzelbalken; niemals eine neue Lage generieren.
- `beams` mit Einträgen: ausschließlich diese Balken verwenden.

Jeder Einzelbalken enthält `id`, `polygon`, `material`, `width`, `height` und optional `z_offset`, `estimated`, `supports`, `free_ends`. `supports` enthält genau zwei Einträge: `null` oder `{ \"kind\": \"wall\" | \"girder\", \"id\": \"...\" }`; `free_ends` enthält genau zwei boolesche Werte. Ein Ende darf nicht gleichzeitig ein Auflager und eine Freigabe als frei besitzen.

Neues Katalogholz besitzt am Material das Objekt `timber_stock: { \"width\": 0.1, \"height\": 0.2, \"length\": 6.0 }`, alle Werte in Metern. Bei neu gezeichneten Balken und Unterzügen stammen Breite, Höhe und maximale Länge daraus; keine freie Querschnittseingabe. Pro Balken kann ein anderes Holz gewählt werden. Existierende Balken mit alten Maßen und ohne Katalogholz bleiben unverändert verwendbar, bis der Benutzer sie gezielt ändert. Eine neue Lage ohne vorherige `joists` erfordert für neue Balken entweder einen ausdrücklich gewählten Holzbestand oder eine Zuordnung zu einem Holzbereich.

### 5.4 Bereiche

Ein Bereich besitzt `id`, `name`, `polygon`, `type`, `z`, `beams`, `spacing`, `orientation`. `type` ist `wood` oder `concrete`, `orientation` ist `longitudinal` oder `transverse`, `spacing` positiv. `beams` enthält IDs der zugehörigen Einzelbalken, nicht deren Kopien. Ein Balken darf höchstens einem Bereich zugeordnet sein, muss diesen geometrisch überlappen und auf dessen Bezugshöhe liegen.

Ein Betonbereich enthält zusätzlich `concrete: { \"material\": \"material:...\", \"thickness\": 0.2 }`, aber weder Balken-IDs noch `infill`. Ein Holzbereich darf optional `infill` enthalten, aber kein `concrete`. Bereiche dürfen sich an Kanten berühren, nicht flächig überlappen. Ihre vier Kanten müssen lückenlos auf Wandflächen liegen; mehrere unmittelbar anschließende Wandsegmente dürfen zusammen eine Kante bilden.

### 5.5 Unterzüge

Ein neuer Unterzug hat genau `id`, `name`, `polygon`, `material`, `width`, `height`, `z_top`, `walls`. `walls` enthält die IDs von zwei **verschiedenen** Wänden in geometrischer Endreihenfolge. Unterzug und Katalogholz müssen in Breite, Höhe und maximaler Länge übereinstimmen. `height <= z_top <= Geschosshöhe`; die Endpunkte liegen an den angegebenen Wandflächen und innerhalb deren Höhenbereich. Eine Wandstirnseite ist zulässig.

Beispiel für ein Bauteil bei passenden Wandflächen `wand-links` und `wand-rechts`:

```json
{
  "id": "unterzug-1",
  "name": "Unterzug 1",
  "polygon": [[0, 1.95], [6, 1.95], [6, 2.05], [0, 2.05]],
  "material": "material:testholz",
  "width": 0.1,
  "height": 0.2,
  "z_top": 2.75,
  "walls": ["wand-links", "wand-rechts"]
}
```

Der Unterzug darf Aussparungen, relevante Schächte, andere Tragwerke, Deckenbalken und Beton nicht räumlich unzulässig überschneiden. Ein vorhandener Träger aus dem Geschosstragwerk kann im Editor als Auflager aktiviert werden, wird aber weder kopiert noch als neue dauerhafte Decken-Trägerzuordnung gespeichert.

### 5.6 Einschub und Schüttung

Das optionale Objekt ist `{ \"boards\": \"material:...\", \"fill\": \"material:...\", \"board_thickness\": 0.02, \"thickness\": 0.05 }`. Beide Materialien müssen existieren, beide Dicken positiv sein. Der Einschub liegt zwischen je zwei benachbarten Balken auf der höheren ihrer Unterkanten; darüber liegt die Schüttung. Einschub plus Schüttung müssen vollständig unter die niedrigere Balkenoberkante passen. Eine Gefachfläche muss tatsächlich existieren; mindestens zwei parallele, nicht überlappende rechteckige Einzelbalken sind erforderlich.

### 5.7 Migration und Erhaltung

Fehlende optionale Felder bleiben fehlend, soweit nicht ausdrücklich bearbeitet. Eine alte automatisch erzeugte Balkenlage muss vor dem ersten Speichern in geometrisch identische Einzelbalken überführt werden; Anzahl, Material, Maße, Höhe und Mengen bleiben erhalten. Unveränderte Altbalken ohne gespeicherte Kontakte dürfen erhalten bleiben, auch wenn sie in der Oberfläche rot erscheinen. Neue oder veränderte Balken müssen die Kontaktregeln erfüllen. Beim Löschen sämtlicher Balken `beams: []` speichern und keine automatische Regeneration auslösen.

## 6. Geometrie, Kontakte und Fehler

### 6.1 Grundregeln

- Rechtecke vollständig gegen den tatsächlichen Deckenpolygon-Umriss prüfen, nicht nur gegen dessen Bounding Box. Selbstüberschneidungen, Nullfläche, ungültige Zahlen und doppelte IDs ablehnen.
- Bereiche liegen vollständig innerhalb der Decke und überlappen einander nicht flächig. Prüfe jede der vier Seiten vollständig gegen die Vereinigung kollinearer Wandflächen. Toleranz der Wandabdeckung: 0,001 m.
- Für bestehende Schächte nur solche berücksichtigen, die **diese** Decke tatsächlich schneiden. Neue Aussparungen sind allgemeine rechteckige Öffnungen, etwa für Treppen, Schächte oder Installationen.
- Balken dürfen weder Betonbereiche noch neue Aussparungen oder relevante bestehende Schächte flächig schneiden. Betonrestfläche darf keine Balken schneiden. Kantenberührung ist keine Flächenüberschneidung; als Flächentoleranz `1e-6 m²` verwenden.
- Überlappende Aussparungen und Schächte dürfen bei der Flächenberechnung nicht mehrfach abgezogen werden. Öffnungen dürfen Bereichsgrenzen schneiden.
- Eine Öffnung mit `area` muss auf einen existierenden Bereich verweisen. Die Löcher verändern die Mengen aller von ihnen tatsächlich getroffenen Teilflächen.

### 6.2 Endkontakte

Ein rechteckiger Balken hat zwei Endpunkte in der Mitte seiner schmalen Stirnseiten, in aufsteigender Achsenrichtung sortiert. Der Benutzer kann den gesamten Balken verschieben oder jedes Ende einzeln ziehen:

| Darstellung | Bedeutung | Speicherbedingung |
|---|---|---|
| Rot | nicht verbunden und nicht ausdrücklich freigegeben | neu/geändert unzulässig |
| Grün | geometrischer Kontakt mit gewählter Wand oder senkrechtem Unterzug | Lage und Höhe serverseitig nachprüfen |
| Blau | vom Benutzer ausdrücklich als frei zulässig markiert | bewusste Freigabe, kein statischer Nachweis |

Ein Kontakt zur Wand liegt höchstens 0,002 m von deren Polygonkante entfernt und auf einer Höhe innerhalb des Wandbereichs, jeweils mit 0,002 m Toleranz. Ein Unterzugkontakt liegt höchstens 0,002 m von dessen Achse entfernt, hat dieselbe Höhe wie dessen Oberkante und steht senkrecht zur Unterzugachse. Wand- und Unterzugkontakte sind keine Berechnung einer Einbindetiefe oder eines Anschlussdetails.

Die Oberfläche bietet beim Ziehen ein Einrasten bis 0,35 m. Nach Wahl eines Kontakts das andere Freifeld desselben Endes zurücksetzen; beim Freigeben den Kontakt löschen. Nach Änderungen des Auflagers gespeicherte Kontakte bei jeder Neuberechnung erneut prüfen. Beim Löschen eines Unterzugs die zugehörigen Entwurfskontakte lösen und die Balkenenden wieder rot anzeigen.

### 6.3 Bereichsmagnetismus

Zwei gegenüberliegende Ecken ziehen. Für jede der vier Rechteckseiten die möglichen parallelen Wandflächen innerhalb von 0,30 m suchen. Kandidatenkombinationen anhand der kleinsten Gesamtabweichung sortieren; nur eine Kombination wählen, deren Seiten vollständig von Wandsegmenten abgedeckt sind und die vollständig innerhalb der Decke und ohne Bereichsüberlappung liegt.

Schon während des Ziehens eingerastete Vorschau und je Kante Status zeigen: Grün = lückenlos an Wand, Rot = nicht vollständig angeschlossen. Falls keine gültige Kombination existiert, die Vorschau trotzdem mit möglichst nahen Wänden zeigen, aber beim Loslassen keinen Bereich anlegen und den Grund ausgeben. Die Prüfung im Core unabhängig wiederholen.

### 6.4 Fehlerbehandlung

Ungültige Eingaben, fehlende Materialien, Überschneidungen, ungültige Auflager, fehlende Klassifikation oder veraltete Modellrevisionen führen zu konkreten Fehlermeldungen; es erfolgt **keine** teilweise Speicherung. Bei beschädigten gespeicherten neuen Konstruktionen Modellfehler ausgeben und Mengenberechnung verweigern statt Teilmengen als vollständig auszugeben. Der reine Konfliktcheck ersetzt nicht die vollständige Speicherprüfung und prüft insbesondere keine Statik.

## 7. Berechnungen

### 7.1 Flächenpartitionierung

1. Den rechtwinkligen Umriss in nicht überlappende Rechtecke zerlegen.
2. Die gültigen Bereiche als getrennte Teilflächen kennzeichnen; die übrige Fläche ist der Bestand.
3. Alle die Decke schneidenden Schacht- und Aussparungsrechtecke durch Mengen-Differenz ausschneiden. Überlappende Löcher nur einmal abziehen; ein Loch kann mehrere Bereiche schneiden.
4. `area_net` ist die Summe aller verbleibenden Teilrechtecke; `area_remainder` ist die Summe der nicht zugeordneten Rechtecke. Für jede Teilfläche dieselben Stücke für 3D und Mengen verwenden.
5. Bekleidung bleibt über Rest und Bereiche erhalten, jedoch mit der jeweiligen Höhenlage. Bestandstragwerk nur auf den nicht ersetzten Restflächen berücksichtigen. Neue Betonvolumen = Nettofläche des jeweiligen Betonbereichs mal Dicke.

### 7.2 Schichten, Balken und Unterzüge

Für eine unveränderte Schicht ist `Volumen = Nettofläche * Dicke`. Bei verschiedenen Bezugshöhen und Unterzugüberschneidungen wird jede Schicht in räumliche Teilstücke `slices: [{rects, z0, z1}]` zerlegt. In jedem Höhenintervall nur den tatsächlich vom Unterzug belegten Grundriss ausschneiden; Volumen = Summe aus Rechteckfläche mal Intervallhöhe. Sichtbare Unterseite korrekt nach vertikaler Verdeckung bestimmen.

Für einen expliziten Balken: `Länge = Polygonfläche / Breite`, `Volumen = Polygonfläche * Höhe`. Pro Balken dessen eigenes Material und dessen eigene Höhe verwenden. Bei einer automatischen Altbalkenlage die Balken im Umriss aus dem Sollraster erzeugen und am Umriss beschneiden; die resultierende Anzahl und das tatsächliche Raster im Modell ausgeben. Bereits explizite Balken niemals zusätzlich automatisch erzeugen.

Für die Altgenerierung die Ausdehnung **quer** zur Balkenrichtung bestimmen: `span = max - min`, `count = max(1, round(span / spacing))`, `spacing_actual = span / count`. Balkenmitte `i` liegt bei `min + (i + 0.5) * spacing_actual`. Ein Streifen der Balkenbreite wird mit dem Deckenpolygon geschnitten; leere Streifen entfallen. Anschließend für jedes resultierende Polygon Länge und Volumen wie oben berechnen. Die im Ziellaufzeitsystem für `round` verwendete Gleichstandsregel muss die Altimplementierung beibehalten; falls es keine Altimplementierung gibt, Rundung auf die nächste gerade Ganzzahl verwenden.

Unterzugvolumen = Grundrissfläche mal Höhe. Ein Unterzug wird in der Tragwerksmenge genau einmal als eigener Eintrag erfasst. Eine Bekleidungsschicht, die seinen Raum durchdringt, wird nur um das tatsächlich überlappende Volumen reduziert. Ein bereits im Geschosstragwerk enthaltener Balken wird nicht erneut als neuer Unterzug gezählt.

### 7.3 Gefache

Parallele Balken nach Querachse sortieren. Für jedes benachbarte Paar die Schnittmenge ihrer Längsausdehnungen und den freien Abstand zwischen den Balken bestimmen. Diese Rechtecke mit dem betreffenden Rest oder Holzbereich schneiden und andere Balken, Aussparungen und relevante Schächte abziehen. Nur positive verbleibende Flächen ausgeben.

Pro Teilfläche `Brettvolumen = Fläche * board_thickness` und `Schüttvolumen = Fläche * thickness`; Materialien separat summieren. Die Unterkante ist das Maximum der beiden Balkenunterkanten. Die Summe der Dicken darf die niedrigere Oberkante beider Balken nicht überschreiten.

## 8. Schnittstellen und Speicherung

HTTP: JSON per POST; ungültige Requestform oder Core-Fehler als HTTP 400 mit `{ \"error\": \"verständliche Meldung\" }`. Erfolgreiche Antworten unverändert als JSON ausgeben. Alle Identifikatoren vor Benutzung validieren; keine Pfade aus ungeprüften Eingaben bilden.

### 8.1 Fußbodenzuordnung

`POST /api/ceiling/floor` entspricht `CEILING_FLOOR_SAVE`:

```json
{
  "storey": "eg",
  "ceiling": "decke-eg",
  "expected": null,
  "floor_ref": { "storey": "dg", "floor": "boden-dg" }
}
```

`expected` ist der vorher gelesene Wert von `floor_ref`, einschließlich explizitem `null`. Ziel `null` entfernt die Zuordnung. Erfolg: `{ \"storey\": \"eg\", \"ceiling\": \"decke-eg\", \"floor_ref\": { \"storey\": \"dg\", \"floor\": \"boden-dg\" } }`. Unter Sperre Ist-Zuordnung mit `expected` vergleichen, nächsthöheres Geschoss und eindeutigen Boden prüfen, nur die betroffene Geschossdatei atomar ersetzen, Cache invalidieren. Bei veraltetem Wert zum Neuladen auffordern. Diese Speicherung ist unabhängig vom noch ungespeicherten Deckenentwurf.

### 8.2 Konfliktprüfung

`POST /api/ceiling/check` entspricht `CEILING_CHECK`:

```json
{
  "storey": "eg",
  "ceiling": "decke-eg",
  "areas": [],
  "beams": [],
  "openings": []
}
```

Alle drei Listen sind Pflicht. Ein Bereich im Prüfrequest enthält mindestens `id`, `type`, `polygon`; ein Balken und eine Aussparung mindestens `id`, `polygon`. Die Antwort ist bei Konflikten `{ \"valid\": false, \"errors\": [\"...\"] }`; bei Erfolg zusätzlich `area_net` und `area_remainder` in m², auf vier Dezimalstellen gerundet. Keine Daten ändern. Der Check umfasst Geometrie, Bereiche, Balken gegen Beton und Öffnungen sowie relevante Schächte, jedoch nicht die gesamte Speicher- oder Statikprüfung.

### 8.3 Konstruktion speichern

`POST /api/ceiling/joists` entspricht `CEILING_JOISTS_SAVE`. Pflicht sind `storey`, `ceiling`, `expected` als Modellrevision und `joists` als vollständiges Objekt mit expliziter `beams`-Liste oder `null`. Optional: `openings`, `layers`, `z`, `areas`, `girders`, `infill`, `base_structure`. `layers` wird als `layer_overrides` gespeichert. Fehlt ein optionales Feld, bleibt der vorhandene Wert erhalten. Explizites `infill: null` bzw. `base_structure: null` entfernt das jeweilige Feld; eine leere `girders`-Liste entfernt die Unterzüge.

Beispiel mit zwei freigegebenen Balken und Gefach, vorausgesetzt `material:testholz` besitzt `timber_stock` 0,1 × 0,2 × mindestens 2 m, alle weiteren Materialien existieren und die Decke liegt bei `z=2.75`:

```json
{
  "storey": "eg",
  "ceiling": "decke-eg",
  "expected": "<aktuelle HOUSE.revision>",
  "joists": {
    "material": "material:testholz",
    "width": 0.1,
    "height": 0.2,
    "spacing": 1.0,
    "direction": "west_east",
    "beams": [
      {
        "id": "balken-1",
        "polygon": [[1, 1], [3, 1], [3, 1.1], [1, 1.1]],
        "material": "material:testholz",
        "width": 0.1,
        "height": 0.2,
        "free_ends": [true, true]
      },
      {
        "id": "balken-2",
        "polygon": [[1, 2], [3, 2], [3, 2.1], [1, 2.1]],
        "material": "material:testholz",
        "width": 0.1,
        "height": 0.2,
        "free_ends": [true, true]
      }
    ]
  },
  "base_structure": { "type": "wood" },
  "layers": [
    { "material": "material:bekleidung", "thickness": 0.02, "role": "lining" }
  ],
  "areas": [],
  "openings": [
    { "id": "aussparung-1", "polygon": [[4, 2], [5, 2], [5, 3], [4, 3]] }
  ],
  "girders": [],
  "infill": {
    "boards": "material:einschub",
    "fill": "material:schuettung",
    "board_thickness": 0.02,
    "thickness": 0.05
  }
}
```

Die lokale Schichtliste muss zur Anzahl der Schichten des im Test verwendeten Aufbaus passen. Freie Enden sind hier nur für die technische Testgeometrie markiert, nicht als Tragfähigkeitsnachweis.

**Atomarer Ablauf:**

1. Eingaben und IDs prüfen; Sperre für den gesamten Lese-/Prüf-/Schreibvorgang erwerben.
2. Aktuelles Modell und Dateisignatur laden. `expected` mit der aktuellen, aus den relevanten Modelldaten abgeleiteten Revision vergleichen.
3. Geschoss und Decke eindeutig finden, Geschossdaten kopieren und nur die gewünschte Decke darin ändern. Bei bestehender Balkenlage darf `joists: null` die Lage nicht heimlich löschen; stattdessen eine ausdrückliche leere Balkenliste verlangen.
4. Schema, Materialreferenzen, Geometrie, Höhen, bestehendes Tragwerk, Unterzüge, Gefache, Schächte und Kontakte am vollständigen Kandidaten neu berechnen. Neue Balken ohne Bestandstragwerk müssen Holzbereichen zugeordnet sein, sofern nicht ausdrücklich Holz als Bestand gewählt ist.
5. Dateisignatur erneut vergleichen, um externe Änderungen während der Prüfung zu erkennen. Bei Konflikt ohne Schreibzugriff abbrechen.
6. Ein temporäres Dokument im selben Verzeichnis vollständig schreiben und atomar an Stelle der Geschossdatei setzen; Cache invalidieren. Erfolg `{ \"storey\": \"eg\", \"ceiling\": \"decke-eg\" }`. Alle anderen Decken und Geschossdaten unverändert erhalten.
7. Weboberfläche lädt nach Erfolg das Modell neu und stellt Geschoss- und Deckenauswahl wieder her. Bei Fehler bleibt der Entwurf erhalten.

## 9. Einbindung in bestehende Core- und Webfunktionen

### 9.1 Modellantwort und Validierung

Die Hausmodellantwort `HOUSE` enthält eine `revision`, die berechneten Geschosse und pro Geschoss `ceilings`. Jede berechnete Decke stellt mindestens bereit: `id`, `name`, `assembly`, `floor_ref`, `polygon`, `area`, `shaft_area`, `z_bottom`, `z_top`, `thickness`, `layers`, `joists`, `openings`, `areas`, `concrete_areas`, `girders`, `infill`, `base_structure` und die zugehörigen Invalid-Markierungen. Zusätzlich sind die unveränderten Quellen für Balkenlage und Gefach für verlustfreies Wiederherstellen bereitzustellen.

Berechnete Balken enthalten Polygon, Material, Maße, absolute `z0`/`z1`, Länge, Volumen, Kontakte und Freigaben; Unterzüge enthalten Footprint, Höhen, Maße, Volumen und Wand-IDs. Betonteile und Gefache enthalten ihre geometrischen Rechteckstücke und Materialvolumen. Schichten mit variierenden Höhen liefern `slices`. Deckenkoordinaten für den Editor nicht vorzeitig auf eine grobe Anzahl Dezimalstellen runden.

Für kompatible Konsumenten sind außerdem diese Feldnamen vorzusehen:

| Objekt | Berechnete Felder |
|---|---|
| Schicht | `index`, `material`, `thickness`, `z0`, `z1`, `volume`, gegebenenfalls `role`, `visible_area`, `rects`, `slices` |
| `joists` | `material`, `width`, `height`, `spacing`, `spacing_actual`, `direction`, `estimated`, `explicit`, `z0`, `z1`, `count`, `length`, `volume`, `beams` |
| `concrete_areas[]` | `id`, `name`, `rects`, `material`, `thickness`, `z0`, `z1`, `area`, `volume` |
| `girders[]` | `id`, `name`, `kind: "beam"`, `footprint`, `material`, `width`, `height`, `z0`, `z1`, `length`, `volume`, `walls` |
| `infill[]` | `area_id`, `boards`, `fill`, `rects`, `area`, `z0`, `board_thickness`, `thickness`, `board_volume`, `fill_volume` |

Ein Rechteck in `rects` hat die Form `[x, y, breite, länge]`. `area_id` ist bei einem Gefach im nicht zugeordneten Bestand `null`. Die Quelldaten heißen `joists_source` und `infill_source`; ungültige Konstruktionen sind mit `joists_invalid`, `openings_invalid`, `layer_overrides_invalid`, `areas_invalid`, `girders_invalid`, `infill_invalid` bzw. `base_structure_invalid` gekennzeichnet.

Globale Modellprüfung meldet unbekannte Referenzen und ungültige Decken. Katalog-/Verwendungsabfragen erfassen Materialien aus lokalen Schichten, Einzelbalken, Beton, Unterzügen und Gefachen sowie deren Aufbauten. Ein ungültiger Fußbodenverweis wird sichtbar als Fehler oder Warnung behandelt und nicht stillschweigend umgebogen.

### 9.2 Mengen

- Pro Decke Nettofläche, Volumen der Bekleidung/Bestandsschichten, Beton- und Gefachvolumen sowie Anzahl, Länge und Volumen der Balken ausweisen.
- Materialmengen pro tatsächlich verwendetem Material erfassen: Schichten, jeder Einzelbalken, Beton, Einschubbretter und Schüttung. Nicht pauschal das erste Balkenmaterial für alle Einzelbalken verwenden.
- `ceiling_volume` enthält Schichten, Beton, Einschub und Schüttung; `joist_volume` die Balken. Neue Unterzüge erscheinen einmal in den Tragwerkszeilen und in `structure_volume`. Sichtbare Unterseite nach den berechneten Teilflächen zählen.
- Ein referenzierter Fußboden bleibt bei seinen eigenen Mengen. Die reine Zuordnung verändert keine Mengen. Dezimalstellen der bestehenden BOM-Konvention folgen; erst am Ausgabeende runden.
- Ungültige gespeicherte neue Balken, Aussparungen, lokalen Schichten, Bereiche, Unterzüge, Gefache oder Bestandstragwerke sperren `BOM` mit Fehlermeldung statt unvollständiger Ergebnisse.

### 9.3 3D und IFC

In der Haus-3D-Ansicht Decke ein-/ausblendbar machen. Aus denselben Modellstücken zeichnen: Schichtslices auf ihren realen Höhen, individuelle Balken mit je eigenem Material, Betonrechtecke, Unterzüge und jeweils getrennte Einschub- und Schüttkörper. Aussparungen und Schächte müssen auch im 3D fehlen. Materialfarben, Auswahl und Hinweise an die bestehenden 3D-Konventionen anbinden. Keine zusätzlichen Kopien beim Anzeigen eines bereits im Geschosstragwerk vorhandenen Unterzugs.

IFC-Export ausdrücklich mit einer objektspezifischen Meldung ablehnen, wenn explizite Deckenbalken, Deckenöffnungen, lokale Schichten, Bereiche, Unterzüge, Gefache oder ein geändertes Bestandstragwerk vorhanden und noch nicht vollständig exportierbar sind. Vorhandene unterstützte Altdaten dürfen weiterhin über den bestehenden Export laufen; keine erfolgreiche, aber unvollständige IFC-Datei ausgeben.

## 10. Weboberfläche nach den drei Bildschirmvorlagen

### 10.1 Gemeinsames Layout und Übersicht

Die globale dunkle Seitennavigation bleibt bestehen; `Decken` ist blau als aktiv markiert. Der Inhaltsbereich nutzt links eine schmale, bei Desktopansicht sichtbare Geschoss-/Deckenliste und rechts eine breite Detailspalte. Oberhalb stehen `Decken` und „Bodenaufbau, Tragwerk und Deckenaufbau gemeinsam betrachten und bearbeiten.“ Ein Hinweis erläutert, dass die tragende Decke nur einmal erfasst wird.

Links: Auswahl `Geschoss`, Überschrift `Decken in diesem Geschoss` mit Anzahl, darunter auswählbare Karten mit Name, Fläche und Aufbauname. Die aktive Karte hat hellblauen Hintergrund und blauen linken Rand. Kein Geschoss oder keine Decke: verständlicher Leerzustand. Beim Wechsel mit ungesichertem Entwurf Bestätigung zum Verwerfen verlangen.

In der Übersicht rechts: Name, Geschoss, Nettofläche und Ober-/Unterkante; `Decke bearbeiten`; oberer Bodenaufbau und Zuordnung; Zusammenfassung von Balken, Beton und deckeneigenen Unterzügen; separate Liste vorhandener Tragwerksbalken; Deckenschichten und schematischer Schnitt. Die Bodenliste zeigt auch den Zustand ohne vorhandenen Boden.

### 10.2 Bildschirmvorlage 1: oberer Editorbereich

```text
┌ Geschoss ──────────┐  ┌ Editor · Decke EG ─────────── [Konflikte prüfen] [Decke speichern] [Entwurf verwerfen] ┐
│ [Erdgeschoss    v] │  │ ! Speicherung: Bereiche, Tragwerk, Unterzüge, Gefachfüllung, Höhe, Schichten und          │
│ Decken in diesem   │  │   Aussparungen werden gespeichert. Geometrieprüfung ersetzt keinen statischen Nachweis. │
│ Geschoss        3  │  │                                                                                         │
│ ▌ Decke EG         │  │ Bodenaufbau · Dachgeschoss                                                              │
│   Fläche · Aufbau  │  │ Erdgeschoss → Dachgeschoss; Zuordnung unabhängig vom Deckenentwurf                     │
│   weitere Decken   │  │ [Nicht zugeordnet / Fußboden wählen v] [Zuordnung speichern]                             │
└────────────────────┘  │                                                                                         │
                        │ Tragwerk · Bestand (nicht zugeordnet)                                                     │
                        │ [Tragwerksart: Holzbalkendecke / Betondecke v] [Bezugshöhe (m)        ]                 │
                        │ [Katalogholz für neue Balken und Unterzüge v] [Soll-Achsabstand (cm)] [Balkenrichtung v] │
                        │ Gefachfüllung · Einschub (Fehlboden)                                                     │
                        │ [ ] Einschub mit Schüttung   [Brettermaterial v] [Schüttmaterial v] [Brettdicke] [Höhe] │
                        │ Bestandsfläche ... · bestehende Schachtfläche ...                                        │
                        └─────────────────────────────────────────────────────────────────────────────────────────┘
```

Die Hinweisbox ist hellbeige mit orangefarbener linker Linie. Felder sind beschriftet und bei ungültigen Werten rot hervorgehoben. Der obere Boden kann separat gespeichert werden; bei fehlendem oberem Geschoss oder Boden ist dies klar anzuzeigen.

Im Holzmodus Katalogholz mit Name, Querschnitt und maximaler Länge wählen; `Soll-Achsabstand` in cm und `Balkenrichtung` als `Längs · entlang längerer Deckenachse` oder `Quer · entlang kürzerer Deckenachse`. Die Wahl bezieht sich auf die Bounding-Box-Achsen der aktiven Decke/des Bereichs: längere Achse = längs, bei Gleichstand x-Achse; sie verschiebt bestehende Balken nicht.

Jeder Balken und Unterzug besitzt eine eigene Katalogauswahl. Die letzte gültige Auswahl als benutzerspezifischen Browser-Default über Seitenwechsel und Neustart erhalten; einen im Katalog nicht mehr vorhandenen Default nicht verwenden. Im Betonmodus stattdessen Betonmaterial und `Plattendicke (cm)` anzeigen. Holz- und Betonentwurf während des Umschaltens getrennt erhalten; vor dem Speichern Kollisionen ablehnen.

Gefachfüllung über Checkbox aktivieren; dann Bretter- und Schüttmaterial, Brettdicke und Schütthöhe erfassen. Hinweis: Einschubbretter liegen auf seitlichen Leisten, die Leisten werden nicht automatisch erfasst; mögliche Schadstoffe fachlich prüfen. Unbestimmter Bestand bleibt als solcher sichtbar und wird nicht automatisch zu Holz oder Beton erklärt.

### 10.3 Bildschirmvorlage 2: grafischer Grundriss

```text
Grundriss · Balken und Aussparungen
Neuer Bereich · Tragwerksart  [Holzbalkendecke / Betondecke v]
[Balken verschieben / Auflager setzen] [Balken zeichnen] [Unterzug zeichnen]
[Aussparung zeichnen] [Bereich entlang Wänden zeichnen] [Gewählten Balken löschen]
┌───────────────────────────────────────────────────────────────────────────────────┐
│                  graue Außen- und Innenwände, auch Wandstirnseiten                 │
│                  ╔════════════════════════════════════════╗                       │
│                  ║ 🔴──────── brauner Balken ──────────🟢 ║                       │
│                  ║ 🔵──────── brauner Balken ──────────🟢 ║    violett: Schacht  │
│                  ║                  ▒ Unterzug ▒           ║                       │
│                  ╚════════════════════════════════════════╝                       │
└───────────────────────────────────────────────────────────────────────────────────┘
Deckenbereiche im Entwurf  [Bestand (nicht zugeordnet)] [Bereich ...] [×]
```

Der Grundriss ist ein maßstäbliches SVG oder gleichwertiger interaktiver Vektorplan: weißes Deckenpolygon, graue Wandkörper, braune Balken, violette bestehende Schächte und Unterzüge, rot hinterlegte neue Aussparungen. Unbearbeitete Balken anderer Bereiche sind gestrichelt und nicht direkt auswählbar. Aktiver Balken ist blau markiert. Werkzeugzustand ist blau hinterlegt; Werkzeugleiste bleibt beim Scrollen sichtbar.

- **Balken verschieben / Auflager setzen:** Balken anklicken und ziehen; Endmarkierung einzeln ziehen, um anzuschließen. Kontakte und Freigaben gemäß Abschnitt 6 anzeigen.
- **Balken zeichnen:** nur mit gültigem Katalogholz; Achse durch aktuelle Längs-/Querwahl vorgeben; Länge begrenzen. Neue Enden zunächst unverbunden, bis sie gezielt angeschlossen oder freigegeben werden.
- **Unterzug zeichnen:** quer zur gewählten Balkenrichtung von einer Wand zur anderen ziehen. Beide Enden rasten innerhalb 35 cm ein; Wandstirnseiten sind zulässig. Keine gleiche Wand an beiden Enden.
- **Aussparung zeichnen:** zwei gegenüberliegende Ecken eines Rechtecks ziehen; Eintrag anschließend entfernbar. Sie darf alle Nutzungen darstellen, nicht nur Treppen.
- **Bereich entlang Wänden zeichnen:** zunächst Tragwerksart für den neuen Bereich wählen, dann Rechteck mit Vorschau und Magnetismus aus Abschnitt 6.3 ziehen. Danach den Bereich als aktiven Kontext auswählen.
- **Gewählten Balken löschen:** ausgewählten Balken entfernen, auch nach vorherigem Verschieben; ohne Auswahl verständlichen Hinweis anzeigen. Kein Werkzeugwechsel darf den Löschknopf funktionslos machen.

Bestehende Schächte nur anzeigen, wenn sie diese Decke schneiden. Ein Hinweis stellt klar, dass Öffnungen Balken und Beton nicht automatisch konstruktiv lösen und Wechsel sowie Bewehrung gesondert geplant werden müssen.

### 10.4 Bildschirmvorlage 3: Listen und untere Editorbereiche

```text
Deckenbereiche im Entwurf
[Bestand (nicht zugeordnet)] [Holzbereich] [Betonbereich] ...
Hinweis zu 30-cm-Einrasten, grünen/roten Kanten, nicht überlappenden Bereichen und Bestandsbalken

Auflagerwände · Erdgeschoss (Geschoss unter der Decke)
┌───────────────────────────────────────────────────────────────────────────────────┐
│ Außenwand ...     Aufbau · Länge · Dicke       Auflager möglich · Tragfähigkeit ungeprüft │
│ Innenwand ...     Aufbau · Länge · Dicke       Auflager möglich · Tragfähigkeit ungeprüft │
└────────────────────────────── scrollbare Liste ─────────────────────────────────────┘

Unterzüge · Entwurf für diese Decke
┌───────────────────────────────────────────────────────────────────────────────────┐
│ Unterzug 1  Material / Querschnitt [Katalogholz v] [Entfernen]                     │
└───────────────────────────────────────────────────────────────────────────────────┘

Balkenenden · Auflagerkontakte
┌───────────────────────────────────────────────────────────────────────────────────┐
│ Balken 1 · Quer                                                                   │
│ Ende 1: nicht verbunden · unzulässig   Ende 2: an Wand ...                        │
│ [ ] Ende 1 als frei zulässig markieren   [ ] Ende 2 als frei zulässig markieren   │
│ Material / Querschnitt [Bestand oder Katalogholz v]                                │
│ Balken 2 ...                                                                      │
└────────────────────────────── scrollbare Liste ─────────────────────────────────────┘
```

Darunter `Deckenaufbau · Bestand` mit Material, Dicke und Rolle je Schicht; `Schnitt · schematisch` mit Boden oben, Holz oder Beton und Bekleidung unten; `Weitere Tragwerksbalken · Zuordnung ausprobieren` mit auswählbaren vorhandenen Trägern als mögliche Auflager. Gestrichelte vorhandene Träger erzeugen keine neuen Mengen. Die Unterzugliste zeigt alle neu für diese Decke angelegten Unterzüge bereichsübergreifend.

Rot, Grün und Blau zusätzlich als Text beschreiben; Farben allein reichen nicht. Die Vorschauskizze ist ausdrücklich schematisch, nicht maßstäblicher oder statischer Nachweis.

### 10.5 Bedienqualität

Formulare und Schaltflächen benötigen sichtbare Beschriftungen, Tastaturbedienung und sinnvolle Fokusfolge; Status- und Fehlermeldungen werden für Hilfstechnologien angekündigt. Text und Materialien aus Daten müssen bei HTML-Ausgabe maskiert werden. Auf schmalen Bildschirmen wird die linke Auswahl über dem Detailbereich angeordnet, Felder und Werkzeugknöpfe umbrechen. Ungesicherte Änderungen beim Verlassen oder Wechseln bestätigen.

## 11. Verbindliche Abnahme und Testdaten

Alle Tests mit einer isolierten Kopie ausführen. Prüfe sowohl Core-Aufrufe als auch HTTP-Adapter und eine echte Browserinteraktion mit Speichern, Neuladen und 3D. Produktive Daten dürfen nicht geändert werden.

### 11.1 Rechenbeispiel mit konkreten Sollwerten

Ein Testgeschoss besitzt `elevation=0`, `height=2.75`, eine Decke mit Umriss `[[0,0],[6,0],[6,4],[0,4]]`, einer 0,02 m starken Bekleidungsschicht sowie die Konstruktion aus Abschnitt 8.3. Kein Schacht, keine Bereiche und keine weiteren Decken/Träger. Das verwendete Holz ist mindestens 2 m lang. Alle Testmaterialien existieren.

Für ein neu angelegtes isoliertes Testhaus können folgende Katalogobjekte verwendet werden. Die Liste ist eine Transportdarstellung: Jedes Objekt als eigenständigen Materialdatensatz unter seiner `id` ablegen; die Zielversion behält ihre übrigen notwendigen Katalog- und Hausdaten. Das Aussehen dient nur dem Test und ist keine Materialeignungsaussage:

```json
[
  {
    "id": "testholz", "name": "Testholz", "category": "Holz",
    "appearance": { "color": "#b78651" },
    "timber_stock": { "width": 0.1, "height": 0.2, "length": 6.0 }
  },
  {
    "id": "bekleidung", "name": "Testbekleidung", "category": "Platten",
    "appearance": { "color": "#eeeeee" }
  },
  {
    "id": "einschub", "name": "Testeinschub", "category": "Holz",
    "appearance": { "color": "#79552f" }
  },
  {
    "id": "schuettung", "name": "Testschüttung", "category": "Baustoffe",
    "appearance": { "color": "#b9a895" }
  },
  {
    "id": "testbeton", "name": "Testbeton", "category": "Beton",
    "appearance": { "color": "#999999" }
  }
]
```

Aufbau `assembly:deckenbekleidung` als eigenen Katalogdatensatz ablegen:

```json
{
  "id": "deckenbekleidung",
  "name": "Test-Deckenbekleidung",
  "category": "slab",
  "layer_order": "top_down",
  "ifc": { "entity": "IfcCovering", "predefined_type": "CEILING" },
  "layers": [{ "material": "material:bekleidung", "thickness": 0.02 }]
}
```

Die Decke aus Abschnitt 4 im Testgeschoss anlegen; dessen ID ist für den Request `eg`. Für die Kontakt- und Bereichstests zusätzlich Wände mit real berechneten Flächen entlang aller benötigten Kanten und gegebenenfalls Zwischenwänden sowie ein darüberliegendes Geschoss `dg` mit einem Fußboden `boden-dg` einrichten. Für den ersten Mengenfall müssen sich die Wände nicht mit den frei markierten Balkenenden decken.

| Größe | Erwartet |
|---|---:|
| Bruttofläche | 24 m² |
| Aussparung | 1 m² |
| Nettofläche und Restfläche | je 23 m² |
| Zwei Balken à 2 × 0,1 × 0,2 m | je 0,04 m³, zusammen 0,08 m³ |
| Gefach zwischen `y=1.1` und `y=2` über 2 m | 1,8 m² |
| Einschubbretter 0,02 m | 0,036 m³ |
| Schüttung 0,05 m | 0,09 m³ |
| Bekleidung 0,02 m | 0,46 m³ |
| Deckenvolumen ohne Balken | 0,586 m³ |
| Balkenvolumen separat | 0,08 m³ |

Nach Speichern und Neustart sind beide Balken, alle Maße, Freigaben, die Öffnung und beide Gefachmaterialien wieder vorhanden. `HOUSE`, `BOM`, Plan und 3D zeigen dieselbe Geometrie. Der reine Fußbodenlink verändert keine dieser Mengen. Die Sollwerte gelten nur für das isolierte Modell ohne weitere Materialien oder Bauteile; Projekt-Gesamtsummen entsprechend um vorhandene Mengen bereinigen.

### 11.2 Funktionale Tests

1. **Altbestand:** automatisch erzeugte Balkenlage laden, ohne Geometrieveränderung speichern, neu laden; Anzahl und Materialvolumen unverändert. `beams: []` ergibt null Balken. Eine alte Decke ohne Balken und ohne Bereiche bleibt unverändert.
2. **Zuordnung:** Boden im eindeutig nächsthöheren Geschoss zuordnen und entfernen; andere/nicht existente Geschosse und Böden ablehnen. Zwei Decken dürfen denselben Boden referenzieren. Ein veraltetes `expected` darf nichts überschreiben.
3. **Balkenmaterial:** zwei Hölzer mit unterschiedlichen Querschnitten an zwei Balken wählen; Mengen je Material prüfen. Zu lange neue Balken und ungültige Querschnitte ablehnen. Letzte gültige Auswahl nach erneutem Öffnen als Default vorfinden; Altmaße ohne Materialwahl erhalten.
4. **Kontakte:** ein Ende an einer Wand, eins an einem senkrechten Unterzug anschließen; grün. Unverbundenes neues Ende rot und beim Speichern blockiert. Explizit freigegebenes Ende blau. Falsche Wand, paralleler Unterzug und falsche Höhe werden serverseitig abgelehnt. Nach Entfernen eines Unterzugs den Kontakt lösen. Unveränderten Altbalken ohne Kontakte erhalten.
5. **Editorwerkzeug:** Balken auswählen, verschieben, erneut auswählen und löschen. Nach Neuladen bleibt er entfernt; die übrigen Balken bleiben bestehen. Alle Wände des unteren Geschosses und Wandstirnseiten sind sichtbar.
6. **Magnetismus:** Rechteck mit bis zu 0,30 m Abstand auf Wände ziehen und vier grüne, vollständig abgedeckte Kanten erhalten. Zwei lückenlos anschließende Segmente unterstützen eine Seite; Wandlücke, außerhalb liegendes Rechteck und Flächenüberlappung verhindern die Anlage. Beim Ziehen partielle rote/grüne Kanten zeigen.
7. **Gemischte Bereiche:** Holz- und Betonbereich an unterschiedlichen gültigen Höhen anlegen; vorhandene Balken außerhalb neuer Bereiche bleiben unverändert. Bekleidung hat je Bereich die richtige Höhe, Bestandstragwerk nur im Rest. Fläche, Schicht- und Betonvolumen sowie 3D-Slices prüfen. Nicht klassifizierte Bestandsschichten verhindern die Ersetzung.
8. **Wechsel:** Holz zu Beton mit vorhandenen Balkenkollisionen ablehnen; nach ausdrücklichem Entfernen der kollidierenden Balken speichern. Zurück zu Holz ohne Balken auf vorhandener Restfläche ablehnen; mit gültigem Balken speichern. Keine stillschweigende Zerstörung von Bestand.
9. **Aussparungen und Schächte:** allgemeine Öffnung speichern und entfernen; Balkenüberschneidung mit Öffnung, Beton oder tatsächlichem Deckenschacht blockieren. Außerhalb der Decke liegenden bzw. anderen Geschossen zugeordneten Schacht nicht fälschlich als Deckenkollision behandeln. Überlappende Öffnungen/Schächte einmalig abziehen; bereichsübergreifende Öffnung korrekt aufteilen.
10. **Unterzüge:** zwei verschiedene Wandauflager einschließlich Stirnseite, Katalogmaße, Länge und Höhen prüfen. Konflikte mit anderem Tragwerk, Aussparungen, Beton und Balken ablehnen. Durchlaufender Balken erhält nicht automatisch ein Zwischenauflager. Neuer Unterzug erscheint einmal in 3D und einmal in Tragwerksmengen; Schichtschnitt nur im tatsächlichen Überlappungsvolumen.
11. **Gefache:** mindestens zwei parallele Rechteckbalken; Materialien und positive Dicken erforderlich. Überlappende, nicht parallele oder ungültige Balken und zu hohe Füllung ablehnen. Fremdbalken, Aussparungen und Schächte ausschneiden. Einschub und Schüttung getrennt im Modell, in 3D und in Materialmengen ausweisen.
12. **Transaktion:** veraltete Modellrevision, parallel geänderte Datei, ungültige Daten und unbekannte Referenzen führen zu Fehler und unveränderter Geschossdatei. Nach erfolgreicher Speicherung bleibt eine zweite Decke einschließlich ihrer Schichten unverändert. JSON ist nach Prozessneustart lesbar.
13. **Fehler und Export:** absichtlich ungültigen gespeicherten Kontakt oder unbekanntes Material in Testdaten herstellen; Modellfehler und BOM-Sperre prüfen. Für jeden in 9.3 genannten neuen Datentyp eine ausdrückliche IFC-Sperre nachweisen.
14. **Oberfläche:** alle drei Bildschirmvorlagen, Auswahl, verständliche Leerzustände, Fehlermeldungen, Abbruch, Schichteditor, Schnitt und kleine Fenstergröße prüfen. Eine ungültige gespeicherte Konstruktion nicht ohne Fehlermeldung als gültigen Entwurf öffnen.

## 12. Fertigstellung

Die Funktion gilt erst als fertig, wenn Datenmodell, Migration, Berechnung, alle drei HTTP-Routen, Editor, Mengen, 3D, Materialverwendung und IFC-Sperre integriert sind und die obigen Prüfungen erfolgreich waren. Die Anwendung muss nach einem Neustart `/decken` ausliefern und gespeicherte Daten unverändert wieder einlesen. Geometrische Ergebnisse sind unabhängig von der später erforderlichen fachlichen Tragwerksplanung.
