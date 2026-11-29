"""Migrate wall-mounted TGA runs and terminals into editable wall-hosted parts (house/tga/parts).

Keeps existing parts (p-1..p-4), buried outdoor KG runs (aw-grund-ost, aw-kueche-kg,
aw-bad-sammel-kg, aw-bad-wc-kg) and uebergabe-klaeranlage untouched.
Run without --write to preview and validate in memory; pass --write to apply to disk.
"""
import json
import math
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
os.environ["WEINGAERTEN_HOME"] = ROOT

import weingaerten_core  # noqa: E402
from weingaerten_core.compute.part_frame import PartFrame  # noqa: E402
from weingaerten_core.compute.part_ports import PartPorts  # noqa: E402
from weingaerten_core.model.issue_log import IssueLog  # noqa: E402

MIGRATED_RUNS = (
    "aw-bad-dusche", "aw-bad-sammel", "aw-bad-wb", "aw-bad-wc", "aw-kueche-fall", "aw-kueche-spuele",
    "tw-dusche-cold", "tw-eg-cold", "tw-eg-hot", "tw-spuele-cold", "tw-spuele-hot",
    "tw-steig-cold", "tw-steig-hot", "tw-wb-cold", "tw-wb-hot",
    "el-kueche-dose", "el-kueche-herd",
)
KEEP_TERMINALS = {"uebergabe-klaeranlage.json"}

CLAMP_5P = "tga-component:wago-hebelklemme-0-2-4-mm2-5-polig-5-stueck"
CONDUIT_M20 = "tga-component:installationsrohr-m20-starr-lichtgrau-dr"
BEND_M20 = "tga-component:steckbogen-m20-fuer-installationsrohr-2"
CABLE_3X25 = "tga-component:emskabel-feuchtraumleitung-nym-j-3-x-2-5-mm2-50-m"
CABLE_5X25 = "tga-component:emskabel-feuchtraumleitung-nym-j-5-x-2-5-mm2-50-m"
BOX_KUECHE = "tga-component:abzweigkasten-aufputz-100-mm-x-100-mm-grau-ip54"
BOX_HERD = "tga-component:herd-anschlussdose-aufputz"

PPR_PIPE = "tga-component:ppr-rohr-dn-20-x-2-m"
PPR_TEE = "tga-component:ppr-tee-20"
PPR_BEND90 = "tga-component:ppr-bend-20-90"
PPR_BEND45 = "tga-component:ppr-winkel-45deg-dn-20"
PPR_PLATE = "tga-component:ppr-wall-plate-20"
PPR_CAP = "tga-component:ppr-cap-20"

HT_PIPE_90 = "tga-component:ht-pipe-90"
HT_PIPE_50 = "tga-component:ht-pipe-50"
HT_BRANCH_90_50 = "tga-component:ht-branch-90-50-90"
HT_BRANCH_50_50 = "tga-component:ht-branch-50-50-90"
HT_BEND_90_45 = "tga-component:ht-bend-90-45"
HT_BEND_50_45 = "tga-component:ht-bend-50-45"
HT_PLUG_90 = "tga-component:ht-plug-90"


def r4(value: float) -> float:
    return round(float(value), 4)


def unit(v: List[float]) -> List[float]:
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def dot(a: List[float], b: List[float]) -> float:
    return sum(a[i] * b[i] for i in range(3))


def dist(a: List[float], b: List[float]) -> float:
    return math.dist(a, b)


def add(a: List[float], b: List[float], scale: float = 1.0) -> List[float]:
    return [a[i] + b[i] * scale for i in range(3)]


def sub(a: List[float], b: List[float]) -> List[float]:
    return [a[i] - b[i] for i in range(3)]


def world_to_wall(wall: Dict[str, Any], face: str, point: List[float]) -> Tuple[float, float, float]:
    d = PartFrame.direction(wall)
    n = wall["normal_in"]
    t_face, sign = PartFrame.face_depth(wall, face)
    s = wall["start"]
    u = (point[0] - s[0]) * d[0] + (point[1] - s[1]) * d[1]
    z = point[2] - float(wall["z0"])
    t = (point[0] - s[0]) * n[0] + (point[1] - s[1]) * n[1]
    depth = (t - t_face) * sign
    return r4(u), r4(z), r4(depth)


def wall_to_world(wall: Dict[str, Any], face: str, u: float, z: float, depth: float) -> List[float]:
    d = PartFrame.direction(wall)
    n = wall["normal_in"]
    t_face, sign = PartFrame.face_depth(wall, face)
    s = wall["start"]
    return [
        s[0] + d[0] * u + n[0] * (t_face + sign * depth),
        s[1] + d[1] * u + n[1] * (t_face + sign * depth),
        float(wall["z0"]) + z,
    ]


