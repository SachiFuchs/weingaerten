"""BOM tally for ceilings: layers, concrete areas, infill, per-beam joists, girders and invalid blocker."""
import logging
from typing import Any, Dict, List, Optional, Tuple

from .material_tally import MaterialTally

logger = logging.getLogger(__name__)

INVALID_FLAGS = (
    ("joists_invalid", "Deckenbalken"),
    ("openings_invalid", "Aussparungen"),
    ("layer_overrides_invalid", "lokale Schichten"),
    ("areas_invalid", "Bereiche"),
    ("girders_invalid", "Unterzüge"),
    ("infill_invalid", "Gefachfüllung"),
    ("base_structure_invalid", "Bestandstragwerk"),
)


class CeilingTally:
    """Computes BOM rows and material volumes for ceilings and ceiling-owned girders."""

    def __init__(self, materials: MaterialTally, totals: Dict[str, Any]) -> None:
        self._materials = materials
        self._totals = totals

    @staticmethod
    def blocker(model: Dict[str, Any]) -> Optional[str]:
        """Return an error string if any ceiling contains invalid new constructs, else None."""
        for storey in model.get("storeys_out") or []:
            for ceiling in storey.get("ceilings") or []:
                for flag, label in INVALID_FLAGS:
                    if ceiling.get(flag):
                        return "BOM verweigert: Decke %s.%s hat ungültige %s" % (storey["id"], ceiling["id"], label)
        return None

    def tally(self, storey: Dict[str, Any], ceiling: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Tally one ceiling into `materials` and `totals`; return `(ceiling_row, girder_structure_rows)`."""
        layer_volume = 0.0
        has_visible = any(layer.get("visible_area", 0.0) > 0 for layer in ceiling.get("layers") or [])
        for layer in ceiling.get("layers") or []:
            self._materials.add(layer["material"], "volume", layer["volume"])
            layer_volume += layer["volume"]
            if has_visible and layer.get("visible_area", 0.0) > 0:
                self._materials.add(layer["material"], "area_inside", layer["visible_area"])
        if not has_visible and ceiling.get("layers"):
            self._materials.add(ceiling["layers"][-1]["material"], "area_inside", ceiling["area"])

        concrete_volume = 0.0
        for conc in ceiling.get("concrete_areas") or []:
            self._materials.add(conc["material"], "volume", conc["volume"])
            concrete_volume += conc["volume"]

        infill_volume = 0.0
        for inf in ceiling.get("infill") or []:
            self._materials.add(inf["boards"], "volume", inf["board_volume"])
            self._materials.add(inf["fill"], "volume", inf["fill_volume"])
            infill_volume += inf["board_volume"] + inf["fill_volume"]

        ceiling_vol = layer_volume + concrete_volume + infill_volume
        self._totals["ceiling_volume"] += ceiling_vol

        joists = ceiling.get("joists")
        joist_summary = None
        if joists:
            for beam in joists.get("beams") or []:
                b_mat = beam.get("material") or joists["material"]
                self._materials.add(b_mat, "volume", beam["volume"])
            self._totals["joist_volume"] += joists["volume"]
            joist_summary = {
                "material": joists["material"],
                "count": joists["count"],
                "length": joists["length"],
                "volume": joists["volume"],
                "estimated": joists["estimated"],
            }

        girder_rows: List[Dict[str, Any]] = []
        for girder in ceiling.get("girders") or []:
            self._materials.add(girder["material"], "volume", girder["volume"])
            self._totals["structure_volume"] += girder["volume"]
            girder_rows.append({
                "structure": girder["id"],
                "storey": storey["id"],
                "name": girder["name"],
                "kind": girder["kind"],
                "material": girder["material"],
                "length": girder["length"],
                "volume": girder["volume"],
            })

        row: Dict[str, Any] = {
            "ceiling": ceiling["id"],
            "storey": storey["id"],
            "name": ceiling["name"],
            "assembly": ceiling["assembly"],
            "area": ceiling["area"],
            "volume": ceiling_vol,
            "layer_volume": layer_volume,
            "concrete_volume": concrete_volume,
            "infill_volume": infill_volume,
            "joists": joist_summary,
        }
        return row, girder_rows
