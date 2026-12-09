"""Builds 3D solid parts, material volumes and visible face areas for a valid timber-frame draft."""
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..geometry.polygon import Polygon
from ..geometry.timber_frame import AREA_EPS, TimberFrame
from ..geometry.timber_solid import TimberSolid
from ..geometry.vector2d import Point
from .wall_data import WallData

logger = logging.getLogger(__name__)


class TimberFrameSolids:
    """Computes 3D solids, per-material volumes and visible surface areas for a timber-frame wall."""

    @staticmethod
    def build(wall: WallData, z0: float, layer_index: int, visible_first: bool, visible_last: bool,
              beams: Sequence[Dict[str, Any]], half_laps: Sequence[Dict[str, Any]],
              cells: Sequence[Dict[str, Any]],
              joints: Sequence[Dict[str, Any]] = ()) -> Dict[str, Any]:
        """Build all 3D solid parts and volume/area summaries.

        Args:
            wall: computed wall.
            z0: storey elevation.
            layer_index: 0-based index of the timber-frame core layer.
            visible_first: True if timber is exposed on the first face (layers `< layer_index`).
            visible_last: True if timber is exposed on the last face (layers `> layer_index`).
            beams: analyzed beam dicts with clipped `poly`, `depth`, `material`, `id`.
            half_laps: half-lap crossing dicts `{beams: [id_a, id_b], polygon}`.
            cells: infill cell dicts `{id, material, pieces: [poly, ...]}`.

        Returns:
            `{solid_parts, material_volumes, material_areas, replaced_layers}`.
        """
        layers = wall.info["layers"]
        core = layers[layer_index]
        t_core0 = float(core["offset"])
        t_core1 = t_core0 + float(core["thickness"])
        t_mid = (t_core0 + t_core1) / 2.0

        solid_parts: List[Dict[str, Any]] = []
        volumes: Dict[str, float] = {}
        areas_first: Dict[str, float] = {}
        areas_last: Dict[str, float] = {}

        all_laps = list(half_laps) + [
            {"beams": j["beams"], "polygon": j["lap_polygon"]}
            for j in joints if j.get("lap_polygon")
        ]
        TimberFrameSolids._add_beams(wall, z0, t_mid, beams, all_laps, solid_parts, volumes,
                                     areas_first if visible_first else None,
                                     areas_last if visible_last else None)
        TimberFrameSolids._add_infills(wall, z0, t_core0, t_core1, cells, solid_parts, volumes)

        replaced_layers = [layer_index]
        if visible_first:
            first_layers = [i for i in range(layer_index)]
            replaced_layers.extend(first_layers)
            TimberFrameSolids._add_cover_layers(wall, z0, layers, first_layers, cells, solid_parts, volumes)
            TimberFrameSolids._add_face_infill_areas(layers, first_layers, cells, areas_first, True)
        if visible_last:
            last_layers = [i for i in range(layer_index + 1, len(layers))]
            replaced_layers.extend(last_layers)
            TimberFrameSolids._add_cover_layers(wall, z0, layers, last_layers, cells, solid_parts, volumes)
            TimberFrameSolids._add_face_infill_areas(layers, last_layers, cells, areas_last, False)

        return {
            "solid_parts": solid_parts,
            "material_volumes": volumes,
            "material_areas": {"first": areas_first, "last": areas_last},
            "replaced_layers": sorted(set(replaced_layers)),
        }

    @staticmethod
    def _add_beams(wall: WallData, z0: float, t_mid: float, beams: Sequence[Dict[str, Any]],
                   half_laps: Sequence[Dict[str, Any]], parts: List[Dict[str, Any]],
                   volumes: Dict[str, float], areas_first: Optional[Dict[str, float]],
                   areas_last: Optional[Dict[str, float]]) -> None:
        for beam in beams:
            bt0 = t_mid - beam["depth"] / 2.0
            bt1 = t_mid + beam["depth"] / 2.0
            mat = beam["material"]
            my_laps: List[Tuple[List[Point], bool]] = []
            for lap in half_laps:
                if beam["id"] == lap["beams"][0]:
                    my_laps.append((lap["polygon"], True))
                elif beam["id"] == lap["beams"][1]:
                    my_laps.append((lap["polygon"], False))
            body_pieces = [beam["poly"]]
            for lap_poly, _ in my_laps:
                body_pieces = TimberFrame.subtract_convex(body_pieces, lap_poly)
            idx = 0
            for poly in body_pieces:
                part = TimberSolid.prism(wall, poly, bt0, bt1, z0, mat, "beam", "beam:%s:%d" % (beam["id"], idx))
                idx += 1
                parts.append(part)
                volumes[mat] = volumes.get(mat, 0.0) + part["volume"]
                if areas_first is not None:
                    areas_first[mat] = areas_first.get(mat, 0.0) + part["area"]
                if areas_last is not None:
                    areas_last[mat] = areas_last.get(mat, 0.0) + part["area"]
            for lap_poly, is_first_half in my_laps:
                clipped = Polygon.clip(beam["poly"], lap_poly)
                if TimberFrame.area(clipped) <= AREA_EPS:
                    continue
                lt0, lt1 = (bt0, t_mid) if is_first_half else (t_mid, bt1)
                part = TimberSolid.prism(wall, Polygon.counter_clockwise(clipped), lt0, lt1, z0, mat,
                                         "beam", "beam:%s:lap:%d" % (beam["id"], idx))
                idx += 1
                parts.append(part)
                volumes[mat] = volumes.get(mat, 0.0) + part["volume"]
                # visible face area at a half-lap belongs to the beam on that face
                if is_first_half and areas_first is not None:
                    areas_first[mat] = areas_first.get(mat, 0.0) + part["area"]
                if not is_first_half and areas_last is not None:
                    areas_last[mat] = areas_last.get(mat, 0.0) + part["area"]

    @staticmethod
    def _add_infills(wall: WallData, z0: float, t0: float, t1: float, cells: Sequence[Dict[str, Any]],
                     parts: List[Dict[str, Any]], volumes: Dict[str, float]) -> None:
        for cell in cells:
            mat = cell["material"]
            for idx, poly in enumerate(cell["pieces"]):
                part = TimberSolid.prism(wall, poly, t0, t1, z0, mat, "infill", "infill:%s:%d" % (cell["id"], idx))
                parts.append(part)
                volumes[mat] = volumes.get(mat, 0.0) + part["volume"]

    @staticmethod
    def _add_cover_layers(wall: WallData, z0: float, layers: Sequence[Dict[str, Any]],
                          indices: Sequence[int], cells: Sequence[Dict[str, Any]],
                          parts: List[Dict[str, Any]], volumes: Dict[str, float]) -> None:
        for layer_idx in indices:
            layer = layers[layer_idx]
            mat = layer["material"]
            t0 = float(layer["offset"])
            t1 = t0 + float(layer["thickness"])
            for cell in cells:
                for p_idx, poly in enumerate(cell["pieces"]):
                    part = TimberSolid.prism(wall, poly, t0, t1, z0, mat, "cover",
                                             "cover:%d:%s:%d" % (layer_idx, cell["id"], p_idx))
                    parts.append(part)
                    volumes[mat] = volumes.get(mat, 0.0) + part["volume"]

    @staticmethod
    def _add_face_infill_areas(layers: Sequence[Dict[str, Any]], cover_indices: Sequence[int],
                               cells: Sequence[Dict[str, Any]], areas: Dict[str, float],
                               is_first: bool) -> None:
        cover_mat = layers[0]["material"] if (is_first and cover_indices) else (
            layers[-1]["material"] if (not is_first and cover_indices) else None
        )
        for cell in cells:
            mat = cover_mat or cell["material"]
            areas[mat] = areas.get(mat, 0.0) + cell["area"]
