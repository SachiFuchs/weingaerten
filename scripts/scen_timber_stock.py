"""Scenario test: material.timber_stock creation, validation and HOUSE exposure."""
from sandbox import Checks, Sandbox


def main() -> int:
    c = Checks("scen_timber_stock")
    with Sandbox(check_catalog=False) as sb:
        mat = {
            "id": "kvh-test-100x140",
            "name": "KVH Test 10x14x400",
            "category": "Holz",
            "timber_stock": {"width": 0.10, "height": 0.14, "length": 4.0},
            "appearance": {"color": "#C8A068", "roughness": 0.7, "hatch": "wood"},
        }
        r = sb.q("SAVE", ref="material:kvh-test-100x140", element=mat, create=True)
        c.ok("error" not in r, "SAVE gültiges Balkenmaterial: %s" % r)

        el = sb.q("ELEMENT", ref="material:kvh-test-100x140")
        c.near((el.get("timber_stock") or {}).get("width"), 0.10, "timber_stock.width")
        c.near((el.get("timber_stock") or {}).get("height"), 0.14, "timber_stock.height")
        c.near((el.get("timber_stock") or {}).get("length"), 4.0, "timber_stock.length")

        # Invalid timber_stock (width <= 0) must be rejected
        bad = dict(mat, timber_stock={"width": 0.0, "height": 0.14, "length": 4.0})
        r_bad = sb.q("SAVE", ref="material:kvh-test-100x140", element=bad, create=False)
        c.ok("error" in r_bad, "width=0 muss abgelehnt werden")

        # Missing length must be rejected
        bad2 = dict(mat, timber_stock={"width": 0.10, "height": 0.14})
        r_bad2 = sb.q("SAVE", ref="material:kvh-test-100x140", element=bad2, create=False)
        c.ok("error" in r_bad2, "fehlendes length muss abgelehnt werden")

        # Removing timber_stock is allowed when unused
        cleared = {k: v for k, v in mat.items() if k != "timber_stock"}
        r_clr = sb.q("SAVE", ref="material:kvh-test-100x140", element=cleared, create=False)
        c.ok("error" not in r_clr, "Entfernen von timber_stock: %s" % r_clr)
    return c.finish()


if __name__ == "__main__":
    raise SystemExit(main())
