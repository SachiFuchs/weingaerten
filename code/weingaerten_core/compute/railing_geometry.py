"""Computes the 3D parts and decorative scrollwork ornaments of a balcony or stair railing."""
import logging
import math
from typing import Any, Dict, List, Tuple

from ..geometry.polygon import Polygon

logger = logging.getLogger(__name__)

HANDRAIL_WIDTH = 0.04
HANDRAIL_HEIGHT = 0.02
BOTTOM_RAIL_WIDTH = 0.03
BOTTOM_RAIL_HEIGHT = 0.015
POST_SIZE = 0.03
BASE_PLATE_SIZE = 0.08
BASE_PLATE_HEIGHT = 0.008
BALUSTER_SIZE = 0.014
BRACKET_WIDTH = 0.024
BRACKET_HEIGHT = 0.015
BRACKET_LENGTH = 0.04
SCROLL_LARGE = (0.24, 0.44, 0.012, 1.90)
SCROLL_SMALL = (0.06, 0.22, 0.010, 0.48)
PART_NAMES = {"handrail": "Handlauf", "bottom_rail": "Untergurt", "post": "Pfosten",
              "base_plate": "Fußplatte", "bracket": "Wandhalterung", "baluster": "Füllstab"}


class RailingGeometry:
    """Builds rectangular parts and scrollwork ornament descriptors along a 2D polyline path."""

    def __init__(self, spec: Dict[str, Any], z0: float, color: str) -> None:
        """Args:
            spec: validated railing specification dictionary.
            z0: absolute base elevation in metres.
            color: resolved hex display colour.
        """
        self._id = str(spec["id"])
        self._material = spec["material"]
        self._color = color
        self._z0 = z0
        self._height = float(spec["height"])
        self._clearance = float(spec.get("bottom_clearance", 0.09))
        self._path = [(float(p[0]), float(p[1])) for p in spec["path"]]
        self._post_spacing = float(spec.get("post_spacing", 2.0))
        self._baluster_spacing = float(spec.get("baluster_spacing", 0.13))
        self._wall_ends = set(spec.get("wall_ends") or [])
        self._ornament = spec.get("ornament") or "none"
        self._parts: List[Dict[str, Any]] = []
        self._ornaments: List[Dict[str, Any]] = []
        self._counts = {"post": 0, "baluster": 0, "bracket": 0, "scroll_large": 0, "scroll_small": 0}
        self._paint_area = 0.0

    def build(self) -> Dict[str, Any]:
        """Compute parts, ornaments, counts, total length, volume and painted surface area."""
        total_length = 0.0
        last_idx = len(self._path) - 2
        for seg_idx in range(len(self._path) - 1):
            start, end = self._path[seg_idx], self._path[seg_idx + 1]
            dx, dy = end[0] - start[0], end[1] - start[1]
            seg_len = math.hypot(dx, dy)
            total_length += seg_len
            direction = (dx / seg_len, dy / seg_len)
            self._build_segment(seg_idx, last_idx, start, direction, seg_len)
        volume = sum(p["volume"] for p in self._parts) + sum(o["volume"] for o in self._ornaments)
        return {"length": total_length, "counts": self._counts, "parts": self._parts,
                "ornaments": self._ornaments, "volume": volume, "paint_area": self._paint_area}

    def _build_segment(self, seg_idx: int, last_idx: int, start: Tuple[float, float],
                       direction: Tuple[float, float], seg_len: float) -> None:
        z_bot_low = self._z0 + self._clearance
        z_bot_high = z_bot_low + BOTTOM_RAIL_HEIGHT
        z_top_low = self._z0 + self._height - HANDRAIL_HEIGHT
        z_top_high = self._z0 + self._height

        # extend rails by half-width at interior corners so orthogonal rails meet cleanly without notches
        ext_start_top = -HANDRAIL_WIDTH / 2.0 if seg_idx > 0 else 0.0
        ext_end_top = HANDRAIL_WIDTH / 2.0 if seg_idx < last_idx else 0.0
        ext_start_bot = -BOTTOM_RAIL_WIDTH / 2.0 if seg_idx > 0 else 0.0
        ext_end_bot = BOTTOM_RAIL_WIDTH / 2.0 if seg_idx < last_idx else 0.0
        self._add_box("handrail", start, direction, ext_start_top, seg_len + ext_end_top,
                      HANDRAIL_WIDTH, z_top_low, z_top_high)
        self._add_box("bottom_rail", start, direction, ext_start_bot, seg_len + ext_end_bot,
                      BOTTOM_RAIL_WIDTH, z_bot_low, z_bot_high)

        n_bays = max(1, math.ceil(seg_len / self._post_spacing))
        self._add_endpoint_hardware(seg_idx, last_idx, start, direction, seg_len, z_bot_low, z_top_low)
        for bay in range(1, n_bays):
            self._add_post(start, direction, bay * seg_len / n_bays, z_top_low)

        for bay in range(n_bays):
            u_a = bay * seg_len / n_bays
            u_b = (bay + 1) * seg_len / n_bays
            inset_a = 0.0 if (seg_idx == 0 and bay == 0 and "start" in self._wall_ends) else POST_SIZE / 2.0
            inset_b = 0.0 if (seg_idx == last_idx and bay == n_bays - 1 and "end" in self._wall_ends) else POST_SIZE / 2.0
            self._add_bay_balusters(start, direction, u_a + inset_a, u_b - inset_b, z_bot_high, z_top_low)

    def _add_endpoint_hardware(self, seg_idx: int, last_idx: int, start: Tuple[float, float],
                               direction: Tuple[float, float], seg_len: float,
                               z_bot_low: float, z_top_low: float) -> None:
        if seg_idx == 0:
            if "start" in self._wall_ends:
                self._add_wall_brackets(start, direction, 0.0, BRACKET_LENGTH, z_bot_low, z_top_low)
            else:
                self._add_post(start, direction, 0.0, z_top_low)
        else:
            # interior corner vertices get one shared post at the start of the outgoing segment
            self._add_post(start, direction, 0.0, z_top_low)
        if seg_idx == last_idx:
            if "end" in self._wall_ends:
                self._add_wall_brackets(start, direction, seg_len - BRACKET_LENGTH, seg_len, z_bot_low, z_top_low)
            else:
                self._add_post(start, direction, seg_len, z_top_low)

    def _add_wall_brackets(self, origin: Tuple[float, float], direction: Tuple[float, float],
                           u0: float, u1: float, z_bot_low: float, z_top_low: float) -> None:
        self._add_box("bracket", origin, direction, u0, u1, BRACKET_WIDTH, z_top_low - BRACKET_HEIGHT, z_top_low)
        self._add_box("bracket", origin, direction, u0, u1, BRACKET_WIDTH, z_bot_low, z_bot_low + BRACKET_HEIGHT)
        self._counts["bracket"] += 2

    def _add_post(self, origin: Tuple[float, float], direction: Tuple[float, float],
                  u_center: float, z_top_low: float) -> None:
        plate_top = self._z0 + BASE_PLATE_HEIGHT
        self._add_box("base_plate", origin, direction, u_center - BASE_PLATE_SIZE / 2.0,
                      u_center + BASE_PLATE_SIZE / 2.0, BASE_PLATE_SIZE, self._z0, plate_top)
        self._add_box("post", origin, direction, u_center - POST_SIZE / 2.0,
                      u_center + POST_SIZE / 2.0, POST_SIZE, plate_top, z_top_low)
        self._counts["post"] += 1

    def _add_bay_balusters(self, origin: Tuple[float, float], direction: Tuple[float, float],
                           u_start: float, u_end: float, z_bot_high: float, z_top_low: float) -> None:
        clear_span = u_end - u_start
        if clear_span <= BALUSTER_SIZE:
            return
        n_gaps = max(2, math.ceil(clear_span / self._baluster_spacing))
        n_bars = n_gaps - 1
        step = clear_span / n_gaps
        for idx in range(n_bars):
            u_bar = u_start + (idx + 1) * step
            self._add_box("baluster", origin, direction, u_bar - BALUSTER_SIZE / 2.0,
                          u_bar + BALUSTER_SIZE / 2.0, BALUSTER_SIZE, z_bot_high, z_top_low)
            self._counts["baluster"] += 1
        if self._ornament == "scrollwork" and n_bars >= 5:
            self._add_bay_ornaments(origin, direction, u_start, step, n_bars, z_bot_high, z_top_low)

    def _add_bay_ornaments(self, origin: Tuple[float, float], direction: Tuple[float, float],
                           u_start: float, step: float, n_bars: int,
                           z_bot_high: float, z_top_low: float) -> None:
        mid = n_bars // 2
        z_mid = (z_bot_high + z_top_low) / 2.0
        clear_h = z_top_low - z_bot_high
        self._add_scroll("scroll_large", origin, direction, u_start + (mid + 1) * step, z_mid,
                         SCROLL_LARGE[0], min(SCROLL_LARGE[1], clear_h * 0.65), SCROLL_LARGE[2], SCROLL_LARGE[3])
        for side_idx in range(mid - 2, 0, -2):
            self._add_scroll("scroll_small", origin, direction, u_start + (side_idx + 1) * step, z_mid,
                             SCROLL_SMALL[0], min(SCROLL_SMALL[1], clear_h * 0.35), SCROLL_SMALL[2], SCROLL_SMALL[3])
        for side_idx in range(mid + 2, n_bars - 1, 2):
            self._add_scroll("scroll_small", origin, direction, u_start + (side_idx + 1) * step, z_mid,
                             SCROLL_SMALL[0], min(SCROLL_SMALL[1], clear_h * 0.35), SCROLL_SMALL[2], SCROLL_SMALL[3])

    def _add_scroll(self, kind: str, origin: Tuple[float, float], direction: Tuple[float, float],
                    u_center: float, z_mid: float, width: float, height: float,
                    bar_size: float, bar_length: float) -> None:
        cx = origin[0] + u_center * direction[0]
        cy = origin[1] + u_center * direction[1]
        volume = bar_length * (bar_size ** 2)
        self._paint_area += 4.0 * bar_size * bar_length
        self._counts[kind] += 1
        index = self._counts[kind]
        name = "Zierornament groß" if kind == "scroll_large" else "Zierornament klein"
        self._ornaments.append({
            "id": "%s-%s-%d" % (self._id, kind, index), "kind": kind, "name": name,
            "material": self._material, "center": [cx, cy, z_mid], "direction": [direction[0], direction[1]],
            "width": width, "height": height, "bar_size": bar_size, "volume": volume, "color": self._color})

    def _add_box(self, kind: str, origin: Tuple[float, float], direction: Tuple[float, float],
                 u0: float, u1: float, width: float, z0: float, z1: float) -> None:
        normal = (-direction[1], direction[0])
        half_w = width / 2.0
        raw = [(origin[0] + u * direction[0] + t * normal[0], origin[1] + u * direction[1] + t * normal[1])
               for u, t in ((u0, -half_w), (u1, -half_w), (u1, half_w), (u0, half_w))]
        footprint = Polygon.counter_clockwise(raw)
        area = abs(Polygon.signed_area(footprint))
        dz = z1 - z0
        perimeter = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(footprint, footprint[1:] + footprint[:1]))
        self._paint_area += perimeter * dz + 2.0 * area
        idx = len(self._parts) + 1
        self._parts.append({
            "id": "%s-%s-%d" % (self._id, kind, idx), "kind": kind, "name": PART_NAMES[kind],
            "material": self._material, "footprint": [list(p) for p in footprint],
            "z0": z0, "z1": z1, "volume": area * dz, "color": self._color})
