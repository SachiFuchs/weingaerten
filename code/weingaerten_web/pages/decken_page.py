"""Page /decken: ceiling overview and interactive construction editor."""
import logging
from typing import Any, Dict, Optional

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)

TITLE, URL = "Decken", "/decken"
SCRIPTS = ("common.js", "decken_geo.js", "decken_svg.js", "decken_panels.js", "decken.js")


class DeckenPage:
    """Renders `/decken` with embedded house, catalog materials and assemblies for the interactive editor."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self, storey_id: Optional[str] = None) -> str:
        """Return the complete HTML for `/decken`."""
        context = self._context
        if not context.core.available:
            return context.core_missing_page(TITLE, URL, TITLE)
        house = context.core.ask("HOUSE")
        elements = context.all_elements()
        materials = {ref: el for ref, el in elements.items() if ref.startswith("material:")}
        assemblies = {ref: el for ref, el in elements.items() if ref.startswith("assembly:")}
        data: Dict[str, Any] = {
            "house": house,
            "materials": materials,
            "assemblies": assemblies,
            "initial_storey": storey_id,
        }
        scripts = "".join(context.assets.text(name) for name in SCRIPTS)
        body = (
            '<h1>Decken</h1>'
            '<p class="sub">Bodenaufbau, Tragwerk und Deckenaufbau gemeinsam betrachten und bearbeiten.</p>'
            '<div class="dk-hint" role="note">'
            '<strong>Hinweis:</strong> Eine Decke über einem Geschoss wird einmal als Tragkonstruktion geführt. '
            'Der getrennte Fußbodenaufbau des nächsthöheren Geschosses kann explizit zugeordnet werden.'
            '</div>'
            '<div id="dk-app" class="dk-layout">'
            '<aside id="dk-sidebar" class="dk-sidebar" aria-label="Geschoss- und Deckenauswahl"></aside>'
            '<section id="dk-detail" class="dk-detail" aria-label="Deckenansicht und Editor"></section>'
            '</div>'
            '<div id="dk-live" class="dk-sr" aria-live="polite"></div>'
            '<script type="application/json" id="deckendata">%s</script>' % HtmlTools.embed_json(data)
            + '<script>%s</script>' % scripts
        )
        return context.model_page(TITLE, URL, body, house)
