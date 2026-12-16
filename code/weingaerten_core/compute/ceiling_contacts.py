"""Support geometry and end-contact checks for ceiling beams and girders."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry.ortho_polygon import Rect
from ..geometry.rect_ops import RectOps

logger = logging.getLogger(__name__)

CONTACT_TOL = 0.002


class CeilingContacts:
    """Checks geometric end contacts of ceiling beams against walls and girders."""

    @staticmethod
    def wall_segments(walls_out: Sequence[Dict[str, Any]]) -> List[Tuple[Tuple[float, float], Tuple[float, float]]]:
        """Collect all footprint polygon edges of every wall in the lower storey (including end faces)."""
        segments: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
        for wall in walls_out:
            footprint = wall.get("footprint") or []
            count = len(footprint)
            for i in range(count):
                a = (float(footprint[i][0]), float(footprint[i][1]))
                b = (float(footprint[(i + 1) % count][0]), float(footprint[(i + 1) % count][1]))
                segments.append((a, b))
        return segments

    @staticmethod
    def wall_map(walls_out: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Map wall id to its computed wall dict."""
        return {str(w["id"]): w for w in walls_out if isinstance(w, dict) and w.get("id")}

    @staticmethod
    def girder_map(
        girders: Sequence[Dict[str, Any]],
        structure: Sequence[Dict[str, Any]],
    ) -> Dict[str, Dict[str, Any]]:
        """Map girder/beam id to its computed dict (ceiling girders take precedence over storey structure)."""
        result: Dict[str, Dict[str, Any]] = {}
        for item in structure:
            if isinstance(item, dict) and item.get("kind") == "beam" and item.get("id"):
                result[str(item["id"])] = item
        for item in girders:
            if isinstance(item, dict) and item.get("id"):
                result[str(item["id"])] = item
        return result

    @staticmethod
    def rect_axis_and_ends(rect: Rect, width: Optional[float] = None) -> Tuple[str, Tuple[float, float], Tuple[float, float]]:
        """Return `(axis, end0, end1)` for a beam or girder rect; ends are narrow-face centers sorted ascending."""
        x, y, w, h = rect
        if width is not None:
            if abs(h - width) <= abs(w - width):
                axis = "x"
            else:
                axis = "y"
        else:
            axis = "x" if w >= h else "y"
        if axis == "x":
            cy = y + h * 0.5
            return "x", (x, cy), (x + w, cy)
        cx = x + w * 0.5
        return "y", (cx, y), (cx, y + h)

    @staticmethod
    def point_touches_wall(point: Tuple[float, float], z_val: float, wall: Dict[str, Any], tol: float = CONTACT_TOL) -> bool:
        """Return True if `point` is within `tol` of a wall footprint edge and `z_val` is within wall height ± `tol`."""
        z0 = float(wall.get("z0", 0.0))
        z1 = float(wall.get("z1", 0.0))
        if z_val < z0 - tol or z_val > z1 + tol:
            return False
        footprint = wall.get("footprint") or []
        count = len(footprint)
        for i in range(count):
            a = footprint[i]
            b = footprint[(i + 1) % count]
            if RectOps.point_to_segment_dist(point[0], point[1], a, b) <= tol:
                return True
        return False

    @staticmethod
    def girder_axis_segment(girder: Dict[str, Any]) -> Optional[Tuple[str, Tuple[float, float], Tuple[float, float]]]:
        """Return `(axis, p0, p1)` of a girder or structure beam from its footprint."""
        footprint = girder.get("footprint") or []
        rect, err = RectOps.rect_from_polygon(footprint)
        if err or rect is None:
            return None
        return CeilingContacts.rect_axis_and_ends(rect, girder.get("width"))

    @staticmethod
    def point_touches_girder(
        point: Tuple[float, float],
        beam_axis: str,
        z_beam: float,
        girder: Dict[str, Any],
        tol: float = CONTACT_TOL,
    ) -> bool:
        """Return True if `point` meets a perpendicular girder centerline at `girder.z1` within `tol`."""
        if abs(z_beam - float(girder.get("z1", 0.0))) > tol:
            return False
        seg = CeilingContacts.girder_axis_segment(girder)
        if seg is None:
            return False
        g_axis, p0, p1 = seg
        if g_axis == beam_axis:
            return False
        return RectOps.point_to_segment_dist(point[0], point[1], p0, p1) <= tol

    @staticmethod
    def validate_beam_ends(
        rect: Rect,
        width: float,
        z_beam: float,
        supports: Any,
        free_ends: Any,
        wall_map: Dict[str, Dict[str, Any]],
        girder_map: Dict[str, Dict[str, Any]],
        require_contacts: bool = False,
    ) -> Tuple[List[str], List[Optional[Dict[str, str]]], List[bool]]:
        """Validate beam `supports` and `free_ends` against geometry; return `(errors, norm_supports, norm_free)`."""
        errors: List[str] = []
        norm_sup: List[Optional[Dict[str, str]]] = [None, None]
        norm_free: List[bool] = [False, False]
        if supports is not None:
            if not isinstance(supports, list) or len(supports) != 2:
                errors.append("supports muss genau 2 Einträge haben")
                return errors, norm_sup, norm_free
            norm_sup = [dict(s) if isinstance(s, dict) else None for s in supports]
        if free_ends is not None:
            if not isinstance(free_ends, list) or len(free_ends) != 2 or not all(isinstance(v, bool) for v in free_ends):
                errors.append("free_ends muss genau 2 boolesche Werte enthalten")
                return errors, norm_sup, norm_free
            norm_free = list(free_ends)

        axis, end0, end1 = CeilingContacts.rect_axis_and_ends(rect, width)
        ends = (end0, end1)
        for idx in (0, 1):
            sup = norm_sup[idx]
            free = norm_free[idx]
            if sup is not None and free:
                errors.append("Ende %d darf nicht gleichzeitig Auflager und frei sein" % (idx + 1))
                continue
            if sup is None:
                if require_contacts and not free:
                    errors.append("Ende %d ist weder verbunden noch als frei markiert" % (idx + 1))
                continue
            kind, ref_id = sup.get("kind"), sup.get("id")
            if kind == "wall":
                wall = wall_map.get(str(ref_id))
                if wall is None:
                    errors.append("Ende %d: unbekannte Wand %s" % (idx + 1, ref_id))
                elif not CeilingContacts.point_touches_wall(ends[idx], z_beam, wall):
                    errors.append("Ende %d: kein geometrischer Kontakt zu Wand %s" % (idx + 1, ref_id))
            elif kind == "girder":
                girder = girder_map.get(str(ref_id))
                if girder is None:
                    errors.append("Ende %d: unbekannter Unterzug %s" % (idx + 1, ref_id))
                elif not CeilingContacts.point_touches_girder(ends[idx], axis, z_beam, girder):
                    errors.append("Ende %d: kein senkrechter Höhenkontakt zu Unterzug %s" % (idx + 1, ref_id))
            else:
                errors.append("Ende %d: unbekannte Auflagerart %r" % (idx + 1, kind))
        return errors, norm_sup, norm_free
