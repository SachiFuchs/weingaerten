"""Page /haus3d: the three.js view of the house."""
import logging
import os
from typing import Any, Dict

from ..constants import LIBRARY_FILES
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext
from .photo_ref_collector import PhotoRefCollector

logger = logging.getLogger(__name__)

TITLE, URL = "Haus 3D", "/haus3d"
# short checkbox labels of the storeys
SHORT_NAMES = {"Erdgeschoss": "EG", "Dachgeschoss": "DG", "Obergeschoss": "OG", "Kellergeschoss": "KG"}
IMPORT_MAP = ('<script type="importmap">{"imports":{"three":"/lib/three.module.js",'
              '"three/addons/OrbitControls.js":"/lib/OrbitControls.js"}}</script>')
# the 3D page is a flex row: 3D column | splitter | detail panel (full height, sticky)
WIDE_MAIN = ('<style>main{max-width:none;padding:0}'
             '#row3d{display:flex;flex-wrap:nowrap;align-items:flex-start}'
             '#view3d{flex:1;min-width:320px;padding:2rem}'
             '.opt3d{display:inline-block;vertical-align:top;border:1px solid #ccc;margin:0 .6rem .6rem 0;padding:.2rem .7rem .4rem}'
             '.opt3d legend{font-size:.85em;color:#666;padding:0 .3rem}.opt3d label{margin-right:.6rem;white-space:nowrap}'
             '.opt3d button{margin-left:.4rem;padding:.15rem .5rem;cursor:pointer}'
             '.opt3d button.saved{background:#E8F5E9;border:1px solid #2E7D32;color:#2E7D32}'
             '.opt3d select{padding:.15rem .4rem;min-width:10rem;max-width:18rem}'
             '#standort-dlg{border:1px solid #cbd5e1;border-radius:6px;padding:1rem 1.2rem;min-width:18rem;box-shadow:0 8px 24px rgba(0,0,0,.18)}'
             '#standort-dlg::backdrop{background:rgba(15,23,42,.35)}'
             '#standort-dlg h3{margin:0 0 .6rem;font-size:1rem}'
             '#standort-dlg input{width:100%;box-sizing:border-box;padding:.35rem .5rem;margin-bottom:.6rem}'
             '#standort-dlg .dlg-err{color:#B71C1C;font-size:.85em;min-height:1.1em;margin-bottom:.4rem}'
             '#standort-dlg .dlg-actions{display:flex;justify-content:flex-end;gap:.5rem}'
             '#split3d{flex:none;width:16px;align-self:stretch;cursor:col-resize;background:#E0E0E0;display:none}'
             '#detailtoggle{position:sticky;top:45vh;width:16px;padding:8px 0;border:0;background:#1C69D4;color:#fff;'
             'font-size:11px;line-height:1.1;cursor:pointer;white-space:normal;word-break:break-all}'
             '#detail3d{flex:none;position:sticky;top:0;height:100vh;overflow:hidden;display:none;flex-direction:column;background:#fff}'
             '#detail3d iframe{width:100%;height:100%;border:0;flex:1}'
             '#below3d{display:flex;gap:1rem;align-items:flex-start;margin-top:1rem}'
             '.box3d{flex:1;min-width:0;border:1px solid #ccc;padding:.3rem .8rem}'
             '.box3d summary{cursor:pointer;font-weight:bold;padding:.2rem 0}'
             '.box3d table{border-collapse:collapse}.box3d td{padding:.15rem .8rem .15rem 0;vertical-align:top}'
             '#hud3d{position:absolute;right:18px;bottom:20px;pointer-events:none;z-index:5;background:rgba(255,255,255,.9);'
             'border:1px solid #cbd5e1;border-radius:8px;padding:6px 8px 4px;box-shadow:0 2px 8px rgba(0,0,0,.14);'
             'opacity:0;transition:opacity .12s ease;text-align:center}'
             '#hud3d.on{opacity:1}#hud3d svg{display:block;width:96px;height:112px}'
             '#hud3d .hudlbl{font-size:11px;color:#334155;margin-top:2px;font-weight:600}'
             '#hud3d .arr{opacity:.38;transition:opacity .08s,filter .08s}'
             '#hud3d .arr.hi{opacity:1;filter:drop-shadow(0 0 2.5px rgba(229,57,0,.75))}'
             '#hud3d .arr.hi .shaft{stroke:#D84315;fill:none}#hud3d .arr.hi .head{stroke:#D84315;fill:#FF5722}'
             '#hud3d .arr.hi text{fill:#B71C1C;font-weight:700}'
             '#hud3d .wheel.hi{fill:#1C69D4;stroke:#0B3D91;stroke-width:1.8;filter:drop-shadow(0 0 2.5px rgba(28,105,212,.8))}'
             '#hud3d .head3d{transition:transform .12s ease}#hud3d .face3d{transition:transform .08s ease}'
             '#star3d{position:absolute;left:0;top:0;transform:translate(-50%,-50%);pointer-events:none;z-index:5;'
             'font-size:30px;line-height:1;color:#FFC400;text-shadow:0 0 2px #000,0 0 6px rgba(0,0,0,.55);'
             'opacity:0;transition:opacity .12s ease}#star3d.on{opacity:1}'
             '#copytoast3d{position:absolute;left:50%;bottom:18px;transform:translateX(-50%);pointer-events:none;z-index:6;'
             'background:rgba(15,23,42,.88);color:#fff;font-size:13px;padding:6px 12px;border-radius:6px;'
             'box-shadow:0 2px 8px rgba(0,0,0,.22);opacity:0;transition:opacity .15s ease;white-space:nowrap}'
             '#copytoast3d.on{opacity:1}'
             '#tip.live{pointer-events:auto}.tiplinks a{display:inline-block;margin:4px 8px 0 0;color:#1C69D4;cursor:pointer}</style>')
