"""Smoke test of balcony railings (g-balkon in upper.json): geometry, ornaments, BOM, and error/warning cases."""
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
import weingaerten_core  # noqa: E402

failures = []


def check(label, condition, detail=""):
    print(("ok   " if condition else "FAIL ") + label + ("" if condition else "  " + str(detail)))
    if not condition:
        failures.append(label)


def ask(command):
    return json.loads(weingaerten_core.handle(json.dumps(command)))


def near(a, b, eps=2e-3):
    return abs(a - b) < eps


os.environ["WEINGAERTEN_HOME"] = os.environ.get("WEINGAERTEN_HOME", os.path.join(ROOT, "homes", "original"))
validate = ask({"command": "VALIDATE"})
check("VALIDATE ok", validate["ok"], validate["errors"][:3])
check("count railings == 1", validate["counts"].get("railings") == 1, validate["counts"])
check("no warning on g-balkon", not any(w["where"].endswith(".g-balkon") for w in validate["warnings"]), validate["warnings"][:3])

house = ask({"command": "HOUSE"})
upper = next(s for s in house["storeys"] if s["id"] == "upper")
railings = upper.get("railings") or []
check("upper has 1 railing", len(railings) == 1, len(railings))
railing = railings[0]
check("railing id g-balkon", railing["id"] == "g-balkon", railing["id"])
check("z0 == 2.7", near(railing["z0"], 2.7), railing["z0"])
check("z1 == 3.6", near(railing["z1"], 3.6), railing["z1"])
check("length == 6.68", near(railing["length"], 6.68), railing["length"])
check("posts == 3 (SE corner + 2 mid)", railing["counts"]["post"] == 3, railing["counts"])
check("brackets == 4 (2 wall ends)", railing["counts"]["bracket"] == 4, railing["counts"])
check("scroll_large == 4", railing["counts"]["scroll_large"] == 4, railing["counts"])
check("scroll_small >= 8", railing["counts"]["scroll_small"] >= 8, railing["counts"])

balusters = [p for p in railing["parts"] if p["kind"] == "baluster"]
south_bars = sorted(sum(pt[0] for pt in p["footprint"]) / 4.0 for p in balusters
                    if abs(sum(pt[1] for pt in p["footprint"]) / 4.0 - 13.09) < 0.05)
gaps = [b - a - 0.014 for a, b in zip(south_bars, south_bars[1:]) if (b - a) < 0.2]
check("south clear baluster gap <= 0.12 m", bool(gaps) and max(gaps) <= 0.12 + 1e-4, gaps)

bom = ask({"command": "BOM"})
check("BOM railings row", len(bom.get("railings") or []) == 1, bom.get("railings"))
check("BOM totals railing_length", near(bom["totals"].get("railing_length", 0), 6.68), bom["totals"])
check("BOM totals railing_volume > 0", bom["totals"].get("railing_volume", 0) > 0, bom["totals"])
steel_mat = next((m for m in bom["materials"] if m["material"] == "material:steel-painted-white"), None)
paint_mat = next((m for m in bom["materials"] if m["material"] == "material:hammerite-metallschutzlack-ultima-ral-90"), None)
check("steel material volume > 0", steel_mat is not None and steel_mat["volume"] > 0, steel_mat)
check("paint material area_outside > 0", paint_mat is not None and paint_mat["area_outside"] > 0, paint_mat)


def with_change(label, change, expected, kind="errors"):
    tmp = tempfile.mkdtemp()
    try:
        for name in ("catalog", "house"):
            shutil.copytree(os.path.join(ROOT, name), os.path.join(tmp, name))
        path = os.path.join(tmp, "house", "storeys", "upper.json")
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        change(data["railings"][0])
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        os.environ["WEINGAERTEN_HOME"] = tmp
        messages = [x["message"] for x in ask({"command": "VALIDATE"})[kind]]
        check(label, any(expected in m for m in messages), messages[:4])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


with_change("error unknown material", lambda r: r.update(material="material:nope"), "unbekannt: material:nope")
with_change("error height 0", lambda r: r.update(height=0), "Maße ungültig")
with_change("error path 1 point", lambda r: r.update(path=[[3.56, 13.09]]), "Verlauf ungültig")
with_change("warning low height", lambda r: r.update(height=0.8), "Geländer niedriger als 90 cm", kind="warnings")

os.environ["WEINGAERTEN_HOME"] = os.environ.get("WEINGAERTEN_HOME", os.path.join(ROOT, "homes", "original"))
print("FAILED: %s" % failures if failures else "all ok")
sys.exit(1 if failures else 0)
