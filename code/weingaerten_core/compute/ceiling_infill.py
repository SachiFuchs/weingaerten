"""Ceiling bay infill (Einschubbretter + Schüttung) between parallel explicit rectangular beams."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry.ortho_polygon import OrthoPolygon, Rect
from ..geometry.rect_ops import AREA_TOL, RectOps
from ..json_values import JsonValues
from ..model.issue_log import IssueLog
from .ceiling_contacts import CeilingContacts

logger = logging.getLogger(__name__)

EPS = 1e-6


class CeilingInfill:
    """Computes infill boards and fill volumes between adjacent parallel beams."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        self._model = model
        self._issues = issues

    def build_all(
        self,
        where: str,
        raw_infill: Any,
        remainder_rects: Sequence[Rect],
        areas: Sequence[Dict[str, Any]],
        joists: Optional[Dict[str, Any]],
        hole_rects: Sequence[Rect],
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """Compute infill blocks for remainder and every wood area; return `(infill_list, is_invalid)`."""
        all_beams = (joists.get("beams") or []) if (joists and joists.get("explicit")) else []
        results: List[Dict[str, Any]] = []
        invalid = False

        if raw_infill is not None:
            rem_beams = [b for b in all_beams if b.get("area_id") is None]
            other_beams = [b for b in all_beams if b.get("area_id") is not None]
            entry, bad = self._compute_context(
                where + ".infill", None, raw_infill, remainder_rects, rem_beams, other_beams, hole_rects
            )
            if bad:
                invalid = True
            elif entry is not None:
                results.extend(entry)

        for area in areas:
            spec = area.get("infill_source")
            if spec is None:
                continue
            loc = "%s.areas.%s.infill" % (where, area["id"])
            if area["type"] != "wood":
                self._issues.error(loc, "Gefachfüllung nur in Holzbereichen zulässig")
                invalid = True
                continue
            area_beams = [b for b in all_beams if b.get("area_id") == area["id"]]
            other_beams = [b for b in all_beams if b.get("area_id") != area["id"]]
            entry, bad = self._compute_context(
                loc, area["id"], spec, area["rects"], area_beams, other_beams, hole_rects
            )
            if bad:
                invalid = True
            elif entry is not None:
                results.extend(entry)

        return results, invalid

    def _compute_context(
        self,
        loc: str,
        area_id: Optional[str],
        spec: Any,
        context_rects: Sequence[Rect],
        beams: Sequence[Dict[str, Any]],
        other_beams: Sequence[Dict[str, Any]],
        hole_rects: Sequence[Rect],
    ) -> Tuple[Optional[List[Dict[str, Any]]], bool]:
        if not isinstance(spec, dict):
            self._issues.error(loc, "Gefachfüllung muss ein Objekt sein")
            return None, True
        boards_ref = spec.get("boards")
        fill_ref = spec.get("fill")
        b_thick = spec.get("board_thickness")
        f_thick = spec.get("thickness")
        if boards_ref not in self._model["elements"] or fill_ref not in self._model["elements"]:
            self._issues.error(loc, "Gefachmaterial unbekannt (%s / %s)" % (boards_ref, fill_ref))
            return None, True
        if not (JsonValues.is_number(b_thick) and float(b_thick) > 0
                and JsonValues.is_number(f_thick) and float(f_thick) > 0):
            self._issues.error(loc, "Brett- und Schüttdicke müssen > 0 sein")
            return None, True
        bt_val, ft_val = float(b_thick), float(f_thick)
        if len(beams) < 2:
            self._issues.error(loc, "Gefachfüllung benötigt mindestens zwei parallele Einzelbalken")
            return None, True

        axes = set()
        beam_rects: List[Tuple[Dict[str, Any], Rect, str]] = []
        for beam in beams:
            rect = beam.get("rect")
            if not rect:
                self._issues.error(loc, "Gefachfüllung erfordert rechteckige Einzelbalken")
                return None, True
            axis, _, _ = CeilingContacts.rect_axis_and_ends(rect, beam.get("width"))
            axes.add(axis)
            beam_rects.append((beam, rect, axis))
        if len(axes) != 1:
            self._issues.error(loc, "Gefachfüllung erfordert parallele Einzelbalken")
            return None, True
        axis = next(iter(axes))

        for i in range(len(beam_rects)):
            for k in range(i + 1, len(beam_rects)):
                if OrthoPolygon.overlap(beam_rects[i][1], beam_rects[k][1]) > AREA_TOL:
                    self._issues.error(loc, "Überlappende Balken verhindern Gefachfüllung")
                    return None, True

        if axis == "x":
            beam_rects.sort(key=lambda t: (t[1][1], t[1][0]))
        else:
            beam_rects.sort(key=lambda t: (t[1][0], t[1][1]))

        subtract_all = list(hole_rects) + [b["rect"] for b in other_beams if b.get("rect")]
        grouped: Dict[float, List[Rect]] = {}
        for idx in range(len(beam_rects) - 1):
            b1, r1, _ = beam_rects[idx]
            b2, r2, _ = beam_rects[idx + 1]
            bay = self._bay_rect(r1, r2, axis)
            if bay is None:
                continue
            clipped = RectOps.intersect_rects([bay], context_rects)
            other_same = [r for j, (_, r, _) in enumerate(beam_rects) if j not in (idx, idx + 1)]
            net_bay = RectOps.subtract_rects(clipped, subtract_all + other_same)
            if RectOps.total_area(net_bay) <= AREA_TOL:
                continue
            z0 = max(float(b1["z0"]), float(b2["z0"]))
            z_top_limit = min(float(b1["z1"]), float(b2["z1"]))
            if z0 + bt_val + ft_val > z_top_limit + EPS:
                self._issues.error(loc, "Einschub + Schüttung überschreiten die Balkenoberkante")
                return None, True
            grouped.setdefault(round(z0, 6), []).extend(net_bay)

        if not grouped:
            self._issues.error(loc, "Keine gültige Gefachfläche zwischen den Balken vorhanden")
            return None, True

        entries: List[Dict[str, Any]] = []
        for z0_key in sorted(grouped):
            rects = RectOps.union_rects(grouped[z0_key])
            area = RectOps.total_area(rects)
            if area <= AREA_TOL:
                continue
            entries.append({
                "area_id": area_id,
                "boards": boards_ref,
                "fill": fill_ref,
                "rects": rects,
                "area": area,
                "z0": z0_key,
                "board_thickness": bt_val,
                "thickness": ft_val,
                "board_volume": area * bt_val,
                "fill_volume": area * ft_val,
            })
        return entries, False

    @staticmethod
    def _bay_rect(r1: Rect, r2: Rect, axis: str) -> Optional[Rect]:
        if axis == "x":
            y0, y1 = r1[1] + r1[3], r2[1]
            x0, x1 = max(r1[0], r2[0]), min(r1[0] + r1[2], r2[0] + r2[2])
            if y1 - y0 > EPS and x1 - x0 > EPS:
                return [x0, y0, x1 - x0, y1 - y0]
            return None
        x0, x1 = r1[0] + r1[2], r2[0]
        y0, y1 = max(r1[1], r2[1]), min(r1[1] + r1[3], r2[1] + r2[3])
        if x1 - x0 > EPS and y1 - y0 > EPS:
            return [x0, y0, x1 - x0, y1 - y0]
        return None
