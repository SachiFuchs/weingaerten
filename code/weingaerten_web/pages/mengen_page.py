"""Page /mengen: validation result and the bill of materials."""
import logging
from typing import Any, Dict, List
from urllib.parse import quote

from ..rendering.german_format import GermanFormat
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext
from .facade_table import FacadeTable
from .floor_heating_tables import FloorHeatingTables
from .foundation_table import FoundationTable
from .wall_heating_tables import WallHeatingTables
from .lining_table import LiningTable
from .room_tables import RoomTables
from .waste_water_tables import WasteWaterTables
from .water_supply_tables import WaterSupplyTables
from .electrical_tables import ElectricalTables
from .installation_tables import InstallationTables
from .mengen_tabs import MengenTabs
from .railing_table import RailingTable

logger = logging.getLogger(__name__)

TITLE, URL = "Mengen", "/mengen"
COUNT_LABELS = [("Materialien", "materials"), ("Aufbauten", "assemblies"), ("Klassen", "classes"),
                ("Bauteile", "components"), ("Firmen", "companies"), ("Geschosse", "storeys"), ("Wände", "walls"),
                ("Öffnungen", "openings"), ("Räume", "rooms"), ("Beläge", "coverings"),
                ("Einbauteile", "parts")]
STRUCTURE_KINDS = {"beam": "Unterzug", "post": "Stütze", "chimney": "Kamin"}
NUMBER = "<td class=n>%s</td>"

escape = HtmlTools.escape
decimal = GermanFormat.decimal
money = GermanFormat.money


