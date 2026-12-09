"""Scenario test: timber_frame_draft persistence, preview, conflicts and WALLS_SAVE protection."""
from sandbox import Checks, Sandbox


def _pick_wall(house):
    storey = next(s for s in house["storeys"] if s["id"] == "ground")
    wall = next(w for w in storey["walls"] if w["id"] == "w-east")
    ur = wall["u_range"]["outside"]
    lo, hi = min(ur) + 0.2, max(ur) - 0.2
    occ = sorted((o["rough"]["u0"] - 0.1, o["rough"]["u1"] + 0.1) for o in wall["openings"])
    best = (lo, hi)
    cur = lo
    best_len = -1.0
    for a, b in occ + [(hi, hi)]:
        if a - cur > best_len:
            best_len, best = a - cur, (cur, a)
        cur = max(cur, b)
    return storey, wall, best[0]


def main() -> int:
    c = Checks("scen_timber_draft")
    with Sandbox(check_catalog=False) as sb:
        mat = {
            "id": "kvh-draft-10x14",
            "name": "KVH Draft 10x14",
            "category": "Holz",
            "timber_stock": {"width": 0.10, "height": 0.14, "length": 3.5},
            "appearance": {"color": "#C8A068", "roughness": 0.7, "hatch": "wood"},
        }
        c.ok("error" not in sb.q("SAVE", ref="material:kvh-draft-10x14", element=mat, create=True), "KVH anlegen")
        house = sb.q("HOUSE")
        storey, wall, u0 = _pick_wall(house)
        s_json = sb.read("house", "storeys", storey["id"] + ".json")
        w_src = next(w for w in s_json["walls"] if w["id"] == wall["id"])
        mats = sorted(house["materials"].keys())
        core_idx = max(range(len(wall["layers"])), key=lambda i: wall["layers"][i]["thickness"])
        h = wall["height"]

        draft = {
            "layer": core_idx,
            "default_material": mats[0],
            "visible_first": True,
            "visible_last": False,
            "beams": [
                {"id": "b-v", "material": "material:kvh-draft-10x14", "start": [u0 + 0.6, 0.1], "end": [u0 + 0.6, h - 0.1]},
                {"id": "b-h", "material": "material:kvh-draft-10x14", "start": [u0 + 0.2, 1.0], "end": [u0 + 1.8, 1.0], "rotated": True},
            ],
            "infill": [{"id": "g-1", "point": [u0 + 0.3, 0.5], "material": mats[-1]}],
            "connectors": {"lap:b-v:b-h": "schraube"},
        }
        r = sb.q("WALLS_SAVE", storey=storey["id"], upsert=[dict(w_src, timber_frame_draft=draft)])
        c.ok("error" not in r, "Entwurf speichern: %s" % r)
        h2 = sb.q("HOUSE")
        w2 = next(w for w in next(s for s in h2["storeys"] if s["id"] == storey["id"])["walls"] if w["id"] == wall["id"])
        p2 = w2.get("timber_frame_preview") or {}
        c.ok(p2.get("valid") is True, "Entwurf gültig: %s" % p2.get("issues"))
        c.ok(len(p2.get("half_laps") or []) == 1, "Halbholz-Kreuzung erkannt")
        c.ok(len(p2.get("solid_parts") or []) > 0, "3D-Vorschau vorhanden")
        c.ok(any(cell["material"] == mats[-1] for cell in p2.get("cells") or []), "Einzelgefach-Material gesetzt")

        # Normal WALLS_SAVE without timber_frame_draft preserves draft
        plain = {k: v for k, v in w_src.items() if k not in ("timber_frame_draft", "timber_frame_active")}
        plain["name"] = (plain.get("name") or "Wand") + " Test"
        c.ok("error" not in sb.q("WALLS_SAVE", storey=storey["id"], upsert=[plain]), "Normales WALLS_SAVE")
        h3 = sb.q("HOUSE")
        w3 = next(w for w in next(s for s in h3["storeys"] if s["id"] == storey["id"])["walls"] if w["id"] == wall["id"])
        c.ok(w3.get("timber_frame_draft") is not None, "Entwurf bleibt bei normalem WALLS_SAVE erhalten")

        # Problematic draft (over-long, <30 deg, ambiguous infill) produces valid=False and empty solid_parts
        bad_draft = {
            "layer": core_idx,
            "default_material": mats[0],
            "visible_first": False,
            "visible_last": False,
            "beams": [
                {"id": "b-long", "material": "material:kvh-draft-10x14", "start": [u0, 0.5], "end": [u0 + 3.9, 0.5]},
                {"id": "b-flat", "material": "material:kvh-draft-10x14", "start": [u0, 0.3], "end": [u0 + 2.0, 0.8]},
            ],
            "infill": [
                {"point": [u0 + 0.3, 1.5], "material": mats[-1]},
                {"point": [u0 + 0.4, 1.5], "material": mats[-1]},
            ],
        }
        c.ok("error" not in sb.q("WALLS_SAVE", storey=storey["id"], upsert=[dict(w_src, timber_frame_draft=bad_draft)]),
             "Konflikt-Entwurf speichern")
        h4 = sb.q("HOUSE")
        w4 = next(w for w in next(s for s in h4["storeys"] if s["id"] == storey["id"])["walls"] if w["id"] == wall["id"])
        p4 = w4.get("timber_frame_preview") or {}
        c.ok(p4.get("valid") is False and p4.get("solid_parts") == [], "Problematischer Entwurf ohne 3D-Vorschau")
        c.ok(any("Lieferlänge" in m for m in p4.get("issues") or []), "Überlänge gemeldet")
        c.ok(any("30°" in m for m in p4.get("issues") or []), "Winkel < 30° gemeldet")
        c.ok(any("Mehrdeutige" in m for m in p4.get("issues") or []), "Mehrdeutiges Gefach gemeldet")
    return c.finish()


if __name__ == "__main__":
    raise SystemExit(main())
