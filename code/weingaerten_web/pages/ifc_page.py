"""Page /ifc: IFC4 export, upload, central version list across all sources, import preview and completeness check."""
import json
import logging

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)


class IfcPage:
    """Renders the IFC4 Export / Import & Version Management page."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self) -> str:
        """Return the HTML for `/ifc` with embedded initial version list and active instance info."""
        initial = self._context.core.ask("IFC_LIST")
        valid_info = self._context.core.ask("VALIDATE")
        house_valid = bool(valid_info.get("ok"))
        error_count = len(valid_info.get("errors") or [])
        payload_json = json.dumps(initial, ensure_ascii=False).replace("<", "\\u003c")
        script = self._context.assets.text("ifc.js")
        active = initial.get("active_instance") or {}
        label = HtmlTools.escape(str(active.get("display_name") or active.get("label") or "Unbekannt"))
        home = HtmlTools.escape(str(active.get("home") or "–"))
        badge_cls = "ifc-banner-orig" if active.get("is_original") else "ifc-banner-train"
        body = (
            '<h1>IFC4 Export &amp; Import</h1>'
            '<p class="sub">Standardkonformes IFC4 STEP (.ifc) mit zentraler Versionsverwaltung und Vollständigkeitsprüfung</p>'
            '<div class="ifc-banner %s" id="ifc-active-banner">'
            '<strong>Aktive Instanz: %s</strong> (<code>%s</code>) — '
            'Importe wirken ausschließlich auf diese aktive Instanz. Vor jedem Import wird automatisch ein Backup angelegt.'
            '</div>'
            '<div class="ifc-grid">'
            '<section class="card"><h2>Neue Version exportieren</h2>'
            '<div class="kf"><label for="exp-name">Versionsname</label>'
            '<input id="exp-name" type="text" placeholder="z. B. Stand nach Dach-Update"></div>'
            '<div class="kf"><label for="exp-note">Notiz</label>'
            '<input id="exp-note" type="text" placeholder="Optionale Beschreibung"></div>'
            '<div class="kf"><label for="exp-scope">Katalog-Umfang</label>'
            '<select id="exp-scope">'
            '<option value="used">Verwendete Elemente (transitiv, kompakt)</option>'
            '<option value="full">Gesamter Katalog (vollständig)</option>'
            '</select></div>'
            '<p><button class="btn" id="btn-export">Als neue IFC4-Version exportieren</button></p>'
            '</section>'
            '<section class="card"><h2>Externe .ifc-Datei hochladen</h2>'
            '<div class="kf"><label for="up-file">IFC4-Datei (.ifc)</label>'
            '<input id="up-file" type="file" accept=".ifc"></div>'
            '<div class="kf"><label for="up-name">Versionsname</label>'
            '<input id="up-name" type="text" placeholder="Optionaler Name"></div>'
            '<div class="kf"><label for="up-note">Notiz</label>'
            '<input id="up-note" type="text" placeholder="Herkunft / Zweck"></div>'
            '<p><button class="btn2" id="btn-upload">Datei in Versionsliste speichern</button></p>'
            '</section>'
            '</div>'
            '<div id="ifc-status"></div>'
            '<section class="card" style="max-width:none"><h2>Gespeicherte IFC-Versionen (alle Quellen)</h2>'
            '<div class="ifc-filters" id="ifc-filters"></div>'
            '<div id="ifc-table-wrap"></div>'
            '<div id="ifc-busy" class="ifc-busy" style="display:none"></div></section>'
            '<section class="card" id="ifc-check-box" style="display:none;max-width:none"></section>'
            '<dialog id="ifc-modal" class="ifc-modal"><div id="ifc-modal-body"></div></dialog>'
            '<script type="application/json" id="ifcdata">%s</script>'
            '<script>%s</script>'
        ) % (badge_cls, label, home, payload_json, script)
        return self._context.layout.render("IFC4 Export & Import", "/ifc", body,
                                           house_valid=house_valid, error_count=error_count)
