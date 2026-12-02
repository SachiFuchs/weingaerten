"""Page /homes: Admin management of homes (switch, rename, clone, create, delete with 10s safety timer)."""
import json
import logging

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)


class HomesPage:
    """Renders the Homes administration page under `/homes`."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services including `homes` (HomeManager).
        """
        self._context = context

    def render(self) -> str:
        """Return the HTML for `/homes` with embedded initial home list and modal dialog."""
        initial = self._context.homes.list_homes() if self._context.homes else {"homes": [], "active_info": {}}
        house_valid, error_count = self._validation_state()
        payload_json = json.dumps(initial, ensure_ascii=False).replace("<", "\\u003c")
        script = self._context.assets.text("homes.js")
        active_info = initial.get("active_info") or {}
        label = HtmlTools.escape(str(active_info.get("display_name") or "Unbekannt"))
        active_id = HtmlTools.escape(str(initial.get("active_id") or "–"))
        active_path = HtmlTools.escape(str(initial.get("active_path") or "–"))
        badge_cls = "ifc-banner-orig" if active_info.get("kind") == "original" else ""
        body = (
            '<h1>Homes verwalten</h1>'
            '<p class="sub">Instanzen unter <code>homes/</code> wechseln, umbenennen, clonen, neu anlegen oder löschen</p>'
            '<div class="ifc-banner %s" id="homes-active-banner">'
            '<strong>Aktives Home: %s</strong> (<code>%s</code> &middot; <code>%s</code>)'
            '</div>'
            '<div class="homes-toolbar">'
            '<button class="btn" id="btn-home-create">+ Neues Home anlegen</button>'
            '<button class="btn2" id="btn-home-refresh">Aktualisieren</button>'
            '</div>'
            '<div id="homes-status"></div>'
            '<section class="card" style="max-width:none">'
            '<h2>Verfügbare Homes</h2>'
            '<div id="homes-table-wrap"></div>'
            '<div id="homes-busy" class="ifc-busy" style="display:none"></div>'
            '</section>'
            '<dialog id="homes-modal" class="ifc-modal"><div id="homes-modal-body"></div></dialog>'
            '<script type="application/json" id="homesdata">%s</script>'
            '<script>%s</script>'
        ) % (badge_cls, label, active_id, active_path, payload_json, script)
        return self._context.layout.render("Homes verwalten", "/homes", body,
                                           house_valid=house_valid, error_count=error_count)

    def _validation_state(self) -> tuple:
        if not self._context.core.available:
            return True, 0
        valid_info = self._context.core.ask("VALIDATE")
        return bool(valid_info.get("ok")), len(valid_info.get("errors") or [])
