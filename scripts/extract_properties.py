"""Fill the free `properties` (knowledge layer) of catalog elements from the shop product tables.

Reads `product.details.product_data` / `dimensions_weight` (label/value text rows from the retailer page) of
every material, component and tga-component, maps the labels via the aliases of
catalog/reference/property-keys.json to register keys, converts numbers to the register SI unit and writes
`properties: {key: {value, unit, source, raw}}`. Existing property entries are kept (idempotent).
Materials with `conductivity: null` get λ from a found `thermal_conductivity`.

Usage: python scripts/extract_properties.py            (dry run: statistics + unmapped labels)
       python scripts/extract_properties.py --write    (writes files)
       python scripts/extract_properties.py --write --refresh  (recomputes existing shop:* entries)
"""
import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CAT = ROOT / "catalog"
FOLDERS = ("materials", "components", "tga-components")
REGISTER = CAT / "reference" / "property-keys.json"

FACTORS = {  # register unit -> {written unit: factor}
    "m": {"mm": 0.001, "cm": 0.01, "dm": 0.1, "m": 1.0},
    "kg": {"g": 0.001, "kg": 1.0, "t": 1000.0},
    "l": {"ml": 0.001, "l": 1.0, "liter": 1.0},
    "h": {"h": 1.0, "std": 1.0, "std.": 1.0, "min": 1 / 60.0},
    "°": {"°": 1.0, "grad": 1.0},
    "V": {"v": 1.0},
    "m²": {"m²": 1.0, "m2": 1.0, "qm": 1.0},
    "m²/l": {"m²/l": 1.0, "qm/l": 1.0},
    "m²/kg": {"m²/kg": 1.0, "m2/kg": 1.0},
    "kg/m²": {"kg/m²": 1.0, "kg/m2": 1.0, "kg": 1.0},
    "kg/m³": {"kg/m³": 1.0, "kg/m3": 1.0},
    "l/kg": {"l/kg": 1.0},
    "°C": {"°c": 1.0},
    "kPa": {"kpa": 1.0},
    "mm²": {"mm²": 1.0, "mm2": 1.0},
    "W/(m·K)": {"w/(m·k)": 1.0, "w/mk": 1.0, "w/(mk)": 1.0, "w/m·k": 1.0},
    None: {"": 1.0, "stück": 1.0, "stk": 1.0, "stk.": 1.0},
}
NUMBER_RE = re.compile(r"^\s*(-?\d+(?:\.\d{3})*(?:[.,]\d+)?)\s*([^\d\s].*?)?\s*$")
THOUSANDS_RE = re.compile(r"^-?[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?$")
WLG_RE = re.compile(r"WL[GS]\s*(\d{2,3})", re.I)


def parse_number(text):
    """'21,8 kg' -> (21.8, 'kg'); '1.985 mm' -> (1985.0, 'mm'); None if not a single number with optional unit."""
    match = NUMBER_RE.match(text)
    if not match:
        return None
    num_str = match.group(1)
    if THOUSANDS_RE.match(num_str):
        num_str = num_str.replace(".", "").replace(",", ".")
    else:
        num_str = num_str.replace(",", ".")
    return float(num_str), (match.group(2) or "").strip()


def convert(key, definition, text):
    """Return the register value for a text, or None if it cannot be converted safely."""
    if definition["type"] == "text":
        return text.strip() or None
    if definition["type"] == "tags":
        options = definition.get("options")
        opt_map = {opt.lower(): opt for opt in options} if isinstance(options, list) and options else None
        tags = []
        for part in re.split(r"[,;]", text):
            cleaned = part.strip()
            if not cleaned:
                continue
            if opt_map is not None:
                matched = opt_map.get(cleaned.lower())
                if matched and matched not in tags:
                    tags.append(matched)
            elif cleaned not in tags:
                tags.append(cleaned)
        return tags or None
    if definition["type"] == "bool":
        low = text.strip().lower()
        if low == "ja":
            return True
        if low == "nein":
            return False
        return None
    if key == "thermal_conductivity":
        wlg = WLG_RE.search(text)
        if wlg:  # WLG 035 / WLG 35 -> 0.035 W/(m·K)
            return round(int(wlg.group(1)) / 1000.0, 4)
    parsed = parse_number(text)
    if parsed is None:
        return None
    number, unit = parsed
    factor = FACTORS.get(definition["unit"], {}).get(unit.lower())
    if factor is None:
        return None
    value = round(number * factor, 6)
    return int(value) if definition["unit"] is None and value == int(value) else value