# user guide of the 3D view (expandable box right of the legend)
GUIDE_ROWS = (("Rechte Maustaste ziehen", "bewegen: vor / zurück (Maus vor / zurück) und rechts / links"),
              ("Rechte Maustaste + Mausrad", "runter / hoch (0,25 m je Raste)"),
              ("Linke Maustaste ziehen", "umschauen: Blick rechts / links drehen, Maus vor = Blick runter, zurück = rauf"),
              ("Linke Maustaste + Mausrad", "Kopf links / rechts neigen"),
              ("Beide Maustasten ziehen", "auf dem Radius um den Mittelpunkt ★ kreisen (markiertes Objekt, sonst Bildmitte)"),
              ("Mausrad", "Ansicht zoomen (+ / −, optischer Zoom)"),
              ("Doppelklick links", "Horizont gerade stellen (sofern das Objekt keine eigene Doppelklick-Aktion hat)"),
              ("Doppelklick rechts", "Augenhöhe 1,60 m über dem Boden des aktuellen Geschosses"),
              ("Pos1 / R", "Kamera und Zoom auf gespeicherte Standardansicht (sonst Gesamtansicht) zurücksetzen"),
              ("Standort (Speichern / Als Standard / Dropdown / Löschen)", "Aktuellen Standort (Ort, Blickrichtung, Zoom) benannt oder als Standard-/Initialansicht im aktiven HOME speichern, anspringen oder löschen"),
              ("Maus über Objekt", "Hinweisfeld; kurz stehen lassen = Feld friert ein, Links klickbar"),
              ("Klick auf TGA-Bauteil", "markiert das TGA-Bauteil; ein zweiter Klick markiert enthaltene Unterelemente (z. B. Sicherung)"),
              ("Strg+C über Material", "kopiert den eindeutigen Materialnamen in die Zwischenablage"),
              ("Link im Hinweisfeld", "öffnet das Objekt im Detailfenster rechts"),
              ("Doppelklick auf Fenster / Tür", "öffnet das Bauteil im Katalog"),
              ("Esc", "schließt das Hinweisfeld"),
              ("Ecke unten rechts ziehen", "Höhe der Ansicht ändern"))
