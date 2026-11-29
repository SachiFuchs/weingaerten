"""Collects catalog and TGA catalog entries referenced by a house (transitively) or the full catalog."""
import json
import logging
import os
import re
from typing import Any, Dict, Optional, Set

logger = logging.getLogger(__name__)

ALL_REF_RE = re.compile(
    r'"(material|assembly|class|component|company|document|tga-class|tga-component|tga-tree):([a-z0-9]+(?:-[a-z0-9]+)*)"'
)


class IfcCatalogCollector:
    """Extracts used (transitive closure) or full catalog entries plus `property-keys.json`."""

    @classmethod
    def collect(cls, model: Dict[str, Any], scope: str = "used") -> Dict[str, Any]:
        """Collect catalog elements for IFC export.

        Args:
            model: computed house model.
            scope: `"used"` (transitive closure from house + computed outputs) or `"full"`.

        Returns:
            Dict with `scope`, `elements`, `tga_elements`, and `property_keys`.
        """
        elements = model.get("elements") or {}
        tga = model.get("tga") or {}
        tga_elements = tga.get("elements") or {}
        if scope == "full":
            out_elements = {ref: dict(val) for ref, val in sorted(elements.items())}
            out_tga = {ref: dict(val) for ref, val in sorted(tga_elements.items())}
        else:
            out_elements, out_tga = cls._collect_used(model, elements, tga_elements)
        return {
            "scope": scope,
            "elements": out_elements,
            "tga_elements": out_tga,
            "property_keys": cls._load_property_keys(model.get("home")),
            "schemas": cls._load_schemas(model.get("home")),
        }

    @classmethod
    def _collect_used(cls, model: Dict[str, Any], elements: Dict[str, Any],
                      tga_elements: Dict[str, Any]) -> tuple:
        tga = model.get("tga") or {}
        seed_objects = [
            model.get("house"),
            model.get("storeys"),
            tga.get("runs"),
            tga.get("terminals"),
            tga.get("parts"),
            tga.get("penetrations"),
            model.get("foundation"),
            model.get("storeys_out"),
            model.get("shafts"),
            model.get("waste_water"),
            model.get("water_supply"),
            model.get("electrical"),
            model.get("installation"),
        ]
        pending: Set[str] = set()
        for obj in seed_objects:
            if obj is not None:
                pending |= cls._refs_in(obj)
        # include all tga-classes and pipe-fittings so FittingResolver works identically in target homes
        for ref, val in tga_elements.items():
            if ref.startswith("tga-class:") or (isinstance(val, dict) and val.get("class") == "tga-class:pipe-fitting"):
                pending.add(ref)
        seen: Set[str] = set()
        out_elements: Dict[str, Any] = {}
        out_tga: Dict[str, Any] = {}
        while pending:
            ref = pending.pop()
            if ref in seen:
                continue
            seen.add(ref)
            if ref in elements:
                out_elements[ref] = dict(elements[ref])
                pending |= cls._refs_in(elements[ref]) - seen
            elif ref in tga_elements:
                out_tga[ref] = dict(tga_elements[ref])
                pending |= cls._refs_in(tga_elements[ref]) - seen
        logger.debug("collected %d catalog + %d tga elements (used scope)", len(out_elements), len(out_tga))
        return dict(sorted(out_elements.items())), dict(sorted(out_tga.items()))

    @staticmethod
    def _refs_in(obj: Any) -> Set[str]:
        raw = json.dumps(obj, ensure_ascii=False)
        return {"%s:%s" % match for match in ALL_REF_RE.findall(raw)}

    @staticmethod
    def _load_property_keys(home: Optional[str]) -> Optional[Dict[str, Any]]:
        if not home:
            return None
        path = os.path.join(home, "catalog", "reference", "property-keys.json")
        if not os.path.isfile(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except Exception:
            return None

    @staticmethod
    def _load_schemas(home: Optional[str]) -> Dict[str, Any]:
        schemas: Dict[str, Any] = {}
        if not home:
            return schemas
        schema_dir = os.path.join(home, "catalog", "schema")
        if not os.path.isdir(schema_dir):
            return schemas
        for name in sorted(os.listdir(schema_dir)):
            if name.endswith(".schema.json"):
                try:
                    with open(os.path.join(schema_dir, name), "r", encoding="utf-8") as handle:
                        schemas[name] = json.load(handle)
                except Exception:
                    pass
        return schemas
