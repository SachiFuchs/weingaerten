"""Populate install (drawing, ports, flow), placement and cut on Marley HT, Marley Kanalgrund and KG pipe components.

    python scripts/build_ht_kg_pipes.py          # dry run: lists matching pipes
    python scripts/build_ht_kg_pipes.py --write  # writes catalog/tga-components/*.json
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMPONENTS = os.path.join(ROOT, "catalog", "tga-components")
TARGET_PREFIXES = ("Marley HT-Rohr", "Marley Kanalgrund", "KG Rohr")
COLORS = {
    "ht": ("#B0B6BC", "#455A64", "#9AA0A6", "#37474F", "#263238"),
    "kg": ("#D97A43", "#7A3814", "#C0602A", "#5D290C", "#4A1F08"),
}


def is_target(element):
    """Return True for concrete HT/KG pipe components matching the requested names."""
    return (
        element.get("class") == "tga-class:pipe"
        and (element.get("name") or "").startswith(TARGET_PREFIXES)
    )


def build_install(line, dn, od, length):
    """Build the install block with DN-scaled pipe shape, upstream socket thickening, flow arrow and ports."""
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
        "trade": "waste_water",
        "group": "Rohre",
        "shape": "pipe",
        "outer_diameter": od,
        "stretch": {
            "max_length": length,
            "default_length": length,
        },
        "ports": [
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
        ],
        "layout": {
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
        },
    }


def updated_component(element):
    """Return updated copy of a target HT/KG pipe element."""
    params = element.get("params") or {}
    dn = int(params["nominal_size_dn"])
    od = round(float(params["outer_diameter"]), 4)
    line = params["system_line"]
    length = round(float(element["stock"]["lengths"][0]), 4)
    out = dict(element)
    out["placement"] = {
        "hosts": ["wall", "floor"],
        "modes": ["in", "on"],
    }
    out["cut"] = {
        "max_length": length,
        "default_length": length,
    }
    out["connection"] = {
        "line": line,
        "ends": [
            {"id": "a", "dn": dn, "gender": "socket", "flow": "in"},
            {"id": "b", "dn": dn, "gender": "spigot", "flow": "out"},
        ],
    }
    out["install"] = build_install(line, dn, od, length)
    return out


def main(write):
    changed = 0
    matched = 0
    for name in sorted(os.listdir(COMPONENTS)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(COMPONENTS, name)
        with open(path, encoding="utf-8") as handle:
            element = json.load(handle)
        if not is_target(element):
            continue
        matched += 1
        updated = updated_component(element)
        if updated == element:
            continue
        changed += 1
        print(("write " if write else "would write ") + name)
        if write:
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
    print("%d matched, %d changed" % (matched, changed))


if __name__ == "__main__":
    main("--write" in sys.argv)
