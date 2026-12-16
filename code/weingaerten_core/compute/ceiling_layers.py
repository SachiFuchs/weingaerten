"""Ceiling layers with local overrides, role classification, multi-level slices and girder cutouts."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry.ortho_polygon import Rect
from ..geometry.rect_ops import RectOps
from ..json_values import JsonValues
from ..model.issue_log import IssueLog

logger = logging.getLogger(__name__)

EPS = 1e-9


class CeilingLayers:
    """Computes ceiling layer volumes, visible areas and 3D slices across remainder and areas."""

    def __init__(self, model: Dict[str, Any], issues: IssueLog) -> None:
        self._model = model
        self._issues = issues

    def resolve_specs(
        self,
        where: str,
        assembly: Dict[str, Any],
        info: Dict[str, Any],
        raw_overrides: Any,
        require_roles: bool,
    ) -> Tuple[List[Dict[str, Any]], bool]:
        """Merge catalog layers with optional `layer_overrides` and validate roles; return `(specs, invalid)`."""
        base_layers = info["layers"]
        ifc_entity = ((assembly.get("ifc") or {}).get("entity") or "").lower()
        default_role = "lining" if ifc_entity == "ifccovering" else None

        if raw_overrides is None:
            specs = []
            for layer in base_layers:
                src = assembly["layers"][layer["index"]]
                role = src.get("role") or default_role
                specs.append({
                    "index": layer["index"],
                    "material": layer["material"],
                    "thickness": float(layer["thickness"]),
                    "direction": src.get("direction"),
                    "role": role,
                })
            if require_roles and any(s["role"] is None for s in specs):
                self._issues.error(where + ".layer_overrides",
                                   "Schichtrollen (lining/structure) müssen vor Tragwerkswechsel festgelegt werden")
                return specs, True
            return specs, False

        if not isinstance(raw_overrides, list) or len(raw_overrides) != len(base_layers) or not raw_overrides:
            self._issues.error(where + ".layer_overrides",
                               "layer_overrides muss dieselbe Schichtanzahl wie der Katalogaufbau haben")
            return [], True

        specs = []
        invalid = False
        for idx, (base, ov) in enumerate(zip(base_layers, raw_overrides)):
            loc = "%s.layer_overrides.%d" % (where, idx)
            if not isinstance(ov, dict):
                self._issues.error(loc, "Schicht-Override muss ein Objekt sein")
                invalid = True
                continue
            mat_ref = ov.get("material")
            thick = ov.get("thickness")
            role = ov.get("role") or assembly["layers"][base["index"]].get("role") or default_role
            if not isinstance(mat_ref, str) or mat_ref not in self._model["elements"]:
                self._issues.error(loc, "unbekanntes Material: %s" % mat_ref)
                invalid = True
                continue
            if not (JsonValues.is_number(thick) and float(thick) > 0):
                self._issues.error(loc, "Schichtdicke muss > 0 sein")
                invalid = True
                continue
            if role is not None and role not in ("lining", "structure"):
                self._issues.error(loc, "ungültige Schichtrolle: %r" % (role,))
                invalid = True
                continue
            specs.append({
                "index": base["index"],
                "material": mat_ref,
                "thickness": float(thick),
                "direction": assembly["layers"][base["index"]].get("direction"),
                "role": role,
            })
        if not invalid and require_roles and any(s["role"] is None for s in specs):
            self._issues.error(where + ".layer_overrides",
                               "Schichtrollen (lining/structure) müssen vor Tragwerkswechsel festgelegt werden")
            invalid = True
        return specs, invalid

    def build_layers(
        self,
        specs: Sequence[Dict[str, Any]],
        ceiling_level: float,
        remainder_rects: Sequence[Rect],
        areas: Sequence[Dict[str, Any]],
        base_structure: Optional[Dict[str, Any]],
        girders: Sequence[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], float, float]:
        """Compute layers with slices, girder cutouts, volume and visible_area; return `(layers, z_bottom, thickness)`."""
        base_type = (base_structure or {}).get("type", "existing")
        keep_base_structure = base_type == "existing"
        regions: List[Tuple[Sequence[Rect], float, bool]] = [(remainder_rects, ceiling_level, keep_base_structure)]
        for area in areas:
            regions.append((area["rects"], area["level"], False))

        offsets = self._region_offsets(specs, regions)
        out_layers: List[Dict[str, Any]] = []
        total_thick = sum(s["thickness"] for s in specs)
        z_bottom = ceiling_level - total_thick
        girder_boxes = [(g["rect"], float(g["z0"]), float(g["z1"])) for g in girders if g.get("rect")]

        for spec_idx, spec in enumerate(specs):
            slices: List[Dict[str, Any]] = []
            for reg_idx, (rects, _level, has_struct) in enumerate(regions):
                if not rects:
                    continue
                if spec["role"] == "structure" and not has_struct:
                    continue
                z0, z1 = offsets[reg_idx][spec_idx]
                z_bottom = min(z_bottom, z0)
                slices.extend(self._subtract_girders(rects, z0, z1, girder_boxes))
            volume = sum(RectOps.total_area(s["rects"]) * (s["z1"] - s["z0"]) for s in slices)
            all_rects = [r for s in slices for r in s["rects"]]
            mat = self._model["elements"].get(spec["material"], {})
            z0_ref = ceiling_level - sum(s["thickness"] for s in specs[: spec_idx + 1])
            z1_ref = z0_ref + spec["thickness"]
            entry: Dict[str, Any] = {
                "index": spec["index"],
                "material": spec["material"],
                "z0": z0_ref,
                "z1": z1_ref,
                "thickness": spec["thickness"],
                "volume": volume,
                "direction": spec.get("direction"),
                "color": (mat.get("appearance") or {}).get("color"),
                "rects": all_rects,
                "slices": slices,
                "visible_area": 0.0,
            }
            if spec.get("role") is not None:
                entry["role"] = spec["role"]
            out_layers.append(entry)

        self._assign_visible_areas(out_layers, specs, regions)
        return out_layers, z_bottom, total_thick

    @staticmethod
    def _region_offsets(
        specs: Sequence[Dict[str, Any]],
        regions: Sequence[Tuple[Sequence[Rect], float, bool]],
    ) -> List[List[Tuple[float, float]]]:
        result: List[List[Tuple[float, float]]] = []
        for _rects, level, has_struct in regions:
            cur = level
            reg_z: List[Tuple[float, float]] = []
            for spec in specs:
                if spec["role"] == "structure" and not has_struct:
                    reg_z.append((cur, cur))
                else:
                    reg_z.append((cur - spec["thickness"], cur))
                    cur -= spec["thickness"]
            result.append(reg_z)
        return result

    @staticmethod
    def _subtract_girders(
        rects: Sequence[Rect],
        z0: float,
        z1: float,
        girder_boxes: Sequence[Tuple[Rect, float, float]],
    ) -> List[Dict[str, Any]]:
        if z1 - z0 <= EPS:
            return []
        cuts = {z0, z1}
        overlapping = [gb for gb in girder_boxes if gb[2] > z0 + EPS and gb[1] < z1 - EPS]
        for _gr, gz0, gz1 in overlapping:
            if z0 + EPS < gz0 < z1 - EPS:
                cuts.add(gz0)
            if z0 + EPS < gz1 < z1 - EPS:
                cuts.add(gz1)
        zs = sorted(cuts)
        slices: List[Dict[str, Any]] = []
        for a, b in zip(zs, zs[1:]):
            if b - a <= EPS:
                continue
            mid = (a + b) * 0.5
            holes = [gr for gr, gz0, gz1 in overlapping if gz0 <= mid <= gz1]
            pieces = RectOps.subtract_rects(rects, holes) if holes else [list(r) for r in rects]
            if pieces:
                slices.append({"rects": pieces, "z0": a, "z1": b})
        return slices

    @staticmethod
    def _assign_visible_areas(
        out_layers: List[Dict[str, Any]],
        specs: Sequence[Dict[str, Any]],
        regions: Sequence[Tuple[Sequence[Rect], float, bool]],
    ) -> None:
        # for each region, the lowest active layer is the visible underside
        for rects, _level, has_struct in regions:
            reg_area = RectOps.total_area(rects)
            if reg_area <= EPS:
                continue
            for idx in range(len(specs) - 1, -1, -1):
                if specs[idx]["role"] == "structure" and not has_struct:
                    continue
                out_layers[idx]["visible_area"] += reg_area
                break