def source_of(element, product):
    """Origin of the shop data: product URL, else the import id."""
    if product.get("url"):
        return "shop:" + product["url"]
    imported = element.get("imported_from") or ["unbekannt"]
    return "shop:" + str(imported[0])


def with_properties(element, properties):
    """Insert `properties` right before `product` (keeps the field order readable)."""
    result = {}
    for key, value in element.items():
        if key == "properties":
            continue
        if key == "product":
            result["properties"] = properties
        result[key] = value
    if "properties" not in result:
        result["properties"] = properties
    return result


def main(write, refresh=False):
    register = json.loads(REGISTER.read_text(encoding="utf-8"))["keys"]
    alias = {a: k for k, d in register.items() for a in d.get("aliases", [])}
    unmapped, unconverted, added = collections.Counter(), collections.Counter(), collections.Counter()
    changed_files, lambda_files = 0, 0
    for folder in FOLDERS:
        for path in sorted((CAT / folder).rglob("*.json")):
            text = path.read_text(encoding="utf-8")
            element = json.loads(text)
            product = element.get("product") if isinstance(element.get("product"), dict) else {}
            details = product.get("details") or {}
            rows = (details.get("product_data") or []) + (details.get("dimensions_weight") or [])
            if not rows:
                continue
            properties = dict(element.get("properties") or {})
            source = source_of(element, product)
            for row in rows:
                key = alias.get(row["label"])
                if key is None:
                    unmapped[row["label"]] += 1
                    continue
                if key in properties and not (refresh and str(properties[key].get("source", "")).startswith("shop:")):
                    continue
                value = convert(key, register[key], row["value"])
                if value is None:
                    unconverted["%s: %s" % (row["label"], row["value"][:40])] += 1
                    continue
                properties[key] = {"value": value, "unit": register[key]["unit"], "source": source,
                                   "raw": "%s: %s" % (row["label"], row["value"])}
                added[key] += 1
            lam = (properties.get("thermal_conductivity") or {}).get("value")
            new = with_properties(element, properties) if properties else element
            if folder == "materials" and "conductivity" in new and new["conductivity"] is None and lam:
                new["conductivity"] = lam
                new["values_source"] = "Händler-Produktdaten (%s)" % properties["thermal_conductivity"]["raw"]
                lambda_files += 1
            if new != element:
                changed_files += 1
                if write:
                    newline = "\r\n" if "\r\n" in text else "\n"
                    out = json.dumps(new, ensure_ascii=False, indent=2) + "\n"
                    path.write_text(out.replace("\n", newline), encoding="utf-8", newline="")
    print("%s %d Dateien, λ ergänzt: %d" % ("geschrieben:" if write else "würde ändern:", changed_files, lambda_files))
    print("\nEigenschaften je Schlüssel:")
    for key, count in added.most_common():
        print("  %4d  %s" % (count, key))
    print("\nNicht umrechenbar (Top 15):")
    for label, count in unconverted.most_common(15):
        print("  %4d  %s" % (count, label))
    print("\nNicht im Register (Top 25 von %d):" % len(unmapped))
    for label, count in unmapped.most_common(25):
        print("  %4d  %s" % (count, label))


if __name__ == "__main__":
    main("--write" in sys.argv, "--refresh" in sys.argv)