class MengenPage:
    """Renders the quantities page from VALIDATE and BOM."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self) -> str:
        """Return the page HTML."""
        context = self._context
        if not context.core.available:
            return context.core_missing_page(TITLE, URL, TITLE)
        validation = context.core.ask("VALIDATE")
        bom = context.core.ask("BOM")
        body = ["<h1>Mengen</h1>", self._validation_summary(validation)]
        tabs = self._validation_tabs(validation)
        valid, error_count = validation.get("ok", True), len(validation.get("errors", []))
        if "error" in bom:
            if tabs:
                body.append(MengenTabs.render(tabs))
            body.append("<p>%s</p>" % escape(bom["error"]))
            body.append(self._focus3d_script())
            return context.layout.render(TITLE, URL, "".join(body), valid, error_count)
        tabs.extend(self._bom_tabs(bom))
        body.append(MengenTabs.render(tabs))
        body.append(self._focus3d_script())
        return context.layout.render(TITLE, URL, "".join(body), valid, error_count)

    @staticmethod
    def _focus3d_script() -> str:
        """When embedded in the /haus3d detail panel, focus 3D elements via postMessage and sync row highlighting."""
        return ('<script>(function(){if(window.parent===window)return;'
                'let activeRows=[];'
                'function clearRows(){activeRows.forEach(function(tr){tr.style.background="";tr.style.outline=""});activeRows=[]}'
                'function markRows(rows,scroll){clearRows();activeRows=rows.filter(Boolean);'
                'if(activeRows[0]&&window.__mengenShowTabForElement)window.__mengenShowTabForElement(activeRows[0]);'
                'activeRows.forEach(function(tr){tr.style.background="#FFE0B2";tr.style.outline="2px solid #FF6D00"});'
                'if(scroll&&activeRows[0])activeRows[0].scrollIntoView({block:"center",behavior:"smooth"})}'
                'function markWhere(where,scroll){'
                'const rows=[];document.querySelectorAll("a[data-focus3d]").forEach(function(a){'
                'if(a.dataset.focus3d===where){const tr=a.closest("tr");if(tr&&rows.indexOf(tr)<0)rows.push(tr)}});'
                'markRows(rows,scroll)}'
                'document.addEventListener("click",function(e){'
                'const a=e.target&&e.target.closest&&e.target.closest("a[data-focus3d]");if(!a)return;'
                'e.preventDefault();'
                'const tr=a.closest("tr");'
                'window.parent.postMessage({type:"haus3d-focus",where:a.dataset.focus3d,fromMengen:true},location.origin);'
                'if(tr)markRows([tr],false)});'
                'addEventListener("message",function(e){'
                'if(e.origin!==location.origin||!e.data||typeof e.data!=="object")return;'
                'if(e.data.type==="mengen-highlight"&&typeof e.data.where==="string")markWhere(e.data.where,true);'
                'else if(e.data.type==="mengen-clear-focus")clearRows()});'
                'addEventListener("keydown",function(e){if(e.key==="Escape"){'
                'clearRows();window.parent.postMessage({type:"haus3d-clear-focus"},location.origin)}});'
                'if(location.hash.startsWith("#focus="))markWhere(decodeURIComponent(location.hash.slice(7)),true)})();</script>')

    @staticmethod
    def _haus3d_link(where: str) -> str:
        """Return a link to focus the element in /haus3d if `where` points to a 3D model element."""
        if (where.startswith(("storey:", "tga-part:", "tga-run:", "tga-terminal:"))
                or where == "house.foundation" or where.startswith("house.foundation.")):
            return '<a href="/haus3d#focus=%s" data-focus3d="%s" title="In Haus 3D anzeigen und markieren">in 3D zeigen</a>' % (
                quote(where, safe=""), escape(where))
        return ""

    @classmethod
    def _issue_rows(cls, issues: List[Dict[str, Any]]) -> str:
        return "".join('<tr><td><code>%s</code></td><td>%s</td><td style="white-space:nowrap">%s</td></tr>' % (
            escape(x["where"]), escape(x["message"]), cls._haus3d_link(x["where"])) for x in issues)

    @staticmethod
    def _validation_summary(validation: Dict[str, Any]) -> str:
        counts = validation.get("counts", {})
        summary = ", ".join("%s %d" % (label, counts.get(key, 0)) for label, key in COUNT_LABELS)
        if validation.get("ok"):
            return '<p class="ok"><b>Modell gültig</b> – %s</p>' % escape(summary)
        return '<p class="bad"><b>Modell ungültig</b> – %s</p>' % escape(summary)

    def _validation_tabs(self, validation: Dict[str, Any]) -> List[tuple]:
        tabs: List[tuple] = []
        errors = validation.get("errors", [])
        if errors:
            tabs.append((
                "errors",
                "Fehler (%d)" % len(errors),
                '<h2>Fehler</h2><table class="bad"><tr><th>Ort</th><th>Meldung</th><th>3D</th></tr>%s</table>'
                % self._issue_rows(errors),
            ))
        warnings = validation.get("warnings", [])
        if warnings:
            tabs.append((
                "warnings",
                "Warnungen (%d)" % len(warnings),
                '<h2>Warnungen</h2><table class="warn"><tr><th>Ort</th><th>Meldung</th><th>3D</th></tr>%s</table>'
                % self._issue_rows(warnings),
            ))
        return tabs

    def _bom_tabs(self, bom: Dict[str, Any]) -> List[tuple]:
        tabs: List[tuple] = [
            ("materials", "Materialien", self._materials(bom)),
            ("walls", "Wände", self._walls(bom)),
            ("components", "Bauteile", self._components(bom)),
            ("rooms", "Räume", RoomTables.rooms(bom["rooms"])),
        ]
        optional = (
            ("coverings", "Beläge", RoomTables.coverings),
            ("ceilings", "Decken", self._ceilings),
            ("structure", "Tragwerk", self._structure),
            ("outdoor_areas", "Außenflächen", self._outdoor_areas),
            ("roof_structure", "Dachstuhl", self._roof_structure),
        )
        for key, label, fn in optional:
            if bom.get(key):
                tabs.append((key, label, fn(bom[key])))
        if bom.get("foundation") and (bom["foundation"].get("zones") or bom["foundation"].get("footings")):
            tabs.append(("foundation", "Fundament", FoundationTable.render(bom["foundation"])))
        if bom.get("roof_covering"):
            tabs.append(("roof_covering", "Dach", "".join(self._roof_covering(c) for c in bom["roof_covering"])))
        if bom.get("facade"):
            tabs.append(("facade", "Fassade", "".join(FacadeTable.render(f) for f in bom["facade"])))
        detail_tabs = (
            ("linings", "Innendämmung", LiningTable.render),
            ("stairs", "Treppe", self._stairs),
            ("light_wells", "Lichtschächte", self._light_wells),
            ("railings", "Geländer", RailingTable.render),
            ("floors", "Fußboden", FloorHeatingTables.floors),
            ("heating", "Fußbodenheizung", FloorHeatingTables.heating),
            ("wall_heating", "Wandheizung", WallHeatingTables.render),
        )
        for key, label, fn in detail_tabs:
            if bom.get(key):
                tabs.append((key, label, fn(bom[key])))
        tga_tabs = (
            ("waste_water", "Abwasser", WasteWaterTables.render),
            ("water_supply", "Trinkwasser", WaterSupplyTables.render),
            ("electrical", "Elektro", ElectricalTables.render),
            ("installation", "Installation", InstallationTables.render),
        )
        for key, label, fn in tga_tabs:
            if bom.get(key):
                tabs.append((key, label, fn(bom[key], bom["totals"])))
        tabs.append(("totals", "Summen", self._totals(bom["totals"])))
        return tabs

    @staticmethod
    def _materials(bom: Dict[str, Any]) -> str:
        rows = "".join('<tr><td>%s</td><td>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>' % (
            escape(m.get("name") or m["material"]), escape(m.get("category") or ""), decimal(m["volume"]),
            decimal(m["area_outside"]), decimal(m["area_inside"]), decimal(m["area_reveal"])) for m in bom["materials"])
        sums = [sum(m[k] for m in bom["materials"]) for k in ("volume", "area_outside", "area_inside", "area_reveal")]
        return ('<h2>Materialien</h2><table><tr><th>Material</th><th>Kategorie</th><th class=n>Volumen m³</th><th class=n>Fläche außen m²</th>'
                '<th class=n>Fläche innen m²</th><th class=n>Laibung m²</th></tr>%s<tr class="sum"><td>Summe</td><td></td>%s</tr></table>'
                % (rows, "".join(NUMBER % decimal(x) for x in sums)))

    @staticmethod
    def _walls(bom: Dict[str, Any]) -> str:
        rows = "".join('<tr><td>%s</td><td><code>%s</code></td><td class=n>%s</td><td class=n>%s</td><td class=n>%d</td><td class=n>%s</td></tr>' % (
            escape(w["wall"]), escape(w["assembly"]), decimal(w["length_outside"]), decimal(w["length_inside"]),
            w.get("openings", 0), decimal(w["volume"])) for w in bom["walls"])
        return ('<h2>Wände</h2><table><tr><th>Wand</th><th>Aufbau</th><th class=n>Länge außen m</th><th class=n>Länge innen m</th>'
                '<th class=n>Öffnungen</th><th class=n>Volumen m³</th></tr>%s</table>' % rows)

    @staticmethod
    def _components(bom: Dict[str, Any]) -> str:
        rows = "".join('<tr><td>%s</td><td><code>%s</code></td><td>%s</td><td class=n>%d</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>' % (
            escape(x.get("name") or x["component"]), escape(x.get("class") or ""), escape(x.get("manufacturer") or ""),
            x["count"], decimal(x["glass_area"]), money(x.get("unit_price"), x.get("currency")),
            money(x.get("total_price"), x.get("currency"))) for x in bom.get("components", []))
        return ('<h2>Bauteile</h2><table><tr><th>Bauteil</th><th>Klasse</th><th>Hersteller</th><th class=n>Anzahl</th><th class=n>Glasfläche m²</th>'
                '<th class=n>Stückpreis</th><th class=n>Summe</th></tr>%s<tr class="sum"><td>Summe</td><td></td><td></td><td></td><td></td><td></td>'
                '<td class=n>%s</td></tr></table>' % (rows, money(bom["totals"].get("component_price", 0), "EUR")))

    @staticmethod
    def _ceilings(ceilings: List[Dict[str, Any]]) -> str:
        rows = []
        for c in ceilings:
            joists = c["joists"]
            count = ("%d%s" % (joists["count"], " (geschätzt)" if joists["estimated"] else "")) if joists else ""
            rows.append('<tr><td>%s</td><td><code>%s</code></td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>' % (
                escape(c.get("name") or c["ceiling"]), escape(c["assembly"]), decimal(c["area"]), decimal(c["volume"]),
                count, decimal(joists["length"]) if joists else "", decimal(joists["volume"]) if joists else ""))
        return ('<h2>Decken</h2><table><tr><th>Decke</th><th>Aufbau</th><th class=n>Fläche m²</th><th class=n>Volumen m³</th>'
                '<th class=n>Balken</th><th class=n>Balkenlänge m</th><th class=n>Balkenvolumen m³</th></tr>%s</table>' % "".join(rows))

    @staticmethod
    def _structure(structure: List[Dict[str, Any]]) -> str:
        rows = "".join('<tr><td>%s</td><td>%s</td><td><code>%s</code></td><td class=n>%s</td><td class=n>%s</td></tr>' % (
            escape(s.get("name") or s["structure"]), escape(STRUCTURE_KINDS.get(s["kind"], s["kind"])), escape(s["material"]),
            decimal(s["length"]), decimal(s["volume"])) for s in structure)
        return ('<h2>Tragwerk</h2><table><tr><th>Element</th><th>Art</th><th>Material</th><th class=n>Länge m</th>'
                '<th class=n>Volumen m³</th></tr>%s</table>' % rows)

    @staticmethod
    def _roof_structure(rows_in: List[Dict[str, Any]]) -> str:
        rows = "".join('<tr><td>%s</td><td><code>%s</code></td><td class=n>%s × %s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>' % (
            escape(r["name"]), escape(r["material"]), decimal(r["width"] * 100, 0), decimal(r["height"] * 100, 0),
            "%d%s" % (r["count"], " (geschätzt)" if r["estimated"] else ""), decimal(r["length"]), decimal(r["volume"]))
            for r in rows_in)
        total = sum(r["volume"] for r in rows_in)
        return ('<h2>Dachstuhl</h2><table><tr><th>Bauteil</th><th>Material</th><th class=n>b × h cm</th><th class=n>Anzahl</th>'
                '<th class=n>Länge m</th><th class=n>Volumen m³</th></tr>%s<tr class="sum"><td>Summe</td><td></td><td></td><td></td>'
                '<td></td><td class=n>%s</td></tr></table>' % (rows, decimal(total)))

    @staticmethod
    def _roof_covering(c: Dict[str, Any]) -> str:
        # layers, then every quantity next to the invoice value (difference = model - invoice)
        layers = "".join('<tr><td>%d</td><td><code>%s</code></td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>' % (
            layer["index"] + 1, escape(layer["material"]), decimal(layer["thickness"] * 100, 2), decimal(layer["area"]),
            decimal(layer["volume"])) for layer in c["layers"])
        compare = [("Dachfläche brutto", "area", c["area"], "m²", (c.get("invoice") or {}).get("area"))]
        compare += [(i["name"] or i["component"], i["measure"], i["quantity"], i["unit"] or "", i["invoice_quantity"])
                    for i in c["items"]]
        measure_de = {"area": "Fläche", "ridge": "First", "verge": "Ortgang", "eaves": "Traufe", "invoice": "lt. Rechnung"}
        rows = "".join('<tr><td>%s</td><td>%s</td><td class=n>%s %s</td><td class=n>%s</td><td class=n>%s</td></tr>' % (
            escape(name), measure_de.get(measure, measure), decimal(value), escape(unit),
            decimal(invoice) if invoice is not None else "",
            decimal(value - invoice) if invoice is not None and value is not None else "")
            for name, measure, value, unit, invoice in compare)
        openings = ", ".join("%s (%s m²)" % (escape(o["name"] or o["id"]), decimal(o["area"])) for o in c["openings"])
        return ('<h2>Dach</h2><p>Aufbau <code>%s</code>, Dicke %s cm, Überstand Traufe %s m / Ortgang %s m%s; '
                'Fläche netto %s m², Volumen %s m³. Öffnungen: %s</p>'
                '<table><tr><th>Schicht</th><th>Material</th><th class=n>Dicke cm</th><th class=n>Fläche m²</th>'
                '<th class=n>Volumen m³</th></tr>%s</table>'
                '<h3>Dachmengen und Rechnung</h3><table><tr><th>Position</th><th>Messung</th><th class=n>Modell</th>'
                '<th class=n>Rechnung</th><th class=n>Differenz</th></tr>%s</table>' % (
                    escape(c["assembly"]), decimal(c["thickness"] * 100, 2), decimal(c["eaves_overhang"]),
                    decimal(c["verge_overhang"]), " (geschätzt)" if c["estimated"] else "", decimal(c["area_net"]),
                    decimal(c["volume"]), openings or "keine", layers, rows))

    @staticmethod
    def _stair_parts(counts: Dict[str, int]) -> str:
        # solid stairs only have block steps (Blockstufen)
        if "step" in counts:
            return "%d Blockstufen" % counts["step"]
        return "%d / %d / %d" % (counts["tread"], counts["riser"], counts["stringer"])

    @classmethod
    def _stairs(cls, stairs: List[Dict[str, Any]]) -> str:
        rows = "".join('<tr><td>%s</td><td><code>%s</code></td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td>'
                       '<td class=n>%s</td><td class=n>%s</td></tr>' % (
                           escape(s.get("name") or s["stair"]), escape(s["material"]),
                           "%d%s" % (s["risers"], " (geschätzt)" if s["estimated"] else ""),
                           decimal(s["rise"] * 100, 1), decimal(s["going"] * 100, 1), cls._stair_parts(s["counts"]),
                           decimal(s["volume"])) for s in stairs)
        return ('<h2>Treppe</h2><table><tr><th>Treppe</th><th>Material</th><th class=n>Steigungen</th>'
                '<th class=n>Steigung cm</th><th class=n>Auftritt cm</th><th class=n>Tritt- / Setzstufen / Wangen</th>'
                '<th class=n>Volumen m³</th></tr>%s</table>' % rows)

    @staticmethod
    def _light_wells(wells: List[Dict[str, Any]]) -> str:
        rows = "".join('<tr><td>%s</td><td><code>%s</code></td><td class=n>%s × %s × %s</td><td class=n>%s</td>'
                       '<td><code>%s</code></td><td class=n>%s</td></tr>' % (
                           escape((w.get("name") or w["light_well"]) + (" (geschätzt)" if w["estimated"] else "")),
                           escape(w["opening"]), decimal(w["width"] * 100, 0), decimal(w["projection"] * 100, 0),
                           decimal(w["depth"] * 100, 0), decimal(w["volume"]), escape(w["grating_material"]),
                           decimal(w["grating_area"])) for w in wells)
        return ('<h2>Lichtschächte</h2><table><tr><th>Lichtschacht</th><th>Fenster</th><th class=n>B × A × T cm</th>'
                '<th class=n>Beton m³</th><th>Gitterrost</th><th class=n>Gitter m²</th></tr>%s</table>' % rows)

    @staticmethod
    def _outdoor_areas(areas: List[Dict[str, Any]]) -> str:
        rows = "".join('<tr><td>%s</td><td class=n>%s</td></tr>' % (escape(a.get("name") or a["outdoor_area"]), decimal(a["area"])) for a in areas)
        return '<h2>Außenflächen</h2><table><tr><th>Fläche</th><th class=n>m²</th></tr>%s</table>' % rows

    @staticmethod
    def _totals(totals: Dict[str, Any]) -> str:
        rows = ('<tr><td>Wandvolumen</td><td class=n>%s m³</td></tr><tr><td>Bodenplatte</td><td class=n>%s m³</td></tr>'
                '<tr><td>Deckenbekleidung</td><td class=n>%s m³</td></tr><tr><td>Deckenbalken</td><td class=n>%s m³</td></tr>'
                '<tr><td>Tragwerk</td><td class=n>%s m³</td></tr><tr><td>Dachstuhl</td><td class=n>%s m³</td></tr>'
                '<tr><td>Dachfläche netto</td><td class=n>%s m²</td></tr><tr><td>Dachdeckung</td><td class=n>%s m³</td></tr>'
                '<tr><td>Treppe</td><td class=n>%s m³</td></tr><tr><td>Lichtschächte (Beton)</td><td class=n>%s m³</td></tr>'
                '<tr><td>Geländer</td><td class=n>%s m / %s m³</td></tr>'
                '<tr><td>Fassade</td><td class=n>%s m² / %d Bretter</td></tr><tr><td>Innendämmung</td><td class=n>%s m² / %s m³</td></tr>'
                '<tr><td>Fußboden</td><td class=n>%s m² / %s m³</td></tr><tr><td>Heizungsrohr</td><td class=n>%s m</td></tr>'
                '<tr><td>Wandheizung</td><td class=n>%s m² / %d Platten / %s</td></tr>'
                '<tr><td>Öffnungsfläche (Rohbau)</td><td class=n>%s m²</td></tr><tr><td>Bauteile gesamt</td><td class=n>%d</td></tr>'
                '<tr><td>Bauteile Preis</td><td class=n>%s</td></tr>') % (
                    decimal(totals["wall_volume"]), decimal(totals["foundation_volume"]),
                    decimal(totals.get("ceiling_volume", 0)), decimal(totals.get("joist_volume", 0)),
                    decimal(totals.get("structure_volume", 0)), decimal(totals.get("roof_structure_volume", 0)),
                    decimal(totals.get("roof_area", 0)), decimal(totals.get("roof_covering_volume", 0)),
                    decimal(totals.get("stair_volume", 0)), decimal(totals.get("light_well_volume", 0)),
                    decimal(totals.get("railing_length", 0), 2), decimal(totals.get("railing_volume", 0)),
                    decimal(totals.get("facade_area", 0)), totals.get("facade_boards", 0),
                    decimal(totals.get("lining_area", 0)), decimal(totals.get("lining_volume", 0)),
                    decimal(totals.get("floor_area", 0)), decimal(totals.get("floor_volume", 0)),
                    decimal(totals.get("pipe_length", 0), 1), decimal(totals.get("wall_heating_area", 0), 2),
                    totals.get("wall_heating_panels", 0), money(totals.get("wall_heating_price", 0), "EUR"),
                    decimal(totals.get("opening_area", 0)), totals.get("component_count", 0),
                    money(totals.get("component_price", 0), "EUR"))
        return '<h2>Summen</h2><table>%s</table>' % rows
