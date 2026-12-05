"""Overview page for navigation sections (Planung, Katalog, Auswertungen)."""
import logging
from typing import Sequence, Tuple

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)


class SectionOverviewPage:
    """Renders a section landing page with a short description and a table of child pages."""

    def __init__(self, context: PageContext, title: str, url: str, description: str,
                 items: Sequence[Tuple[str, str, str]]) -> None:
        """Args:
            context: shared page services.
            title: section heading and page title.
            url: canonical url of this overview page.
            description: short explanation of the section.
            items: sequence of `(label, href, description)` tuples for child pages.
        """
        self._context = context
        self._title = title
        self._url = url
        self._description = description
        self._items = tuple(items)

    def render(self) -> str:
        """Return the rendered HTML page."""
        rows = "".join(
            '<tr><td><a href="%s">%s</a></td><td>%s</td></tr>'
            % (HtmlTools.escape(href), HtmlTools.escape(label), HtmlTools.escape(desc))
            for label, href, desc in self._items
        )
        body = (
            "<h1>%s</h1><p>%s</p>"
            "<table><thead><tr><th>Seite</th><th>Beschreibung</th></tr></thead>"
            "<tbody>%s</tbody></table>"
            % (HtmlTools.escape(self._title), HtmlTools.escape(self._description), rows)
        )
        return self._context.layout.render(self._title, self._url, body)
