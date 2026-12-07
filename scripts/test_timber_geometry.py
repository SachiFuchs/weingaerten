"""Unit tests for timber-frame 2D/3D geometry and joint analysis."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "code"))

from weingaerten_core.geometry.timber_frame import TimberFrame
from weingaerten_core.geometry.timber_frame_joints import CONTACT_TOLERANCE, TimberFrameJoints
from weingaerten_core.geometry.timber_solid import TimberSolid
from weingaerten_core.geometry.vector2d import Vector2D


class _StubWall:
    def point_3d(self, u: float, t: float, z: float, z0: float):
        return [u, t, z0 + z]


def _make_beam(bid, start, end, width=0.10, depth=0.14, start_cut=None, end_cut=None):
    delta = Vector2D.sub(end, start)
    length = Vector2D.length(delta)
    poly = TimberFrame.beam_polygon(start, end, width, start_cut, end_cut)
    return {
        "id": bid, "material": "material:kvh", "start": start, "end": end,
        "length": length, "dir": (delta[0] / length, delta[1] / length),
        "width": width, "depth": depth, "start_cut": start_cut, "end_cut": end_cut, "poly": poly,
    }


def main() -> int:
    # 1. Wall gable profile split into 2 convex parts
    parts = TimberFrame.split_wall_convex(0.0, 6.0, [[0.0, 1.5], [3.0, 3.0], [6.0, 1.5]])
    assert len(parts) == 2, parts
    total_area = sum(TimberFrame.area(p) for p in parts)
    assert abs(total_area - 13.5) < 1e-6, total_area

    # 2. Beam polygon & bevel cut area preservation
    b_sq = TimberFrame.beam_polygon((0.0, 0.0), (2.0, 0.0), 0.10, None, None)
    assert abs(TimberFrame.area(b_sq) - 0.20) < 1e-6
    b_bev = TimberFrame.beam_polygon((0.0, 0.0), (2.0, 0.0), 0.10, None, {"kind": "bevel", "angle": 30})
    assert abs(TimberFrame.area(b_bev) - 0.20) < 1e-6

    # 3. Convex subtraction & cell grouping
    wall_rect = [TimberFrame.rect_polygon(0.0, 4.0, 0.0, 2.5)]
    post = TimberFrame.beam_polygon((2.0, 0.0), (2.0, 2.5), 0.10, None, None)
    rem = TimberFrame.subtract_convex(wall_rect, post)
    groups = TimberFrame.group_connected(rem)
    assert len(groups) == 2, len(groups)
    assert abs(sum(TimberFrame.area(p) for g in groups for p in g) - (10.0 - 0.25)) < 1e-6

    # 4. Half-lap crossing >= 30 deg OK, < 30 deg rejected
    a = _make_beam("a", (0.5, 1.0), (2.5, 1.0))
    b = _make_beam("b", (1.5, 0.2), (1.5, 2.0))
    res = TimberFrameJoints.analyze([a, b])
    assert not res["issues"], res["issues"]
    assert len(res["half_laps"]) == 1, res["half_laps"]
    assert abs(TimberFrame.area(res["half_laps"][0]["polygon"]) - 0.01) < 1e-6

    c = _make_beam("c", (0.5, 1.0), (2.5, 1.0))
    d = _make_beam("d", (0.5, 0.8), (2.5, 1.2))  # ~11.3 deg < 30 deg
    res_bad = TimberFrameJoints.analyze([c, d])
    assert any("30°" in m for m in res_bad["issues"]), res_bad["issues"]

    # 5. End joint within 0.2 mm contact tolerance + flush trim
    e1 = _make_beam("e1", (0.0, 1.0), (2.0, 1.0))
    e2 = _make_beam("e2", (1.0, 0.0), (1.0, 1.0 - CONTACT_TOLERANCE * 0.5), end_cut={"kind": "flush"})
    res_end = TimberFrameJoints.analyze([e1, e2])
    assert not res_end["issues"], res_end["issues"]
    assert len(res_end["joints"]) == 1 and res_end["joints"][0]["kind"] == "end_joint"
    assert abs(TimberFrame.area(e2["poly"]) - 0.095) < 1e-4, TimberFrame.area(e2["poly"])

    # 6. 3D solid prism volume and vertices
    solid = TimberSolid.prism(_StubWall(), b_sq, 0.02, 0.16, 2.5, "material:kvh", "beam", "beam:1")
    assert abs(solid["volume"] - 0.20 * 0.14) < 1e-6
    assert len(solid["front"]) == 4 and len(solid["back"]) == 4
    print("test_timber_geometry: 6/6 OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
