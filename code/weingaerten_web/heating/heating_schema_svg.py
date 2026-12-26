"""Assembles the complete interactive heating system SVG schematic for `/heizung`."""
import logging

from .heating_svg_dg import HeatingSvgDg
from .heating_svg_eg import HeatingSvgEg
from .heating_svg_helpers import HeatingSvgHelpers
from .heating_svg_indoor import HeatingSvgIndoor
from .heating_svg_lower import HeatingSvgLower
from .heating_svg_outdoor import HeatingSvgOutdoor
from .heating_svg_pipes import HeatingSvgPipes

logger = logging.getLogger(__name__)

SVG_WIDTH = 1960
SVG_HEIGHT = 1666


class HeatingSchemaSvg:
    """Produces the interactive `<svg id="hz-svg">` master schematic of Weingärten 8."""

    @staticmethod
    def build() -> str:
        """Render the complete interactive SVG schematic as an HTML-embeddable string."""
        h = HeatingSvgHelpers
        eg_svg, eg_ports = HeatingSvgEg.render()
        bands = "\n".join([
            HeatingSvgDg.render(),
            eg_svg,
            HeatingSvgOutdoor.render(),
            HeatingSvgIndoor.render(),
            HeatingSvgLower.render(),
            HeatingSvgPipes.render(eg_ports),
        ])
        header = "\n".join([
            '  <rect x="0" y="0" width="%d" height="%d" fill="#F1F5F9"/>' % (SVG_WIDTH, SVG_HEIGHT),
            '  <rect x="14" y="14" width="%d" height="%d" rx="12" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.5"/>' % (SVG_WIDTH - 28, SVG_HEIGHT - 28),
            '  <text x="34" y="44" class="title">Heizungssystem Weingärten 8 – Interaktiver Digitaler Zwilling (WSB 8 · Naturbo DG · Bekotec EG)</text>',
            '  <text x="34" y="64" class="subtitle">Klick auf Komponente, Ventil, Fühler oder Heizkreis = Steuern · ▾/▸ = Box auf-/zuklappen (automatisch beim Zoomen)</text>',
            '  ' + h.badge(1350, 30, 185, "BESTAND (Bau + TGA aktiv)", "ok"),
            '  ' + h.badge(1545, 30, 185, "GEPLANT (TGA planned)", "plan"),
            '  ' + h.badge(1740, 30, 188, "ROT = NACHRÜSTEN (F51!)", "red"),
            '  <line x1="34" y1="76" x2="1926" y2="76" stroke="#E2E8F0" stroke-width="1.5"/>',
        ])
        logger.debug("Built interactive heating SVG schematic (%dx%d)", SVG_WIDTH, SVG_HEIGHT)
        return (
            '<svg id="hz-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
            'width="%d" height="%d" font-family="Segoe UI, Arial, sans-serif">\n'
            '%s\n%s\n%s\n</svg>'
            % (SVG_WIDTH, SVG_HEIGHT, SVG_WIDTH, SVG_HEIGHT, h.defs(), header, bands)
        )
