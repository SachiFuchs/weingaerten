"""Ceiling girders (deckeneigene Unterzüge): validation, wall contacts and collision checks."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..constants import ID_RE
from ..geometry.ortho_polygon import OrthoPolygon, Rect
from ..geometry.rect_ops import AREA_TOL, RectOps
from ..json_values import JsonValues
from ..model.issue_log import IssueLog
from .ceiling_contacts import CONTACT_TOL, CeilingContacts

logger = logging.getLogger(__name__)

STOCK_TOL = 1e-4


class CeilingGirders:
    """Validates and computes ceiling-owned girders."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        self._model = model
        self._issues = issues

    def build(
        self,
        where: str,
        raw_girders: Any,
        storey_z0: float,
        storey_height: float,
        wall_map: Dict[str, Dict[str, Any]],
        structure: Sequence[Dict[str, Any]],
        hole_rects: Sequence[Rect],
        concrete_areas: Sequence[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """Validate and build `girders[]`; return `(girders_out, is_invalid)`."""
        if raw_girders is None:
            return [], False
        if not isinstance(raw_girders, list):
            self._issues.error(where + ".girders", "girders muss eine Liste sein")
            return [], True
        out: List[Dict[str, Any]] = []
        seen_ids = set()
        invalid = False
        for idx, item in enumerate(raw_girders):
            loc = "%s.girders.%d" % (where, idx)
            built = self._build_one(loc, item, seen_ids, storey_z0, storey_height, wall_map, structure,
                                    hole_rects, concrete_areas, out)
            if built is None:
                invalid = True
            else:
                out.append(built)
        return out, invalid

    def _build_one(
        self,
        loc: str,
        item: Any,
        seen_ids: set,
        storey_z0: float,
        storey_height: float,
        wall_map: Dict[str, Dict[str, Any]],
        structure: Sequence[Dict[str, Any]],
        hole_rects: Sequence[Rect],
        concrete_areas: Sequence[Dict[str, Any]],
        existing: Sequence[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        if not isinstance(item, dict):
            self._issues.error(loc, "Unterzug muss ein Objekt sein")
            return None
        gid = item.get("id")
        if not isinstance(gid, str) or not ID_RE.match(gid) or gid in seen_ids:
            self._issues.error(loc, "Unterzug-ID ungültig oder doppelt: %r" % (gid,))
            return None
        seen_ids.add(gid)
        rect, err = RectOps.rect_from_polygon(item.get("polygon"))
        if err or rect is None:
            self._issues.error(loc, "Unterzug-Polygon ungültig: %s" % err)
            return None
        mat_ref = item.get("material")
        mat = self._model["elements"].get(mat_ref) if isinstance(mat_ref, str) else None
        if not isinstance(mat, dict):
            self._issues.error(loc, "unbekanntes Material: %s" % mat_ref)
            return None
        width, height, z_top = item.get("width"), item.get("height"), item.get("z_top")
        if not (JsonValues.is_number(width) and float(width) > 0
                and JsonValues.is_number(height) and float(height) > 0
                and JsonValues.is_number(z_top)):
            self._issues.error(loc, "Unterzug '%s': Maße oder z_top ungültig" % gid)
            return None
        w_val, h_val, zt_val = float(width), float(height), float(z_top)
        if zt_val < h_val - CONTACT_TOL or zt_val > storey_height + CONTACT_TOL:
            self._issues.error(loc, "Unterzug '%s': height <= z_top <= Geschosshöhe verletzt" % gid)
            return None
        area = RectOps.rect_area(rect)
        length = area / w_val
        if not self._matches_stock(loc, gid, mat, w_val, h_val, length):
            return None
        walls = item.get("walls")
        if not (isinstance(walls, list) and len(walls) == 2 and all(isinstance(w, str) for w in walls)
                and walls[0] != walls[1]):
            self._issues.error(loc, "Unterzug '%s' benötigt zwei verschiedene Wand-IDs" % gid)
            return None
        z0, z1 = storey_z0 + zt_val - h_val, storey_z0 + zt_val
        if not self._check_wall_ends(loc, gid, rect, w_val, z0, z1, walls, wall_map):
            return None
        if not self._check_collisions(loc, gid, rect, z0, z1, structure, hole_rects, concrete_areas, existing):
            return None
        return {
            "id": gid,
            "name": str(item.get("name") or gid),
            "kind": "beam",
            "footprint": RectOps.polygon_from_rect(rect),
            "rect": rect,
            "material": mat_ref,
            "width": w_val,
            "height": h_val,
            "z_top": zt_val,
            "z0": z0,
            "z1": z1,
            "length": length,
            "volume": area * h_val,
            "walls": list(walls),
            "color": (mat.get("appearance") or {}).get("color"),
        }

    def _matches_stock(self, loc: str, gid: str, mat: Dict[str, Any], width: float, height: float, length: float) -> bool:
        stock = mat.get("timber_stock")
        if not isinstance(stock, dict):
            self._issues.error(loc, "Unterzug '%s': Material hat kein Katalogholz (timber_stock)" % gid)
            return False
        sw, sh, sl = stock.get("width"), stock.get("height"), stock.get("length")
        if not (JsonValues.is_number(sw) and JsonValues.is_number(sh) and JsonValues.is_number(sl)):
            self._issues.error(loc, "Unterzug '%s': Katalogholz-Maße ungültig" % gid)
            return False
        if abs(float(sw) - width) > STOCK_TOL or abs(float(sh) - height) > STOCK_TOL:
            self._issues.error(loc, "Unterzug '%s': Querschnitt weicht vom Katalogholz ab" % gid)
            return False
        if length > float(sl) + STOCK_TOL:
            self._issues.error(loc, "Unterzug '%s': Länge überschreitet Katalogholz-Maximallänge" % gid)
            return False
        return True

    def _check_wall_ends(
        self,
        loc: str,
        gid: str,
        rect: Rect,
        width: float,
        z0: float,
        z1: float,
        walls: List[str],
        wall_map: Dict[str, Dict[str, Any]],
    ) -> bool:
        _, end0, end1 = CeilingContacts.rect_axis_and_ends(rect, width)
        for idx, (pt, wid) in enumerate(((end0, walls[0]), (end1, walls[1]))):
            wall = wall_map.get(wid)
            if wall is None:
                self._issues.error(loc, "Unterzug '%s': unbekannte Wand '%s'" % (gid, wid))
                return False
            if not (CeilingContacts.point_touches_wall(pt, z1, wall)
                    and float(wall.get("z0", 0.0)) - CONTACT_TOL <= z0):
                self._issues.error(loc, "Unterzug '%s': Ende %d hat keinen Kontakt zu Wand '%s'" % (gid, idx + 1, wid))
                return False
        return True

    def _check_collisions(
        self,
        loc: str,
        gid: str,
        rect: Rect,
        z0: float,
        z1: float,
        structure: Sequence[Dict[str, Any]],
        hole_rects: Sequence[Rect],
        concrete_areas: Sequence[Dict[str, Any]],
        existing: Sequence[Dict[str, Any]],
    ) -> bool:
        for hole in hole_rects:
            if OrthoPolygon.overlap(rect, hole) > AREA_TOL:
                self._issues.error(loc, "Unterzug '%s' schneidet Aussparung/Schacht" % gid)
                return False
        for conc in concrete_areas:
            if z1 > conc["z0"] + 1e-6 and z0 < conc["z1"] - 1e-6:
                if OrthoPolygon.overlap_area([rect], conc["rects"]) > AREA_TOL:
                    self._issues.error(loc, "Unterzug '%s' überschneidet Betonbereich '%s'" % (gid, conc["id"]))
                    return False
        for other in list(existing) + list(structure):
            oz0, oz1 = float(other.get("z0", 0.0)), float(other.get("z1", 0.0))
            if z1 <= oz0 + 1e-6 or z0 >= oz1 - 1e-6:
                continue
            fp = other.get("footprint") or []
            if len(fp) >= 3 and OrthoPolygon.polygon_overlap([tuple(p) for p in fp], [rect]) > AREA_TOL:
                self._issues.error(loc, "Unterzug '%s' überschneidet Tragwerk '%s'" % (gid, other.get("id")))
                return False
        return True
