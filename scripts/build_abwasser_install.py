"""Complete missing install, ports, placement, connection, and layout data for all Abwasser TGA components.

Applies deterministic, idempotent completion across all TGA-bearing homes
(``homes/{kauf,neubau,original,training}``), preserving:
- ``homes/lebkuchenhaus/`` (no TGA catalog),
- all 16 already-complete pipe components (byte-for-byte untouched),
- all non-Abwasser components (e.g. DIN 412 Trinkwasser/Sanitär, Elektro, Heizung),
- existing valid ``connection``, ``placement``, ``cut``, ``stretch``, ``product``,
  ``properties``, ``photos``, and ``install.ports`` ``(id, line, dn, gender, flow)`` on partial items.

Usage:
    python scripts/build_abwasser_install.py          # dry run: lists matching changes
    python scripts/build_abwasser_install.py --write  # writes updated JSON files
"""
from __future__ import annotations

import copy
import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
HOMES = ("kauf", "neubau", "original", "training")

COLORS: Dict[str, Tuple[str, str, str, str, str]] = {
    # line: (barrel_fill, barrel_stroke, socket_fill, socket_stroke, accent_stroke)
    "ht": ("#B0B6BC", "#455A64", "#9AA0A6", "#37474F", "#263238"),
    "kg": ("#D97A43", "#7A3814", "#C0602A", "#5D290C", "#4A1F08"),
    "metal": ("#78909C", "#37474F", "#607D8B", "#263238", "#263238"),
    "other": ("#546E7A", "#263238", "#455A64", "#1C262B", "#263238"),
}

LINE_LABELS = {
    "ht": "HT",
    "kg": "KG",
    "metal": "MET",
    "other": "GUMMI",
}


def r4(value: float) -> float:
    val = round(float(value), 4)
    return 0.0 if val == 0.0 else val


def r6(value: float) -> float:
    val = round(float(value), 6)
    return 0.0 if val == 0.0 else val


def is_abwasser(element: Dict[str, Any]) -> bool:
    """Match katalog_tga.js catOf() classification for Abwasser components."""
    din = str(element.get("din276") or "")
    sys_type = str(element.get("system_type") or "").lower()
    line = (element.get("connection") or {}).get("line") or (element.get("params") or {}).get("system_line") or ""
    return din == "411" or "abwasser" in sys_type or line in ("ht", "kg")


def is_already_complete(element: Dict[str, Any]) -> bool:
    """Return True if component already has complete install.ports, non-empty layout.shapes, and placement."""
    inst = element.get("install")
    plc = element.get("placement")
    if not isinstance(inst, dict) or not isinstance(plc, dict):
        return False
    if not (plc.get("hosts") and plc.get("modes")):
        return False
    ports = inst.get("ports")
    layout = inst.get("layout")
    if not (isinstance(ports, list) and len(ports) > 0):
        return False
    if not (isinstance(layout, dict) and layout.get("symbol") and isinstance(layout.get("shapes"), list) and len(layout["shapes"]) > 0):
        return False
    return True


def default_placement(line: str) -> Dict[str, Any]:
    if line == "kg":
        return {"hosts": ["floor"], "modes": ["in"]}
    return {"hosts": ["wall", "floor"], "modes": ["in", "on"]}


def flow_arrow_shapes(x0: float, y0: float, x1: float, y1: float, head_len: float, stroke: str) -> List[Dict[str, Any]]:
    """Build 3 line shapes forming a directional flow arrow from (x0, y0) to (x1, y1)."""
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return []
    ux, uy = dx / dist, dy / dist
    nx, ny = -uy, ux
    head = min(head_len, dist * 0.45)
    head_w = head * 0.7
    bx, by = x1 - ux * head, y1 - uy * head
    return [
        {"kind": "line", "x": r4(x0), "y": r4(y0), "x2": r4(x1), "y2": r4(y1), "stroke": stroke},
        {"kind": "line", "x": r4(x1), "y": r4(y1), "x2": r4(bx + nx * head_w), "y2": r4(by + ny * head_w), "stroke": stroke},
        {"kind": "line", "x": r4(x1), "y": r4(y1), "x2": r4(bx - nx * head_w), "y2": r4(by - ny * head_w), "stroke": stroke},
    ]


def port_label(gender: str, flow: str, dn: Optional[int] = None) -> str:
    if flow == "none" and gender == "spigot":
        return "Spitzende (Stopfen)"
    if gender == "socket" and flow == "in":
        return "Muffe (Einfluss)" if dn is None else f"Muffe DN {dn} (Einfluss)"
    if gender == "socket" and flow == "out":
        return "Muffe (Ausfluss)"
    if gender == "spigot" and flow == "out":
        return "Spitzende (Ausfluss)"
    if gender == "any":
        return "Fremdanschluss (Einfluss)" if flow == "in" else "Anschluss"
    return "Anschluss"


def pipe_layout(line: str, dn: int, od: float, length: float) -> Dict[str, Any]:
    """Exact geometry and color formula from scripts/build_ht_kg_pipes.py."""
    socket_od = round(od * 1.35, 4)
    socket_len = round(min(max(0.045, 0.65 * od), length * 0.3), 4)
    barrel_len = round(length - socket_len, 4)
    barrel_cx = round(socket_len + barrel_len / 2.0, 4)
    arrow_len = round(min(max(od * 1.4, barrel_len * 0.35), barrel_len * 0.6), 4)
    arrow_x0 = round(barrel_cx - arrow_len / 2.0, 4)
    arrow_x1 = round(barrel_cx + arrow_len / 2.0, 4)
    head = round(min(od * 0.32, arrow_len * 0.35), 4)
    head_y = round(head * 0.7, 4)
    label_y = round(socket_od / 2.0 + od * 0.35, 4)
    label_size = round(max(0.018, od * 0.32), 4)
    barrel_fill, barrel_stroke, socket_fill, socket_stroke, arrow_stroke = COLORS[line]
    return {
        "symbol": "pipe",
        "shapes": [
            {
                "kind": "rect",
                "x": barrel_cx,
                "y": 0,
                "w": barrel_len,
                "h": od,
                "stroke": barrel_stroke,
                "fill": barrel_fill,
            },
            {
                "kind": "rect",
                "x": round(socket_len / 2.0, 4),
                "y": 0,
                "w": socket_len,
                "h": socket_od,
                "stroke": socket_stroke,
                "fill": socket_fill,
            },
            {
                "kind": "line",
                "x": arrow_x0,
                "y": 0,
                "x2": arrow_x1,
                "y2": 0,
                "stroke": arrow_stroke,
            },
            {
                "kind": "line",
                "x": arrow_x1,
                "y": 0,
                "x2": round(arrow_x1 - head, 4),
                "y2": head_y,
                "stroke": arrow_stroke,
            },
            {
                "kind": "line",
                "x": arrow_x1,
                "y": 0,
                "x2": round(arrow_x1 - head, 4),
                "y2": round(-head_y, 4),
                "stroke": arrow_stroke,
            },
            {
                "kind": "text",
                "x": barrel_cx,
                "y": label_y,
                "text": "%s DN %d" % (line.upper(), dn),
                "size": label_size,
                "stroke": arrow_stroke,
            },
        ],
    }


