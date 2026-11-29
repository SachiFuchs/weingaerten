"""Railings in the 2D plan: handrail double-line and square post markers."""
import logging
from typing import Any, Callable, Dict, List

from ..rendering.german_format import GermanFormat
from ..rendering.html_tools import HtmlTools

logger = logging.getLogger(__name__)

Transform = Callable[[float], float]
escape = HtmlTools.escape
decimal = GermanFormat.decimal


class RailingSvg:
    """Draws the `railings` of a storey in `/grundriss`."""

    def __init__(self, to_x: Transform, to_y: Transform) -> None:
        """Args:
            to_x, to_y: plan → SVG coordinate transforms.
        """
        self._to_x, self._to_y = to_x, to_y

    def render(self, storey: Dict[str, Any]) -> str:
        """Return one `<g class="railing">` per railing in the storey."""
        railings = storey.get("railings") or []
        return "".join(self._railing(railing) for railing in railings)

    def _railing(self, railing: Dict[str, Any]) -> str:
        pts = " ".join("%.2f,%.2f" % (self._to_x(p[0]), self._to_y(p[1])) for p in railing["path"])
        posts = "".join(
            '<polygon points="%s" fill="%s" stroke="#333" stroke-width="0.8"/>'
            % (self._poly(p["footprint"]), escape(railing.get("color") or "#F4F4F0"))
            for p in railing["parts"] if p["kind"] == "post")
        title = "%s – Länge %s m, Höhe %s cm" % (
            railing.get("name") or railing["id"], decimal(railing["length"], 2), decimal(railing["height"] * 100, 0))
        return (
            '<g class="railing"><title>%s</title>'
            '<polyline points="%s" fill="none" stroke="#333" stroke-width="4.2" stroke-linecap="square" stroke-linejoin="miter"/>'
            '<polyline points="%s" fill="none" stroke="%s" stroke-width="2.2" stroke-linecap="square" stroke-linejoin="miter"/>'
            '%s</g>' % (escape(title), pts, pts, escape(railing.get("color") or "#F4F4F0"), posts))

    def _poly(self, points: List[List[float]]) -> str:
        return " ".join("%.2f,%.2f" % (self._to_x(p[0]), self._to_y(p[1])) for p in points)
