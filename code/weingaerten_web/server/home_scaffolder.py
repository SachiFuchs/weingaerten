"""Scaffolds a new valid home folder with catalog template, house.json, storeys and instance.json."""
import json
import logging
import os
import shutil
from typing import Any, Dict, List, Optional, Tuple

from ..constants import ID_RE

logger = logging.getLogger(__name__)

DEFAULT_BASE_SLAB = "assembly:base-slab-bs1"
DEFAULT_EXT_WALL = "assembly:exterior-wall-ew1"
STANDARD_CATALOG_SUBS = (
    "schema", "reference", "materials", "assemblies", "classes",
    "components", "companies", "tga-classes", "tga-components", "tga-trees",
)
EMPTY_CATALOG_SUBS = ("documents", "photos")
MINIMAL_ASSEMBLIES = ("base-slab-bs1.json", "exterior-wall-ew1.json")


class HomeScaffolder:
    """Creates a minimal, schema-valid home directory ready for 3D and plan editing."""

    def __init__(self, template_home: str) -> None:
        """Args:
            template_home: existing home directory used as catalog/schema source (usually `homes/original`).
        """
        self._template = os.path.abspath(template_home)

    def create(self, target_dir: str, params: Dict[str, Any]) -> None:
        """Populate `target_dir` with catalog, `house.json`, storeys and `instance.json`.

        Args:
            target_dir: new (not yet existing) directory under `homes/`.
            params: validated parameters (`id`, `display_name`, `house_name`, `description`,
                `width`, `depth`, `eg_height`, `include_upper`, `og_height`, `include_basement`,
                `kg_height`, `catalog_mode`).
        """
        os.makedirs(target_dir, exist_ok=False)
        try:
            self._copy_catalog(target_dir, params["catalog_mode"])
            self._write_house_files(target_dir, params)
        except Exception:
            shutil.rmtree(target_dir, ignore_errors=True)
            raise

    def _copy_catalog(self, target_dir: str, mode: str) -> None:
        src_cat = os.path.join(self._template, "catalog")
        dst_cat = os.path.join(target_dir, "catalog")
        os.makedirs(dst_cat, exist_ok=True)
        if mode == "minimal":
            self._copy_minimal_catalog(src_cat, dst_cat)
            return
        for sub in STANDARD_CATALOG_SUBS:
            src_sub = os.path.join(src_cat, sub)
            dst_sub = os.path.join(dst_cat, sub)
            if os.path.isdir(src_sub):
                shutil.copytree(src_sub, dst_sub)
            else:
                os.makedirs(dst_sub, exist_ok=True)
        for sub in EMPTY_CATALOG_SUBS:
            os.makedirs(os.path.join(dst_cat, sub), exist_ok=True)
        self._strip_document_refs(dst_cat)

    def _copy_minimal_catalog(self, src_cat: str, dst_cat: str) -> None:
        for sub in ("schema", "reference"):
            src_sub = os.path.join(src_cat, sub)
            if os.path.isdir(src_sub):
                shutil.copytree(src_sub, os.path.join(dst_cat, sub))
        for sub in STANDARD_CATALOG_SUBS + EMPTY_CATALOG_SUBS:
            os.makedirs(os.path.join(dst_cat, sub), exist_ok=True)
        needed_materials, needed_companies = set(), set()
        for fname in MINIMAL_ASSEMBLIES:
            src_file = os.path.join(src_cat, "assemblies", fname)
            if not os.path.isfile(src_file):
                continue
            shutil.copy2(src_file, os.path.join(dst_cat, "assemblies", fname))
            data = self.read_json(src_file) or {}
            for layer in data.get("layers") or []:
                ref = layer.get("material", "")
                if isinstance(ref, str) and ref.startswith("material:"):
                    needed_materials.add(ref.split(":", 1)[1] + ".json")
        for mat_file in sorted(needed_materials):
            src_mat = os.path.join(src_cat, "materials", mat_file)
            if not os.path.isfile(src_mat):
                continue
            shutil.copy2(src_mat, os.path.join(dst_cat, "materials", mat_file))
            needed_companies.update(self._company_refs(self.read_json(src_mat)))
        for comp_file in sorted(needed_companies):
            src_comp = os.path.join(src_cat, "companies", comp_file)
            if os.path.isfile(src_comp):
                shutil.copy2(src_comp, os.path.join(dst_cat, "companies", comp_file))
        self._strip_document_refs(dst_cat)

    @staticmethod
    def _company_refs(element: Any) -> List[str]:
        refs: List[str] = []
        if not isinstance(element, dict):
            return refs
        prod = element.get("product")
        if isinstance(prod, dict):
            mfr = prod.get("manufacturer")
            if isinstance(mfr, str) and mfr.startswith("company:"):
                refs.append(mfr.split(":", 1)[1] + ".json")
            for offer in prod.get("offers") or []:
                sup = offer.get("supplier") if isinstance(offer, dict) else None
                if isinstance(sup, str) and sup.startswith("company:"):
                    refs.append(sup.split(":", 1)[1] + ".json")
        return refs

    @classmethod
    def _strip_document_refs(cls, catalog_dir: str) -> None:
        for sub in ("materials", "components", "tga-components", "assemblies"):
            folder = os.path.join(catalog_dir, sub)
            if not os.path.isdir(folder):
                continue
            for name in os.listdir(folder):
                if not name.endswith(".json"):
                    continue
                path = os.path.join(folder, name)
                data = cls.read_json(path)
                if not isinstance(data, dict):
                    continue
                changed = False
                if "documents" in data:
                    data.pop("documents", None)
                    changed = True
                prod = data.get("product")
                if isinstance(prod, dict):
                    if "documents" in prod:
                        prod.pop("documents", None)
                        changed = True
                    for offer in prod.get("offers") or []:
                        if isinstance(offer, dict) and "document" in offer:
                            offer.pop("document", None)
                            changed = True
                if changed:
                    cls.write_json(path, data)

    def _write_house_files(self, target_dir: str, params: Dict[str, Any]) -> None:
        house_dir = os.path.join(target_dir, "house")
        storeys_dir = os.path.join(house_dir, "storeys")
        os.makedirs(storeys_dir, exist_ok=True)
        for sub in ("parts", "runs", "terminals"):
            os.makedirs(os.path.join(house_dir, "tga", sub), exist_ok=True)
        width = float(params["width"])
        depth = float(params["depth"])
        eg_height = float(params["eg_height"])
        storey_refs: List[str] = ["storey:ground"]
        self.write_json(os.path.join(storeys_dir, "ground.json"),
                        self._build_storey("ground", "Erdgeschoss", 0.0, eg_height, width, depth))
        if params.get("include_upper"):
            og_height = float(params["og_height"])
            storey_refs.append("storey:upper")
            self.write_json(os.path.join(storeys_dir, "upper.json"),
                            self._build_storey("upper", "Obergeschoss", round(eg_height, 4), og_height, width, depth))
        if params.get("include_basement"):
            kg_height = float(params["kg_height"])
            storey_refs.append("storey:basement")
            self.write_json(os.path.join(storeys_dir, "basement.json"),
                            self._build_storey("basement", "Keller", round(-kg_height, 4), kg_height, width, depth))
        house_doc: Dict[str, Any] = {
            "id": params["id"], "name": params["house_name"],
            "foundation": {"assembly": DEFAULT_BASE_SLAB, "follow": "outline", "overhang": 0, "top": 0.0},
            "storeys": storey_refs,
        }
        if params.get("description"):
            house_doc["description"] = params["description"]
        self.write_json(os.path.join(house_dir, "house.json"), house_doc)
        self.write_json(os.path.join(house_dir, "instance.json"), {"display_name": params["display_name"]})

    @staticmethod
    def _build_storey(storey_id: str, name: str, elevation: float, height: float,
                      width: float, depth: float) -> Dict[str, Any]:
        walls = [
            {"id": "w-north", "name": "Außenwand Nord", "assembly": DEFAULT_EXT_WALL,
             "start": [0, 0], "end": [width, 0], "reference": "outside_face",
             "shape": {"kind": "rect"}, "outside": "left"},
            {"id": "w-east", "name": "Außenwand Ost", "assembly": DEFAULT_EXT_WALL,
             "start": [width, 0], "end": [width, depth], "reference": "outside_face",
             "shape": {"kind": "rect"}, "outside": "left"},
            {"id": "w-south", "name": "Außenwand Süd", "assembly": DEFAULT_EXT_WALL,
             "start": [width, depth], "end": [0, depth], "reference": "outside_face",
             "shape": {"kind": "rect"}, "outside": "left"},
            {"id": "w-west", "name": "Außenwand West", "assembly": DEFAULT_EXT_WALL,
             "start": [0, depth], "end": [0, 0], "reference": "outside_face",
             "shape": {"kind": "rect"}, "outside": "left"},
        ]
        return {"id": storey_id, "name": name, "elevation": elevation, "height": height, "walls": walls, "rooms": []}

    @staticmethod
    def parse_params(request: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[str]]:
        """Validate and normalize request fields for creating a new home."""
        home_id = str(request.get("id") or "").strip()
        display_name = str(request.get("display_name") or "").strip()
        house_name = str(request.get("house_name") or "").strip() or display_name
        description = str(request.get("description") or "").strip()
        catalog_mode = str(request.get("catalog_mode") or "standard").strip()
        if not ID_RE.match(home_id):
            return {}, "Ungültige Home-ID (nur Kleinbuchstaben, Ziffern und Bindestrich erlaubt)."
        if not display_name:
            return {}, "Anzeigename fehlt."
        if catalog_mode not in ("standard", "minimal"):
            return {}, "Ungültige Katalog-Vorlage."
        try:
            width, depth = float(request.get("width", 10.0)), float(request.get("depth", 8.0))
            eg_h = float(request.get("eg_height", 2.7))
            og_h = float(request.get("og_height", 2.5))
            kg_h = float(request.get("kg_height", 2.3))
        except (TypeError, ValueError):
            return {}, "Abmessungen müssen gültige Zahlen sein."
        if not (2.0 <= width <= 100.0 and 2.0 <= depth <= 100.0
                and all(1.8 <= h <= 10.0 for h in (eg_h, og_h, kg_h))):
            return {}, "Abmessungen außerhalb des zulässigen Bereichs (Breite/Tiefe 2–100 m, Höhe 1,8–10 m)."
        return {
            "id": home_id, "display_name": display_name, "house_name": house_name, "description": description,
            "width": round(width, 3), "depth": round(depth, 3), "eg_height": round(eg_h, 3),
            "include_upper": bool(request.get("include_upper", False)), "og_height": round(og_h, 3),
            "include_basement": bool(request.get("include_basement", False)), "kg_height": round(kg_h, 3),
            "catalog_mode": catalog_mode,
        }, None

    @staticmethod
    def read_json(path: str) -> Any:
        """Read a JSON file, returning None if missing or invalid."""
        if not os.path.isfile(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except Exception:
            return None

    @staticmethod
    def write_json(path: str, payload: Dict[str, Any]) -> None:
        """Write a JSON file with UTF-8 encoding and trailing newline."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")

    @classmethod
    def update_house_name(cls, home_dir: str, house_name: str) -> None:
        """Update `name` in `house/house.json` if the file exists."""
        path = os.path.join(home_dir, "house", "house.json")
        data = cls.read_json(path)
        if isinstance(data, dict):
            data["name"] = house_name
            cls.write_json(path, data)
