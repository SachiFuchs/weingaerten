"""Scenario test: activated timber-frame construction, BOM, IFC/timber_stock/slot guards and deactivation."""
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
    c = Checks("scen_timber_construction")
    with Sandbox(check_catalog=False) as sb:
        mat = {
            "id": "kvh-act-10x14",
            "name": "KVH Aktiv 10x14",
            "category": "Holz",
            "timber_stock": {"width": 0.10, "height": 0.14, "length": 3.5},
            "appearance": {"color": "#C8A068", "roughness": 0.7, "hatch": "wood"},
        }
        c.ok("error" not in sb.q("SAVE", ref="material:kvh-act-10x14", element=mat, create=True), "KVH anlegen")
        bom0 = sb.q("BOM")
        house0 = sb.q("HOUSE")
        storey, wall, u0 = _pick_wall(house0)
        s_json = sb.read("house", "storeys", storey["id"] + ".json")
        w_src = next(w for w in s_json["walls"] if w["id"] == wall["id"])
        mats = sorted(house0["materials"].keys())
        core_idx = max(range(len(wall["layers"])), key=lambda i: wall["layers"][i]["thickness"])
        core_mat = wall["layers"][core_idx]["material"]
        core_vol0 = next((m["volume"] for m in bom0["materials"] if m["material"] == core_mat), 0.0)
        h = wall["height"]

        draft = {
            "layer": core_idx,
            "default_material": mats[0],
            "visible_first": True,
            "visible_last": True,
            "beams": [
                {"id": "b-1", "material": "material:kvh-act-10x14", "start": [u0 + 0.6, 0.1], "end": [u0 + 0.6, h - 0.1]},
                {"id": "b-2", "material": "material:kvh-act-10x14", "start": [u0 + 0.2, 1.0], "end": [u0 + 2.0, 1.0]},
            ],
            "infill": [],
        }
        r = sb.q("WALLS_SAVE", storey=storey["id"],
                 upsert=[dict(w_src, timber_frame_draft=draft, timber_frame_active=True)])
        c.ok("error" not in r, "Aktivierung erfolgreich: %s" % r)

        bom1 = sb.q("BOM")
        c.ok("error" not in bom1, "BOM für aktive Fachwerkwand: %s" % bom1.get("error"))
        kvh = next((m for m in bom1["materials"] if m["material"] == "material:kvh-act-10x14"), None)
        c.ok(kvh is not None and kvh["volume"] > 0, "KVH-Volumen in BOM")
        c.ok(kvh is not None and (kvh["area_outside"] > 0 or kvh["area_inside"] > 0), "KVH-Fläche in BOM")
        if core_mat != mats[0]:
            core_vol1 = next((m["volume"] for m in bom1["materials"] if m["material"] == core_mat), 0.0)
            c.ok(core_vol1 < core_vol0, "Altes Kernmaterial nicht doppelt gezählt")

        # IFC export blocked
        ifc = sb.q("IFC_EXPORT")
        c.ok("error" in ifc, "IFC-Export für aktive Fachwerkwand gesperrt")

        # Shrinking timber_stock below active beam length blocked
        bad_mat = dict(mat, timber_stock={"width": 0.10, "height": 0.14, "length": 1.0})
        c.ok("error" in sb.q("SAVE", ref="material:kvh-act-10x14", element=bad_mat, create=False),
             "Verkleinern von timber_stock bei aktiver Wand gesperrt")

        # Corrupting active wall directly in JSON -> BOM refused and layers cleared (no masonry fallback)
        sb.edit_storey(storey["id"], lambda d: next(w for w in d["walls"] if w["id"] == wall["id"])["timber_frame_draft"]["beams"].clear())
        h_inv = sb.q("HOUSE")
        w_inv = next(w for w in next(s for s in h_inv["storeys"] if s["id"] == storey["id"])["walls"] if w["id"] == wall["id"])
        c.ok(all(len(l["pieces"]) == 0 for l in w_inv["layers"]), "Ungültige aktive Wand nicht als Mauerwerk dargestellt")
        c.ok("error" in sb.q("BOM"), "BOM verweigert bei ungültiger aktiver Fachwerkwand")

        # Restore & deactivate -> original BOM restored
        sb.edit_storey(storey["id"], lambda d: next(w for w in d["walls"] if w["id"] == wall["id"]).update(
            timber_frame_draft=draft, timber_frame_active=False))
        bom2 = sb.q("BOM")
        c.near(bom2["totals"]["wall_volume"], bom0["totals"]["wall_volume"], "Deaktivierung stellt Wandvolumen wieder her", tol=0.002)
    return c.finish()


if __name__ == "__main__":
    raise SystemExit(main())
