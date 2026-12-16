"""Shared helpers for building and merging catalog/materials entries from tga-components."""
import json
import logging
import re
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

IMPORTED_RE = re.compile(r"^(ean|obi|hornbach)-[0-9]*_[a-z0-9_-]+$")
CATEGORY_COLORS = {
    "Elektro/Elektronik": "#D9D9D9",
    "Entwässerung": "#9AA0A6",
    "Trinkwasser": "#4CAF7A",
    "Heizung": "#C8A14B",
    "Befestigung": "#8C939A",
}


def derive_material_category(tga: Dict[str, Any]) -> str:
    """Map a TGA component's DIN 276 / system_type to a standard material catalog category."""
    din = str(tga.get("din276") or "")
    sys_type = str(tga.get("system_type") or "").lower()
    if din == "411" or "abwasser" in sys_type:
        return "Entwässerung"
    if din == "412" or "trinkwasser" in sys_type or "sanit" in sys_type:
        return "Trinkwasser"
    if din in ("420", "430") or "heiz" in sys_type or "abgas" in sys_type or "lüft" in sys_type:
        return "Heizung"
    return "Elektro/Elektronik"


def sanitize_product(product: Any) -> Optional[Dict[str, Any]]:
    """Keep only schema-valid fields of a product block for catalog/materials."""
    if not isinstance(product, dict):
        return None
    out = json.loads(json.dumps(product))
    details = out.get("details")
    if isinstance(details, dict):
        cleaned = {k: v for k, v in details.items() if k in ("product_data", "dimensions_weight") and isinstance(v, list)}
        if cleaned:
            out["details"] = cleaned
        else:
            out.pop("details", None)
    return out


def build_material_from_tga(mat_id: str, tga: Dict[str, Any]) -> Dict[str, Any]:
    """Build a schema-valid material JSON dict from a tga-component dict."""
    category = derive_material_category(tga)
    mat: Dict[str, Any] = {
        "id": mat_id,
        "name": tga.get("name") or mat_id,
        "category": category,
        "appearance": {"color": CATEGORY_COLORS.get(category, "#CCCCCC")},
    }
    desc = tga.get("description") or tga.get("note")
    if isinstance(desc, str) and desc.strip():
        mat["description"] = desc.strip()
    if isinstance(tga.get("properties"), dict) and tga["properties"]:
        mat["properties"] = tga["properties"]
    if isinstance(tga.get("photos"), list) and tga["photos"]:
        mat["photos"] = list(tga["photos"])
    imported = [x for x in (tga.get("imported_from") or []) if isinstance(x, str) and IMPORTED_RE.match(x)]
    if imported:
        mat["imported_from"] = sorted(set(imported))
    product = sanitize_product(tga.get("product"))
    if product:
        mat["product"] = product
    return mat


def merge_tga_into_material(mat: Dict[str, Any], tga: Dict[str, Any]) -> bool:
    """Merge missing product offers, photos, properties and imported_from from tga into mat."""
    changed = False
    tga_prod = sanitize_product(tga.get("product"))
    if tga_prod:
        if not isinstance(mat.get("product"), dict):
            mat["product"] = tga_prod
            changed = True
        else:
            existing_offers = mat["product"].setdefault("offers", [])
            seen = {(o.get("supplier"), o.get("price"), o.get("date")) for o in existing_offers if isinstance(o, dict)}
            for offer in tga_prod.get("offers") or []:
                key = (offer.get("supplier"), offer.get("price"), offer.get("date"))
                if key not in seen:
                    existing_offers.append(offer)
                    seen.add(key)
                    changed = True
            for k in ("manufacturer", "model", "article_no", "ean", "url", "details"):
                if k in tga_prod and k not in mat["product"]:
                    mat["product"][k] = tga_prod[k]
                    changed = True
    for photo in tga.get("photos") or []:
        if photo not in (mat.get("photos") or []):
            mat.setdefault("photos", []).append(photo)
            changed = True
    for k, v in (tga.get("properties") or {}).items():
        if k not in (mat.get("properties") or {}):
            mat.setdefault("properties", {})[k] = v
            changed = True
    for imp in tga.get("imported_from") or []:
        if isinstance(imp, str) and IMPORTED_RE.match(imp) and imp not in (mat.get("imported_from") or []):
            mat.setdefault("imported_from", []).append(imp)
            changed = True
    return changed
