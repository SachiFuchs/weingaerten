"""BOM rows of the railings (Geländer) of a storey."""
import logging
from typing import Any, Dict, List

from .material_tally import MaterialTally

logger = logging.getLogger(__name__)

ZERO_TOTALS = {"railing_length": 0.0, "railing_volume": 0.0}


class RailingTally:
    """Adds railing volumes and painted surface areas to the BOM materials and totals."""

    def __init__(self, materials: MaterialTally, totals: Dict[str, Any]) -> None:
        """Args:
            materials: the material tally of the BOM.
            totals: the BOM totals (`railing_length`, `railing_volume` are added up).
        """
        self._materials = materials
        self._totals = totals

    def rows(self, storey: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Return one BOM row per railing in the storey."""
        return [self._row(storey, railing) for railing in storey.get("railings") or []]

    def _row(self, storey: Dict[str, Any], railing: Dict[str, Any]) -> Dict[str, Any]:
        self._materials.add(railing["material"], "volume", railing["volume"])
        paint_ref = railing.get("paint") or railing["material"]
        self._materials.add(paint_ref, "area_outside", railing["paint_area"])
        self._totals["railing_length"] += railing["length"]
        self._totals["railing_volume"] += railing["volume"]
        return {
            "storey": storey["id"], "railing": railing["id"], "name": railing.get("name"),
            "material": railing["material"], "paint": railing.get("paint"),
            "length": railing["length"], "height": railing["height"],
            "counts": railing["counts"], "volume": railing["volume"],
            "paint_area": railing["paint_area"], "estimated": railing["estimated"]}