GUIDE = ('<details class="box3d" id="guide3d" open><summary>Bedienung 3D-Ansicht</summary><table>%s</table></details>'
         % "".join('<tr><td><b>%s</b></td><td>%s</td></tr>' % row for row in GUIDE_ROWS))
# technical systems of the box "Technik": (checkbox id, label, tuple of storey / house / installation trade keys)
TECHNIK = (("heizung3d", "Heizung", ("heating", "wall_heating")),
           ("abwasser3d", "Abwasser", ("waste_water",)),
           ("zuwasser3d", "Zuwasser", ("water_supply",)), ("elektrik3d", "Elektrik", ("electrical",)))


class Haus3dPage:
    """Renders the 3D page; the scene itself is built in the browser by `haus3d.js`."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self) -> str:
        """Return the page HTML (a hint instead of the canvas if three.js is missing)."""
        context = self._context
        house = context.house_or_none()
        if house is None:
            return context.core_missing_page(TITLE, URL, TITLE)
        body = ['<div id="row3d"><div id="view3d"><h1>Haus 3D</h1><p class="sub">Maus: bewegen (rechts ziehen, rechts + Rad = hoch / runter), umschauen (links ziehen, links + Rad = Kopf neigen), umkreisen (beide Tasten), zoomen (Rad) – '
                'Höhe der Ansicht: Ecke unten rechts ziehen</p>',
                '<div>%s%s%s%s</div>' % (self._storey_fieldset(house), self._technik_fieldset(house),
                                          self._details_fieldset(), self._standort_fieldset())]
        if not self._libraries_present():
            body.append('<p class="bad">three.js fehlt – weingaerten-web ausführen</p></div></div>')
            return context.model_page(TITLE, URL, "".join(body), house)
        body.append('<div id="scene3d" style="position:relative;width:100%;resize:vertical;overflow:hidden;'
                    'min-height:240px;max-height:129vh;background:#EEF2F6;border:1px solid #ccc">'
                    '</div>')
        body.append('<div id="below3d"><details class="box3d" open><summary>Legende Materialien</summary>'
                    '<div id="legend3d"></div></details>%s</div></div>' % GUIDE)
        body.append('<div id="split3d"><button id="detailtoggle" type="button" title="Details ein-/ausklappen">&lt;|&gt;</button></div>'
                    '<div id="detail3d"><div id="detailtabs3d" class="panel-tabs">'
                    '<button type="button" class="ptab on" data-tab="details">Details</button>'
                    '<button type="button" class="ptab" data-tab="photos">Fotos <span id="photocnt3d"></span></button></div>'
                    '<div id="detailpane3d" class="panel-pane on"><div id="photodetail3d" class="pd3d" style="display:none"></div>'
                    '<iframe id="detailframe" title="Details" '
                    'srcdoc="&lt;p style=&quot;font-family:sans-serif;color:#666;padding:1rem&quot;&gt;Objekt anklicken&lt;/p&gt;">'
                    '</iframe></div><div id="photopane3d" class="panel-pane"></div></div></div>')
        viewpoints = context.viewpoints.list_viewpoints() if context.viewpoints is not None else []
        default_viewpoint = context.viewpoints.get_default() if context.viewpoints is not None else None
        photos = context.photos.list_photos() if context.photos is not None else []
        photo_refs = PhotoRefCollector.collect(context, house)
        body.append('<dialog id="standort-dlg"><form method="dialog" id="standort-form">'
                    '<h3>Standort speichern</h3>'
                    '<input type="text" id="standort-name" maxlength="80" placeholder="Name des Standorts (z. B. Wohnzimmer Nord)" autocomplete="off">'
                    '<div class="dlg-err" id="standort-err"></div>'
                    '<div class="dlg-actions">'
                    '<button type="button" id="standort-cancel">Abbrechen</button>'
                    '<button type="submit" id="standort-ok">Speichern</button>'
                    '</div></form></dialog>')
        body.append('<script type="application/json" id="house">%s</script>' % HtmlTools.embed_json(house))
        body.append('<script type="application/json" id="viewpoints">%s</script>' % HtmlTools.embed_json(viewpoints))
        body.append('<script type="application/json" id="defaultviewpoint">%s</script>' % HtmlTools.embed_json(default_viewpoint))
        body.append('<script type="application/json" id="housephotos">%s</script>' % HtmlTools.embed_json(photos))
        body.append('<script type="application/json" id="housephotorefs">%s</script>' % HtmlTools.embed_json(photo_refs))
        body.append('<script type="application/json" id="smarttga">%s</script>' % HtmlTools.embed_json(self._smart_tga_meta(context)))
        body.append('<script>%s</script>' % context.assets.text("tip.js"))
        body.append('<script>%s</script>' % context.assets.text("detail3d.js"))
        body.append('<script>%s</script>' % context.assets.text("waste3d.js"))
        body.append('<script>%s</script>' % context.assets.text("water3d.js"))
        body.append('<script>%s</script>' % context.assets.text("electric3d.js"))
        body.append('<script>%s</script>' % context.assets.text("tga_model3d_geom.js"))
        body.append('<script>%s</script>' % context.assets.text("parts3d.js"))
        body.append('<script>%s</script>' % context.assets.text("room3d.js"))
        body.append('<script>%s</script>' % context.assets.text("wallheat3d.js"))
        body.append('<script>%s</script>' % context.assets.text("railing3d.js"))
        body.append('<script>%s</script>' % context.assets.text("photos3d.js"))
        body.append('<script>%s</script>' % context.assets.text("photopanel3d.js"))
        body.append('<script type="module">%s</script>' % context.assets.text("haus3d.js"))
        return context.model_page(TITLE, URL, "".join(body), house, IMPORT_MAP + WIDE_MAIN)

    @staticmethod
    def _storey_fieldset(house: Dict[str, Any]) -> str:
        return ('<fieldset class="opt3d"><legend>Stockwerke</legend>%s'
                '<label><input type="checkbox" id="decke3d"> Decke</label>%s%s</fieldset>'
                % (Haus3dPage._storey_boxes(house), Haus3dPage._roof_structure_box(house),
                   Haus3dPage._roof_covering_box(house)))

    @staticmethod
    def _technik_fieldset(house: Dict[str, Any]) -> str:
        # one checkbox per technical system, active when a storey, house block or installed part of that trade exists
        storeys = house.get("storeys") or []
        parts = (house.get("installation") or {}).get("parts") or []
        part_trades = {p.get("trade") for p in parts if p.get("trade")}
        boxes = []
        for box_id, label, keys in TECHNIK:
            if any(any(s.get(key) for s in storeys) or Haus3dPage._present(house.get(key)) or key in part_trades
                   for key in keys):
                boxes.append('<label><input type="checkbox" id="%s" checked> %s</label>' % (box_id, label))
            else:
                boxes.append('<label title="noch nicht vorhanden"><input type="checkbox" disabled> %s</label>' % label)
        return '<fieldset class="opt3d"><legend>Technik</legend>%s</fieldset>' % "".join(boxes)

    @staticmethod
    def _present(value: Any) -> bool:
        # the installation block always exists; it counts only with placed parts
        if isinstance(value, dict) and "parts" in value and "catalog" in value:
            return bool(value["parts"])
        return bool(value)

    @staticmethod
    def _details_fieldset() -> str:
        return ('<fieldset class="opt3d"><legend>Details</legend>'
                '<label><input type="checkbox" id="tragend3d"> Tragend</label>'
                '<label><input type="checkbox" id="geplant3d"> Geplant</label>'
                '<label><input type="checkbox" id="transp3d"> transparent</label>'
                '<label><input type="checkbox" id="beschr3d"> Beschriftungen</label>'
                '<label><input type="checkbox" id="moebel3d"> Möbel</label>'
                '<label><input type="checkbox" id="details3d"> Details</label>'
                '<label><input type="checkbox" id="fotos3d"> Fotos</label>'
                '<label><input type="checkbox" id="photomarker3d" checked> Kamera-Marker</label>'
                '<label><input type="checkbox" id="huelicht3d"> Beleuchtung</label></fieldset>')

    @staticmethod
    def _standort_fieldset() -> str:
        return ('<fieldset class="opt3d" id="standortbox3d"><legend>Standort</legend>'
                '<select id="standort3d" title="Gespeicherten Standort im aktiven HOME anspringen">'
                '<option value="">– Standort wählen –</option></select>'
                '<button type="button" id="savestandort3d" title="Aktuellen Standort (Ort, Richtung, Zoom) unter einem Namen speichern">Speichern…</button>'
                '<button type="button" id="setstdstandort3d" title="Aktuelle Kameraposition als Standard- / Initialansicht im aktiven HOME speichern">Als Standard</button>'
                '<button type="button" id="delstandort3d" title="Ausgewählten Standort löschen" disabled>Löschen</button></fieldset>')

    @staticmethod
    def _storey_boxes(house: Dict[str, Any]) -> str:
        # one checkbox per storey (bottom up), label = short name (EG, DG) with the full name as title
        storeys = sorted(house.get("storeys") or [], key=lambda s: s.get("elevation") or 0)
        boxes = []
        for storey in storeys:
            storey_id = HtmlTools.escape(str(storey.get("id")))
            name = str(storey.get("name") or storey.get("id"))
            boxes.append('<label title="%s"><input type="checkbox" id="geschoss3d-%s" checked> %s</label>'
                         % (HtmlTools.escape(name), storey_id, HtmlTools.escape(SHORT_NAMES.get(name, name))))
        return "".join(boxes)

    @staticmethod
    def _roof_structure_box(house: Dict[str, Any]) -> str:
        # active only when a storey has a roof structure
        if any(s.get("roof_structure") for s in house.get("storeys") or []):
            return '<label><input type="checkbox" id="dachstuhl3d" checked> Dachstuhl</label>'
        return '<label title="noch nicht vorhanden"><input type="checkbox" disabled> Dachstuhl</label>'

    @staticmethod
    def _roof_covering_box(house: Dict[str, Any]) -> str:
        # active only when a storey has a roof covering
        if any(s.get("roof_covering") for s in house.get("storeys") or []):
            return '<label><input type="checkbox" id="dach3d" checked> Dach</label>'
        return ('<label title="noch nicht vorhanden"><input type="checkbox" disabled> Dach</label>'
                '<span class="note">(Dach noch nicht vorhanden)</span>')

    @staticmethod
    def _smart_tga_meta(context: PageContext) -> Dict[str, Any]:
        """Return Smart Home TGA component IDs and 1:1 part links for 3D lighting and popups."""
        ids, part_links = set(), {}
        for ref, entry in context.all_elements().items():
            if not ref.startswith("tga-component:"):
                continue
            el = entry.get("element") or {}
            if el.get("system_type") == "Smart Home" or (el.get("install") or {}).get("group") == "Smart Home":
                ids.add(ref.split(":", 1)[1])
        if context.smarthome is not None:
            summary = context.smarthome.status_summary() or {}
            for link in (summary.get("catalog_links") or {}).values():
                tga_ref = str((link or {}).get("tga_ref") or "")
                if tga_ref.startswith("tga-component:"):
                    ids.add(tga_ref.split(":", 1)[1])
            part_links = dict(summary.get("part_links") or {})
        return {"tga_ids": sorted(ids), "part_links": part_links}

    def _libraries_present(self) -> bool:
        lib_dir = self._context.settings.lib_dir
        return all(os.path.isfile(os.path.join(lib_dir, name)) for name in LIBRARY_FILES)
