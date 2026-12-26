"""Foundation BOM tally: zones (KG 322), footings (KG 322) and legacy base slab."""
import logging
from typing import Any, Dict, List

from .material_tally import MaterialTally

logger = logging.getLogger(__name__)


class FoundationTally:
    """Adds foundation zones, footings or legacy layers to the BOM material tally and totals."""

    def __init__(self, materials: MaterialTally, totals: Dict[str, Any]) -> None:
        """Args:
            materials: shared BOM material accumulator.
            totals: shared BOM totals dictionary.
        """
        self._materials = materials
        self._totals = totals

    def add(self, foundation: Any) -> Dict[str, Any]:
        """Tally the foundation into materials and totals and return the BOM `foundation` summary block."""
        if not isinstance(foundation, dict):
            return {"zoned": False, "zones": [], "footings": [], "total_area": 0.0, "total_volume": 0.0}
        if not foundation.get("zoned"):
            vol = 0.0
            for layer in foundation.get("layers") or []:
                self._materials.add(layer["material"], "volume", layer["volume"])
                self._totals["foundation_volume"] += layer["volume"]
                vol += float(layer["volume"])
            return {
                "zoned": False,
                "zones": [],
                "footings": self._tally_footings(foundation.get("footings") or []),
                "total_area": float(foundation.get("area") or 0.0),
                "total_volume": self._totals["foundation_volume"],
            }
        zone_rows = self._tally_zones(foundation.get("zones") or [])
        footing_rows = self._tally_footings(foundation.get("footings") or [])
        total_area = sum(z["area"] for z in zone_rows)
        logger.debug("foundation BOM tallied: %d zones, %d footings, %.3f m³",
                     len(zone_rows), len(footing_rows), self._totals["foundation_volume"])
        return {
            "zoned": True,
            "zones": zone_rows,
            "footings": footing_rows,
            "total_area": total_area,
            "total_volume": self._totals["foundation_volume"],
        }

    def _tally_zones(self, zones: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for zone in zones:
            linked = bool(zone.get("storey_floor_ref"))
            z_vol = 0.0
            for layer in zone.get("layers") or []:
                if not linked:
                    self._materials.add(layer["material"], "volume", layer["volume"])
                    self._totals["foundation_volume"] += layer["volume"]
                z_vol += float(layer["volume"])
            rows.append({
                "id": zone["id"],
                "name": zone["name"],
                "kind": zone["kind"],
                "verification": zone.get("verification", "assumed"),
                "area": zone["area"],
                "thickness": zone["thickness"],
                "z_top": zone["z_top"],
                "z_bottom": zone["z_bottom"],
                "volume": 0.0 if linked else z_vol,
                "gross_volume": z_vol,
                "linked_floor": linked,
                "u_value": zone.get("u_value"),
            })
        return rows

    def _tally_footings(self, footings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for f in footings:
            self._materials.add(f["material"], "volume", f["volume"])
            self._totals["foundation_volume"] += f["volume"]
            rows.append({
                "id": f["id"],
                "name": f["name"],
                "kind": f["kind"],
                "verification": f.get("verification", "assumed"),
                "material": f["material"],
                "width": f["width"],
                "length": f["length"],
                "height": f["height"],
                "z_top": f["z_top"],
                "z_bottom": f["z_bottom"],
                "volume": f["volume"],
            })
        return rows
