"""Unit tests for timber-frame 2D/3D geometry and joint analysis."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "code"))

from weingaerten_core.compute.timber_frame_edges import TimberFrameEdges
from weingaerten_core.compute.timber_frame_solids import TimberFrameSolids
from weingaerten_core.geometry.timber_frame import TimberFrame
from weingaerten_core.geometry.timber_frame_joints import (
    CONTACT_TOLERANCE,
    DEFAULT_CORNER_CONNECTOR,
    DEFAULT_END_CONNECTOR,
    DEFAULT_EXTENSION_CONNECTOR,
    DEFAULT_LAP_CONNECTOR,
    TimberFrameJoints,
)
from weingaerten_core.geometry.timber_solid import TimberSolid
from weingaerten_core.geometry.vector2d import Vector2D


class _StubWall:
    def __init__(self):
        self.info = {"layers": [{"offset": 0.0, "thickness": 0.16, "material": "material:lehm"}]}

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

    # 7. Gapless diagonal flush cut (45 deg) + Zapfen default & connector override
    post = _make_beam("p1", (1.0, 0.0), (1.0, 2.5), width=0.10)
    diag = _make_beam("d1", (2.0, 1.0), (1.05, 1.95), width=0.10)  # end on post outer face at 45 deg
    res_diag = TimberFrameJoints.analyze([post, diag])
    assert not res_diag["issues"], res_diag["issues"]
    assert len(res_diag["joints"]) == 1
    assert res_diag["joints"][0]["connector"] == DEFAULT_END_CONNECTOR == "zapfen"
    # both left & right cut corners must sit flush on x = 1.05 (no triangular gap)
    xs_touch = [p[0] for p in diag["poly"] if abs(p[0] - 1.05) < 1e-4]
    assert len(xs_touch) == 2, diag["poly"]

    # 8. Half-lap (Überblattung) defaults to gewindestange and accepts override
    ha = _make_beam("ha", (0.5, 1.0), (2.5, 1.0))
    hb = _make_beam("hb", (1.5, 0.2), (1.5, 2.0))
    res_hl = TimberFrameJoints.analyze([ha, hb])
    assert res_hl["half_laps"][0]["connector"] == DEFAULT_LAP_CONNECTOR == "gewindestange"
    res_hl_ov = TimberFrameJoints.analyze([_make_beam("ha", (0.5, 1.0), (2.5, 1.0)),
                                           _make_beam("hb", (1.5, 0.2), (1.5, 2.0))],
                                          connectors={"cross:ha:hb": "schraube"})
    assert res_hl_ov["half_laps"][0]["connector"] == "schraube"

    # 9. Wall-edge parallel beams (Wandanschluss) -> green markers, default schraube; free ends -> blue
    edges = TimberFrameEdges.wall_edges(0.0, 4.0, [[0.0, 2.5], [4.0, 2.5]], [])
    sill = _make_beam("sill", (0.2, 0.05), (3.8, 0.05), width=0.10)  # flush on z = 0
    free = _make_beam("free", (1.0, 1.2), (2.0, 1.2), width=0.10)
    ej = TimberFrameEdges.detect_edge_connections([sill, free], edges)
    assert len(ej) == 2 and all(e["connector"] == "schraube" for e in ej), ej
    markers = TimberFrameEdges.build_markers([sill, free], [], [], [], ej, {})
    by_id = {(m.get("beam_id"), m.get("slot")): m for m in markers}
    assert by_id[("sill", "start")]["status"] == "green" and by_id[("sill", "end")]["status"] == "green"
    assert by_id[("free", "start")]["status"] == "blue" and by_id[("free", "end")]["status"] == "blue"

    # 10. Invalid angle < 30 deg produces red invalid_points
    r_bad = TimberFrameJoints.analyze([_make_beam("x1", (0.0, 1.0), (2.0, 1.0)),
                                       _make_beam("x2", (0.0, 0.8), (1.0, 1.0))])
    assert r_bad["invalid_points"], r_bad
    m_bad = TimberFrameEdges.build_markers(r_bad["beams"], r_bad["joints"], r_bad["half_laps"],
                                           r_bad["invalid_points"], [], {})
    assert any(m["status"] == "red" for m in m_bad), m_bad

    # 11. Head-to-head corner joint (90 deg & obtuse 150 deg): 50%/50% miter cut + konstruktionsschraube
    c1 = _make_beam("c1", (0.05, 0.05), (0.05, 2.45), width=0.10)
    c2 = _make_beam("c2", (0.05, 2.45), (3.95, 2.45), width=0.10)
    r_cor = TimberFrameJoints.analyze([c1, c2])
    assert not r_cor["issues"], r_cor["issues"]
    assert len(r_cor["joints"]) == 1 and r_cor["joints"][0]["kind"] == "corner_joint"
    assert r_cor["joints"][0]["connector"] == DEFAULT_CORNER_CONNECTOR == "konstruktionsschraube"
    # 50%/50% miter at (0.05, 2.45) puts outer corner of BOTH beams at (0.00, 2.50) and inner at (0.10, 2.40)
    for bm in (c1, c2):
        assert any(abs(p[0] - 0.00) < 1e-4 and abs(p[1] - 2.50) < 1e-4 for p in bm["poly"]), bm["poly"]
        assert any(abs(p[0] - 0.10) < 1e-4 and abs(p[1] - 2.40) < 1e-4 for p in bm["poly"]), bm["poly"]

    # Obtuse 150 deg gable ridge head-to-head is valid (not rejected by < 30 deg acute check)
    g1 = _make_beam("g1", (0.5, 1.0), (2.0, 1.0 + 1.5 * math.tan(math.radians(15))), width=0.10)
    g2 = _make_beam("g2", (2.0, 1.0 + 1.5 * math.tan(math.radians(15))), (3.5, 1.0), width=0.10)
    r_gab = TimberFrameJoints.analyze([g1, g2])
    assert not r_gab["issues"], r_gab["issues"]
    assert r_gab["joints"][0]["kind"] == "corner_joint"
    assert abs(r_gab["joints"][0]["angle"] - 150.0) < 0.1, r_gab["joints"][0]
    assert r_gab["joints"][0]["connector"] == "konstruktionsschraube"

    # 12. Collinear extension (Verlängerung): Gerades Blatt + 50%/50% depth 3D solids
    v1 = _make_beam("v1", (0.2, 1.0), (1.5, 1.0), width=0.10, depth=0.14)
    v2 = _make_beam("v2", (1.5, 1.0), (2.8, 1.0), width=0.10, depth=0.14)
    r_ext = TimberFrameJoints.analyze([v1, v2])
    assert not r_ext["issues"], r_ext["issues"]
    assert len(r_ext["joints"]) == 1 and r_ext["joints"][0]["kind"] == "extension_joint"
    assert r_ext["joints"][0]["connector"] == DEFAULT_EXTENSION_CONNECTOR == "gerades_blatt"
    assert abs(TimberFrame.area(r_ext["joints"][0]["lap_polygon"]) - 0.02) < 1e-4  # 0.20 m x 0.10 m
    m_ext = TimberFrameEdges.build_markers(r_ext["beams"], r_ext["joints"], r_ext["half_laps"],
                                           r_ext["invalid_points"], [], {})
    ext_map = {(m["beam_id"], m["slot"]): m for m in m_ext}
    assert ext_map[("v1", "end")]["status"] == "green" and ext_map[("v1", "end")]["connector"] == "gerades_blatt"
    assert ext_map[("v2", "start")]["status"] == "green" and ext_map[("v2", "start")]["connector"] == "gerades_blatt"
    solids = TimberFrameSolids.build(_StubWall(), 0.0, 0, True, False, r_ext["beams"], [], [], r_ext["joints"])
    lap_parts = [p for p in solids["solid_parts"] if ":lap:" in p["id"]]
    assert len(lap_parts) == 2, lap_parts
    assert abs(lap_parts[0]["thickness"] - 0.07) < 1e-5 and abs(lap_parts[1]["thickness"] - 0.07) < 1e-5
    assert abs(lap_parts[0]["t1"] - lap_parts[1]["t0"]) < 1e-5  # complementary 50% / 50% halves

    # 13. Offset parallel heads (versetzter Parallelstoß) remain invalid
    p1 = _make_beam("p1", (0.2, 1.0), (1.5, 1.0), width=0.10)
    p2 = _make_beam("p2", (1.5, 1.04), (2.8, 1.04), width=0.10)
    r_off = TimberFrameJoints.analyze([p1, p2])
    assert r_off["issues"] and r_off["invalid_points"], r_off

    print("test_timber_geometry: 13/13 OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
