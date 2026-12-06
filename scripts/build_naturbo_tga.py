"""Generate naturbo Klima-Dämmplatten (D, E, F, G, I, K, L), press fittings, and Alu-Verbund pipes (idempotent).

Data sources:
- Datasheet: document:2026-02-20-naturbo-datenblatt-klima-daemmplatte (70 mm, Stand 20.02.2026)
- Laying sketch: document:2026-05-08-naturbo-s03806-verlegeskizze-wandheizung-dg (Stand 08.05.2026_B_)
- Invoice: document:2026-06-16-naturbo-13202600675-lehmplatten-wandhzg

Geometry convention:
- Local frame: origin at panel centre; x right, y up, w out of wall (towards room).
- Panel thickness: 0.070 m (60 mm Holzweichfaser + 10 mm Lehmputz; pipe sits in the front clay layer at w = 0.060 m).
- Ports: always 0.050 m (5 cm) from the panel corner and recessed by RECESS = 0.018 m inside the Pressfenster.
- Straight press coupling 11,6 / 11,6: z_length = 0.020 m (ports at -0.020 and +0.020 -> 40 mm port-to-port).
  When two adjacent panels connect via a straight coupling, the board gap is 40 - 2*18 = 4 mm (<= 5 mm Klebelehm).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "homes" / "original" / "catalog"
TGA_DIR = CATALOG / "tga-components"

DOC_INVOICE = "document:2026-06-16-naturbo-13202600675-lehmplatten-wandhzg"
DOC_DATASHEET = "document:2026-02-20-naturbo-datenblatt-klima-daemmplatte"
DOC_PLAN = "document:2026-05-08-naturbo-s03806-verlegeskizze-wandheizung-dg"

THICKNESS = 0.070
PIPE_W = 0.060
CORNER_OFFSET = 0.050
RECESS = 0.018
Z_COUPLING = 0.020
Z_ELBOW = 0.022


def r4(v: float) -> float:
    return round(float(v), 4)


# type -> dict of datasheet + Verlegeskizze specs
# variant:
#   "corner_right": port a = right edge near top (+x), port b = bottom edge near right (-y)
#   "corner_left":  port a = left edge near top (-x),  port b = bottom edge near left (-y)
#   "through_left": port a = top edge near left (+y),  port b = bottom edge near left (-y)
PANELS = {
    "d": {"art": "1002-73", "w": 0.625, "h": 1.050, "area": 0.65, "weight": 19.9, "pipe_len": 5.8, "water": 0.34,
          "runs": 10, "variant": "corner_right", "port_corner": "bottom_right", "port_exits": "side_bottom",
          "price": 78.62, "pos": 3},
    "e": {"art": "1002-74", "w": 0.625, "h": 1.050, "area": 0.65, "weight": 19.9, "pipe_len": 5.8, "water": 0.34,
          "runs": 10, "variant": "corner_left", "port_corner": "bottom_left", "port_exits": "side_bottom",
          "price": 78.62, "pos": 4},
    "f": {"art": "1002-75", "w": 0.625, "h": 1.050, "area": 0.65, "weight": 19.9, "pipe_len": 5.8, "water": 0.34,
          "runs": 10, "variant": "through_left", "port_corner": "left", "port_exits": "top_bottom",
          "price": 78.62, "pos": 5},
    "g": {"art": "1002-76", "w": 1.250, "h": 0.625, "area": 0.78, "weight": 23.9, "pipe_len": 7.0, "water": 0.41,
          "runs": 6, "variant": "corner_right", "port_corner": "right", "port_exits": "side_bottom",
          "price": 93.59, "pos": 6},
    "i": {"art": "1002-78", "w": 1.250, "h": 0.625, "area": 0.78, "weight": 23.9, "pipe_len": 7.0, "water": 0.41,
          "runs": 6, "variant": "through_left", "port_corner": "left", "port_exits": "top_bottom",
          "price": 93.59, "pos": 7},
    "k": {"art": "1002-80", "w": 1.250, "h": 0.425, "area": 0.53, "weight": 16.2, "pipe_len": 4.8, "water": 0.28,
          "runs": 4, "variant": "corner_left", "port_corner": "left", "port_exits": "side_bottom",
          "price": 63.64, "pos": 8},
    "l": {"art": "1002-81", "w": 1.250, "h": 0.425, "area": 0.53, "weight": 16.2, "pipe_len": 4.8, "water": 0.28,
          "runs": 4, "variant": "through_left", "port_corner": "left", "port_exits": "top_bottom",
          "price": 63.64, "pos": 9},
}


def panel_ports_and_meander(spec: dict):
    """Build the two ports (a, b), Pressfenster rects, and smooth meander control points."""
    w, h, runs, variant = spec["w"], spec["h"], spec["runs"], spec["variant"]
    hw, hh = w / 2.0, h / 2.0
    x_left = -hw + CORNER_OFFSET
    x_right = hw - CORNER_OFFSET
    y_top = hh - CORNER_OFFSET
    y_bot = -hh + CORNER_OFFSET
    ys = [y_top - k * (y_top - y_bot) / (runs - 1) for k in range(runs)]
    step = (y_top - y_bot) / (runs - 1)
    bend_r = min(0.035, step * 0.35)

    if variant == "corner_right":
        port_a = {"id": "a", "pos": [r4(hw - RECESS), r4(y_top), PIPE_W], "dir": [1, 0, 0],
                  "line": "alu_composite", "dn": 11.6, "gender": "spigot", "angle": "right", "label": "Anschluss oben rechts"}
        port_b = {"id": "b", "pos": [r4(x_right), r4(-hh + RECESS), PIPE_W], "dir": [0, -1, 0],
                  "line": "alu_composite", "dn": 11.6, "gender": "spigot", "angle": "right", "label": "Anschluss unten rechts"}
        pockets = [
            {"kind": "rect", "x": r4(hw - 0.025), "y": r4(y_top), "w": 0.05, "h": 0.06, "stroke": "#8D6E63", "fill": "#EFEBE9"},
            {"kind": "rect", "x": r4(x_right), "y": r4(-hh + 0.025), "w": 0.06, "h": 0.05, "stroke": "#8D6E63", "fill": "#EFEBE9"},
        ]
        # Start at top-right, go left on even runs, right on odd runs, end at bottom-right going down
        pts = [[r4(x_right), r4(ys[0])]]
        for k in range(runs):
            y = ys[k]
            if k % 2 == 0:  # right -> left
                if k > 0:
                    pts.append([r4(x_right - bend_r), r4(y)])
                pts.append([r4(x_left + bend_r), r4(y)])
                if k < runs - 1:
                    pts.append([r4(x_left), r4((ys[k] + ys[k + 1]) / 2.0)])
            else:  # left -> right
                pts.append([r4(x_left + bend_r), r4(y)])
                if k < runs - 1:
                    pts.append([r4(x_right - bend_r), r4(y)])
                    pts.append([r4(x_right), r4((ys[k] + ys[k + 1]) / 2.0)])
                else:
                    pts.append([r4(x_right), r4(y)])
    else:
        # Both corner_left and through_left have ports on the left side
        if variant == "corner_left":
            port_a = {"id": "a", "pos": [r4(-hw + RECESS), r4(y_top), PIPE_W], "dir": [-1, 0, 0],
                      "line": "alu_composite", "dn": 11.6, "gender": "spigot", "angle": "right", "label": "Anschluss oben links"}
            pocket_a = {"kind": "rect", "x": r4(-hw + 0.025), "y": r4(y_top), "w": 0.05, "h": 0.06, "stroke": "#8D6E63", "fill": "#EFEBE9"}
        else:  # through_left
            port_a = {"id": "a", "pos": [r4(x_left), r4(hh - RECESS), PIPE_W], "dir": [0, 1, 0],
                      "line": "alu_composite", "dn": 11.6, "gender": "spigot", "angle": "right", "label": "Anschluss oben links"}
            pocket_a = {"kind": "rect", "x": r4(x_left), "y": r4(hh - 0.025), "w": 0.06, "h": 0.05, "stroke": "#8D6E63", "fill": "#EFEBE9"}
        port_b = {"id": "b", "pos": [r4(x_left), r4(-hh + RECESS), PIPE_W], "dir": [0, -1, 0],
                  "line": "alu_composite", "dn": 11.6, "gender": "spigot", "angle": "right", "label": "Anschluss unten links"}
        pockets = [
            pocket_a,
            {"kind": "rect", "x": r4(x_left), "y": r4(-hh + 0.025), "w": 0.06, "h": 0.05, "stroke": "#8D6E63", "fill": "#EFEBE9"},
        ]
        # Start at top-left, go right on even runs, left on odd runs, end at bottom-left going down
        pts = [[r4(x_left), r4(ys[0])]]
        for k in range(runs):
            y = ys[k]
            if k % 2 == 0:  # left -> right
                if k > 0:
                    pts.append([r4(x_left + bend_r), r4(y)])
                pts.append([r4(x_right - bend_r), r4(y)])
                if k < runs - 1:
                    pts.append([r4(x_right), r4((ys[k] + ys[k + 1]) / 2.0)])
            else:  # right -> left
                pts.append([r4(x_right - bend_r), r4(y)])
                if k < runs - 1:
                    pts.append([r4(x_left + bend_r), r4(y)])
                    pts.append([r4(x_left), r4((ys[k] + ys[k + 1]) / 2.0)])
                else:
                    pts.append([r4(x_left), r4(y)])

    ends = [[port_a["pos"][0], port_a["pos"][1]], [port_b["pos"][0], port_b["pos"][1]]]
    cable = {"kind": "cable", "from": "a", "to": "b", "points": pts, "ends": ends, "width": 0.0116, "stroke": "#D84315"}
    return [port_a, port_b], pockets, cable


def build_panel(key: str, spec: dict) -> dict:
    w, h = spec["w"], spec["h"]
    ports, pockets, cable = panel_ports_and_meander(spec)
    spacing = round((h - 2 * CORNER_OFFSET) / (spec["runs"] - 1), 4)
    shapes = [
        {"kind": "rect", "x": 0, "y": 0, "w": w, "h": h, "stroke": "#6D4C41", "fill": "#C9B48A"},
        *pockets,
        cable,
        {"kind": "text", "x": 0, "y": 0, "text": key.upper(), "size": 0.14, "stroke": "#2E7D32"},
    ]
    return {
        "id": f"naturbo-klima-platte-{key}",
        "name": f"Naturbo Klima-Dämmplatte Typ {key.upper()}",
        "description": (
            f"Dampfdiffusionsoffene Innendämmplatte (70 mm, ehem. naturbo therm 70) mit integriertem "
            f"11,6-mm-Mehrschichtverbundrohr ({spec['runs']} Lagen, {spec['pipe_len']} m Rohr). "
            f"Aufbau: 60 mm Holzweichfaserplatte (DIN EN 13171) + 10 mm Lehmputz mit Glasgewebe."
        ),
        "class": "tga-class:wall-heating-panel",
        "din276": "420",
        "system_type": "Wandheizung",
        "materials": {
            "board": "material:holzfaserplatte-naturbo",
            "plaster": "material:lehmputz-naturbo",
        },
        "params": {
            "panel_type": key.upper(),
            "width": w,
            "height": h,
            "thickness": THICKNESS,
            "pipe_direction": "horizontal",
            "pipe_spacing": spacing,
            "pipe_length": spec["pipe_len"],
            "port_corner": spec["port_corner"],
            "pipe_runs": spec["runs"],
            "port_exits": spec["port_exits"],
        },
        "properties": {
            "area": {"value": spec["area"], "unit": "m²", "source": DOC_DATASHEET,
                     "raw": f"Typ {key.upper()}: Fläche {spec['area']} m²"},
            "weight": {"value": spec["weight"], "unit": "kg", "source": DOC_DATASHEET,
                       "raw": f"Typ {key.upper()}: Gewicht {spec['weight']} kg"},
            "pipe_length": {"value": spec["pipe_len"], "unit": "m", "source": DOC_DATASHEET,
                            "raw": f"Typ {key.upper()}: Rohrlänge {spec['pipe_len']} m"},
            "water_volume": {"value": spec["water"], "unit": "l", "source": DOC_DATASHEET,
                             "raw": f"Typ {key.upper()}: Wasservolumen {spec['water']} l"},
            "thickness": {"value": THICKNESS, "unit": "m", "source": DOC_DATASHEET,
                          "raw": "60 mm Holzweichfaser + 10 mm Lehmputz = 70 mm"},
            "density": {"value": 438, "unit": "kg/m³", "source": DOC_DATASHEET,
                        "raw": "Dichte: 438 kg/m³ (Durchschnitt)"},
            "weight_per_area": {"value": 30.6, "unit": "kg/m²", "source": DOC_DATASHEET,
                                "raw": "Gewicht pro m²: 30,6 kg/m²"},
            "vapour_resistance": {"value": 7, "unit": None, "source": DOC_DATASHEET,
                                  "raw": "Wasserdampfdiffusionswiderstand: µ ges < 7"},
            "pipe_spacing": {"value": 0.09, "unit": "m", "source": DOC_DATASHEET,
                             "raw": "lichter Rohrabstand 90 mm"},
        },
        "note": (
            f"Maße/Kennwerte aus Datenblatt Klima-Dämmplatte (20.02.2026), Rohrführung & Anschlüsse aus "
            f"Verlegeskizze DG (08.05.2026_B_); Anschlüsse 5 cm vom Eck, 1,8 cm im Pressfenster eingerückt "
            f"(4 mm Klebelehm-Fuge mit 11,6-mm-Presskupplung); Rechnung 13202600675 Pos. {spec['pos']}"
        ),
        "product": {
            "manufacturer": "company:naturbo",
            "model": f"Klima-Dämmplatte Typ {key.upper()} ({int(w*1000)}×{int(h*1000)}×70 mm)",
            "article_no": spec["art"],
            "offers": [
                {
                    "supplier": "company:naturbo",
                    "price": spec["price"],
                    "currency": "EUR",
                    "price_basis": "net",
                    "date": "2026-06-16",
                    "source": f"Rechnung 13202600675, Pos. {spec['pos']}, je Platte",
                    "document": DOC_INVOICE,
                }
            ],
        },
        "placement": {"hosts": ["wall"], "modes": ["on"]},
        "connection": {
            "line": "alu_composite",
            "ends": [
                {"id": "a", "dn": 11.6, "gender": "spigot"},
                {"id": "b", "dn": 11.6, "gender": "spigot"},
            ],
        },
        "install": {
            "trade": "heating",
            "group": "Klimaplatten",
            "shape": "panel",
            "size": [w, h, THICKNESS],
            "ports": ports,
            "layout": {
                "symbol": "other",
                "shapes": shapes,
            },
        },
    }


def template_press_straight(dn_a: float, dn_b: float, z: float, label: str) -> dict:
    """Reusable drawing template for a straight brass/stainless press coupling (Simplytherm 12x12 style)."""
    h_a = round((dn_a + 4.4) / 1000.0, 4)
    h_b = round((dn_b + 4.4) / 1000.0, 4)
    h_mid = max(h_a, h_b) + 0.002
    sleeve_w = round(z * 0.85, 4)
    shapes = [
        # Brass centre body
        {"kind": "rect", "x": 0, "y": 0, "w": r4(z * 0.5), "h": r4(h_mid), "stroke": "#795548", "fill": "#C8A14B"},
        # Left stainless press sleeve (dn_a)
        {"kind": "rect", "x": r4(-z * 0.65), "y": 0, "w": sleeve_w, "h": h_a, "stroke": "#455A64", "fill": "#CFD8DC"},
        # Right stainless press sleeve (dn_b)
        {"kind": "rect", "x": r4(z * 0.65), "y": 0, "w": sleeve_w, "h": h_b, "stroke": "#455A64", "fill": "#CFD8DC"},
        # Guide rings
        {"kind": "rect", "x": r4(-z * 0.25), "y": 0, "w": 0.003, "h": r4(h_a + 0.002), "stroke": "#263238", "fill": "#ECEFF1"},
        {"kind": "rect", "x": r4(z * 0.25), "y": 0, "w": 0.003, "h": r4(h_b + 0.002), "stroke": "#263238", "fill": "#ECEFF1"},
        # Sight windows
        {"kind": "circle", "x": r4(-z * 0.4), "y": 0, "r": 0.0022, "stroke": "#263238", "fill": "#FFFFFF"},
        {"kind": "circle", "x": r4(z * 0.4), "y": 0, "r": 0.0022, "stroke": "#263238", "fill": "#FFFFFF"},
        # Label
        {"kind": "text", "x": 0, "y": r4(h_mid / 2 + 0.009), "text": label, "size": 0.008, "stroke": "#263238"},
    ]
    return {
        "trade": "heating",
        "group": "Presskupplungen",
        "shape": "fitting",
        "outer_diameter": round(max(dn_a, dn_b) / 1000.0, 4),
        "ports": [
            {"id": "a", "pos": [r4(-z), 0, 0], "dir": [-1, 0, 0], "line": "alu_composite", "dn": dn_a,
             "gender": "socket", "angle": "right", "label": f"Pressmuffe {dn_a:g} mm"},
            {"id": "b", "pos": [r4(z), 0, 0], "dir": [1, 0, 0], "line": "alu_composite", "dn": dn_b,
             "gender": "socket", "angle": "right", "label": f"Pressmuffe {dn_b:g} mm"},
        ],
        "layout": {"symbol": "fitting", "shapes": shapes},
    }


def template_press_elbow90(dn_a: float, dn_b: float, z: float, label: str) -> dict:
    """Reusable drawing template for a 90° brass/stainless press elbow (Veporit Connect 90° style)."""
    h_a = round((dn_a + 4.4) / 1000.0, 4)
    h_b = round((dn_b + 4.4) / 1000.0, 4)
    body = round(max(h_a, h_b) + 0.002, 4)
    sleeve = round(z * 0.72, 4)
    shapes = [
        # Brass 90° corner body
        {"kind": "rect", "x": 0, "y": 0, "w": body, "h": body, "stroke": "#795548", "fill": "#C8A14B"},
        # Left leg stainless press sleeve (-x, dn_a)
        {"kind": "rect", "x": r4(-z * 0.68), "y": 0, "w": sleeve, "h": h_a, "stroke": "#455A64", "fill": "#CFD8DC"},
        # Top leg stainless press sleeve (+y, dn_b)
        {"kind": "rect", "x": 0, "y": r4(z * 0.68), "w": h_b, "h": sleeve, "stroke": "#455A64", "fill": "#CFD8DC"},
        # Guide rings
        {"kind": "rect", "x": r4(-z * 0.34), "y": 0, "w": 0.003, "h": r4(h_a + 0.002), "stroke": "#263238", "fill": "#ECEFF1"},
        {"kind": "rect", "x": 0, "y": r4(z * 0.34), "w": r4(h_b + 0.002), "h": 0.003, "stroke": "#263238", "fill": "#ECEFF1"},
        # Sight windows
        {"kind": "circle", "x": r4(-z * 0.52), "y": 0, "r": 0.0022, "stroke": "#263238", "fill": "#FFFFFF"},
        {"kind": "circle", "x": 0, "y": r4(z * 0.52), "r": 0.0022, "stroke": "#263238", "fill": "#FFFFFF"},
        # Label
        {"kind": "text", "x": r4(body * 0.8), "y": r4(-body * 0.8), "text": label, "size": 0.008, "stroke": "#263238"},
    ]
    return {
        "trade": "heating",
        "group": "Presskupplungen",
        "shape": "fitting",
        "outer_diameter": round(max(dn_a, dn_b) / 1000.0, 4),
        "ports": [
            {"id": "a", "pos": [r4(-z), 0, 0], "dir": [-1, 0, 0], "line": "alu_composite", "dn": dn_a,
             "gender": "socket", "angle": "right", "label": f"Pressmuffe {dn_a:g} mm"},
            {"id": "b", "pos": [0, r4(z), 0], "dir": [0, 1, 0], "line": "alu_composite", "dn": dn_b,
             "gender": "socket", "angle": "right", "label": f"Pressmuffe {dn_b:g} mm"},
        ],
        "layout": {"symbol": "fitting", "shapes": shapes},
    }


def update_fittings():
    specs = [
        ("naturbo-presskupplung-11-6", "9201-10", 11.6, 11.6, None, Z_COUPLING, "11,6"),
        ("naturbo-presskupplung-11-6-90", "9201-15", 11.6, 11.6, 90, Z_ELBOW, "90° 11,6"),
        ("naturbo-presskupplung-11-6-16", "9201-20", 11.6, 16.0, None, Z_COUPLING, "11,6/16"),
        ("naturbo-presskupplung-11-6-16-90", "9201-25", 11.6, 16.0, 90, Z_ELBOW, "90° 11,6/16"),
    ]
    for cid, art, dn_a, dn_b, angle, z, label in specs:
        path = TGA_DIR / f"{cid}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["params"]["z_length"] = z
        data["product"]["article_no"] = art
        data["placement"] = {"hosts": ["wall"], "modes": ["in", "on"]}
        data["install"] = (
            template_press_elbow90(dn_a, dn_b, z, label)
            if angle == 90
            else template_press_straight(dn_a, dn_b, z, label)
        )
        write(path, data)


def update_pipes_and_accessories():
    for cid, art, dn, od in [
        ("naturbo-alu-verbundrohr-11-6", "9200-10", 11.6, 0.0116),
        ("naturbo-alu-verbundrohr-16", None, 16.0, 0.016),
    ]:
        path = TGA_DIR / f"{cid}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if art:
            data.setdefault("product", {})["article_no"] = art
        data["cut"] = {"max_length": 25.0, "default_length": 1.0}
        data["placement"] = {"hosts": ["wall", "floor"], "modes": ["in", "on"]}
        data["install"] = {
            "trade": "heating",
            "group": "Rohre",
            "shape": "pipe",
            "outer_diameter": od,
            "stretch": {"max_length": 25.0, "default_length": 1.0},
            "ports": [
                {"id": "a", "pos": [0, 0, 0], "dir": [-1, 0, 0], "line": "alu_composite", "dn": dn,
                 "gender": "spigot", "angle": "right", "label": "Rohrende a"},
                {"id": "b", "pos": [0, 0, 0], "dir": [1, 0, 0], "at_length": True, "line": "alu_composite", "dn": dn,
                 "gender": "spigot", "angle": "right", "label": "Rohrende b"},
            ],
            "layout": {"symbol": "pipe"},
        }
        write(path, data)

    for cid, art in [
        ("naturbo-pressfenster-einleger", "9201-01"),
        ("naturbo-innenkalibrierer", "9203-00"),
    ]:
        path = TGA_DIR / f"{cid}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("product", {})["article_no"] = art
        write(path, data)


def write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", path.relative_to(ROOT))


def main() -> None:
    for key, spec in PANELS.items():
        data = build_panel(key, spec)
        write(TGA_DIR / f"{data['id']}.json", data)
    update_fittings()
    update_pipes_and_accessories()


if __name__ == "__main__":
    main()
