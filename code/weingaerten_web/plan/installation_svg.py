"""Installed TGA parts (`house/tga/parts`) and wall/floor penetrations in the plan of one storey."""
import logging
import math
from typing import Any, Callable, Dict, List, Optional

from ..rendering.german_format import GermanFormat
from ..rendering.html_tools import HtmlTools

logger = logging.getLogger(__name__)

Transform = Callable[[float], float]
escape = HtmlTools.escape
decimal = GermanFormat.decimal
PEN_COLOR = "#E5332A"
MIN_PLAN_LENGTH = 0.005


class InstallationSvg:
    """Draws wall-hosted and free TGA parts (`installation.parts`) and penetrations for one storey."""

    def __init__(self, to_x: Transform, to_y: Transform, scale: float) -> None:
        """Args:
            to_x, to_y: plan → SVG transforms.
            scale: px per metre.
        """
        self._to_x = to_x
        self._to_y = to_y
        self._scale = scale

    def render(self, installation: Optional[Dict[str, Any]], storey: Dict[str, Any]) -> str:
        """Return a `<g class="installation">` or "" when no parts or penetrations lie in `storey`."""
        if not installation:
            return ""
        sid = storey["id"]
        elements: List[str] = []
        for part in installation.get("parts") or []:
            if part.get("storey") != sid:
                continue
            elements.extend(self._part(part))
        for pen in installation.get("penetrations") or []:
            if pen.get("kind") == "through" and pen.get("storey") == sid and pen.get("position"):
                elements.append(self._penetration(pen))
        return '<g class="installation">%s</g>' % "".join(elements) if elements else ""

    def _part(self, part: Dict[str, Any]) -> List[str]:
        out: List[str] = []
        title = self._title(part)
        color = part.get("color") or "#666666"
        width = max(2.0, float(part.get("outer_diameter") or 0.02) * self._scale)
        dashed = part.get("shape") == "cable" or bool(part.get("cable"))
        for a, b in part.get("legs") or []:
            out.append(self._leg(a, b, width, color, dashed, title))
        if part.get("shape") in ("box", "insert") and part.get("origin"):
            out.append(self._box(part, color, title))
        return out

    def _leg(self, a: List[float], b: List[float], width: float, color: str, dashed: bool, title: str) -> str:
        if math.hypot(b[0] - a[0], b[1] - a[1]) < MIN_PLAN_LENGTH:
            return ('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s"><title>%s (senkrecht)</title></circle>'
                    % (self._to_x(a[0]), self._to_y(a[1]), max(2.0, width / 2), color, title))
        dash = ' stroke-dasharray="6 3"' if dashed else ""
        return ('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="%.2f" '
                'stroke-linecap="round"%s><title>%s</title></line>'
                % (self._to_x(a[0]), self._to_y(a[1]), self._to_x(b[0]), self._to_y(b[1]),
                   color, width, dash, title))

    def _box(self, part: Dict[str, Any], color: str, title: str) -> str:
        origin = part["origin"]
        x, y = self._to_x(origin[0]), self._to_y(origin[1])
        is_elec = part.get("trade") == "electrical"
        fill = "#FFFFFF" if is_elec else color
        stroke = "#E53935" if is_elec else "#444444"
        return ('<rect x="%.2f" y="%.2f" width="7" height="7" fill="%s" stroke="%s" stroke-width="1.5">'
                '<title>%s</title></rect>' % (x - 3.5, y - 3.5, fill, stroke, title))

    def _penetration(self, pen: Dict[str, Any]) -> str:
        pos = pen["position"]
        x, y = self._to_x(pos[0]), self._to_y(pos[1])
        drill = float(pen.get("core_drill") or 0.05)
        radius = max(4.0, drill / 2 * self._scale)
        label = "Durchbruch %s: Kernbohrung Ø %s cm, Teil %s" % (
            pen.get("element_name") or pen.get("element") or "",
            decimal(drill * 100, 0),
            pen.get("part") or "",
        )
        return ('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="none" stroke="%s" stroke-width="1.6">'
                '<title>%s</title></circle>' % (x, y, radius, PEN_COLOR, escape(label)))

    @staticmethod
    def _title(part: Dict[str, Any]) -> str:
        name = part.get("component_name") or part.get("component") or ""
        z_cm = decimal(float(part.get("z") or 0.0) * 100, 0)
        return escape("%s – %s (z = %s cm)" % (part["id"], name, z_cm))
