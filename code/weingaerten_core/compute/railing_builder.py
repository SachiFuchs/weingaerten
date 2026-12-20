"""Railings (Geländer / Absturzsicherungen, IfcRailing) of a storey."""
import logging
from typing import Any, Dict, List, Optional

from ..constants import TOLERANCE
from ..json_values import JsonValues
from ..model.issue_log import IssueLog
from ..validation.class_validator import ClassValidator
from .railing_geometry import RailingGeometry

logger = logging.getLogger(__name__)

MIN_GUARD_HEIGHT = 0.90


class RailingBuilder:
    """Validates and builds `railings` of a storey; invalid railings are reported and skipped."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        """Args:
            model: the loaded model (materials).
            issues: receives railing errors and warnings.
        """
        self._model = model
        self._issues = issues

    def build(self, storey_ref: str, storey: Dict[str, Any], elevation: float) -> List[Dict[str, Any]]:
        """Return the computed railings of the storey in file order.

        Args:
            storey_ref: `storey:<id>`.
            storey: the storey JSON.
            elevation: storey floor z in metres.
        """
        specs = [r for r in (storey.get("railings") or []) if isinstance(r, dict)]
        ids = [r.get("id") for r in specs]
        for dup in set(ids):
            if ids.count(dup) > 1:
                self._issues.error("%s.%s" % (storey_ref, dup), "doppelte Geländer-id")
        result = []
        for spec in specs:
            built = self._railing("%s.%s" % (storey_ref, spec.get("id")), spec, elevation)
            if built is not None:
                result.append(built)
        return result

    def _railing(self, where: str, spec: Dict[str, Any], elevation: float) -> Optional[Dict[str, Any]]:
        if not self._checked_materials(where, spec):
            return None
        if not self._checked_numbers(where, spec):
            return None
        if not self._checked_path(where, spec.get("path")):
            return None
        height = float(spec["height"])
        if height < MIN_GUARD_HEIGHT - TOLERANCE:
            self._issues.warning(where, "Geländer niedriger als 90 cm (Absturzsicherung)")
        z0 = elevation + float(spec.get("z0") or 0.0)
        color = self._resolve_color(spec)
        geom = RailingGeometry(spec, z0, color).build()
        return {
            "id": spec.get("id"), "name": spec.get("name"), "material": spec["material"],
            "paint": spec.get("paint"), "color": color, "height": height,
            "bottom_clearance": float(spec.get("bottom_clearance", 0.09)),
            "z0": z0, "z1": z0 + height, "path": [[float(p[0]), float(p[1])] for p in spec["path"]],
            "length": geom["length"], "ornament": spec.get("ornament") or "none",
            "estimated": bool(spec.get("estimated")), "planned": bool(spec.get("planned")), "note": spec.get("note"),
            "counts": geom["counts"], "parts": geom["parts"], "ornaments": geom["ornaments"],
            "volume": geom["volume"], "paint_area": geom["paint_area"]}

    def _checked_materials(self, where: str, spec: Dict[str, Any]) -> bool:
        for key in ("material", "paint"):
            ref = spec.get(key)
            if ref is None and key == "paint":
                continue
            if not ClassValidator.is_material(self._model, ref):
                self._issues.error(where, "unbekannt: %s" % ref)
                return False
        return True

    def _checked_numbers(self, where: str, spec: Dict[str, Any]) -> bool:
        height = spec.get("height")
        clearance = spec.get("bottom_clearance", 0.09)
        post_sp = spec.get("post_spacing", 2.0)
        bal_sp = spec.get("baluster_spacing", 0.13)
        z0_local = spec.get("z0", 0.0)
        valid = (JsonValues.is_number(height) and height > 0
                 and JsonValues.is_number(clearance) and 0 <= clearance < height - 0.1
                 and JsonValues.is_number(post_sp) and post_sp > 0
                 and JsonValues.is_number(bal_sp) and bal_sp > 0
                 and JsonValues.is_number(z0_local))
        if not valid:
            self._issues.error(where, "Maße ungültig")
            return False
        return True

    def _checked_path(self, where: str, path: Any) -> bool:
        if not (isinstance(path, list) and len(path) >= 2 and all(
                isinstance(p, list) and len(p) == 2 and all(JsonValues.is_number(v) for v in p) for p in path)):
            self._issues.error(where, "Verlauf ungültig")
            return False
        for a, b in zip(path, path[1:]):
            if ((float(b[0]) - float(a[0])) ** 2 + (float(b[1]) - float(a[1])) ** 2) ** 0.5 <= TOLERANCE:
                self._issues.error(where, "Verlauf ungültig")
                return False
        return True

    def _resolve_color(self, spec: Dict[str, Any]) -> str:
        elements = self._model["elements"]
        for ref in (spec.get("paint"), spec.get("material")):
            if isinstance(ref, str) and ref in elements:
                color = (elements[ref].get("appearance") or {}).get("color")
                if color:
                    return color
        return "#F4F4F0"
