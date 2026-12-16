"""CEILING_CHECK: read-only geometric conflict check for draft areas, beams and openings."""
import logging
from typing import Any, Dict, List

from ..constants import ID_RE
from ..geometry.ortho_polygon import OrthoPolygon, Rect
from ..geometry.rect_ops import AREA_TOL, RectOps

logger = logging.getLogger(__name__)


class CeilingCheckService:
    """Validates draft areas, beams and openings against ceiling outline, cutouts and each other."""

    @staticmethod
    def check(model: Dict[str, Any], request: Dict[str, Any]) -> Dict[str, Any]:
        """Return `{valid, area_net, area_remainder}` or `{valid: False, errors}` without mutating data."""
        storey_id = request.get("storey")
        ceiling_id = request.get("ceiling")
        if not (isinstance(storey_id, str) and ID_RE.match(storey_id)
                and isinstance(ceiling_id, str) and ID_RE.match(ceiling_id)):
            return {"error": "ungültige Geschoss- oder Decken-ID"}
        for key in ("areas", "beams", "openings"):
            if not isinstance(request.get(key), list):
                return {"error": "%s muss eine Liste sein" % key}

        storey = next((s for s in model.get("storeys_out") or [] if s["id"] == storey_id), None)
        if storey is None:
            return {"error": "unbekanntes Geschoss: %s" % storey_id}
        ceiling = next((c for c in storey.get("ceilings") or [] if c["id"] == ceiling_id), None)
        if ceiling is None:
            return {"error": "unbekannte Decke: %s" % ceiling_id}

        outline_pts = [tuple(p) for p in ceiling["polygon"]]
        outline_rects = OrthoPolygon.rects(outline_pts)
        cutout_rects = [r for poly in (ceiling.get("cutouts") or [])
                        for r in [RectOps.rect_from_polygon(poly)[0]] if r is not None]

        errors: List[str] = []
        areas_parsed = CeilingCheckService._parse_areas(request["areas"], outline_rects, errors)
        openings_parsed = CeilingCheckService._parse_openings(
            request["openings"], outline_rects, {a["id"] for a in areas_parsed}, errors
        )
        hole_rects = cutout_rects + [o["rect"] for o in openings_parsed]
        concrete_rects = [a["rect"] for a in areas_parsed if a["type"] == "concrete"]
        CeilingCheckService._check_beams(request["beams"], outline_rects, hole_rects, concrete_rects, errors)

        if errors:
            return {"valid": False, "errors": errors}

        area_rects = [a["rect"] for a in areas_parsed]
        rem_net = RectOps.subtract_rects(RectOps.subtract_rects(outline_rects, area_rects), hole_rects)
        area_remainder = RectOps.total_area(rem_net)
        area_net = area_remainder + sum(RectOps.total_area(RectOps.subtract_rects([a["rect"]], hole_rects))
                                        for a in areas_parsed)
        return {
            "valid": True,
            "area_net": round(area_net, 4),
            "area_remainder": round(area_remainder, 4),
        }

    @staticmethod
    def _parse_areas(raw: List[Any], outline_rects: List[Rect], errors: List[str]) -> List[Dict[str, Any]]:
        parsed: List[Dict[str, Any]] = []
        seen = set()
        for idx, item in enumerate(raw):
            if not isinstance(item, dict):
                errors.append("Bereich %d ist kein Objekt" % (idx + 1))
                continue
            aid = item.get("id")
            if not isinstance(aid, str) or not ID_RE.match(aid) or aid in seen:
                errors.append("Bereichs-ID ungültig oder doppelt: %r" % (aid,))
                continue
            seen.add(aid)
            kind = item.get("type")
            if kind not in ("wood", "concrete"):
                errors.append("Bereich '%s': ungültiger Typ %r" % (aid, kind))
                continue
            rect, err = RectOps.rect_from_polygon(item.get("polygon"))
            if err or rect is None:
                errors.append("Bereich '%s': %s" % (aid, err))
                continue
            if not RectOps.rect_inside_rects(rect, outline_rects):
                errors.append("Bereich '%s' liegt außerhalb des Deckenumrisses" % aid)
                continue
            for other in parsed:
                if OrthoPolygon.overlap(rect, other["rect"]) > AREA_TOL:
                    errors.append("Bereich '%s' überlappt Bereich '%s'" % (aid, other["id"]))
            parsed.append({"id": aid, "type": kind, "rect": rect})
        return parsed

    @staticmethod
    def _parse_openings(raw: List[Any], outline_rects: List[Rect], area_ids: set, errors: List[str]) -> List[Dict[str, Any]]:
        parsed: List[Dict[str, Any]] = []
        seen = set()
        for idx, item in enumerate(raw):
            if not isinstance(item, dict):
                errors.append("Aussparung %d ist kein Objekt" % (idx + 1))
                continue
            oid = item.get("id")
            if not isinstance(oid, str) or not ID_RE.match(oid) or oid in seen:
                errors.append("Aussparungs-ID ungültig oder doppelt: %r" % (oid,))
                continue
            seen.add(oid)
            rect, err = RectOps.rect_from_polygon(item.get("polygon"))
            if err or rect is None:
                errors.append("Aussparung '%s': %s" % (oid, err))
                continue
            if not RectOps.rect_inside_rects(rect, outline_rects):
                errors.append("Aussparung '%s' liegt außerhalb des Deckenumrisses" % oid)
                continue
            area_ref = item.get("area")
            if area_ref is not None and area_ref not in area_ids:
                errors.append("Aussparung '%s' verweist auf unbekannten Bereich '%s'" % (oid, area_ref))
                continue
            parsed.append({"id": oid, "rect": rect})
        return parsed

    @staticmethod
    def _check_beams(
        raw: List[Any],
        outline_rects: List[Rect],
        hole_rects: List[Rect],
        concrete_rects: List[Rect],
        errors: List[str],
    ) -> None:
        seen = set()
        for idx, item in enumerate(raw):
            if not isinstance(item, dict):
                errors.append("Balken %d ist kein Objekt" % (idx + 1))
                continue
            bid = item.get("id")
            if not isinstance(bid, str) or not ID_RE.match(bid) or bid in seen:
                errors.append("Balken-ID ungültig oder doppelt: %r" % (bid,))
                continue
            seen.add(bid)
            rect, err = RectOps.rect_from_polygon(item.get("polygon"))
            if err or rect is None:
                errors.append("Balken '%s': %s" % (bid, err))
                continue
            if not RectOps.rect_inside_rects(rect, outline_rects):
                errors.append("Balken '%s' liegt außerhalb des Deckenumrisses" % bid)
            for hole in hole_rects:
                if OrthoPolygon.overlap(rect, hole) > AREA_TOL:
                    errors.append("Balken '%s' schneidet Aussparung oder Schacht" % bid)
                    break
            for conc in concrete_rects:
                if OrthoPolygon.overlap(rect, conc) > AREA_TOL:
                    errors.append("Balken '%s' schneidet Betonbereich" % bid)
                    break
