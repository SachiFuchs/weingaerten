"""Page /planung/fundament: foundation zones, footings, sections and plausibility checks (KG 320)."""
import logging
from typing import Any, Dict

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)

TITLE, URL = "Fundament", "/planung/fundament"
SCRIPTS = ("common.js", "fundament_svg.js", "fundament_panels.js", "fundament.js")


class FundamentPage:
    """Renders `/planung/fundament` with embedded house, BOM and catalog materials/assemblies."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self) -> str:
        """Return the complete HTML for `/planung/fundament`."""
        context = self._context
        if not context.core.available:
            return context.core_missing_page(TITLE, URL, TITLE)
        house = context.core.ask("HOUSE")
        bom = context.core.ask("BOM")
        elements = context.all_elements()
        materials = {ref: el for ref, el in elements.items() if ref.startswith("material:")}
        assemblies = {ref: el for ref, el in elements.items() if ref.startswith("assembly:")}
        data: Dict[str, Any] = {
            "house": house,
            "bom_foundation": (bom.get("foundation") if isinstance(bom, dict) else None),
            "materials": materials,
            "assemblies": assemblies,
        }
        scripts = "".join(context.assets.text(name) for name in SCRIPTS)
        body = (
            '<h1>Fundament</h1>'
            '<p class="sub">Gründungszonen, Streifen- und Einzelfundamente, Standortdaten, Schnitte und Plausibilitätsprüfungen (DIN 276 KG 320).</p>'
            '<div class="dk-hint" role="note">'
            '<strong>Abgrenzung:</strong> Die Kellerdecke über dem Teilkeller wird getrennt unter '
            '<a href="/decken?storey=basement">/decken</a> geführt. '
            'Geometrie- und Bauphysikprüfungen auf dieser Seite ersetzen weder Statik noch Baugrundgutachten.'
            '</div>'
            '<div id="fd-app" class="dk-layout">'
            '<aside id="fd-sidebar" class="dk-sidebar" aria-label="Standort, Gründungszonen und Fundamente"></aside>'
            '<section id="fd-detail" class="dk-detail" aria-label="Fundamentplan, Schnitte und Editor"></section>'
            '</div>'
            '<div id="fd-live" class="dk-sr" aria-live="polite"></div>'
            '<script type="application/json" id="fundamentdata">%s</script>' % HtmlTools.embed_json(data)
            + '<script>%s</script>' % scripts
        )
        return context.model_page(TITLE, URL, body, house)
