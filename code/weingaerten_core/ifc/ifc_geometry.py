"""IFC4 3D geometry representation helpers (right-handed IFC4 coordinates from Weingärten plan coords)."""
import logging
import math
from typing import Any, List, Optional, Sequence, Tuple

from .step_writer import StepWriter

logger = logging.getLogger(__name__)

Point2 = Sequence[float]
Point3 = Sequence[float]


class IfcGeometry:
    """Builds `IfcProductDefinitionShape` representations in IFC4 coordinates `(x, -y, z)`."""

    def __init__(self, writer: StepWriter, context_id: int) -> None:
        """Args:
            writer: STEP writer emitting geometry entities.
            context_id: `IfcGeometricRepresentationContext` entity id.
        """
        self._w = writer
        self._ctx = writer.ref(context_id)
        self._dir_z = writer.ref(writer.direction((0.0, 0.0, 1.0)))

    @staticmethod
    def to_ifc_xy(point: Point2) -> Tuple[float, float]:
        """Convert Weingärten 2D plan point `(x east, y south)` to IFC4 `(x east, -y north)`."""
        return (float(point[0]), -float(point[1]))

    @staticmethod
    def to_ifc_xyz(point: Point3) -> Tuple[float, float, float]:
        """Convert Weingärten 3D point `(x, y, z)` to IFC4 `(x, -y, z)`."""
        return (float(point[0]), -float(point[1]), float(point[2]))

    @staticmethod
    def _ensure_ccw(points: List[Tuple[float, float]], ccw: bool = True) -> List[Tuple[float, float]]:
        area2 = 0.0
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            area2 += x0 * y1 - x1 * y0
        is_ccw = area2 >= 0.0
        return points if is_ccw == ccw else list(reversed(points))

    def _polyline_2d(self, polygon: Sequence[Point2], ccw: bool = True) -> int:
        pts = self._ensure_ccw([self.to_ifc_xy(p) for p in polygon], ccw=ccw)
        if pts[0] != pts[-1]:
            pts.append(pts[0])
        refs = [self._w.ref(self._w.point(p)) for p in pts]
        return self._w.add("IFCPOLYLINE", refs)

    def _wrap_shape(self, rep_type: str, items: List[int]) -> int:
        rep = self._w.add("IFCSHAPEREPRESENTATION", self._ctx, "Body", rep_type,
                          [self._w.ref(i) for i in items])
        return self._w.add("IFCPRODUCTDEFINITIONSHAPE", None, None, [self._w.ref(rep)])

    def extruded_solid(self, polygon: Sequence[Point2], z0: float, z1: float,
                       holes: Optional[Sequence[Sequence[Point2]]] = None) -> Optional[int]:
        """Return an `IfcExtrudedAreaSolid` entity id for a 2D polygon extruded from `z0` to `z1`."""
        height = float(z1) - float(z0)
        if len(polygon) < 3 or height <= 1e-6:
            return None
        outer = self._w.ref(self._polyline_2d(polygon, ccw=True))
        if holes:
            inner_refs = [self._w.ref(self._polyline_2d(h, ccw=False)) for h in holes if len(h) >= 3]
            if inner_refs:
                profile = self._w.add("IFCARBITRARYPROFILEDEFWITHVOIDS", self._w.enum("AREA"), None, outer, inner_refs)
            else:
                profile = self._w.add("IFCARBITRARYCLOSEDPROFILEDEF", self._w.enum("AREA"), None, outer)
        else:
            profile = self._w.add("IFCARBITRARYCLOSEDPROFILEDEF", self._w.enum("AREA"), None, outer)
        pos = self._w.ref(self._w.placement3d((0.0, 0.0, float(z0))))
        return self._w.add("IFCEXTRUDEDAREASOLID", self._w.ref(profile), pos, self._dir_z, height)

    def extruded_polygon(self, polygon: Sequence[Point2], z0: float, z1: float,
                         holes: Optional[Sequence[Sequence[Point2]]] = None) -> Optional[int]:
        """Return an `IfcProductDefinitionShape` for an extruded polygon (with optional voids)."""
        solid = self.extruded_solid(polygon, z0, z1, holes=holes)
        return self._wrap_shape("SweptSolid", [solid]) if solid else None

    def sloped_prism_solid(self, polygon: Sequence[Point2], z0: float, z1: float,
                           top_plane: Optional[Sequence[float]] = None,
                           bottom_plane: Optional[Sequence[float]] = None) -> Optional[int]:
        """Return an `IfcFacetedBrep` entity id for a prism with optional sloped top/bottom planes."""
        if len(polygon) < 3:
            return None
        pts_xy = self._ensure_ccw([self.to_ifc_xy(p) for p in polygon], ccw=True)
        n = len(pts_xy)
        bot_pts = [self._plane_point(p, z0, bottom_plane) for p in polygon]
        top_pts = [self._plane_point(p, z1, top_plane) for p in polygon]
        if [self.to_ifc_xy(p) for p in polygon] != pts_xy:
            bot_pts.reverse()
            top_pts.reverse()
        bot_refs = [self._w.ref(self._w.point(pt)) for pt in bot_pts]
        top_refs = [self._w.ref(self._w.point(pt)) for pt in top_pts]
        faces = [self._face(list(reversed(bot_refs))), self._face(top_refs)]
        for i in range(n):
            j = (i + 1) % n
            faces.append(self._face([bot_refs[i], bot_refs[j], top_refs[j], top_refs[i]]))
        shell = self._w.add("IFCCLOSEDSHELL", [self._w.ref(f) for f in faces])
        return self._w.add("IFCFACETEDBREP", self._w.ref(shell))

    def _plane_point(self, xy: Point2, default_z: float,
                     plane: Optional[Sequence[float]]) -> Tuple[float, float, float]:
        x, y = float(xy[0]), float(xy[1])
        z = plane[0] * x + plane[1] * y + plane[2] if plane else float(default_z)
        return (x, -y, z)

    def _face(self, vertex_refs: List[Tuple[str, int]]) -> int:
        loop = self._w.add("IFCPOLYLOOP", vertex_refs)
        bound = self._w.add("IFCFACEOUTERBOUND", self._w.ref(loop), True)
        return self._w.add("IFCFACE", [self._w.ref(bound)])

    def sloped_prism(self, polygon: Sequence[Point2], z0: float, z1: float,
                     top_plane: Optional[Sequence[float]] = None,
                     bottom_plane: Optional[Sequence[float]] = None) -> Optional[int]:
        """Return an `IfcProductDefinitionShape` (`Brep`) for a sloped prism."""
        brep = self.sloped_prism_solid(polygon, z0, z1, top_plane=top_plane, bottom_plane=bottom_plane)
        return self._wrap_shape("Brep", [brep]) if brep else None

    def oriented_box_solid(self, center: Point3, size: Point3, direction_deg: float = 0.0) -> Optional[int]:
        """Return an `IfcExtrudedAreaSolid` for a box at `center` with `[sx, sy, sz]` and yaw `direction_deg`."""
        sx, sy, sz = float(size[0]), float(size[1]), float(size[2])
        if sx <= 1e-6 or sy <= 1e-6 or sz <= 1e-6:
            return None
        rad = math.radians(-float(direction_deg))
        origin = (float(center[0]), -float(center[1]), float(center[2]) - sz * 0.5)
        ref_dir = (math.cos(rad), math.sin(rad), 0.0)
        place = self._w.placement3d(origin, (0.0, 0.0, 1.0), ref_dir)
        prof_pos = self._w.ref(self._w.add("IFCAXIS2PLACEMENT2D", self._w.ref(self._w.point((0.0, 0.0))), None))
        prof = self._w.add("IFCRECTANGLEPROFILEDEF", self._w.enum("AREA"), None, prof_pos, sx, sy)
        return self._w.add("IFCEXTRUDEDAREASOLID", self._w.ref(prof), self._w.ref(place), self._dir_z, sz)

    def oriented_box(self, center: Point3, size: Point3, direction_deg: float = 0.0) -> Optional[int]:
        """Return an `IfcProductDefinitionShape` for an oriented 3D box."""
        solid = self.oriented_box_solid(center, size, direction_deg=direction_deg)
        return self._wrap_shape("SweptSolid", [solid]) if solid else None

    def pipe_segment_solid(self, p0: Point3, p1: Point3, radius: float) -> Optional[int]:
        """Return an `IfcExtrudedAreaSolid` cylinder between 3D Weingärten points `p0` and `p1`."""
        a = self.to_ifc_xyz(p0)
        b = self.to_ifc_xyz(p1)
        dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        if length <= 1e-5 or radius <= 1e-5:
            return None
        axis = (dx / length, dy / length, dz / length)
        ref_dir = self._ortho_ref(axis)
        place = self._w.placement3d(a, axis, ref_dir)
        prof_pos = self._w.ref(self._w.add("IFCAXIS2PLACEMENT2D", self._w.ref(self._w.point((0.0, 0.0))), None))
        prof = self._w.add("IFCCIRCLEPROFILEDEF", self._w.enum("AREA"), None, prof_pos, float(radius))
        return self._w.add("IFCEXTRUDEDAREASOLID", self._w.ref(prof), self._w.ref(place), self._dir_z, length)

    @staticmethod
    def _ortho_ref(axis: Tuple[float, float, float]) -> Tuple[float, float, float]:
        helper = (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0)
        ux = helper[1] * axis[2] - helper[2] * axis[1]
        uy = helper[2] * axis[0] - helper[0] * axis[2]
        uz = helper[0] * axis[1] - helper[1] * axis[0]
        mag = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
        return (ux / mag, uy / mag, uz / mag)

    def multi_solid(self, solids: Sequence[Optional[int]], rep_type: str = "SweptSolid") -> Optional[int]:
        """Combine multiple solid/brep entity ids into a single `IfcProductDefinitionShape`."""
        valid = [s for s in solids if s is not None]
        return self._wrap_shape(rep_type, valid) if valid else None
