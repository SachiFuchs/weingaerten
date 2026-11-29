"""Table "Geländer" of the page /mengen: length, height, parts, steel volume and painted area."""
import logging
from typing import Any, Dict, List

from ..rendering.german_format import GermanFormat
from ..rendering.html_tools import HtmlTools

logger = logging.getLogger(__name__)

escape = HtmlTools.escape
decimal = GermanFormat.decimal


class RailingTable:
    """Renders the railings section of the BOM."""

    @staticmethod
    def render(railings: List[Dict[str, Any]]) -> str:
        """Return the HTML table for `bom['railings']`."""
        rows = []
        for r in railings:
            c = r["counts"]
            parts_info = "%d / %d / %d" % (c["post"], c["baluster"], c["scroll_large"] + c["scroll_small"])
            rows.append(
                '<tr><td>%s</td><td><code>%s</code></td><td><code>%s</code></td>'
                '<td class=n>%s</td><td class=n>%s</td><td class=n>%s</td>'
                '<td class=n>%s</td><td class=n>%s</td></tr>' % (
                    escape((r.get("name") or r["railing"]) + (" (geschätzt)" if r["estimated"] else "")),
                    escape(r["material"]), escape(r.get("paint") or "–"),
                    decimal(r["length"], 2), decimal(r["height"] * 100, 0),
                    parts_info, decimal(r["volume"]), decimal(r["paint_area"])))
        return (
            '<h2>Geländer</h2><table><tr><th>Geländer</th><th>Material</th><th>Lack</th>'
            '<th class=n>Länge m</th><th class=n>Höhe cm</th><th class=n>Pfosten / Stäbe / Ornamente</th>'
            '<th class=n>Volumen m³</th><th class=n>Streichfläche m²</th></tr>%s</table>' % "".join(rows))
