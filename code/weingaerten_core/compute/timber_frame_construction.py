"""Applies an activated timber-frame draft to a wall's layers, faces and 3D construction."""
import logging
from typing import Any, Dict, List

from ..model.issue_log import IssueLog
from .wall_data import WallData

logger = logging.getLogger(__name__)


class TimberFrameConstruction:
    """Replaces core/cover layers and face material areas when `wall.timber_frame_active` is True."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        """Args:
            model: loaded model containing catalog `elements`.
            issues: receives validation errors for invalid active timber-frame walls.
        """
        self._elements = model.get("elements") or {}
        self._issues = issues

    def apply(self, wall: WallData) -> None:
        """Activate timber-frame construction on `wall` if `wall.timber_frame_active` is True."""
        if not wall.timber_frame_active:
            return
        errors = self._check_activation(wall)
        if errors:
            for msg in errors:
                self._issues.error(wall.where, msg)
            # do not render invalid active timber-frame walls as masonry
            for layer in wall.layers:
                layer["pieces"] = []
                layer["volume"] = 0.0
            wall.timber_frame_construction = {
                "active": True, "valid": False, "errors": errors, "replaced_layers": [],
                "solid_parts": [], "material_volumes": {}, "material_areas": {"first": {}, "last": {}},
            }
            return

        preview = wall.timber_frame_preview or {}
        replaced = set(preview.get("replaced_layers") or [])
        for layer in wall.layers:
            if layer.get("index") in replaced:
                layer["pieces"] = []
                layer["volume"] = 0.0
                layer["timber_frame_replaced"] = True

        self._apply_face_areas(wall, preview)
        wall.timber_frame_construction = {
            "active": True,
            "valid": True,
            "errors": [],
            "layer": preview["layer"],
            "visible_first": preview["visible_first"],
            "visible_last": preview["visible_last"],
            "replaced_layers": sorted(replaced),
            "solid_parts": preview["solid_parts"],
            "material_volumes": preview["material_volumes"],
            "material_areas": preview["material_areas"],
        }

    def _check_activation(self, wall: WallData) -> List[str]:
        errors: List[str] = []
        if not isinstance(wall.timber_frame_draft, dict):
            return ["Aktive Fachwerkwand ohne gespeicherten Entwurf"]
        if self._has_facade_cladding(wall):
            errors.append("Aktive Fachwerkwand mit Fassadenschalung wird nicht unterstützt")
        preview = wall.timber_frame_preview
        if not isinstance(preview, dict):
            errors.append("Fachwerkentwurf konnte nicht berechnet werden")
            return errors
        if not preview.get("beams"):
            errors.append("Aktive Fachwerkwand benötigt mindestens einen Balken")
        if not preview.get("valid"):
            issues = preview.get("issues") or ["Fachwerkentwurf enthält Konflikte"]
            errors.extend("Aktives Fachwerk ungültig: %s" % msg for msg in issues)
        return errors

    def _has_facade_cladding(self, wall: WallData) -> bool:
        assembly = self._elements.get(wall.info["ref"]) or {}
        return any(isinstance(layer, dict) and layer.get("cladding") for layer in assembly.get("layers") or [])

    @staticmethod
    def _apply_face_areas(wall: WallData, preview: Dict[str, Any]) -> None:
        first_key = "outside" if wall.is_exterior else "left"
        last_key = "inside" if wall.is_exterior else "right"
        mat_areas = preview.get("material_areas") or {}
        if preview.get("visible_first") and first_key in wall.faces and mat_areas.get("first"):
            TimberFrameConstruction._assign_face(wall.faces[first_key], mat_areas["first"])
        if preview.get("visible_last") and last_key in wall.faces and mat_areas.get("last"):
            TimberFrameConstruction._assign_face(wall.faces[last_key], mat_areas["last"])

    @staticmethod
    def _assign_face(face: Dict[str, Any], areas: Dict[str, float]) -> None:
        face["material_areas"] = dict(areas)
        total = sum(areas.values())
        if total <= 1e-9:
            return
        for segment in face.get("segments") or []:
            share = float(segment.get("area") or 0.0) / total
            if share > 0:
                segment["material_areas"] = {mat: val * share for mat, val in areas.items()}