def complete_pipe(element: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(element)
    params = out.get("params") or {}
    dn = int(params["nominal_size_dn"])
    od = round(float(params["outer_diameter"]), 4)
    line = params["system_line"]
    lengths = (out.get("stock") or {}).get("lengths") or [1.0]
    cut = out.get("cut")
    inst = copy.deepcopy(out.get("install") or {})
    stretch = inst.get("stretch")

    if isinstance(cut, dict) and cut.get("default_length"):
        default_len = float(cut["default_length"])
        max_len = float(cut.get("max_length") or default_len)
    elif isinstance(stretch, dict) and stretch.get("default_length"):
        default_len = float(stretch["default_length"])
        max_len = float(stretch.get("max_length") or default_len)
    else:
        default_len = 1.0 if 1.0 in lengths else float(lengths[0])
        max_len = float(max(lengths))

    if not out.get("placement"):
        out["placement"] = default_placement(line)
    if not out.get("connection"):
        out["connection"] = {
            "line": line,
            "ends": [
                {"id": "a", "dn": dn, "gender": "socket", "flow": "in"},
                {"id": "b", "dn": dn, "gender": "spigot", "flow": "out"},
            ],
        }

    ports = inst.get("ports")
    if isinstance(ports, list) and len(ports) == 2:
        new_ports = []
        for p in ports:
            np = dict(p)
            np.setdefault("angle", "right")
            np.setdefault("label", port_label(np["gender"], np.get("flow", "in")))
            new_ports.append(np)
    else:
        new_ports = [
            {
                "id": "a",
                "pos": [0, 0, 0],
                "dir": [-1, 0, 0],
                "line": line,
                "dn": dn,
                "gender": "socket",
                "flow": "in",
                "angle": "right",
                "label": "Muffe (Einfluss)",
            },
            {
                "id": "b",
                "pos": [0, 0, 0],
                "dir": [1, 0, 0],
                "at_length": True,
                "line": line,
                "dn": dn,
                "gender": "spigot",
                "flow": "out",
                "angle": "right",
                "label": "Spitzende (Ausfluss)",
            },
        ]

    out["install"] = {
        "trade": "waste_water",
        "group": inst.get("group") or "Rohre",
        "shape": "pipe",
        "outer_diameter": od,
        "stretch": stretch if isinstance(stretch, dict) else {"max_length": r4(max_len), "default_length": r4(default_len)},
        "ports": new_ports,
        "layout": pipe_layout(line, dn, od, default_len),
    }
    return out


def bend_layout(line: str, dn: int, od: float, angle_deg: float, z: float) -> Dict[str, Any]:
    barrel_fill, barrel_stroke, socket_fill, socket_stroke, accent = COLORS[line]
    r = od / 2.0
    sock_od = r4(od * 1.35)
    sock_len = r4(min(max(0.016, z * 0.55), z * 0.72))
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    bx, by = z * ca, z * sa
    nx, ny = -sa, ca  # unit normal to downstream axis

    shapes: List[Dict[str, Any]] = [
        # Elbow hub at origin (0, 0)
        {"kind": "circle", "x": 0, "y": 0, "r": r4(r), "stroke": barrel_stroke, "fill": barrel_fill},
        # Upstream straight leg (-z .. 0)
        {"kind": "rect", "x": r4(-z / 2.0), "y": 0, "w": r4(z), "h": r4(od), "stroke": barrel_stroke, "fill": barrel_fill},
        # Upstream socket collar at port a (-z)
        {"kind": "rect", "x": r4(-z + sock_len / 2.0), "y": 0, "w": sock_len, "h": sock_od, "stroke": socket_stroke, "fill": socket_fill},
    ]

    # Downstream angled leg walls + flat spigot end face at b
    shapes.extend([
        {"kind": "line", "x": r4(nx * r), "y": r4(ny * r), "x2": r4(bx + nx * r), "y2": r4(by + ny * r), "stroke": barrel_stroke},
        {"kind": "line", "x": r4(-nx * r), "y": r4(-ny * r), "x2": r4(bx - nx * r), "y2": r4(by - ny * r), "stroke": barrel_stroke},
        {"kind": "line", "x": r4(bx - nx * r), "y": r4(by - ny * r), "x2": r4(bx + nx * r), "y2": r4(by + ny * r), "stroke": barrel_stroke},
    ])

    # Flow indicator through elbow: upstream -> hub -> downstream
    shapes.append({"kind": "line", "x": r4(-z * 0.65), "y": 0, "x2": 0, "y2": 0, "stroke": accent})
    shapes.extend(flow_arrow_shapes(0.0, 0.0, bx * 0.9, by * 0.9, min(0.012, z * 0.45), accent))

    label_y = r4(-(sock_od / 2.0 + max(0.022, od * 0.30)))
    label_size = r4(max(0.018, min(0.032, od * 0.32)))
    shapes.append({
        "kind": "text",
        "x": 0,
        "y": label_y,
        "text": "%s %g° DN %d" % (line.upper(), angle_deg, dn),
        "size": label_size,
        "stroke": accent,
    })
    return {"symbol": "fitting", "shapes": shapes}


def branch_layout(line: str, dn: int, dn_branch: int, angle_deg: float, z: float) -> Dict[str, Any]:
    barrel_fill, barrel_stroke, socket_fill, socket_stroke, accent = COLORS[line]
    od = dn / 1000.0
    od_b = dn_branch / 1000.0
    r_b = od_b / 2.0
    sock_od = r4(od * 1.35)
    sock_od_b = r4(od_b * 1.35)
    sock_len = r4(min(max(0.016, z * 0.55), z * 0.72))

    ac = math.radians(180.0 - angle_deg)
    cc, sc = math.cos(ac), math.sin(ac)
    cx, cy = z * cc, z * sc
    nx, ny = -sc, cc

    shapes: List[Dict[str, Any]] = [
        # Main horizontal run (-z .. +z)
        {"kind": "rect", "x": 0, "y": 0, "w": r4(2.0 * z), "h": r4(od), "stroke": barrel_stroke, "fill": barrel_fill},
        # Branch body junction + socket collar toward port c
        {"kind": "circle", "x": r4(cx * 0.5), "y": r4(cy * 0.5), "r": r4(r_b), "stroke": barrel_stroke, "fill": barrel_fill},
        {"kind": "circle", "x": r4(cx * 0.78), "y": r4(cy * 0.78), "r": r4(sock_od_b * 0.42), "stroke": socket_stroke, "fill": socket_fill},
        # Branch side walls + inlet mouth face
        {"kind": "line", "x": r4(nx * r_b), "y": r4(ny * r_b), "x2": r4(cx + nx * r_b), "y2": r4(cy + ny * r_b), "stroke": barrel_stroke},
        {"kind": "line", "x": r4(-nx * r_b), "y": r4(-ny * r_b), "x2": r4(cx - nx * r_b), "y2": r4(cy - ny * r_b), "stroke": barrel_stroke},
        {"kind": "line", "x": r4(cx - nx * sock_od_b / 2.0), "y": r4(cy - ny * sock_od_b / 2.0), "x2": r4(cx + nx * sock_od_b / 2.0), "y2": r4(cy + ny * sock_od_b / 2.0), "stroke": socket_stroke},
        # Upstream main socket collar at port a (-z)
        {"kind": "rect", "x": r4(-z + sock_len / 2.0), "y": 0, "w": sock_len, "h": sock_od, "stroke": socket_stroke, "fill": socket_fill},
    ]

    # Flow arrows: main run a -> b and branch c -> junction
    shapes.extend(flow_arrow_shapes(-z * 0.45, 0.0, z * 0.65, 0.0, min(0.014, z * 0.4), accent))
    shapes.extend(flow_arrow_shapes(cx * 0.85, cy * 0.85, cx * 0.25, cy * 0.25, min(0.011, z * 0.35), accent))

    label_y = r4(-(sock_od / 2.0 + max(0.022, od * 0.30)))
    label_size = r4(max(0.018, min(0.032, od * 0.30)))
    shapes.append({
        "kind": "text",
        "x": 0,
        "y": label_y,
        "text": "%s %d/%d %g°" % (line.upper(), dn, dn_branch, angle_deg),
        "size": label_size,
        "stroke": accent,
    })
    return {"symbol": "fitting", "shapes": shapes}


def adapter_layout(line_a: str, dn_a: int, gender_a: str, line_b: str, dn_b: int, z: float) -> Dict[str, Any]:
    bf_a, bs_a, sf_a, ss_a, acc_a = COLORS.get(line_a, COLORS["other"])
    bf_b, bs_b, _, _, acc_b = COLORS.get(line_b, COLORS["other"])
    od_a = dn_a / 1000.0
    od_b = dn_b / 1000.0
    od_max = max(od_a, od_b)
    sock_od_a = r4(od_a * 1.35)
    sock_len = r4(min(max(0.016, z * 0.55), z * 0.72))

    shapes: List[Dict[str, Any]] = [
        # Left segment (port a -> center)
        {"kind": "rect", "x": r4(-z / 2.0), "y": 0, "w": r4(z), "h": r4(od_a), "stroke": bs_a, "fill": bf_a},
        # Right segment (center -> port b)
        {"kind": "rect", "x": r4(z / 2.0), "y": 0, "w": r4(z), "h": r4(od_b), "stroke": bs_b, "fill": bf_b},
    ]
    if gender_a in ("socket", "any"):
        shapes.append({
            "kind": "rect",
            "x": r4(-z + sock_len / 2.0),
            "y": 0,
            "w": sock_len,
            "h": sock_od_a,
            "stroke": ss_a,
            "fill": sf_a,
        })
    # Transition collar at center
    shapes.append({
        "kind": "rect",
        "x": 0,
        "y": 0,
        "w": r4(max(0.008, z * 0.2)),
        "h": r4(od_max * 1.12),
        "stroke": bs_b,
        "fill": sf_a,
    })
    shapes.extend(flow_arrow_shapes(-z * 0.45, 0.0, z * 0.55, 0.0, min(0.014, z * 0.35), acc_b))

    if line_a == line_b:
        text = "%s DN %d/%d" % (line_b.upper(), max(dn_a, dn_b), min(dn_a, dn_b))
    else:
        lbl_a = LINE_LABELS.get(line_a, line_a.upper())
        lbl_b = LINE_LABELS.get(line_b, line_b.upper())
        text = "%s/%s %d/%d" % (lbl_b, lbl_a, dn_b, dn_a)

    top_h = max(sock_od_a if gender_a in ("socket", "any") else od_a, od_max * 1.12)
    label_y = r4(top_h / 2.0 + max(0.022, od_max * 0.28))
    label_size = r4(max(0.018, min(0.032, od_max * 0.28)))
    shapes.append({"kind": "text", "x": 0, "y": label_y, "text": text, "size": label_size, "stroke": acc_b})
    return {"symbol": "fitting", "shapes": shapes}


def coupling_layout(line: str, dn: int, z: float) -> Dict[str, Any]:
    barrel_fill, barrel_stroke, socket_fill, socket_stroke, accent = COLORS[line]
    od = dn / 1000.0
    sock_od = r4(od * 1.35)
    sock_len = r4(min(max(0.016, z * 0.55), z * 0.72))
    shapes: List[Dict[str, Any]] = [
        {"kind": "rect", "x": 0, "y": 0, "w": r4(2.0 * z), "h": r4(od), "stroke": barrel_stroke, "fill": barrel_fill},
        {"kind": "rect", "x": r4(-z + sock_len / 2.0), "y": 0, "w": sock_len, "h": sock_od, "stroke": socket_stroke, "fill": socket_fill},
        {"kind": "rect", "x": r4(z - sock_len / 2.0), "y": 0, "w": sock_len, "h": sock_od, "stroke": socket_stroke, "fill": socket_fill},
        {"kind": "line", "x": 0, "y": r4(-od / 2.0), "x2": 0, "y2": r4(od / 2.0), "stroke": accent},
    ]
    shapes.extend(flow_arrow_shapes(-z * 0.45, 0.0, z * 0.45, 0.0, min(0.014, z * 0.35), accent))
    label_y = r4(sock_od / 2.0 + max(0.022, od * 0.30))
    label_size = r4(max(0.018, min(0.032, od * 0.30)))
    shapes.append({"kind": "text", "x": 0, "y": label_y, "text": "%s Muffe DN %d" % (line.upper(), dn), "size": label_size, "stroke": accent})
    return {"symbol": "fitting", "shapes": shapes}


def plug_layout(line: str, dn: int) -> Dict[str, Any]:
    barrel_fill, barrel_stroke, socket_fill, socket_stroke, accent = COLORS[line]
    od = dn / 1000.0
    body_len = r4(max(0.025, od * 0.35))
    flange_len = r4(max(0.008, body_len * 0.25))
    flange_od = r4(od * 1.25)
    shapes: List[Dict[str, Any]] = [
        {"kind": "rect", "x": r4(body_len / 2.0), "y": 0, "w": body_len, "h": r4(od), "stroke": barrel_stroke, "fill": barrel_fill},
        {"kind": "rect", "x": r4(body_len + flange_len / 2.0), "y": 0, "w": flange_len, "h": flange_od, "stroke": socket_stroke, "fill": socket_fill},
        {"kind": "line", "x": r4(body_len * 0.25), "y": r4(-od * 0.35), "x2": r4(body_len * 0.8), "y2": r4(od * 0.35), "stroke": accent},
        {"kind": "line", "x": r4(body_len * 0.25), "y": r4(od * 0.35), "x2": r4(body_len * 0.8), "y2": r4(-od * 0.35), "stroke": accent},
        {
            "kind": "text",
            "x": r4(body_len / 2.0),
            "y": r4(flange_od / 2.0 + max(0.020, od * 0.28)),
            "text": "%s Stopfen DN %d" % (line.upper(), dn),
            "size": r4(max(0.018, min(0.030, od * 0.30))),
            "stroke": accent,
        },
    ]
    return {"symbol": "fitting", "shapes": shapes}


def complete_fitting(element: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(element)
    params = out.get("params") or {}
    ftype = params["fitting_type"]
    line = params["system_line"]
    dn = int(params["dn"])
    z = float(params.get("z_length") or 0.03)
    od = r4(dn / 1000.0)
    inst = copy.deepcopy(out.get("install") or {})
    conn = out.get("connection") or {}
    ends = conn.get("ends") or []

    if not out.get("placement"):
        out["placement"] = default_placement(line)

    if ftype == "bend":
        angle_deg = float(params["angle"])
        a = math.radians(angle_deg)
        default_ports = [
            {"id": "a", "pos": [r4(-z), 0, 0], "dir": [-1, 0, 0], "line": line, "dn": dn, "gender": "socket", "flow": "in", "angle": "right", "label": "Muffe (Einfluss)"},
            {"id": "b", "pos": [r4(z * math.cos(a)), r4(z * math.sin(a)), 0], "dir": [r6(math.cos(a)), r6(math.sin(a)), 0], "line": line, "dn": dn, "gender": "spigot", "flow": "out", "angle": "right", "label": "Spitzende (Ausfluss)"},
        ]
        group = inst.get("group") or "Bögen"
        shape = "fitting"
        layout = bend_layout(line, dn, od, angle_deg, z)

    elif ftype == "branch":
        angle_deg = float(params["angle"])
        dn_branch = int(params["dn_branch"])
        ac = math.radians(180.0 - angle_deg)
        default_ports = [
            {"id": "a", "pos": [r4(-z), 0, 0], "dir": [-1, 0, 0], "line": line, "dn": dn, "gender": "socket", "flow": "in", "angle": "right", "label": "Muffe (Einfluss)"},
            {"id": "b", "pos": [r4(z), 0, 0], "dir": [1, 0, 0], "line": line, "dn": dn, "gender": "spigot", "flow": "out", "angle": "right", "label": "Spitzende (Ausfluss)"},
            {"id": "c", "pos": [r4(z * math.cos(ac)), r4(z * math.sin(ac)), 0], "dir": [r6(math.cos(ac)), r6(math.sin(ac)), 0], "line": line, "dn": dn_branch, "gender": "socket", "flow": "in", "angle": "right", "label": "Abzweig DN %d (Einfluss)" % dn_branch},
        ]
        group = inst.get("group") or "Abzweige"
        shape = "fitting"
        layout = branch_layout(line, dn, dn_branch, angle_deg, z)

    elif ftype == "adapter":
        end_a = ends[0] if len(ends) >= 1 else {"id": "a", "line": params.get("line_to", line), "dn": params.get("dn_to", dn), "gender": "socket", "flow": "in"}
        end_b = ends[1] if len(ends) >= 2 else {"id": "b", "dn": dn, "gender": "spigot", "flow": "out"}
        line_a = end_a.get("line") or conn.get("line") or line
        line_b = end_b.get("line") or conn.get("line") or line
        dn_a = int(end_a["dn"])
        dn_b = int(end_b["dn"])
        gender_a = end_a["gender"]
        gender_b = end_b["gender"]
        flow_a = end_a.get("flow", "in")
        flow_b = end_b.get("flow", "out")
        od = r4(max(dn_a, dn_b) / 1000.0)
        default_ports = [
            {"id": end_a["id"], "pos": [r4(-z), 0, 0], "dir": [-1, 0, 0], "line": line_a, "dn": dn_a, "gender": gender_a, "flow": flow_a, "angle": "right", "label": port_label(gender_a, flow_a, dn_a)},
            {"id": end_b["id"], "pos": [r4(z), 0, 0], "dir": [1, 0, 0], "line": line_b, "dn": dn_b, "gender": gender_b, "flow": flow_b, "angle": "right", "label": port_label(gender_b, flow_b, dn_b)},
        ]
        group = inst.get("group") or "Übergänge"
        shape = "fitting"
        layout = adapter_layout(line_a, dn_a, gender_a, line_b, dn_b, z)

    elif ftype == "coupling":
        end_a = ends[0] if len(ends) >= 1 else {"id": "a", "dn": dn, "gender": "socket", "flow": "in"}
        end_b = ends[1] if len(ends) >= 2 else {"id": "b", "dn": dn, "gender": "socket", "flow": "out"}
        default_ports = [
            {"id": end_a["id"], "pos": [r4(-z), 0, 0], "dir": [-1, 0, 0], "line": end_a.get("line") or line, "dn": int(end_a["dn"]), "gender": end_a["gender"], "flow": end_a.get("flow", "in"), "angle": "right", "label": "Muffe (Einfluss)"},
            {"id": end_b["id"], "pos": [r4(z), 0, 0], "dir": [1, 0, 0], "line": end_b.get("line") or line, "dn": int(end_b["dn"]), "gender": end_b["gender"], "flow": end_b.get("flow", "out"), "angle": "right", "label": "Muffe (Ausfluss)"},
        ]
        group = inst.get("group") or "Muffen"
        shape = "fitting"
        layout = coupling_layout(line, dn, z)

    elif ftype == "plug":
        default_ports = [
            {"id": "a", "pos": [0, 0, 0], "dir": [-1, 0, 0], "line": line, "dn": dn, "gender": "spigot", "flow": "none", "angle": "right", "label": "Spitzende (Stopfen)"},
        ]
        group = inst.get("group") or "Stopfen"
        shape = "cap"
        layout = plug_layout(line, dn)

    else:
        raise ValueError(f"Unsupported fitting_type: {ftype}")

    existing_ports = inst.get("ports")
    if isinstance(existing_ports, list) and len(existing_ports) == len(default_ports):
        by_id = {p["id"]: p for p in default_ports}
        ports = []
        for ep in existing_ports:
            np = dict(ep)
            dp = by_id.get(np.get("id"), {})
            if "angle" not in np and "angle" in dp:
                np["angle"] = dp["angle"]
            if "label" not in np and "label" in dp:
                np["label"] = dp["label"]
            ports.append(np)
    else:
        ports = default_ports

    out["install"] = {
        "trade": "waste_water",
        "group": group,
        "shape": shape,
        "outer_diameter": inst.get("outer_diameter") or od,
        "ports": ports,
        "layout": layout,
    }
    return out


def special_specs() -> Dict[str, Dict[str, Any]]:
    """Deterministic placement, connection, and install specs for install-parts and terminals."""
    return {
        "biotopp-pe-aussensaeule": {
            "placement": {"hosts": ["floor"], "modes": ["on"]},
            "install": {
                "trade": "waste_water",
                "group": "Anlagen",
                "shape": "box",
                "size": [0.4, 1.695, 0.25],
                "ports": [
                    {"id": "a", "pos": [0, -0.8475, 0], "dir": [0, -1, 0], "line": "other", "dn": 50, "gender": "any", "flow": "in", "angle": "any", "label": "Anschluss unten (Gebläse/Kabel)"},
                ],
                "layout": {
                    "symbol": "box",
                    "size": [0.4, 1.695, 0.25],
                    "shapes": [
                        {"kind": "rect", "x": 0, "y": 0, "w": 0.4, "h": 1.695, "stroke": "#263238", "fill": "#455A64"},
                        {"kind": "rect", "x": 0, "y": 0.8075, "w": 0.42, "h": 0.08, "stroke": "#263238", "fill": "#37474F"},
                        {"kind": "rect", "x": 0, "y": -0.7875, "w": 0.42, "h": 0.12, "stroke": "#263238", "fill": "#263238"},
                        {"kind": "rect", "x": 0, "y": 0.1, "w": 0.3, "h": 0.9, "stroke": "#CFD8DC", "fill": "#607D8B"},
                        {"kind": "line", "x": -0.1, "y": 0.42, "x2": 0.1, "y2": 0.42, "stroke": "#CFD8DC"},
                        {"kind": "line", "x": -0.1, "y": 0.36, "x2": 0.1, "y2": 0.36, "stroke": "#CFD8DC"},
                        {"kind": "line", "x": -0.1, "y": 0.3, "x2": 0.1, "y2": 0.3, "stroke": "#CFD8DC"},
                        {"kind": "text", "x": 0, "y": -0.52, "text": "Außensäule", "size": 0.055, "stroke": "#ECEFF1"},
                    ],
                },
            },
        },
        "marley-ht-siphon-winkel-90deg-dn-50-40": {
            "placement": {"hosts": ["wall", "floor"], "modes": ["on"]},
            "install": {
                "trade": "waste_water",
                "group": "Abläufe",
                "shape": "fitting",
                "outer_diameter": 0.05,
                "ports": [
                    {"id": "a", "pos": [0, 0.04, 0], "dir": [0, 1, 0], "line": "other", "dn": 40, "gender": "socket", "flow": "in", "angle": "right", "label": "Zulauf DN 40"},
                    {"id": "b", "pos": [0.05, 0, 0], "dir": [1, 0, 0], "line": "ht", "dn": 50, "gender": "spigot", "flow": "out", "angle": "right", "label": "HT-Abgang DN 50"},
                ],
                "layout": {
                    "symbol": "fitting",
                    "shapes": [
                        {"kind": "circle", "x": 0, "y": 0, "r": 0.025, "stroke": "#455A64", "fill": "#B0B6BC"},
                        {"kind": "rect", "x": 0, "y": 0.028, "w": 0.052, "h": 0.024, "stroke": "#263238", "fill": "#546E7A"},
                        {"kind": "rect", "x": 0.025, "y": 0, "w": 0.05, "h": 0.05, "stroke": "#455A64", "fill": "#B0B6BC"},
                        {"kind": "line", "x": 0, "y": 0.028, "x2": 0, "y2": 0, "stroke": "#263238"},
                        *flow_arrow_shapes(0.0, 0.0, 0.042, 0.0, 0.011, "#263238"),
                        {"kind": "text", "x": 0.015, "y": -0.045, "text": "Siphon DN 50/40", "size": 0.018, "stroke": "#263238"},
                    ],
                },
            },
        },
        "veporit-duschablauf-fuer-dusche-90-mm-h": {
            "placement": {"hosts": ["floor"], "modes": ["in"]},
            "connection": {
                "line": "ht",
                "ends": [{"id": "a", "dn": 50, "gender": "spigot", "flow": "out"}],
            },
            "install": {
                "trade": "waste_water",
                "group": "Abläufe",
                "shape": "fitting",
                "outer_diameter": 0.09,
                "ports": [
                    {"id": "a", "pos": [0.075, 0, 0], "dir": [1, 0, 0], "line": "ht", "dn": 50, "gender": "spigot", "flow": "out", "angle": "right", "label": "HT-Abgang DN 50"},
                ],
                "layout": {
                    "symbol": "fitting",
                    "shapes": [
                        {"kind": "rect", "x": 0.055, "y": 0, "w": 0.04, "h": 0.05, "stroke": "#455A64", "fill": "#B0B6BC"},
                        {"kind": "circle", "x": 0, "y": 0, "r": 0.045, "stroke": "#455A64", "fill": "#CFD8DC"},
                        {"kind": "circle", "x": 0, "y": 0, "r": 0.03, "stroke": "#37474F", "fill": "#ECEFF1"},
                        {"kind": "line", "x": -0.02, "y": 0, "x2": 0.02, "y2": 0, "stroke": "#37474F"},
                        {"kind": "line", "x": 0, "y": -0.02, "x2": 0, "y2": 0.02, "stroke": "#37474F"},
                        {"kind": "text", "x": 0, "y": -0.068, "text": "Duschablauf DN 50", "size": 0.02, "stroke": "#263238"},
                    ],
                },
            },
        },
        "koero-wand-wc-anschlussgarnitur-90-mm-x-220-mm-4-teilig": {
            "placement": {"hosts": ["wall"], "modes": ["in", "on"]},
            "connection": {
                "line": "ht",
                "ends": [
                    {"id": "a", "line": "other", "dn": 90, "gender": "socket", "flow": "in"},
                    {"id": "b", "dn": 90, "gender": "spigot", "flow": "out"},
                ],
            },
            "install": {
                "trade": "waste_water",
                "group": "Abläufe",
                "shape": "fitting",
                "outer_diameter": 0.09,
                "ports": [
                    {"id": "a", "pos": [-0.11, 0, 0], "dir": [-1, 0, 0], "line": "other", "dn": 90, "gender": "socket", "flow": "in", "angle": "right", "label": "WC-Stutzen DN 90"},
                    {"id": "b", "pos": [0.11, 0, 0], "dir": [1, 0, 0], "line": "ht", "dn": 90, "gender": "spigot", "flow": "out", "angle": "right", "label": "HT-Abgang DN 90"},
                ],
                "layout": {
                    "symbol": "fitting",
                    "shapes": [
                        {"kind": "rect", "x": 0, "y": 0, "w": 0.22, "h": 0.09, "stroke": "#455A64", "fill": "#ECEFF1"},
                        {"kind": "rect", "x": -0.09, "y": 0, "w": 0.04, "h": 0.115, "stroke": "#263238", "fill": "#546E7A"},
                        {"kind": "rect", "x": 0.09, "y": 0, "w": 0.04, "h": 0.09, "stroke": "#455A64", "fill": "#B0B6BC"},
                        *flow_arrow_shapes(-0.045, 0.0, 0.045, 0.0, 0.018, "#263238"),
                        {"kind": "text", "x": 0, "y": 0.085, "text": "WC-Anschluss DN 90", "size": 0.025, "stroke": "#263238"},
                    ],
                },
            },
        },
        "dichtungssortiment-fuer-geruchverschluss": {
            "placement": {"hosts": ["wall", "floor"], "modes": ["on"]},
            "install": {
                "trade": "waste_water",
                "group": "Dichtungen",
                "shape": "insert",
                "outer_diameter": 0.039,
                "size": [0.039, 0.039, 0.01],
                "ports": [
                    {"id": "a", "pos": [0, 0, 0], "dir": [0, 0, -1], "line": "other", "dn": 40, "gender": "any", "flow": "none", "angle": "any", "label": "Dichtring Ø 30-39 mm"},
                ],
                "layout": {
                    "symbol": "other",
                    "size": [0.039, 0.039, 0.01],
                    "shapes": [
                        {"kind": "circle", "x": 0, "y": 0, "r": 0.0195, "stroke": "#263238", "fill": "#455A64"},
                        {"kind": "circle", "x": 0, "y": 0, "r": 0.015, "stroke": "#263238", "fill": "#ECEFF1"},
                        {"kind": "text", "x": 0, "y": -0.035, "text": "Dichtset DN 40", "size": 0.018, "stroke": "#263238"},
                    ],
                },
            },
        },
        "biotopp-ok-4-ew": {
            "placement": {"hosts": ["floor"], "modes": ["in"]},
            "connection": {
                "line": "kg",
                "ends": [
                    {"id": "a", "dn": 110, "gender": "socket", "flow": "in"},
                    {"id": "b", "dn": 110, "gender": "spigot", "flow": "out"},
                ],
            },
            "install": {
                "trade": "waste_water",
                "group": "Anlagen",
                "shape": "box",
                "size": [1.6, 1.5, 1.6],
                "ports": [
                    {"id": "a", "pos": [-0.8, 0.25, 0], "dir": [-1, 0, 0], "line": "kg", "dn": 110, "gender": "socket", "flow": "in", "angle": "right", "label": "Zulauf KG DN 110"},
                    {"id": "b", "pos": [0.8, 0.15, 0], "dir": [1, 0, 0], "line": "kg", "dn": 110, "gender": "spigot", "flow": "out", "angle": "right", "label": "Ablauf KG DN 110"},
                ],
                "layout": {
                    "symbol": "other",
                    "size": [1.6, 1.5, 1.6],
                    "shapes": [
                        {"kind": "rect", "x": 0, "y": 0, "w": 1.5, "h": 1.4, "stroke": "#2D4F38", "fill": "#4E7A5B"},
                        {"kind": "rect", "x": 0, "y": 0.72, "w": 0.6, "h": 0.12, "stroke": "#263238", "fill": "#37474F"},
                        {"kind": "line", "x": 0, "y": -0.65, "x2": 0, "y2": 0.55, "stroke": "#2D4F38"},
                        {"kind": "circle", "x": -0.35, "y": -0.15, "r": 0.22, "stroke": "#ECEFF1", "fill": "#6A9B78"},
                        {"kind": "circle", "x": 0.35, "y": -0.15, "r": 0.22, "stroke": "#ECEFF1", "fill": "#6A9B78"},
                        {"kind": "rect", "x": -0.76, "y": 0.25, "w": 0.08, "h": 0.1485, "stroke": "#5D290C", "fill": "#C0602A"},
                        {"kind": "rect", "x": 0.76, "y": 0.15, "w": 0.08, "h": 0.11, "stroke": "#7A3814", "fill": "#D97A43"},
                        {"kind": "text", "x": 0, "y": -0.52, "text": "BioTopp OK 4 EW", "size": 0.1, "stroke": "#ECEFF1"},
                    ],
                },
            },
        },
        "biotopp-vererdung-4-6-ew": {
            "placement": {"hosts": ["floor"], "modes": ["in"]},
            "connection": {
                "line": "kg",
                "ends": [
                    {"id": "a", "dn": 110, "gender": "socket", "flow": "in"},
                    {"id": "b", "dn": 110, "gender": "spigot", "flow": "out"},
                ],
            },
            "install": {
                "trade": "waste_water",
                "group": "Anlagen",
                "shape": "box",
                "size": [2.0, 1.0, 2.0],
                "ports": [
                    {"id": "a", "pos": [-1.0, 0.15, 0], "dir": [-1, 0, 0], "line": "kg", "dn": 110, "gender": "socket", "flow": "in", "angle": "right", "label": "Zulauf KG DN 110"},
                    {"id": "b", "pos": [1.0, -0.2, 0], "dir": [1, 0, 0], "line": "kg", "dn": 110, "gender": "spigot", "flow": "out", "angle": "right", "label": "Drainage KG DN 110"},
                ],
                "layout": {
                    "symbol": "other",
                    "size": [2.0, 1.0, 2.0],
                    "shapes": [
                        {"kind": "rect", "x": 0, "y": 0, "w": 1.9, "h": 0.96, "stroke": "#2D4F38", "fill": "#5D7A52"},
                        {"kind": "rect", "x": 0, "y": 0.12, "w": 1.74, "h": 0.45, "stroke": "#2D4F38", "fill": "#7A9B68"},
                        {"kind": "line", "x": -0.15, "y": -0.45, "x2": -0.15, "y2": 0.45, "stroke": "#2D4F38"},
                        {"kind": "circle", "x": 0.65, "y": -0.2, "r": 0.12, "stroke": "#263238", "fill": "#CFD8DC"},
                        {"kind": "rect", "x": -0.96, "y": 0.15, "w": 0.08, "h": 0.1485, "stroke": "#5D290C", "fill": "#C0602A"},
                        {"kind": "rect", "x": 0.96, "y": -0.2, "w": 0.08, "h": 0.11, "stroke": "#7A3814", "fill": "#D97A43"},
                        {"kind": "text", "x": 0, "y": -0.32, "text": "Vererdung 4-6 EW", "size": 0.1, "stroke": "#ECEFF1"},
                    ],
                },
            },
        },
        "sewage-transfer": {
            "placement": {"hosts": ["floor"], "modes": ["in"]},
            "connection": {
                "line": "kg",
                "ends": [{"id": "a", "dn": 110, "gender": "socket", "flow": "in"}],
            },
            "install": {
                "trade": "waste_water",
                "group": "Übergabe",
                "shape": "fitting",
                "outer_diameter": 0.11,
                "ports": [
                    {"id": "a", "pos": [-0.08, 0, 0], "dir": [-1, 0, 0], "line": "kg", "dn": 110, "gender": "socket", "flow": "in", "angle": "right", "label": "Übergabe KG DN 110"},
                ],
                "layout": {
                    "symbol": "other",
                    "shapes": [
                        {"kind": "circle", "x": 0.04, "y": 0, "r": 0.1, "stroke": "#5D290C", "fill": "#ECEFF1"},
                        {"kind": "rect", "x": -0.045, "y": 0, "w": 0.07, "h": 0.1485, "stroke": "#5D290C", "fill": "#C0602A"},
                        *flow_arrow_shapes(-0.06, 0.0, 0.09, 0.0, 0.035, "#4A1F08"),
                        {"kind": "text", "x": 0.02, "y": -0.145, "text": "Übergabe KG DN 110", "size": 0.035, "stroke": "#4A1F08"},
                    ],
                },
            },
        },
        "sanitary-wc": {
            "placement": {"hosts": ["wall", "floor"], "modes": ["on"]},
            "connection": {
                "line": "ht",
                "ends": [{"id": "a", "dn": 90, "gender": "spigot", "flow": "out"}],
            },
            "install": {
                "trade": "waste_water",
                "group": "Endgeräte",
                "shape": "insert",
                "outer_diameter": 0.09,
                "size": [0.36, 0.4, 0.54],
                "ports": [
                    {"id": "a", "pos": [0, -0.09, 0], "dir": [0, -1, 0], "line": "ht", "dn": 90, "gender": "spigot", "flow": "out", "angle": "right", "label": "Abgang DN 90"},
                ],
                "layout": {
                    "symbol": "other",
                    "size": [0.36, 0.4, 0.54],
                    "shapes": [
                        {"kind": "circle", "x": 0, "y": 0.03, "r": 0.17, "stroke": "#455A64", "fill": "#ECEFF1"},
                        {"kind": "circle", "x": 0, "y": 0.03, "r": 0.11, "stroke": "#455A64", "fill": "#CFD8DC"},
                        {"kind": "rect", "x": 0, "y": -0.07, "w": 0.09, "h": 0.04, "stroke": "#455A64", "fill": "#B0B6BC"},
                        {"kind": "text", "x": 0, "y": 0.03, "text": "WC DN 90", "size": 0.045, "stroke": "#263238"},
                    ],
                },
            },
        },
        "sanitary-shower-drain": {
            "placement": {"hosts": ["floor"], "modes": ["in"]},
            "connection": {
                "line": "ht",
                "ends": [{"id": "a", "dn": 50, "gender": "spigot", "flow": "out"}],
            },
            "install": {
                "trade": "waste_water",
                "group": "Endgeräte",
                "shape": "fitting",
                "outer_diameter": 0.05,
                "ports": [
                    {"id": "a", "pos": [0.06, 0, 0], "dir": [1, 0, 0], "line": "ht", "dn": 50, "gender": "spigot", "flow": "out", "angle": "right", "label": "Abgang DN 50"},
                ],
                "layout": {
                    "symbol": "other",
                    "shapes": [
                        {"kind": "rect", "x": 0.045, "y": 0, "w": 0.03, "h": 0.05, "stroke": "#455A64", "fill": "#B0B6BC"},
                        {"kind": "rect", "x": 0, "y": 0, "w": 0.12, "h": 0.12, "stroke": "#455A64", "fill": "#ECEFF1"},
                        {"kind": "circle", "x": 0, "y": 0, "r": 0.04, "stroke": "#37474F", "fill": "#CFD8DC"},
                        {"kind": "line", "x": -0.028, "y": 0, "x2": 0.028, "y2": 0, "stroke": "#37474F"},
                        {"kind": "line", "x": 0, "y": -0.028, "x2": 0, "y2": 0.028, "stroke": "#37474F"},
                        {"kind": "text", "x": 0, "y": -0.09, "text": "Dusche DN 50", "size": 0.028, "stroke": "#263238"},
                    ],
                },
            },
        },
        "sanitary-washbasin": {
            "placement": {"hosts": ["wall"], "modes": ["on"]},
            "connection": {
                "line": "ht",
                "ends": [{"id": "a", "dn": 50, "gender": "spigot", "flow": "out"}],
            },
            "install": {
                "trade": "waste_water",
                "group": "Endgeräte",
                "shape": "insert",
                "outer_diameter": 0.05,
                "size": [0.55, 0.25, 0.45],
                "ports": [
                    {"id": "a", "pos": [0, -0.1, 0], "dir": [0, -1, 0], "line": "ht", "dn": 50, "gender": "spigot", "flow": "out", "angle": "right", "label": "Siphon DN 50"},
                ],
                "layout": {
                    "symbol": "other",
                    "size": [0.55, 0.25, 0.45],
                    "shapes": [
                        {"kind": "rect", "x": 0, "y": 0.03, "w": 0.55, "h": 0.2, "stroke": "#455A64", "fill": "#ECEFF1"},
                        {"kind": "rect", "x": 0, "y": 0.04, "w": 0.45, "h": 0.12, "stroke": "#455A64", "fill": "#CFD8DC"},
                        {"kind": "circle", "x": 0, "y": 0.02, "r": 0.025, "stroke": "#37474F", "fill": "#9AA0A6"},
                        {"kind": "rect", "x": 0, "y": -0.08, "w": 0.05, "h": 0.04, "stroke": "#455A64", "fill": "#B0B6BC"},
                        {"kind": "text", "x": 0, "y": 0.165, "text": "Waschbecken DN 50", "size": 0.04, "stroke": "#263238"},
                    ],
                },
            },
        },
        "sanitary-sink": {
            "placement": {"hosts": ["wall"], "modes": ["on"]},
            "connection": {
                "line": "ht",
                "ends": [{"id": "a", "dn": 50, "gender": "spigot", "flow": "out"}],
            },
            "install": {
                "trade": "waste_water",
                "group": "Endgeräte",
                "shape": "insert",
                "outer_diameter": 0.05,
                "size": [0.6, 0.25, 0.5],
                "ports": [
                    {"id": "a", "pos": [0, -0.1, 0], "dir": [0, -1, 0], "line": "ht", "dn": 50, "gender": "spigot", "flow": "out", "angle": "right", "label": "Siphon DN 50"},
                ],
                "layout": {
                    "symbol": "other",
                    "size": [0.6, 0.25, 0.5],
                    "shapes": [
                        {"kind": "rect", "x": 0, "y": 0.03, "w": 0.6, "h": 0.22, "stroke": "#455A64", "fill": "#ECEFF1"},
                        {"kind": "rect", "x": -0.08, "y": 0.03, "w": 0.34, "h": 0.15, "stroke": "#455A64", "fill": "#CFD8DC"},
                        {"kind": "circle", "x": -0.08, "y": 0.02, "r": 0.025, "stroke": "#37474F", "fill": "#9AA0A6"},
                        {"kind": "rect", "x": 0, "y": -0.08, "w": 0.05, "h": 0.04, "stroke": "#455A64", "fill": "#B0B6BC"},
                        {"kind": "text", "x": 0, "y": 0.175, "text": "Spüle DN 50", "size": 0.04, "stroke": "#263238"},
                    ],
                },
            },
        },
        "waste-stub": {
            "placement": {"hosts": ["wall", "floor"], "modes": ["in", "on"]},
            "connection": {
                "line": "ht",
                "ends": [{"id": "a", "dn": 50, "gender": "socket", "flow": "in"}],
            },
            "install": {
                "trade": "waste_water",
                "group": "Endgeräte",
                "shape": "cap",
                "outer_diameter": 0.05,
                "ports": [
                    {"id": "a", "pos": [-0.03, 0, 0], "dir": [-1, 0, 0], "line": "ht", "dn": 50, "gender": "socket", "flow": "in", "angle": "right", "label": "Anschluss DN 50"},
                ],
                "layout": {
                    "symbol": "other",
                    "shapes": [
                        {"kind": "rect", "x": -0.01, "y": 0, "w": 0.04, "h": 0.0675, "stroke": "#37474F", "fill": "#9AA0A6"},
                        {"kind": "rect", "x": 0.015, "y": 0, "w": 0.012, "h": 0.072, "stroke": "#263238", "fill": "#455A64"},
                        {"kind": "line", "x": -0.02, "y": -0.02, "x2": 0.005, "y2": 0.02, "stroke": "#263238"},
                        {"kind": "line", "x": -0.02, "y": 0.02, "x2": 0.005, "y2": -0.02, "stroke": "#263238"},
                        {"kind": "text", "x": 0, "y": 0.062, "text": "Anschluss DN 50", "size": 0.024, "stroke": "#263238"},
                    ],
                },
            },
        },
    }


def complete_special(element: Dict[str, Any], specs: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    cid = element["id"]
    if cid not in specs:
        raise ValueError(f"Missing special component spec for: {cid}")
    spec = specs[cid]
    out = copy.deepcopy(element)
    if not out.get("placement") and "placement" in spec:
        out["placement"] = copy.deepcopy(spec["placement"])
    if not out.get("connection") and "connection" in spec:
        out["connection"] = copy.deepcopy(spec["connection"])
    out["install"] = copy.deepcopy(spec["install"])
    return out


def updated_component(element: Dict[str, Any], specs: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not is_abwasser(element):
        return None
    if is_already_complete(element):
        return None
    cls = element.get("class")
    if cls == "tga-class:pipe":
        return complete_pipe(element)
    if cls == "tga-class:pipe-fitting":
        return complete_fitting(element)
    if cls in ("tga-class:install-part", "tga-class:terminal"):
        return complete_special(element, specs)
    raise ValueError(f"Unexpected Abwasser class {cls} for {element.get('id')}")


def main(write: bool) -> int:
    specs = special_specs()
    total_matched = 0
    total_changed = 0
    for home in HOMES:
        comp_dir = ROOT / "homes" / home / "catalog" / "tga-components"
        if not comp_dir.is_dir():
            continue
        matched = 0
        changed = 0
        for path in sorted(comp_dir.glob("*.json")):
            with path.open(encoding="utf-8") as handle:
                element = json.load(handle)
            updated = updated_component(element, specs)
            if updated is None:
                continue
            matched += 1
            if updated == element:
                continue
            changed += 1
            print(f"{'write' if write else 'would write'} homes/{home}/catalog/tga-components/{path.name}")
            if write:
                with path.open("w", encoding="utf-8", newline="\n") as handle:
                    handle.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
        print(f"[{home}] {matched} incomplete Abwasser matched, {changed} changed")
        total_matched += matched
        total_changed += changed
    print(f"TOTAL: {total_matched} matched, {total_changed} changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main("--write" in sys.argv))
