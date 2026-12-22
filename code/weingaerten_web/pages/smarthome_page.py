"""Smart Home pages: /smarthome/geraete, /smarthome/katalog, /smarthome/verbindungen."""
import logging
import os
from typing import Any, Dict, List

from ..constants import LIBRARY_FILES
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)

VIEW_META = {
    "geraete": (
        "Smart Home – Geräte",
        "/smarthome/geraete",
        "Smart Home – Geräte",
        "Live-Zustand, Steuerung und Detailansicht für Philips Hue &amp; Tuya / Smart Life.",
    ),
    "raeume": (
        "Smart Home – Räume, Zonen & Szenen",
        "/smarthome/raeume",
        "Smart Home – Räume, Zonen &amp; Szenen",
        "Räume, Zonen und Lichtszenen schalten, dimmen und direkt zu den zugehörigen Geräten springen.",
    ),
    "katalog": (
        "Smart Home – Katalog-Abgleich",
        "/smarthome/katalog",
        "Smart Home – Katalog- &amp; TGA-Abgleich",
        "Abgleich erkannter Gerätetypen mit Materialien und TGA-Komponenten inkl. 3D-Geometrie.",
    ),
    "verbindungen": (
        "Smart Home – Verbindungen",
        "/smarthome/verbindungen",
        "Smart Home – Verbindungen &amp; Credentials",
        "Provider-Konfiguration (Philips Hue Bridge, Tuya Cloud) und sichere Zugangsdaten im Windows Keystore.",
    ),
}
IMPORT_MAP = ('<script type="importmap">{"imports":{"three":"/lib/three.module.js",'
              '"three/addons/OrbitControls.js":"/lib/OrbitControls.js"}}</script>')


