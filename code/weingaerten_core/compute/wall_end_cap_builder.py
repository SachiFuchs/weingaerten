"""Computes plastered end caps for free ends of interior walls."""
import logging
from typing import Any, Dict, List, Optional

from ..constants import TOLERANCE
from .wall_data import WallData

logger = logging.getLogger(__name__)


class WallEndCapBuilder:
    """Builds the `end_caps` list (material, area, quads) for open wall ends listed in `free_ends`."""

    def __init__(self, z0: float) -> None:
        """Args:
            z0: storey elevation.
        """
        self._z0 = z0

    def build(self, wall: WallData) -> List[Dict[str, Any]]:
        """Return the end caps for every unconnected end listed in `wall.source['free_ends']`."""
        free_ends = wall.source.get("free_ends") or []
        if not free_ends:
            return []
        material = self._material(wall)
        if not material:
            return []
        caps = []
        thickness = wall.thickness
        for at_end, name in ((False, "start"), (True, "end")):
            if name not in free_ends:
                continue
            if wall.neighbours[at_end] is not None or wall.tees[at_end] is not None:
                continue
            u_end = wall.length if at_end else 0.0
            height = wall.top_at(u_end)
            if height <= TOLERANCE:
                continue
            quad = [wall.point_3d(u_end, 0.0, 0.0, self._z0),
                    wall.point_3d(u_end, thickness, 0.0, self._z0),
                    wall.point_3d(u_end, thickness, height, self._z0),
                    wall.point_3d(u_end, 0.0, height, self._z0)]
            caps.append({"end": name, "material": material, "area": thickness * height, "quads": [quad]})
        return caps

    @staticmethod
    def _material(wall: WallData) -> Optional[str]:
        override = wall.source.get("end_cap_material")
        if override:
            return override
        layers = wall.info["layers"]
        if len(layers) <= 1:
            return None
        return layers[-1]["material"]
