"""BOM HTML table for foundation zones and footings (KG 320) on /mengen."""
import logging
from typing import Any, Dict

from ..rendering.german_format import GermanFormat
from ..rendering.html_tools import HtmlTools

logger = logging.getLogger(__name__)

escape = HtmlTools.escape
decimal = GermanFormat.decimal

ZONE_KINDS = {
    "basement_slab": "Teilkeller-Sohle",
    "base_slab": "Bodenplatte",
    "strip_with_slab": "Streifenfund. + Sohle",
    "crawl_space": "Kriechraum",
    "terrace_slab": "Terrasse",
    "transition": "Übergang",
}
FOOTING_KINDS = {"strip": "Streifenfundament", "pad": "Einzelfundament", "frost_apron": "Frostschürze"}


class FoundationTable:
    """Renders the KG 320 foundation zones and footings table for `/mengen`."""

    @staticmethod
    def render(foundation: Dict[str, Any]) -> str:
        """Return HTML tables for foundation zones and footings."""
        parts = ['<h2>Fundament (KG 320)</h2>']
        zones = foundation.get("zones") or []
        if zones:
            z_rows = "".join(
                '<tr><td>%s</td><td>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>'
                % (
                    escape(z["name"]),
                    escape(ZONE_KINDS.get(z["kind"], z["kind"])),
                    decimal(z["area"]),
                    decimal(z["z_bottom"], 2),
                    decimal(z["u_value"], 2) if z.get("u_value") is not None else "–",
                    ("über f-kg (%s)" % decimal(z["gross_volume"])) if z.get("linked_floor") else decimal(z["volume"]),
                )
                for z in zones
            )
            parts.append(
                '<h3>Gründungszonen</h3>'
                '<table><tr><th>Zone</th><th>Art</th><th class=n>Fläche m²</th><th class=n>UK m</th>'
                '<th class=n>U-Wert</th><th class=n>Volumen m³</th></tr>%s</table>' % z_rows
            )
        footings = foundation.get("footings") or []
        if footings:
            f_rows = "".join(
                '<tr><td>%s</td><td>%s</td><td><code>%s</code></td><td class=n>%s × %s × %s</td>'
                '<td class=n>%s</td><td class=n>%s</td></tr>'
                % (
                    escape(f["name"]),
                    escape(FOOTING_KINDS.get(f["kind"], f["kind"])),
                    escape(f["material"]),
                    decimal(f["width"], 2),
                    decimal(f["length"], 2),
                    decimal(f["height"], 2),
                    decimal(f["z_bottom"], 2),
                    decimal(f["volume"]),
                )
                for f in footings
            )
            parts.append(
                '<h3>Streifen- und Einzelfundamente</h3>'
                '<table><tr><th>Fundament</th><th>Art</th><th>Material</th><th class=n>b × l × h m</th>'
                '<th class=n>UK m</th><th class=n>Volumen m³</th></tr>%s</table>' % f_rows
            )
        parts.append(
            '<p class="note">Gesamtvolumen Gründung (KG 320, ohne Doppelzählung verknüpfter Kellerböden): '
            '<strong>%s m³</strong> · Planung unter <a href="/planung/fundament">/planung/fundament</a>.</p>'
            % decimal(foundation.get("total_volume") or 0.0)
        )
        return "".join(parts)