def clean_rot(rot: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for k in ("plane", "tilt", "turn"):
        v = float(rot.get(k) or 0.0)
        if abs(v) > 1e-6:
            out[k] = round(v % 360.0 if k == "plane" else v, 3)
    if rot.get("flip"):
        out["flip"] = True
    return out


def all_rotations() -> List[Dict[str, Any]]:
    rots = []
    for flip in (False, True):
        for turn in (0, 90, -90, 180, 45, -45, 135, -135):
            for tilt in (0, 90, -90, 180, 45, -45, 135, -135):
                for plane in (0, 90, 180, 270, 45, 135, 225, 315):
                    rots.append({"plane": plane, "tilt": tilt, "turn": turn, "flip": flip})
    return rots


ROTS = all_rotations()


def solve_rot(wall: Dict[str, Any], face: str, dir_specs: List[Tuple[List[float], List[float]]]) -> Dict[str, Any]:
    for rot in ROTS:
        dummy = {"host": {"wall": wall["id"], "face": face}, "u": 0.0, "z": 0.0, "depth": 0.0, "rot": rot}
        frame = PartFrame.on_wall(wall, dummy)
        if all(dot(frame.vector(local_d), unit(world_d)) > 0.9999 for local_d, world_d in dir_specs):
            return clean_rot(rot)
    raise RuntimeError(f"No rotation found on {wall['id']}.{face} for {dir_specs}")


def compute_ports(wall: Dict[str, Any], part: Dict[str, Any], catalog: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    comp = catalog[part["component"]]
    frame = PartFrame.on_wall(wall, part)
    length = part.get("length")
    out = {}
    for q in comp["ports"]:
        pos = list(q["pos"])
        if q.get("at_length"):
            pos[0] += float(length)
        out[q["id"]] = {
            "id": q["id"],
            "position": frame.point(pos),
            "direction": frame.vector(q["dir"]),
            "line": q["line"],
            "dn": q["dn"],
            "gender": q["gender"],
            "flow": q.get("flow"),
            "connected_to": None,
            "status": "open",
            "transfer": None,
        }
    return out


class Builder:
    def __init__(self, house: Dict[str, Any]) -> None:
        self.house = house
        self.storeys = {s["id"]: s for s in house["storeys"]}
        self.walls = {w["id"]: (s["id"], w) for s in house["storeys"] for w in s["walls"]}
        self.catalog = {c["ref"]: c for c in house["installation"]["catalog"]}
        self.parts: List[Dict[str, Any]] = []
        self.ids = set()

    def wall(self, wall_id: str) -> Tuple[str, Dict[str, Any]]:
        return self.walls[wall_id]

    def add_part(self, pid: str, comp: str, wall_id: str, face: str, u: float, z: float, depth: float,
                 rot: Dict[str, Any], **extra: Any) -> Dict[str, Any]:
        assert pid not in self.ids, f"Duplicate id {pid}"
        self.ids.add(pid)
        sid, _ = self.wall(wall_id)
        part = {
            "id": pid,
            "component": comp,
            "storey": sid,
            "host": {"wall": wall_id, "face": face},
            "u": r4(u),
            "z": r4(z),
            "depth": r4(depth),
        }
        cr = clean_rot(rot)
        if cr:
            part["rot"] = cr
        for k, v in extra.items():
            if v is not None:
                part[k] = v
        self.parts.append(part)
        return part

    def add_fitting_by_origin(self, pid: str, comp: str, wall_id: str, face: str, origin_world: List[float],
                              port_dirs: Dict[str, List[float]], **extra: Any) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        _, w = self.wall(wall_id)
        c = self.catalog[comp]
        specs = [(q["dir"], port_dirs[q["id"]]) for q in c["ports"] if q["id"] in port_dirs]
        rot = solve_rot(w, face, specs)
        u, z, dep = world_to_wall(w, face, origin_world)
        part = self.add_part(pid, comp, wall_id, face, u, z, dep, rot, **extra)
        return part, compute_ports(w, part, self.catalog)

    def add_fitting_by_anchor(self, pid: str, comp: str, wall_id: str, face: str, anchor_port: str,
                              anchor_world: List[float], port_dirs: Dict[str, List[float]],
                              **extra: Any) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        _, w = self.wall(wall_id)
        c = self.catalog[comp]
        specs = [(q["dir"], port_dirs[q["id"]]) for q in c["ports"] if q["id"] in port_dirs]
        rot = solve_rot(w, face, specs)
        dummy = {"host": {"wall": wall_id, "face": face}, "u": 0.0, "z": 0.0, "depth": 0.0, "rot": rot}
        frame0 = PartFrame.on_wall(w, dummy)
        q_local = next(q["pos"] for q in c["ports"] if q["id"] == anchor_port)
        delta = sub(frame0.point(q_local), frame0.origin)
        origin_world = sub(anchor_world, delta)
        u, z, dep = world_to_wall(w, face, origin_world)
        part = self.add_part(pid, comp, wall_id, face, u, z, dep, rot, **extra)
        return part, compute_ports(w, part, self.catalog)

    def add_elbow45_pair(self, pid_prefix: str, comp: str, wall_id: str, face: str,
                         anchor_port: str, anchor_world: List[float],
                         d_in: List[float], d_out: List[float],
                         extra1: Optional[Dict[str, Any]] = None,
                         extra2: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Chain two 45-deg fittings (socket a -> spigot b) into a 90-deg turn from d_in to d_out."""
        d_in_u = unit(d_in)
        d_out_u = unit(d_out)
        d_mid = unit(add(d_in_u, d_out_u))
        if anchor_port == "a":
            _, p1 = self.add_fitting_by_anchor(
                f"{pid_prefix}-1", comp, wall_id, face, "a", anchor_world,
                {"a": [-c for c in d_in_u], "b": d_mid}, **(extra1 or {}),
            )
            _, p2 = self.add_fitting_by_anchor(
                f"{pid_prefix}-2", comp, wall_id, face, "a", p1["b"]["position"],
                {"a": [-c for c in d_mid], "b": d_out_u}, **(extra2 or {}),
            )
            return p1["a"], p2["b"]
        _, p2 = self.add_fitting_by_anchor(
            f"{pid_prefix}-2", comp, wall_id, face, "b", anchor_world,
            {"a": [-c for c in d_mid], "b": d_out_u}, **(extra2 or {}),
        )
        _, p1 = self.add_fitting_by_anchor(
            f"{pid_prefix}-1", comp, wall_id, face, "b", p2["a"]["position"],
            {"a": [-c for c in d_in_u], "b": d_mid}, **(extra1 or {}),
        )
        return p1["a"], p2["b"]

    def add_pipe_chain(self, pid_prefix: str, comp: str, wall_id: str, face: str,
                       p_start: List[float], p_end: List[float], **extra: Any) -> List[Dict[str, Any]]:
        _, w = self.wall(wall_id)
        c = self.catalog[comp]
        total = dist(p_start, p_end)
        if total < 0.005:
            raise RuntimeError(f"Pipe {pid_prefix} too short: {total:.4f} m")
        max_len = float(c["stretch"]["max_length"])
        n = max(1, math.ceil((total - 1e-6) / max_len))
        v = unit(sub(p_end, p_start))
        # pick a clean perpendicular local +y vector
        up = [1.0, 0.0, 0.0] if abs(v[2]) > 0.9 else [0.0, 0.0, 1.0]
        # make up orthogonal to v if diagonal
        d_vu = dot(v, up)
        up = unit([up[i] - d_vu * v[i] for i in range(3)])
        rot = solve_rot(w, face, [([1, 0, 0], v), ([0, 1, 0], up)])
        seg_len = total / n
        created = []
        for idx in range(n):
            pid = pid_prefix if n == 1 else f"{pid_prefix}-{idx + 1}"
            s_pt = add(p_start, v, idx * seg_len)
            u, z, dep = world_to_wall(w, face, s_pt)
            part = self.add_part(pid, comp, wall_id, face, u, z, dep, rot, length=r4(seg_len), **extra)
            created.append(part)
        return created


def build_electrical(b: Builder) -> None:
    note_dose = "Küche Verteilerdose im M20-Schutzrohr aus dem Keller"
    _, w_east = b.wall("w-east")
    _, w_kk = b.wall("iw-kueche-kammer")
    _, w_kg = b.wall("w-kg-ost")

    clamps_3 = [{"role": r, "clamp": CLAMP_5P} for r in ("L", "N", "PE")]
    clamps_5 = [{"role": r, "clamp": CLAMP_5P} for r in ("L1", "L2", "L3", "N", "PE")]

    # 1. el-kueche-dose + el-dose-kueche
    _, dose_k_ports = b.add_fitting_by_origin(
        "el-dose-kueche", BOX_KUECHE, "w-east", "inside",
        wall_to_world(w_east, "inside", 4.30, 1.10, 0.04),
        {"top": [0, 0, 1], "bottom": [0, 0, -1], "left": [0, -1, 0], "right": [0, 1, 0]},
        system="electrical-kueche", circuit="Küche", clamps=clamps_3,
        open_ok=["front", "top", "left", "right"], estimated=True, note=note_dose,
    )
    _, bend1 = b.add_fitting_by_origin(
        "el-dose-bogen-1", BEND_M20, "w-east", "inside",
        wall_to_world(w_east, "inside", 4.30, 0.60, 0.02),
        {"a": [0, 1, 0], "b": [0, 0, 1]},
        system="electrical-kueche", estimated=True,
    )
    _, bend2 = b.add_fitting_by_origin(
        "el-dose-bogen-2", BEND_M20, "w-east", "inside",
        wall_to_world(w_east, "inside", 4.87, 0.60, 0.02),
        {"a": [0, -1, 0], "b": [0, 0, -1]},
        system="electrical-kueche", estimated=True,
    )
    b.add_pipe_chain("el-dose-rohr-v", CONDUIT_M20, "w-east", "inside",
                     dose_k_ports["bottom"]["position"], bend1["b"]["position"],
                     cable=CABLE_3X25, circuit="Küche", system="electrical-kueche", estimated=True)
    b.add_pipe_chain("el-dose-rohr-h", CONDUIT_M20, "w-east", "inside",
                     bend1["a"]["position"], bend2["a"]["position"],
                     cable=CABLE_3X25, circuit="Küche", system="electrical-kueche", estimated=True)
    b.add_pipe_chain("el-dose-rohr-fall", CONDUIT_M20, "w-east", "inside",
                     bend2["b"]["position"], wall_to_world(w_east, "inside", 4.87, 0.0, 0.02),
                     cable=CABLE_3X25, circuit="Küche", system="electrical-kueche", estimated=True)
    # Basement continuation (transfer: above at z=2.0 -> z=1.65 / world -0.60)
    b.add_pipe_chain("el-dose-rohr-kg", CONDUIT_M20, "w-kg-ost", "inside",
                     wall_to_world(w_kg, "inside", 4.87 - 2.08, 2.0, 0.048),
                     wall_to_world(w_kg, "inside", 4.87 - 2.08, 1.65, 0.048),
                     cable=CABLE_3X25, circuit="Küche", system="electrical-kueche",
                     open_ok=["b"], estimated=True, note="Keller, offen gelassen – Anschluss Sicherungskasten später")

    # 2. el-kueche-herd + el-dose-herd
    _, herd_ports = b.add_fitting_by_origin(
        "el-dose-herd", BOX_HERD, "iw-kueche-kammer", "left",
        wall_to_world(w_kk, "left", 1.985, 0.40, 0.037),
        {"top": [0, 0, 1], "bottom": [0, 0, -1], "right": [1, 0, 0]},
        system="electrical-kueche", circuit="Herd", clamps=clamps_5,
        open_ok=["front", "bottom", "right"], estimated=True, note="Aufputz-Herdanschlussdose Küche",
    )
    _, hb1 = b.add_fitting_by_origin(
        "el-herd-bogen-1", BEND_M20, "iw-kueche-kammer", "left",
        wall_to_world(w_kk, "left", 1.985, 0.60, 0.0185),
        {"a": [0, 0, -1], "b": [1, 0, 0]},
        system="electrical-kueche", estimated=True,
    )
    _, hb2 = b.add_fitting_by_origin(
        "el-herd-bogen-2", BEND_M20, "iw-kueche-kammer", "left",
        wall_to_world(w_kk, "left", 2.36, 0.60, 0.0185),
        {"a": [-1, 0, 0], "b": [0, -1, 0]},
        system="electrical-kueche", estimated=True,
    )
    b.add_pipe_chain("el-herd-rohr-dose", CONDUIT_M20, "iw-kueche-kammer", "left",
                     herd_ports["top"]["position"], hb1["a"]["position"],
                     cable=CABLE_5X25, circuit="Herd", system="electrical-kueche", estimated=True)
    b.add_pipe_chain("el-herd-rohr-wand", CONDUIT_M20, "iw-kueche-kammer", "left",
                     hb1["b"]["position"], hb2["a"]["position"],
                     cable=CABLE_5X25, circuit="Herd", system="electrical-kueche", estimated=True)

    # Bend 3 on w-east inside at y=5.06 (u=5.06), x=6.575 (dep=0.217), z=0.60
    _, hb3 = b.add_fitting_by_origin(
        "el-herd-bogen-3", BEND_M20, "w-east", "inside",
        wall_to_world(w_east, "inside", 5.06, 0.60, 0.217),
        {"a": [0, 1, 0], "b": [0, 0, -1]},
        system="electrical-kueche", estimated=True,
    )
    b.add_pipe_chain("el-herd-rohr-quer", CONDUIT_M20, "w-east", "inside",
                     hb2["b"]["position"], hb3["a"]["position"],
                     cable=CABLE_5X25, circuit="Herd", system="electrical-kueche", estimated=True)
    b.add_pipe_chain("el-herd-rohr-fall", CONDUIT_M20, "w-east", "inside",
                     hb3["b"]["position"], wall_to_world(w_east, "inside", 5.06, 0.0, 0.217),
                     cable=CABLE_5X25, circuit="Herd", system="electrical-kueche", estimated=True)
    b.add_pipe_chain("el-herd-rohr-kg", CONDUIT_M20, "w-kg-ost", "inside",
                     wall_to_world(w_kg, "inside", 5.06 - 2.08, 2.0, 0.245),
                     wall_to_world(w_kg, "inside", 5.06 - 2.08, 1.65, 0.245),
                     cable=CABLE_5X25, circuit="Herd", system="electrical-kueche",
                     open_ok=["b"], estimated=True, note="Keller, offen gelassen – Anschluss Sicherungskasten später")


def build_ppr_crossing_loop(b: Builder, pid_prefix: str, wall_id: str, face: str,
                            center_world: List[float], d_along: List[float], d_out: List[float],
                            step_out: float = 0.03, half_span: float = 0.06,
                            **extra: Any) -> Tuple[List[float], List[float]]:
    """Build a 4x45-deg PPR crossing loop stepping out by `step_out` along `d_out` centered on `center_world`.
    Returns (entry_world_pos, exit_world_pos) on the base plane facing -d_along and +d_along respectively.
    """
    da = unit(d_along)
    do = unit(d_out)
    d_up_diag = unit(add(da, do))
    d_dn_diag = unit(sub(da, do))

    p1_anchor = add(center_world, da, -half_span)
    _, p1 = b.add_fitting_by_anchor(f"{pid_prefix}-w1", PPR_BEND45, wall_id, face, "a", p1_anchor,
                                    {"a": [-c for c in da], "b": d_up_diag}, **extra)

    # Find p2 so its port b has dot(p2.b - center_world, do) == step_out
    # First solve at arbitrary anchor to measure delta from p2.a to p2.b
    _, w = b.wall(wall_id)
    rot2 = solve_rot(w, face, [([-1, 0, 0], [-c for c in d_up_diag]), ([0.7071, 0.7071, 0], da)])
    dummy2 = {"host": {"wall": wall_id, "face": face}, "u": 0.0, "z": 0.0, "depth": 0.0, "rot": rot2}
    f2 = PartFrame.on_wall(w, dummy2)
    c45 = b.catalog[PPR_BEND45]
    a_loc = next(q["pos"] for q in c45["ports"] if q["id"] == "a")
    b_loc = next(q["pos"] for q in c45["ports"] if q["id"] == "b")
    step_2_out = dot(sub(f2.point(b_loc), f2.point(a_loc)), do)
    cur_out = dot(sub(p1["b"]["position"], center_world), do)
    diag_dist = (step_out - cur_out - step_2_out) / dot(d_up_diag, do)
    p2_a_target = add(p1["b"]["position"], d_up_diag, diag_dist)
    _, p2 = b.add_fitting_by_anchor(f"{pid_prefix}-w2", PPR_BEND45, wall_id, face, "a", p2_a_target,
                                    {"a": [-c for c in d_up_diag], "b": da}, **extra)
    b.add_pipe_chain(f"{pid_prefix}-s1", PPR_PIPE, wall_id, face, p1["b"]["position"], p2["a"]["position"], **extra)

    # Mirror back down on the +half_span side
    p4_anchor = add(center_world, da, half_span)
    _, p4 = b.add_fitting_by_anchor(f"{pid_prefix}-w4", PPR_BEND45, wall_id, face, "b", p4_anchor,
                                    {"a": [-c for c in d_dn_diag], "b": da}, **extra)
    rot3 = solve_rot(w, face, [([-1, 0, 0], [-c for c in da]), ([0.7071, 0.7071, 0], d_dn_diag)])
    dummy3 = {"host": {"wall": wall_id, "face": face}, "u": 0.0, "z": 0.0, "depth": 0.0, "rot": rot3}
    f3 = PartFrame.on_wall(w, dummy3)
    step_3_out = dot(sub(f3.point(b_loc), f3.point(a_loc)), do)  # negative along do
    cur_4_out = dot(sub(p4["a"]["position"], center_world), do)
    diag3_dist = (cur_4_out - step_out - step_3_out) / dot(d_dn_diag, do)
    # Wait: p3.b + diag3 * d_dn_diag = p4.a, and p3.b = p3.a + (b-a), with dot(p3.a - center, do) == step_out
    # -> dot(p4.a - center, do) - dot(b-a, do) - step_out = diag3 * (-dot(d_dn_diag, do))
    diag3_dist = (step_out + step_3_out - cur_4_out) / (-dot(d_dn_diag, do))
    p3_b_target = add(p4["a"]["position"], d_dn_diag, -diag3_dist)
    _, p3 = b.add_fitting_by_anchor(f"{pid_prefix}-w3", PPR_BEND45, wall_id, face, "b", p3_b_target,
                                    {"a": [-c for c in da], "b": d_dn_diag}, **extra)
    b.add_pipe_chain(f"{pid_prefix}-s3", PPR_PIPE, wall_id, face, p3["b"]["position"], p4["a"]["position"], **extra)
    b.add_pipe_chain(f"{pid_prefix}-s2", PPR_PIPE, wall_id, face, p2["b"]["position"], p3["a"]["position"], **extra)

    return p1["a"]["position"], p4["b"]["position"]


def build_water_supply(b: Builder) -> None:
    _, w_east = b.wall("w-east")
    _, w_ano = b.wall("iw-alt-nord-ost")
    _, w_dg = b.wall("w-dg-east")
    _, w_kg = b.wall("w-kg-ost")
    kw_c = {"system": "water-supply-eg", "medium": "cold_water", "estimated": True}
    kw_h = {"system": "water-supply-eg", "medium": "hot_water", "estimated": True}

    # --- COLD WATER ---
    # DG tee at floor (b at z=0.0 connecting to EG riser) + short stub + cap on branch + riser + top cap
    _, t_dg_c = b.add_fitting_by_anchor("tw-tee-dg-cold", PPR_TEE, "w-dg-east", "inside", "b",
                                        wall_to_world(w_dg, "inside", 4.93 - 2.069, 0.0, 0.05),
                                        {"a": [0, 0, 1], "b": [0, 0, -1], "c": [0, -1, 0]}, **kw_c)
    c_stub_end = add(t_dg_c["c"]["position"], [0.0, -0.03, 0.0])
    b.add_pipe_chain("tw-stub-dg-cold", PPR_PIPE, "w-dg-east", "inside",
                     t_dg_c["c"]["position"], c_stub_end, **kw_c)
    _, cap_dg_c_br = b.add_fitting_by_anchor("tw-cap-dg-cold-br", PPR_CAP, "w-dg-east", "inside", "a",
                                             c_stub_end, {"a": [0, 1, 0]}, **kw_c)
    _, cap_dg_c = b.add_fitting_by_origin("tw-cap-dg-cold", PPR_CAP, "w-dg-east", "inside",
                                          wall_to_world(w_dg, "inside", 4.93 - 2.069, 0.30, 0.05),
                                          {"a": [0, 0, -1]}, **kw_c)
    b.add_pipe_chain("tw-steig-dg-cold", PPR_PIPE, "w-dg-east", "inside",
                     cap_dg_c["a"]["position"], t_dg_c["a"]["position"], **kw_c)

    # EG w-east cold riser + main + tees + wall plates
    _, t_steig_c = b.add_fitting_by_origin("tw-tee-steig-cold", PPR_TEE, "w-east", "inside",
                                           wall_to_world(w_east, "inside", 4.93, 0.20, 0.05),
                                           {"a": [0, 0, 1], "b": [0, 0, -1], "c": [0, -1, 0]}, **kw_c)
    b.add_pipe_chain("tw-steig-eg-cold-o", PPR_PIPE, "w-east", "inside",
                     wall_to_world(w_east, "inside", 4.93, 2.70, 0.05), t_steig_c["a"]["position"], **kw_c)
    b.add_pipe_chain("tw-steig-eg-cold-u", PPR_PIPE, "w-east", "inside",
                     t_steig_c["b"]["position"], wall_to_world(w_east, "inside", 4.93, 0.0, 0.05), **kw_c)

    # KG cold
    b.add_pipe_chain("tw-steig-kg-cold", PPR_PIPE, "w-kg-ost", "inside",
                     wall_to_world(w_kg, "inside", 4.93 - 2.08, 2.00, 0.078),
                     wall_to_world(w_kg, "inside", 4.93 - 2.08, 1.70, 0.078), open_ok=["b"], **kw_c)

    # Spuele cold tee + wall plate
    _, t_sp_c = b.add_fitting_by_origin("tw-tee-spuele-cold", PPR_TEE, "w-east", "inside",
                                        wall_to_world(w_east, "inside", 3.95, 0.20, 0.05),
                                        {"a": [0, 1, 0], "b": [0, -1, 0], "c": [0, 0, 1]}, **kw_c)
    _, wp_sp_c = b.add_fitting_by_origin("tw-ws-spuele-cold", PPR_PLATE, "w-east", "inside",
                                         wall_to_world(w_east, "inside", 3.95, 0.50, 0.05),
                                         {"a": [0, 0, -1], "out": [-1, 0, 0]}, open_ok=["out"], **kw_c)
    b.add_pipe_chain("tw-spuele-cold-r", PPR_PIPE, "w-east", "inside", t_sp_c["c"]["position"], wp_sp_c["a"]["position"], **kw_c)

    # Bad WB cold tee (branch points into Bad along -x -> +dep on w-east? No! iw-alt-nord-ost is at y=2.03,
    # running along -x! So at y=2.03, branch points along -x = +dep of w-east!)
    _, t_wb_c = b.add_fitting_by_origin("tw-tee-wb-cold", PPR_TEE, "w-east", "inside",
                                        wall_to_world(w_east, "inside", 2.03, 0.20, 0.05),
                                        {"a": [0, 1, 0], "b": [0, -1, 0], "c": [-1, 0, 0]}, **kw_c)
    # Dusche cold tee + wall plate
    _, t_du_c = b.add_fitting_by_origin("tw-tee-dusche-cold", PPR_TEE, "w-east", "inside",
                                        wall_to_world(w_east, "inside", 1.73, 0.20, 0.05),
                                        {"a": [0, 1, 0], "b": [0, -1, 0], "c": [0, 0, 1]}, **kw_c)
    _, wp_du_c = b.add_fitting_by_origin("tw-ws-dusche-cold", PPR_PLATE, "w-east", "inside",
                                         wall_to_world(w_east, "inside", 1.73, 1.10, 0.05),
                                         {"a": [0, 0, -1], "out": [-1, 0, 0]}, open_ok=["out"], **kw_c)
    b.add_pipe_chain("tw-dusche-cold-r", PPR_PIPE, "w-east", "inside", t_du_c["c"]["position"], wp_du_c["a"]["position"], **kw_c)

    # WC cold bend + wall plate
    _, b_wc_c = b.add_fitting_by_origin("tw-bogen-wc-cold", PPR_BEND90, "w-east", "inside",
                                        wall_to_world(w_east, "inside", 0.65, 0.20, 0.05),
                                        {"a": [0, 1, 0], "b": [0, 0, 1]}, **kw_c)
    _, wp_wc_c = b.add_fitting_by_origin("tw-ws-wc-cold", PPR_PLATE, "w-east", "inside",
                                         wall_to_world(w_east, "inside", 0.65, 0.50, 0.05),
                                         {"a": [0, 0, -1], "out": [-1, 0, 0]}, open_ok=["out"], **kw_c)
    b.add_pipe_chain("tw-wc-cold-r", PPR_PIPE, "w-east", "inside", b_wc_c["b"]["position"], wp_wc_c["a"]["position"], **kw_c)

    # Connect cold main along w-east
    b.add_pipe_chain("tw-eg-cold-1", PPR_PIPE, "w-east", "inside", t_steig_c["c"]["position"], t_sp_c["a"]["position"], **kw_c)
    b.add_pipe_chain("tw-eg-cold-2", PPR_PIPE, "w-east", "inside", t_sp_c["b"]["position"], t_wb_c["a"]["position"], **kw_c)
    b.add_pipe_chain("tw-eg-cold-3", PPR_PIPE, "w-east", "inside", t_wb_c["b"]["position"], t_du_c["a"]["position"], **kw_c)
    b.add_pipe_chain("tw-eg-cold-4", PPR_PIPE, "w-east", "inside", t_du_c["b"]["position"], b_wc_c["a"]["position"], **kw_c)

    # Cold branch on iw-alt-nord-ost (left, y=2.03 -> dep=0.05) to WB at x=4.70 (u=0.605)
    _, b_wb_c = b.add_fitting_by_origin("tw-bogen-wb-cold", PPR_BEND90, "iw-alt-nord-ost", "left",
                                        wall_to_world(w_ano, "left", 0.605, 0.20, 0.05),
                                        {"a": [1, 0, 0], "b": [0, 0, 1]}, **kw_c)
    _, wp_wb_c = b.add_fitting_by_origin("tw-ws-wb-cold", PPR_PLATE, "iw-alt-nord-ost", "left",
                                         wall_to_world(w_ano, "left", 0.605, 0.50, 0.05),
                                         {"a": [0, 0, -1], "out": [0, -1, 0]}, open_ok=["out"], **kw_c)
    b.add_pipe_chain("tw-wb-cold-h", PPR_PIPE, "iw-alt-nord-ost", "left", t_wb_c["c"]["position"], b_wb_c["a"]["position"], **kw_c)
    b.add_pipe_chain("tw-wb-cold-v", PPR_PIPE, "iw-alt-nord-ost", "left", b_wb_c["b"]["position"], wp_wb_c["a"]["position"], **kw_c)

    # --- HOT WATER ---
    _, t_dg_h = b.add_fitting_by_anchor("tw-tee-dg-hot", PPR_TEE, "w-dg-east", "inside", "b",
                                        wall_to_world(w_dg, "inside", 5.03 - 2.069, 0.0, 0.05),
                                        {"a": [0, 0, 1], "b": [0, 0, -1], "c": [0, 1, 0]}, **kw_h)
    h_stub_end = add(t_dg_h["c"]["position"], [0.0, 0.03, 0.0])
    b.add_pipe_chain("tw-stub-dg-hot", PPR_PIPE, "w-dg-east", "inside",
                     t_dg_h["c"]["position"], h_stub_end, **kw_h)
    _, cap_dg_h_br = b.add_fitting_by_anchor("tw-cap-dg-hot-br", PPR_CAP, "w-dg-east", "inside", "a",
                                             h_stub_end, {"a": [0, -1, 0]}, **kw_h)
    _, cap_dg_h = b.add_fitting_by_origin("tw-cap-dg-hot", PPR_CAP, "w-dg-east", "inside",
                                          wall_to_world(w_dg, "inside", 5.03 - 2.069, 0.30, 0.05),
                                          {"a": [0, 0, -1]}, **kw_h)
    b.add_pipe_chain("tw-steig-dg-hot", PPR_PIPE, "w-dg-east", "inside",
                     cap_dg_h["a"]["position"], t_dg_h["a"]["position"], **kw_h)

    _, t_steig_h = b.add_fitting_by_origin("tw-tee-steig-hot", PPR_TEE, "w-east", "inside",
                                           wall_to_world(w_east, "inside", 5.03, 0.25, 0.05),
                                           {"a": [0, 0, 1], "b": [0, 0, -1], "c": [0, -1, 0]}, **kw_h)
    b.add_pipe_chain("tw-steig-eg-hot-o", PPR_PIPE, "w-east", "inside",
                     wall_to_world(w_east, "inside", 5.03, 2.70, 0.05), t_steig_h["a"]["position"], **kw_h)
    b.add_pipe_chain("tw-steig-eg-hot-u", PPR_PIPE, "w-east", "inside",
                     t_steig_h["b"]["position"], wall_to_world(w_east, "inside", 5.03, 0.0, 0.05), **kw_h)

    b.add_pipe_chain("tw-steig-kg-hot", PPR_PIPE, "w-kg-ost", "inside",
                     wall_to_world(w_kg, "inside", 5.03 - 2.08, 2.00, 0.078),
                     wall_to_world(w_kg, "inside", 5.03 - 2.08, 1.70, 0.078), open_ok=["b"], **kw_h)

    # Crossing loop around cold riser at u=4.93 (z=0.25, dep=0.05 -> 0.08)
    l1_in, l1_out = build_ppr_crossing_loop(
        b, "tw-loop-493", "w-east", "inside",
        wall_to_world(w_east, "inside", 4.93, 0.25, 0.05), [0, -1, 0], [-1, 0, 0],
        step_out=0.03, half_span=0.06, **kw_h,
    )
    b.add_pipe_chain("tw-eg-hot-0", PPR_PIPE, "w-east", "inside", t_steig_h["c"]["position"], l1_in, **kw_h)

    # Crossing loop around cold spuele riser at u=3.95
    l2_in, l2_out = build_ppr_crossing_loop(
        b, "tw-loop-395", "w-east", "inside",
        wall_to_world(w_east, "inside", 3.95, 0.25, 0.05), [0, -1, 0], [-1, 0, 0],
        step_out=0.03, half_span=0.05, **kw_h,
    )
    b.add_pipe_chain("tw-eg-hot-1", PPR_PIPE, "w-east", "inside", l1_out, l2_in, **kw_h)

    # Spuele hot tee at u=3.85
    _, t_sp_h = b.add_fitting_by_origin("tw-tee-spuele-hot", PPR_TEE, "w-east", "inside",
                                        wall_to_world(w_east, "inside", 3.85, 0.25, 0.05),
                                        {"a": [0, 1, 0], "b": [0, -1, 0], "c": [0, 0, 1]}, **kw_h)
    _, wp_sp_h = b.add_fitting_by_origin("tw-ws-spuele-hot", PPR_PLATE, "w-east", "inside",
                                         wall_to_world(w_east, "inside", 3.85, 0.50, 0.05),
                                         {"a": [0, 0, -1], "out": [-1, 0, 0]}, open_ok=["out"], **kw_h)
    b.add_pipe_chain("tw-spuele-hot-r", PPR_PIPE, "w-east", "inside", t_sp_h["c"]["position"], wp_sp_h["a"]["position"], **kw_h)
    b.add_pipe_chain("tw-eg-hot-2", PPR_PIPE, "w-east", "inside", l2_out, t_sp_h["a"]["position"], **kw_h)

    # WB hot tee at u=2.03
    _, t_wb_h = b.add_fitting_by_origin("tw-tee-wb-hot", PPR_TEE, "w-east", "inside",
                                        wall_to_world(w_east, "inside", 2.03, 0.25, 0.05),
                                        {"a": [0, 1, 0], "b": [0, -1, 0], "c": [-1, 0, 0]}, **kw_h)
    b.add_pipe_chain("tw-eg-hot-3", PPR_PIPE, "w-east", "inside", t_sp_h["b"]["position"], t_wb_h["a"]["position"], **kw_h)

    # Crossing loop around cold dusche riser at u=1.73
    l3_in, l3_out = build_ppr_crossing_loop(
        b, "tw-loop-173", "w-east", "inside",
        wall_to_world(w_east, "inside", 1.73, 0.25, 0.05), [0, -1, 0], [-1, 0, 0],
        step_out=0.03, half_span=0.05, **kw_h,
    )
    b.add_pipe_chain("tw-eg-hot-4", PPR_PIPE, "w-east", "inside", t_wb_h["b"]["position"], l3_in, **kw_h)

    # Dusche hot bend + wall plate at u=1.63
    _, b_du_h = b.add_fitting_by_origin("tw-bogen-dusche-hot", PPR_BEND90, "w-east", "inside",
                                        wall_to_world(w_east, "inside", 1.63, 0.25, 0.05),
                                        {"a": [0, 1, 0], "b": [0, 0, 1]}, **kw_h)
    _, wp_du_h = b.add_fitting_by_origin("tw-ws-dusche-hot", PPR_PLATE, "w-east", "inside",
                                         wall_to_world(w_east, "inside", 1.63, 1.10, 0.05),
                                         {"a": [0, 0, -1], "out": [-1, 0, 0]}, open_ok=["out"], **kw_h)
    b.add_pipe_chain("tw-dusche-hot-r", PPR_PIPE, "w-east", "inside", b_du_h["b"]["position"], wp_du_h["a"]["position"], **kw_h)
    b.add_pipe_chain("tw-eg-hot-5", PPR_PIPE, "w-east", "inside", l3_out, b_du_h["a"]["position"], **kw_h)

    # Hot branch on iw-alt-nord-ost (left, y=2.03 -> dep=0.05, z=0.25) with loop around cold WB at u=0.605
    l4_in, l4_out = build_ppr_crossing_loop(
        b, "tw-loop-wb", "iw-alt-nord-ost", "left",
        wall_to_world(w_ano, "left", 0.605, 0.25, 0.05), [-1, 0, 0], [0, -1, 0],
        step_out=0.03, half_span=0.055, **kw_h,
    )
    _, b_wb_h = b.add_fitting_by_origin("tw-bogen-wb-hot", PPR_BEND90, "iw-alt-nord-ost", "left",
                                        wall_to_world(w_ano, "left", 0.505, 0.25, 0.05),
                                        {"a": [1, 0, 0], "b": [0, 0, 1]}, **kw_h)
    _, wp_wb_h = b.add_fitting_by_origin("tw-ws-wb-hot", PPR_PLATE, "iw-alt-nord-ost", "left",
                                         wall_to_world(w_ano, "left", 0.505, 0.50, 0.05),
                                         {"a": [0, 0, -1], "out": [0, -1, 0]}, open_ok=["out"], **kw_h)
    b.add_pipe_chain("tw-wb-hot-h1", PPR_PIPE, "iw-alt-nord-ost", "left", t_wb_h["c"]["position"], l4_in, **kw_h)
    b.add_pipe_chain("tw-wb-hot-h2", PPR_PIPE, "iw-alt-nord-ost", "left", l4_out, b_wb_h["a"]["position"], **kw_h)
    b.add_pipe_chain("tw-wb-hot-v", PPR_PIPE, "iw-alt-nord-ost", "left", b_wb_h["b"]["position"], wp_wb_h["a"]["position"], **kw_h)


def build_waste_water(b: Builder) -> None:
    _, w_east = b.wall("w-east")
    _, w_ano = b.wall("iw-alt-nord-ost")
    _, w_dg = b.wall("w-dg-east")
    _, w_kg = b.wall("w-kg-ost")
    kw = {"system": "waste-water-eg", "medium": "waste_water", "estimated": True}

    # --- KÜCHE FALLLEITUNG + SPÜLE ---
    _, plug_dg = b.add_fitting_by_origin("aw-kueche-stopfen-dg", HT_PLUG_90, "w-dg-east", "inside",
                                         wall_to_world(w_dg, "inside", 5.00 - 2.069, 0.10, 0.142),
                                         {"a": [0, 0, -1]}, **kw)
    b.add_pipe_chain("aw-kueche-fall-dg", HT_PIPE_90, "w-dg-east", "inside",
                     plug_dg["a"]["position"], wall_to_world(w_dg, "inside", 5.00 - 2.069, 0.0, 0.142), **kw)

    _, br_k = b.add_fitting_by_origin("aw-kueche-abzweig", HT_BRANCH_90_50, "w-east", "inside",
                                      wall_to_world(w_east, "inside", 5.00, 0.426, 0.142),
                                      {"a": [0, 0, 1], "b": [0, 0, -1], "c": [-1, 0, 0]}, **kw)
    b.add_pipe_chain("aw-kueche-fall-eg-o", HT_PIPE_90, "w-east", "inside",
                     wall_to_world(w_east, "inside", 5.00, 2.70, 0.142), br_k["a"]["position"], **kw)
    b.add_pipe_chain("aw-kueche-fall-eg-u", HT_PIPE_90, "w-east", "inside",
                     br_k["b"]["position"], wall_to_world(w_east, "inside", 5.00, 0.0, 0.142), **kw)
    b.add_pipe_chain("aw-kueche-fall-kg", HT_PIPE_90, "w-kg-ost", "inside",
                     wall_to_world(w_kg, "inside", 5.00 - 2.08, 2.00, 0.170),
                     wall_to_world(w_kg, "inside", 5.00 - 2.08, 1.85, 0.170), open_ok=["b"], **kw)

    # Kitchen sink (u=3.90 -> 5.00 at z=0.426, dep=0.242 -> x=6.55) turning +x into br_k.c
    sp_b_in, sp_b_out = b.add_elbow45_pair(
        "aw-spuele-bogen", HT_BEND_50_45, "w-east", "inside", "b",
        [6.60, 5.00, 0.426], [0, 1, 0], [1, 0, 0], extra1=kw, extra2=kw,
    )
    b.add_pipe_chain("aw-kueche-spuele-anschluss", HT_PIPE_50, "w-east", "inside",
                     sp_b_out["position"], br_k["c"]["position"], **kw)
    b.add_pipe_chain("aw-kueche-spuele", HT_PIPE_50, "w-east", "inside",
                     [sp_b_in["position"][0], 3.90, 0.426], sp_b_in["position"],
                     open_ok=["a"], note="Spüle Küche EG", **kw)

    # --- BAD WB + DUSCHE + SAMMELLEITUNG + WC ---
    # Horizontal plane at z=0.10 so 2x45-deg elbow down to fall pipe leaves >= 2.7 cm above z=0.0
    wb_b1_in, wb_b1_out = b.add_elbow45_pair(
        "aw-bad-wb-bogen1", HT_BEND_50_45, "iw-alt-nord-ost", "left", "b",
        [4.7012, 1.98, 0.10], [0, 0, -1], [1, 0, 0], extra1=kw, extra2=kw,
    )
    b.add_pipe_chain("aw-bad-wb-v", HT_PIPE_50, "iw-alt-nord-ost", "left",
                     [wb_b1_in["position"][0], 1.98, 0.45], wb_b1_in["position"],
                     open_ok=["a"], note="Waschbecken Bad EG", **kw)

    # Second elbow turning from +x to -y toward shower at x=6.40 (u=2.305)
    wb_b2_in, wb_b2_out = b.add_elbow45_pair(
        "aw-bad-wb-bogen2", HT_BEND_50_45, "iw-alt-nord-ost", "left", "a",
        [6.40 - 0.0724, 1.98, 0.10], [1, 0, 0], [0, -1, 0], extra1=kw, extra2=kw,
    )
    b.add_pipe_chain("aw-bad-wb-h", HT_PIPE_50, "iw-alt-nord-ost", "left",
                     wb_b1_out["position"], wb_b2_in["position"], **kw)

    # Shower branch at (6.40, 1.68, 0.10) hosted on w-east inside (u=1.68, dep=0.392, z=0.10) -> straight +x through w-east
    _, br_du = b.add_fitting_by_origin("aw-bad-dusche-abzweig", HT_BRANCH_50_50, "w-east", "inside",
                                       [6.40, 1.68, 0.10],
                                       {"a": [-1, 0, 0], "b": [1, 0, 0], "c": [0, 1, 0]},
                                       open_ok=["a"], note="Duschablauf Bad EG", **kw)
    b.add_pipe_chain("aw-bad-wb-du", HT_PIPE_50, "iw-alt-nord-ost", "left",
                     wb_b2_out["position"], br_du["c"]["position"], **kw)

    # Outside collecting pipe on w-east outside (dep=0.18 -> x=7.30, z=0.10)
    _, br_sam = b.add_fitting_by_origin("aw-bad-sammel-abzweig", HT_BRANCH_90_50, "w-east", "outside",
                                        wall_to_world(w_east, "outside", 1.68, 0.10, 0.18),
                                        {"a": [0, -1, 0], "b": [0, 1, 0], "c": [-1, 0, 0]}, **kw)
    # Through-wall shower pipe from br_du.b (x=6.43) to br_sam.c (x=7.27)
    b.add_pipe_chain("aw-bad-dusche", HT_PIPE_50, "w-east", "inside",
                     br_du["b"]["position"], br_sam["c"]["position"], **kw)

    _, plug_sam = b.add_fitting_by_origin("aw-bad-sammel-stopfen", HT_PLUG_90, "w-east", "outside",
                                          wall_to_world(w_east, "outside", 1.50, 0.10, 0.18),
                                          {"a": [0, 1, 0]}, **kw)
    b.add_pipe_chain("aw-bad-sammel-1", HT_PIPE_90, "w-east", "outside",
                     plug_sam["a"]["position"], br_sam["a"]["position"], **kw)
    sam_b_in, sam_b_out = b.add_elbow45_pair(
        "aw-bad-sammel-bogen", HT_BEND_90_45, "w-east", "outside", "a",
        wall_to_world(w_east, "outside", 1.85, 0.10, 0.18), [0, 1, 0], [0, 0, -1], extra1=kw, extra2=kw,
    )
    b.add_pipe_chain("aw-bad-sammel-2", HT_PIPE_90, "w-east", "outside",
                     br_sam["b"]["position"], sam_b_in["position"], **kw)
    b.add_pipe_chain("aw-bad-sammel-fall", HT_PIPE_90, "w-east", "outside",
                     sam_b_out["position"], [sam_b_out["position"][0], sam_b_out["position"][1], 0.0], **kw)

    # WC Bad EG (u=0.65, z=0.20) straight +x through w-east to outside elbow -> down to z=0.0
    wc_b_in, wc_b_out = b.add_elbow45_pair(
        "aw-bad-wc-bogen", HT_BEND_90_45, "w-east", "outside", "a",
        wall_to_world(w_east, "outside", 0.65, 0.20, 0.13), [1, 0, 0], [0, 0, -1], extra1=kw, extra2=kw,
    )
    b.add_pipe_chain("aw-bad-wc", HT_PIPE_90, "w-east", "inside",
                     [6.45, 0.65, 0.20], wc_b_in["position"],
                     open_ok=["a"], note="WC Bad EG", **kw)
    b.add_pipe_chain("aw-bad-wc-fall", HT_PIPE_90, "w-east", "outside",
                     wc_b_out["position"], [wc_b_out["position"][0], wc_b_out["position"][1], 0.0], **kw)


def auto_connect(b: Builder) -> None:
    """Compute world ports for all newly created parts and write symmetric `connections`."""
    all_ports = []
    for p in b.parts:
        _, w = b.wall(p["host"]["wall"])
        pm = compute_ports(w, p, b.catalog)
        for q in pm.values():
            all_ports.append((p, q))
    for i, (pa, qa) in enumerate(all_ports):
        for pb, qb in all_ports[i + 1:]:
            if pa is pb:
                continue
            if PartPorts.seated(qa, qb) and PartPorts.compatible(qa, qb):
                pa.setdefault("connections", {})[qa["id"]] = f"{pb['id']}.{qb['id']}"
                pb.setdefault("connections", {})[qb["id"]] = f"{pa['id']}.{qa['id']}"


def main(write: bool) -> int:
    house = json.loads(weingaerten_core.handle(json.dumps({"command": "HOUSE"})))
    b = Builder(house)
    build_electrical(b)
    build_water_supply(b)
    build_waste_water(b)
    auto_connect(b)
    print(f"Generated {len(b.parts)} parts")

    if write:
        parts_dir = os.path.join(ROOT, "house", "tga", "parts")
        for p in b.parts:
            path = os.path.join(parts_dir, f"{p['id']}.json")
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(p, ensure_ascii=False, indent=2) + "\n")

        runs_dir = os.path.join(ROOT, "house", "tga", "runs")
        for rid in MIGRATED_RUNS:
            rp = os.path.join(runs_dir, f"{rid}.json")
            if os.path.exists(rp):
                os.remove(rp)

        terms_dir = os.path.join(ROOT, "house", "tga", "terminals")
        for fn in os.listdir(terms_dir):
            if fn.endswith(".json") and fn not in KEEP_TERMINALS:
                os.remove(os.path.join(terms_dir, fn))

        house_path = os.path.join(ROOT, "house", "house.json")
        with open(house_path, "r", encoding="utf-8") as fh:
            hdata = json.load(fh)
        for shaft in hdata.get("shafts") or []:
            shaft["penetrations"] = []
        with open(house_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(hdata, ensure_ascii=False, indent=2) + "\n")

        weingaerten_core.handle(json.dumps({"command": "RELOAD"}))
        val = json.loads(weingaerten_core.handle(json.dumps({"command": "VALIDATE"})))
        print("VALIDATE ok=", val.get("ok"), "errors=", len(val.get("errors") or []))
        for err in val.get("errors") or []:
            print("  ERROR:", err)
        part_warnings = [w for w in (val.get("warnings") or []) if str(w.get("where", "")).startswith("tga-part:")]
        print("tga-part warnings:", len(part_warnings))
        for w in part_warnings:
            print("  WARN:", w)
        return 0 if val.get("ok") else 1
    else:
        # In dry-run, validate port matching locally against PartPorts
        dummy_model = {"errors": [], "warnings": []}
        issues = IssueLog(dummy_model)
        model_parts = []
        for p in b.parts:
            _, w = b.wall(p["host"]["wall"])
            pm = list(compute_ports(w, p, b.catalog).values())
            model_parts.append({
                "id": p["id"], "storey": p["storey"], "host": p["host"],
                "connections": p.get("connections") or {}, "open_ok": p.get("open_ok") or [],
                "ports": pm,
            })
        PartPorts(issues).match(model_parts, b.storeys)
        print("Dry-run PartPorts warnings:", len(dummy_model["warnings"]))
        for w in dummy_model["warnings"]:
            print("  WARN:", w)
        open_p = [(p["id"], q["id"]) for p in model_parts for q in p["ports"] if q["status"] == "open"]
        print("Dry-run unacknowledged open ports:", len(open_p), open_p[:20])
        return 1 if dummy_model["warnings"] else 0


if __name__ == "__main__":
    raise SystemExit(main("--write" in sys.argv))
