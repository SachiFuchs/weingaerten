"""Smoke test: HT/KG Marley & KG Rohr representation, placement suitability, port validation and connection rules.

    python scripts/smoke_ht_kg_pipes.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
FAILED = []
TARGET_PREFIXES = ("Marley HT-Rohr", "Marley Kanalgrund", "KG Rohr")


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)[:300]))
    if not ok:
        FAILED.append(name)


def call(handle, command, **kw):
    return json.loads(handle(json.dumps(dict(kw, command=command))))


def clean(element):
    out = copy.deepcopy(element)
    for key in ("ref", "type", "file", "material_product"):
        out.pop(key, None)
    return out


def hosted(pid, component, wall_id, face, u, z, depth, rot=None, length=None):
    part = {
        "id": pid,
        "component": component,
        "storey": "ground",
        "host": {"wall": wall_id, "face": face},
        "u": u,
        "z": z,
        "depth": depth,
        "rot": rot or {},
    }
    if length is not None:
        part["length"] = length
    return part


def check_catalog(tga, house):
    targets = [
        (ref, el)
        for ref, el in sorted(tga["elements"].items())
        if ref.startswith("tga-component:")
        and el.get("class") == "tga-class:pipe"
        and (el.get("name") or "").startswith(TARGET_PREFIXES)
    ]
    check("genau 16 Ziel-Rohre vorhanden", len(targets) == 16, len(targets))
    cat_by_ref = {r["ref"]: r for r in house["installation"]["catalog"]}
    for ref, el in targets:
        params = el["params"]
        dn = params["nominal_size_dn"]
        line = params["system_line"]
        od = round(dn / 1000.0, 4)
        stock_len = el["stock"]["lengths"][0]
        row = cat_by_ref.get(ref)
        check("%s in Palette" % el["id"], row is not None)
        if not row:
            continue
        expected_color = "#9AA0A6" if line == "ht" else "#C0602A"
        check("%s Basisdaten & Farbe" % el["id"],
              row["trade"] == "waste_water" and row["shape"] == "pipe"
              and abs(row["outer_diameter"] - od) < 1e-6 and row["color"] == expected_color,
              (row.get("trade"), row.get("shape"), row.get("outer_diameter"), row.get("color")))
        check("%s Eignung Wand/Boden in/on" % el["id"],
              row["placement"] == {"hosts": ["wall", "floor"], "modes": ["in", "on"], "derived": False, "none": False},
              row["placement"])
        check("%s stretch = stock" % el["id"],
              row["stretch"] == {"max_length": stock_len, "default_length": stock_len}, row.get("stretch"))
        ports = row.get("ports") or []
        pa = next((p for p in ports if p["id"] == "a"), None)
        pb = next((p for p in ports if p["id"] == "b"), None)
        check("%s Ports a/b" % el["id"],
              len(ports) == 2 and pa is not None and pb is not None
              and pa["pos"] == [0, 0, 0] and pa["dir"] == [-1, 0, 0]
              and pa["gender"] == "socket" and pa["flow"] == "in"
              and pa["angle"] == "right" and pa["line"] == line and pa["dn"] == dn
              and pb["pos"] == [0, 0, 0] and pb["dir"] == [1, 0, 0] and pb.get("at_length") is True
              and pb["gender"] == "spigot" and pb["flow"] == "out"
              and pb["angle"] == "right" and pb["line"] == line and pb["dn"] == dn,
              ports)
        layout = row.get("layout") or {}
        shapes = layout.get("shapes") or []
        rects = [s for s in shapes if s.get("kind") == "rect"]
        lines = [s for s in shapes if s.get("kind") == "line"]
        texts = [s for s in shapes if s.get("kind") == "text"]
        barrel = next((s for s in rects if abs(s["h"] - od) < 1e-6), None)
        socket = next((s for s in rects if s["h"] > od and abs(s["x"] - s["w"] / 2.0) < 1e-4), None)
        check("%s Darstellung (Rohr, Verdickung, Pfeil, DN)" % el["id"],
              layout.get("symbol") == "pipe" and barrel is not None and socket is not None
              and any(s["x2"] > s["x"] and s["y"] == 0 and s["y2"] == 0 for s in lines)
              and any(t.get("text") == "%s DN %d" % (line.upper(), dn) for t in texts),
              layout)


def check_save_rules(handle, tga):
    ht_ref = "tga-component:marley-ht-rohr-mit-steckmuffe-dn-50-grau-1000-mm"
    kg_ref = "tga-component:marley-kanalgrundrohr-dn-110-1-000-mm"
    check("SAVE unverändertes HT-Rohr ok", "error" not in call(handle, "SAVE", ref=ht_ref, element=clean(tga["elements"][ht_ref])))
    check("SAVE unverändertes KG-Rohr ok", "error" not in call(handle, "SAVE", ref=kg_ref, element=clean(tga["elements"][kg_ref])))

    def reject(label, mutator):
        bad = clean(tga["elements"][ht_ref])
        mutator(bad)
        ans = call(handle, "SAVE", ref=ht_ref, element=bad)
        check(label, "error" in ans, ans)

    reject("falsche DN am Port abgelehnt", lambda e: e["install"]["ports"][0].__setitem__("dn", 90))
    reject("falsches Leitungssystem am Port abgelehnt", lambda e: e["install"]["ports"][0].__setitem__("line", "kg"))
    reject("umgekehrte Fließrichtung abgelehnt", lambda e: e["install"]["ports"][0].__setitem__("flow", "out"))
    reject("fehlende Fließrichtung abgelehnt", lambda e: e["install"]["ports"][0].pop("flow"))
    reject("angle=any am HT/KG-Rohr abgelehnt", lambda e: e["install"]["ports"][0].__setitem__("angle", "any"))
    reject("zwei Muffen am Rohr abgelehnt", lambda e: e["install"]["ports"][1].update({"gender": "socket", "flow": "in"}))
    reject("fehlender zweiter Port abgelehnt", lambda e: e["install"]["ports"].pop())
    reject("Abweichung zu connection.ends abgelehnt", lambda e: e["connection"]["ends"][1].__setitem__("dn", 90))


def check_installation_rules(handle, house):
    ground = next(s for s in house["storeys"] if s["id"] == "ground")
    wall = next(w for w in ground["walls"] if w["category"] == "interior_wall" and w["length"] > 3.0)
    wid = wall["id"]
    u0 = min(wall["u_range"]["left"]) + 0.3

    ht50 = "tga-component:marley-ht-rohr-mit-steckmuffe-dn-50-grau-1000-mm"
    ht90 = "tga-component:marley-ht-rohr-mit-steckmuffe-dn-90-1000-mm"
    kg110 = "tga-component:marley-kanalgrundrohr-dn-110-1-000-mm"
    kg160 = "tga-component:marley-kanalgrundrohr-dn-160-500-mm"

    def save_parts(*parts, delete=()):
        return call(handle, "PART_SAVE", upsert=list(parts), delete=list(delete))

    def parts_map():
        return {p["id"]: p for p in call(handle, "HOUSE")["installation"]["parts"]}

    def port_of(parts, pid, qid):
        return next(q for q in parts[pid]["ports"] if q["id"] == qid)

    def warnings_for(*pids):
        prefixes = tuple("tga-part:" + p for p in pids)
        return [w["message"] for w in call(handle, "VALIDATE")["warnings"] if w["where"] in prefixes]

    # 1. Coaxial same system & DN, out -> in, embedded (in) and surface (on)
    ans = save_parts(
        hosted("p-ht1", ht50, wid, "left", u0, 1.0, -0.04, length=0.6),
        hosted("p-ht2", ht50, wid, "left", u0 + 0.6, 1.0, -0.04, length=0.5),
        hosted("p-kg1", kg110, wid, "left", u0, 1.5, 0.08, length=0.5),
        hosted("p-kg2", kg110, wid, "left", u0 + 0.5, 1.5, 0.08, length=0.5),
    )
    check("HT/KG koaxiale Paare gespeichert", "error" not in ans, ans)
    pm = parts_map()
    check("HT DN 50 verbunden", port_of(pm, "p-ht1", "b")["connected_to"] == "p-ht2.a")
    check("KG DN 110 verbunden", port_of(pm, "p-kg1", "b")["connected_to"] == "p-kg2.a")
    w_ok = warnings_for("p-ht1", "p-ht2", "p-kg1", "p-kg2")
    check("keine Eignungs- oder Anschlusswarnung bei gültigen Paaren",
          not any("passt nicht" in m or "ohne Verbindung" in m or "Fließrichtung" in m
                  or "nicht für Wände" in m or "nicht geeignet" in m for m in w_ok),
          w_ok)

    # 2. Mismatched DN / system / gender / angle
    save_parts(
        hosted("p-bad-dn", ht90, wid, "left", u0 + 1.1, 1.0, -0.04, length=0.4),
        hosted("p-bad-sys", kg110, wid, "left", u0, 2.0, 0.08, length=0.4),
        hosted("p-bad-sys2", ht90, wid, "left", u0 + 0.4, 2.0, 0.08, length=0.4),
        hosted("p-bad-kg", kg160, wid, "left", u0 + 1.0, 1.5, 0.08, length=0.4),
        hosted("p-sock", ht50, wid, "left", u0, 1.0, -0.04, rot={"plane": 180}, length=0.3),
        hosted("p-spig", kg110, wid, "left", u0 + 1.3, 1.5, 0.08, rot={"plane": 180}, length=0.3),
        hosted("p-ang", ht50, wid, "left", u0 + 1.5, 0.5, 0.05, length=0.4),
        hosted("p-ang2", ht50, wid, "left", u0 + 1.9, 0.5, 0.05, rot={"plane": 45}, length=0.4),
    )
    pm = parts_map()
    check("HT DN 50 -> HT DN 90 nicht verbunden", port_of(pm, "p-ht2", "b")["status"] != "connected")
    check("KG DN 110 -> HT DN 90 nicht verbunden", port_of(pm, "p-bad-sys", "b")["status"] != "connected")
    check("KG DN 110 -> KG DN 160 nicht verbunden", port_of(pm, "p-kg2", "b")["status"] != "connected")
    check("Muffe an Muffe nicht verbunden", port_of(pm, "p-sock", "a")["status"] != "connected")
    check("Spitzende an Spitzende nicht verbunden", port_of(pm, "p-spig", "b")["status"] != "connected")
    check("45°-Winkel nicht verbunden", port_of(pm, "p-ang", "b")["status"] != "connected")
    w_bad = warnings_for("p-ht2", "p-bad-dn", "p-bad-sys", "p-bad-sys2", "p-kg2", "p-bad-kg",
                         "p-sock", "p-spig", "p-ang", "p-ang2")
    check("Warnung bei DN/System-Fehlanpassung", any("passt nicht" in m for m in w_bad), w_bad)
    check("Warnung bei Schrägansatz (ohne Verbindung)", any("ohne Verbindung" in m for m in w_bad), w_bad)

    # 3. Cut length limits
    check("gekürztes Rohr erlaubt", "error" not in save_parts(hosted("p-cut", ht50, wid, "left", u0, 0.3, 0.05, length=0.35)))
    check("Überlänge > max_length abgelehnt", "error" in save_parts(hosted("p-over", ht50, wid, "left", u0, 0.3, 0.05, length=1.2)))


def main():
    home = tempfile.mkdtemp(prefix="wg-htkg-")
    try:
        for folder in ("catalog", "house"):
            shutil.copytree(os.path.join(os.environ.get("WEINGAERTEN_HOME", os.path.join(ROOT, "homes", "original")), folder), os.path.join(home, folder),
                            ignore=shutil.ignore_patterns("imported_*", "photos"))
        shutil.rmtree(os.path.join(home, "house", "tga", "parts"), ignore_errors=True)
        os.environ["WEINGAERTEN_HOME"] = home
        from weingaerten_core.command_handler import handle
        val = call(handle, "VALIDATE")
        tga_warns = [w for w in val["warnings"] if w["where"].startswith(("tga-", "catalog/tga-"))]
        check("VALIDATE 0 Fehler und 0 TGA-Warnungen", val["ok"] and not tga_warns,
              (val["errors"][:3], tga_warns[:3]))
        tga = call(handle, "TGA_CATALOG")
        house = call(handle, "HOUSE")
        check_catalog(tga, house)
        check_save_rules(handle, tga)
        check_installation_rules(handle, house)
    finally:
        os.environ["WEINGAERTEN_HOME"] = os.environ.get("WEINGAERTEN_HOME", os.path.join(ROOT, "homes", "original"))
        shutil.rmtree(home, ignore_errors=True)
    print("FAILED: %s" % FAILED if FAILED else "alle Prüfungen ok")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
