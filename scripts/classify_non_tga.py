"""Classify non-TGA entries in catalog/tga-components/ (items without media/power ports) for review."""
import argparse
import glob
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# (category_label, regex_pattern) — matched against id + lowercase name for concrete non-assembly items
NON_TGA_RULES: List[Tuple[str, str]] = [
    ("Abdeck-/Zwischenrahmen, Wippen, Deckel & Rosetten",
     r"abdeckrahmen|zwischenrahmen|montagerahmen|wippe|federdeckel|signaldeckel|blindabdeckung|zentralscheibe|schubrosette|abdeckung"),
    ("Rohrclips, Schellen & Befestigung",
     r"rohrclip|klemmschelle|nagelschelle|montageschelle|rohrschelle|schallschutzrohrschelle|pvc-schelle|"
     r"schelle-fuer|kabelbinder|klemmband|wandhalter|stuetzfuss|befestigung|duebel|schraube"),
    ("Bänder, Dichtungen, Werkzeug & Verbrauchsmaterial",
     r"isolierband|gewindedichtband|dichtband|dichtungs-?set|dichtungssortiment|gummi-ringe|"
     r"schrumpfschlauch|gleitmittel|hanf|teflon|kleber|reiniger|innenkalibrierer|pressfenster-einleger"),
]

# Patterns that must stay TGA even if a broad keyword matches (e.g. switches, flue pipes, wall seals)
KEEP_TGA_PATTERN = re.compile(
    r"wechselschalter|wippschalter|schalterserie|hauptschalter|steckdose|ringraumdichtung|"
    r"gsa-fl150-(?!klemmband|wandhalter|stuetzfuss)|eckventil|kugelhahn|einhebel-kuechenarmatur|duscharmatur|schaftventil|zwischenventil"
)


class NonTgaClassifier:
    """Finds tga-components that are pure materials (no media/power connections) and inspects their usages."""

    def __init__(self, home_dir: str) -> None:
        """Args:
            home_dir: path to a home directory (e.g. homes/original).
        """
        self._home = home_dir
        self._tga_dir = os.path.join(home_dir, "catalog", "tga-components")

    def classify(self) -> List[Dict[str, Any]]:
        """Return candidate rows sorted by category and id."""
        usages = self._scan_usages()
        candidates: List[Dict[str, Any]] = []
        for path in sorted(glob.glob(os.path.join(self._tga_dir, "*.json"))):
            data = self._read_json(path)
            if not isinstance(data, dict) or data.get("abstract") or data.get("assembly"):
                continue
            category = self._match_category(data)
            if category is None:
                continue
            eid = data.get("id", os.path.basename(path)[:-5])
            ref = "tga-component:" + eid
            candidates.append({
                "id": eid,
                "ref": ref,
                "name": data.get("name", ""),
                "category": category,
                "part_type": (data.get("params") or {}).get("part_type") or "",
                "has_install": bool(data.get("install")),
                "has_connection": bool(data.get("connection")),
                "catalog_material": data.get("catalog_material") or "",
                "usages": usages.get(ref, []),
            })
        candidates.sort(key=lambda r: (r["category"], r["id"]))
        logger.info("Found %d non-TGA candidates in %s", len(candidates), self._home)
        return candidates

    def _match_category(self, data: Dict[str, Any]) -> Optional[str]:
        eid = str(data.get("id") or "")
        text = (eid + " " + str(data.get("name") or "")).lower()
        if KEEP_TGA_PATTERN.search(text):
            return None
        for label, pattern in NON_TGA_RULES:
            if re.search(pattern, text):
                return label
        part_type = (data.get("params") or {}).get("part_type")
        if part_type in ("cable_fixing", "seal") and not data.get("install"):
            return "Sonstiges Befestigungs-/Dichtmaterial"
        return None

    def _scan_usages(self) -> Dict[str, List[str]]:
        """Find where each tga-component:* ref is used across house/tga, documents, trees and assemblies."""
        found: Dict[str, List[str]] = {}
        scan_globs = [
            ("house", os.path.join(self._home, "house", "tga", "**", "*.json")),
            ("document", os.path.join(self._home, "catalog", "documents", "*.json")),
            ("tree", os.path.join(self._home, "catalog", "tga-trees", "*.json")),
            ("assembly", os.path.join(self._tga_dir, "*.json")),
        ]
        ref_re = re.compile(r"tga-component:[a-z0-9]+(?:-[a-z0-9]+)*")
        for kind, pattern in scan_globs:
            for path in glob.glob(pattern, recursive=True):
                rel = os.path.relpath(path, self._home).replace("\\", "/")
                own_ref = "tga-component:" + os.path.basename(path)[:-5] if kind == "assembly" else ""
                try:
                    raw = open(path, encoding="utf-8").read()
                except OSError:
                    continue
                for ref in sorted(set(ref_re.findall(raw))):
                    if ref == own_ref:
                        continue
                    found.setdefault(ref, []).append(f"{kind}:{rel}")
        return found

    @staticmethod
    def _read_json(path: str) -> Any:
        try:
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)
        except Exception as exc:
            logger.warning("Failed to read %s: %s", path, exc)
            return None


def main() -> None:
    """CLI entry point: print non-TGA candidates as JSON or Markdown table."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description="Classify non-TGA candidates in tga-components.")
    parser.add_argument("--home", default="homes/original", help="Path to home directory.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output as JSON.")
    args = parser.parse_args()

    rows = NonTgaClassifier(args.home).classify()
    if args.as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    print(f"Kandidaten in {args.home}: {len(rows)}\n")
    current_cat = None
    for row in rows:
        if row["category"] != current_cat:
            current_cat = row["category"]
            print(f"\n### {current_cat}")
            print("| ID | Name | install | catalog_material | Verwendungen |")
            print("|---|---|---:|---|---|")
        usage_str = ", ".join(row["usages"]) if row["usages"] else "–"
        print(f"| `{row['id']}` | {row['name']} | {'ja' if row['has_install'] else 'nein'} | "
              f"`{row['catalog_material']}` | {usage_str} |")


if __name__ == "__main__":
    main()