class SmartHomePage:
    """Renders Smart Home sub-pages (`geraete`, `katalog`, `verbindungen`)."""

    def __init__(self, context: PageContext, view: str = "geraete") -> None:
        """Args:
            context: shared page services including `smarthome` (`SmartHomeManager`).
            view: active sub-view slug (``geraete``, ``katalog``, or ``verbindungen``).
        """
        self._context = context
        self._view = view if view in VIEW_META else "geraete"

    def render(self) -> str:
        """Return the complete HTML for the configured Smart Home sub-page."""
        context = self._context
        title, url, heading, subtitle = VIEW_META[self._view]
        house = context.house_or_none()
        if house is None:
            return context.core_missing_page(title, url, title)
        status = context.smarthome.status_summary() if context.smarthome is not None else {}
        materials, tga_items, tga_models = self._catalog_choices(context, status)
        tga_parts = self._placed_tga_parts(house)
        payload: Dict[str, Any] = {
            "view": self._view,
            "status": status,
            "materials": materials,
            "tga_components": tga_items,
            "tga_models": tga_models,
            "tga_parts": tga_parts,
        }
        has_three = self._libraries_present()
        scripts = [
            '<script type="application/json" id="shdata">%s</script>' % HtmlTools.embed_json(payload),
            '<script>%s</script>' % context.assets.text("tga_model3d_geom.js"),
        ]
        if has_three:
            scripts.append('<script type="module">%s</script>' % context.assets.text("tga_model3d_view.js"))
        scripts.append('<script>%s</script>' % context.assets.text("smarthome_catalog.js"))
        scripts.append('<script>%s</script>' % context.assets.text("smarthome.js"))
        head_extra = (IMPORT_MAP if has_three else "") + "<style>main{max-width:none}</style>"
        return context.model_page(title, url, self._body_html(self._view, heading, subtitle) + "".join(scripts), house, head_extra)

    def _libraries_present(self) -> bool:
        lib_dir = self._context.settings.lib_dir
        return all(os.path.isfile(os.path.join(lib_dir, name)) for name in LIBRARY_FILES)

    @staticmethod
    def _placed_tga_parts(house: Dict[str, Any]) -> List[Dict[str, str]]:
        parts = (house.get("installation") or {}).get("parts") or []
        out: List[Dict[str, str]] = []
        for part in parts:
            if not isinstance(part, dict) or not part.get("id"):
                continue
            out.append({
                "id": str(part.get("id") or ""),
                "component": str(part.get("component") or ""),
                "component_name": str(part.get("component_name") or ""),
                "storey": str(part.get("storey") or ""),
                "trade": str(part.get("trade") or ""),
                "note": str(part.get("note") or ""),
            })
        out.sort(key=lambda item: item["id"].lower())
        return out

    @staticmethod
    def _catalog_choices(context: PageContext, status: Dict[str, Any]) -> tuple:
        materials: List[Dict[str, str]] = []
        tga_items: List[Dict[str, str]] = []
        tga_models: Dict[str, Dict[str, Any]] = {}
        linked_tga = {
            str((link or {}).get("tga_ref") or "")
            for link in (status.get("catalog_links") or {}).values()
        }
        for ref, entry in context.all_elements().items():
            el = entry.get("element") or {}
            name = str(el.get("name") or ref)
            if ref.startswith("material:"):
                materials.append({"ref": ref, "name": name})
            elif ref.startswith("tga-component:"):
                tga_items.append({"ref": ref, "name": name})
                install = el.get("install") or {}
                m3 = (install.get("layout") or {}).get("model3d")
                is_smart = el.get("system_type") == "Smart Home" or install.get("group") == "Smart Home" or ref in linked_tga
                if is_smart and isinstance(m3, dict) and m3.get("primitives"):
                    tga_models[ref] = {"id": el.get("id") or ref.split(":", 1)[1], "name": name, "install": install}
        materials.sort(key=lambda item: item["name"].lower())
        tga_items.sort(key=lambda item: item["name"].lower())
        return materials, tga_items, tga_models

    @staticmethod
    def _body_html(view: str, heading: str, subtitle: str) -> str:
        hide_conn = "" if view == "verbindungen" else " hidden"
        hide_rooms = "" if view == "raeume" else " hidden"
        hide_dev = "" if view == "geraete" else " hidden"
        hide_cat = "" if view == "katalog" else " hidden"
        hide_sync = "" if view == "katalog" else " hidden"
        return (
            '<div class="sh-page" data-view="' + view + '">'
            '<div class="sh-head">'
            '<div><h1>' + heading + '</h1>'
            '<p class="sub">' + subtitle + '</p></div>'
            '<div class="sh-head-actions">'
            '<button type="button" class="btn" id="sh-refresh">Aktualisieren</button>'
            '<button type="button" class="btn2" id="sh-sync-all" disabled' + hide_sync + '>Alle fehlenden in Katalog anlegen</button>'
            '</div></div>'
            '<div id="sh-status-bar" class="sh-status" aria-live="polite"></div>'
            '<section class="sh-section"' + hide_conn + '>'
            '<h2>Verbindungen &amp; Credentials</h2>'
            '<div id="sh-conn-grid" class="sh-conn-grid"></div>'
            '</section>'
            '<section class="sh-section"' + hide_rooms + '>'
            '<div id="sh-groups-wrap" class="sh-groups-wrap"></div>'
            '</section>'
            '<section class="sh-section"' + hide_dev + '>'
            '<div class="sh-toolbar">'
            '<input type="search" id="sh-search" placeholder="Suche (Name, Raum, Modell-ID, Produkt)…">'
            '<select id="sh-filter-provider"><option value="">Alle Provider</option><option value="hue">Philips Hue</option><option value="tuya">Tuya / Smart Life</option></select>'
            '<select id="sh-filter-cat">'
            '<option value="">Alle Typen</option>'
            '<option value="light">Lampen</option>'
            '<option value="switch">Schalter / Dimmer</option>'
            '<option value="sensor">Sensoren</option>'
            '<option value="plug">Steckdosen</option>'
            '<option value="camera">Kameras</option>'
            '<option value="bridge">Bridge</option>'
            '<option value="other">Sonstige</option>'
            '</select>'
            '<select id="sh-filter-catstate">'
            '<option value="">Katalog: Alle</option>'
            '<option value="missing">Fehlt in Material/TGA</option>'
            '<option value="complete">Vollständig im Katalog</option>'
            '</select>'
            '<span id="sh-counts" class="sh-counts"></span>'
            '</div>'
            '<div id="sh-split-wrap" class="sh-split-wrap">'
            '<div id="sh-devices-wrap" class="sh-table-wrap sh-list-pane"></div>'
            '<div id="sh-vsplit" class="sh-vsplit" title="Breite anpassen"></div>'
            '<aside id="sh-detail-pane" class="sh-detail-pane" aria-label="Objekt-Details">'
            '<p class="sh-empty">Objekt in der Liste auswählen, um Details, Steuerung und TGA-Zuordnung anzuzeigen.</p>'
            '</aside>'
            '</div>'
            '</section>'
            '<section class="sh-section"' + hide_cat + '>'
            '<h2>Katalog- &amp; TGA-Abgleich nach Gerätetyp</h2>'
            '<p class="sub">Pro Gerätetyp (Modell-ID) wird gegen bestehende Materialien und TGA-Komponenten abgeglichen. '
            'Fehlende Typen werden inkl. 3D-Geometrie (<code>install.layout.model3d</code>) angelegt.</p>'
            '<div id="sh-catalog-wrap" class="sh-table-wrap"></div>'
            '</section>'
            '<dialog id="sh-cfg-dlg" class="sh-dlg"></dialog>'
            '</div>'
        )
