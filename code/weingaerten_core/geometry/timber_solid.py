"""Builds 3D prism descriptors from 2D wall-local (u, z) polygons and depth intervals."""
import logging
from typing import Any, Dict, List, Sequence

from .timber_frame import TimberFrame
from .vector2d import Point

logger = logging.getLogger(__name__)


class TimberSolid:
    """Converts wall-local `(u, z)` polygons and depth bands `[t0, t1]` into 3D solid parts."""

    @staticmethod
    def prism(wall: Any, poly_uz: Sequence[Point], t0: float, t1: float, z0: float,
              material: str, kind: str, part_id: str) -> Dict[str, Any]:
        """Return a 3D prism solid part for a beam, infill cell or cover patch.

        Args:
            wall: computed wall providing `point_3d(u, t, z, z0)`.
            poly_uz: CCW polygon in wall-local `(u, z)` coordinates (metres).
            t0, t1: depth interval from the wall's first face (metres, `t1 > t0`).
            z0: storey elevation (metres).
            material: material reference `material:<id>`.
            kind: `"beam"`, `"infill"`, or `"cover"`.
            part_id: unique part identifier within the wall.

        Returns:
            Solid part dictionary with world 3D `front`/`back` rings, `polygon_uz`, `area` and `volume`.
        """
        thickness = max(0.0, t1 - t0)
        area = TimberFrame.area(poly_uz)
        volume = area * thickness
        front = [wall.point_3d(p[0], t0, p[1], z0) for p in poly_uz]
        back = [wall.point_3d(p[0], t1, p[1], z0) for p in poly_uz]
        cu, cz = TimberFrame.centroid(poly_uz)
        center = wall.point_3d(cu, (t0 + t1) / 2.0, cz, z0)
        return {
            "id": part_id,
            "kind": kind,
            "material": material,
            "t0": t0,
            "t1": t1,
            "thickness": thickness,
            "area": area,
            "volume": volume,
            "polygon_uz": [[p[0], p[1]] for p in poly_uz],
            "front": front,
            "back": back,
            "center": center,
        }
