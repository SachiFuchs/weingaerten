"""Matches Smart Home device types with catalog materials/TGA and creates missing entries."""
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from ..core_client import CoreClient
from .hue_catalog_models import HueCatalogModels

logger = logging.getLogger(__name__)


class SmartHomeCatalogSync:
    """Synchronizes discovered Smart Home device types with Weingärten materials and TGA."""

    def __init__(self, core: CoreClient) -> None:
        """Args:
            core: CoreClient used to query CATALOG and persist via SAVE.
        """
        self._core = core

    def load_catalog_index(self) -> Dict[str, List[Dict[str, Any]]]:
        """Fetch existing materials, tga-components and companies from Core."""
        if not self._core.available:
            return {"materials": [], "tga_components": [], "companies": []}
        elements = self._core.ask("CATALOG", full=True).get("elements", [])
        tga_raw = (self._core.ask("TGA_CATALOG") or {}).get("elements") or {}
        if isinstance(tga_raw, dict) and tga_raw:
            tga_list = [{"ref": ref, "element": val} for ref, val in tga_raw.items() if ref.startswith("tga-component:")]
        else:
            tga_list = [e for e in elements if e.get("ref", "").startswith("tga-component:")]
        return {
            "materials": [e for e in elements if e.get("ref", "").startswith("material:")],
            "tga_components": tga_list,
            "companies": [e for e in elements if e.get("ref", "").startswith("company:")],
        }

    def enrich_devices(self, devices: List[Dict[str, Any]],
                       manual_links: Dict[str, Dict[str, str]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Attach catalog match status to every device and return grouped device types."""
        index = self.load_catalog_index()
        type_map: Dict[str, Dict[str, Any]] = {}
        for dev in devices:
            key = self.type_key(dev.get("provider", "hue"), dev.get("model_id", ""), dev.get("product_name", ""))
            if key not in type_map:
                match = self._match_type(dev, key, index, manual_links.get(key, {}))
                type_map[key] = match
            type_map[key]["count"] += 1
            type_map[key]["device_names"].append(dev.get("name", ""))
            dev["type_key"] = key
            dev["catalog"] = {
                "material_ref": type_map[key]["material_ref"],
                "tga_ref": type_map[key]["tga_ref"],
                "complete": bool(type_map[key]["material_ref"] and type_map[key]["tga_ref"]),
            }
        return devices, list(type_map.values())

    def sync_device_type(self, spec: Dict[str, Any], create_material: bool = True,
                         create_tga: bool = True, existing_material_ref: str = "") -> Dict[str, Any]:
        """Create missing Material and/or TGA-Component (with 3D model) via Core SAVE."""
        if not self._core.available:
            raise RuntimeError("Weingärten-Core nicht verfügbar.")
        index = self.load_catalog_index()
        has_philips = any(c.get("ref") == "company:philips-hue" for c in index["companies"])
        is_signify = self._is_signify(spec)
        prefix = "hue" if is_signify else self.slugify(str(spec.get("manufacturer") or "smarthome").split()[0])
        raw_name = str(spec.get("product_name") or spec.get("category") or "geraet")
        model_part = str(spec.get("model_id") or "std")
        base_slug = raw_name if raw_name.lower().startswith(prefix) else "%s-%s" % (prefix, raw_name)
        slug = self.slugify(base_slug if model_part.lower() in base_slug.lower() else "%s-%s" % (base_slug, model_part))
        template = HueCatalogModels.build_template(
            str(spec.get("category") or "other"),
            str(spec.get("archetype") or ""),
            str(spec.get("product_name") or ""),
        )
        mat_ref = existing_material_ref.strip()
        created: List[str] = []
        if create_material and not mat_ref:
            mat_ref = "material:" + slug
            if not any(m.get("ref") == mat_ref for m in index["materials"]):
                mat_el = self._build_material(slug, spec, template, has_philips and is_signify)
                res = self._core.ask("SAVE", ref=mat_ref, element=mat_el, create=True)
                if isinstance(res, dict) and "error" in res:
                    raise RuntimeError("Material konnte nicht angelegt werden: %s" % res["error"])
                created.append(mat_ref)
        tga_ref = ""
        if create_tga:
            tga_ref = "tga-component:" + slug
            if not any(t.get("ref") == tga_ref for t in index["tga_components"]):
                tga_el = self._build_tga(slug, spec, template, mat_ref)
                res = self._core.ask("SAVE", ref=tga_ref, element=tga_el, create=True)
                if isinstance(res, dict) and "error" in res:
                    raise RuntimeError("TGA-Komponente konnte nicht angelegt werden: %s" % res["error"])
                created.append(tga_ref)
        logger.info("SmartHomeCatalogSync created %s for %s", created, spec.get("model_id"))
        return {"material_ref": mat_ref, "tga_ref": tga_ref, "created": created}

    def _match_type(self, dev: Dict[str, Any], key: str, index: Dict[str, List[Dict[str, Any]]],
                    saved: Dict[str, str]) -> Dict[str, Any]:
        mat_ref = saved.get("material_ref") or ""
        tga_ref = saved.get("tga_ref") or ""
        if mat_ref and not any(m.get("ref") == mat_ref for m in index["materials"]):
            mat_ref = ""
        if tga_ref and not any(t.get("ref") == tga_ref for t in index["tga_components"]):
            tga_ref = ""
        if not tga_ref:
            tga_ref = self._find_best_match(dev, index["tga_components"])
        if not mat_ref:
            mat_ref = self._find_best_match(dev, index["materials"])
        return {
            "type_key": key, "provider": dev.get("provider", "hue"),
            "model_id": dev.get("model_id", ""), "product_name": dev.get("product_name") or dev.get("name", ""),
            "manufacturer": dev.get("manufacturer", ""), "category": dev.get("category", "other"),
            "archetype": dev.get("archetype", ""), "material_ref": mat_ref, "tga_ref": tga_ref,
            "count": 0, "device_names": [],
        }

    @staticmethod
    def _is_signify(spec: Dict[str, Any]) -> bool:
        mfr = str(spec.get("manufacturer") or "").lower()
        pname = str(spec.get("product_name") or "").lower()
        model = str(spec.get("model_id") or "").lower()
        if any(tok in mfr or tok in model for tok in ("ikea", "tradfri", "tretakt", "inspelning", "osram", "ledvance", "innr")):
            return False
        return "signify" in mfr or "philips" in mfr or "hue" in pname or not mfr

    @classmethod
    def _find_best_match(cls, dev: Dict[str, Any], elements: List[Dict[str, Any]]) -> str:
        model_id = (dev.get("model_id") or "").lower().strip()
        for el in elements:
            data = el.get("element") or {}
            props = data.get("properties") or {}
            art = str((props.get("manufacturer_article_no") or {}).get("value") or "").lower()
            prod_art = str((data.get("product") or {}).get("article_no") or "").lower()
            if model_id and (art == model_id or prod_art == model_id or model_id in el.get("ref", "").lower()):
                return el["ref"]
        if not cls._is_signify(dev):
            return ""
        pname = (dev.get("product_name") or "").lower()
        arch = (dev.get("archetype") or "").lower()
        cat = (dev.get("category") or "").lower()
        # Strict category/type rules for existing Philips Hue materials (avoid false positives on generic words).
        rules = [
            (cat == "camera" or "camera" in pname, ("kamera", "camera", "ueberwa")),
            (cat == "sensor" and "contact" in pname, ("kontakt", "contact")),
            (cat == "switch" and "dimmer" in pname, ("dimmschalter", "dimmer")),
            (cat == "light" and arch in ("classic_bulb", "sultan_bulb") and ("color" in pname or "ambiance" in pname),
             ("color-ambiance", "color & ambiance", "color ambiance")),
            (cat == "light" and arch in ("classic_bulb", "sultan_bulb") and ("white" in pname or "essential" in pname),
             ("e27-led-lampe", "white e27")),
        ]
        for cond, tokens in rules:
            if not cond:
                continue
            for el in elements:
                hay = ((el.get("ref") or "") + " " + str((el.get("element") or {}).get("name") or "")).lower()
                if "hue" in hay and any(tok in hay for tok in tokens):
                    return el["ref"]
        return ""

    @classmethod
    def _display_name(cls, spec: Dict[str, Any]) -> str:
        pname = str(spec.get("product_name") or spec.get("model_id") or "Smart-Home-Gerät").strip()
        model_id = str(spec.get("model_id") or "").strip()
        if cls._is_signify(spec):
            base = pname if "hue" in pname.lower() else "Philips Hue " + pname
        else:
            mfr = str(spec.get("manufacturer") or "").split()[0]
            base = "%s %s" % (mfr, model_id or pname) if mfr and mfr.lower() not in (model_id or pname).lower() else (model_id or pname)
        return "%s (%s)" % (base, model_id) if model_id and model_id.lower() not in base.lower() else base

    @classmethod
    def _build_material(cls, slug: str, spec: Dict[str, Any], template: Dict[str, Any], has_philips: bool) -> Dict[str, Any]:
        pname = str(spec.get("product_name") or spec.get("model_id") or "Smart-Home-Gerät")
        model_id = str(spec.get("model_id") or "")
        product: Dict[str, Any] = {"model": pname}
        if has_philips:
            product["manufacturer"] = "company:philips-hue"
        if model_id:
            product["article_no"] = model_id
        props: Dict[str, Any] = {}
        if model_id:
            props["manufacturer_article_no"] = {"value": model_id, "unit": None, "source": "manual:hue-bridge"}
        return {
            "id": slug, "name": cls._display_name(spec),
            "category": "Elektro/Elektronik",
            "description": "Smart-Home-Gerät (%s, Modell %s) aus lokaler Hue Bridge übernommen." % (pname, model_id or "-"),
            "conductivity": None, "values_source": "aus lokaler Hue Bridge (CLIP API v2)",
            "product": product,
            "appearance": {"color": template["color"], "roughness": 0.4, "hatch": "none"},
            **({"properties": props} if props else {}),
        }

    @classmethod
    def _build_tga(cls, slug: str, spec: Dict[str, Any], template: Dict[str, Any], mat_ref: str) -> Dict[str, Any]:
        model_id = str(spec.get("model_id") or "")
        w, h, d = template["size"]
        props: Dict[str, Any] = {
            "width": {"value": w, "unit": "m", "source": "estimate:hue-template"},
            "height": {"value": h, "unit": "m", "source": "estimate:hue-template"},
            "depth": {"value": d, "unit": "m", "source": "estimate:hue-template"},
        }
        if model_id:
            props["manufacturer_article_no"] = {"value": model_id, "unit": None, "source": "manual:hue-bridge"}
        el: Dict[str, Any] = {
            "id": slug, "name": cls._display_name(spec),
            "class": "tga-class:terminal", "din276": "440", "system_type": "Smart Home",
            "params": {"terminal_type": template["terminal_type"], "mounting": template["mounting"],
                       "width": w, "height": h, "depth": d},
            "note": "Aus lokaler Philips Hue Bridge übernommen (Modell %s)." % (model_id or "-"),
            "properties": props,
            "install": {
                "trade": "electrical", "group": "Smart Home", "shape": "box", "size": [w, h, d],
                "ports": cls._default_ports(spec, d),
                "layout": {"model3d": {"version": 1, "active": True, "primitives": template["primitives"]}},
            },
        }
        if mat_ref:
            el["catalog_material"] = mat_ref
        return el

    @staticmethod
    def _default_ports(spec: Dict[str, Any], depth: float) -> List[Dict[str, Any]]:
        cat = str(spec.get("category") or "").lower()
        arch = str(spec.get("archetype") or "").lower()
        pname = str(spec.get("product_name") or "").lower()
        if cat == "plug":
            return [
                {"id": "p1", "pos": [0.0, 0.0, 0.0], "dir": [0.0, 0.0, -1.0], "line": "schuko", "dn": 16, "gender": "spigot"},
                {"id": "p2", "pos": [0.0, 0.0, depth], "dir": [0.0, 0.0, 1.0], "line": "schuko", "dn": 16, "gender": "socket"},
            ]
        if cat == "light":
            if "spot" in arch or "spot" in pname or "gu10" in pname:
                return [{"id": "p1", "pos": [0.0, 0.0, 0.0], "dir": [0.0, 0.0, -1.0], "line": "gu10", "dn": 10, "gender": "spigot"}]
            return [{"id": "p1", "pos": [0.0, 0.0, 0.0], "dir": [0.0, 0.0, -1.0], "line": "e27", "dn": 27, "gender": "spigot"}]
        if cat in ("bridge", "camera"):
            return [{"id": "p1", "pos": [0.0, 0.0, 0.0], "dir": [0.0, 0.0, -1.0], "line": "power", "dn": 2, "gender": "socket"}]
        return [{"id": "p1", "pos": [0.0, 0.0, 0.0], "dir": [0.0, 0.0, -1.0], "line": "other", "dn": 1, "gender": "any"}]

    @staticmethod
    def type_key(provider: str, model_id: str, product_name: str) -> str:
        """Build a stable lookup key per provider and device model."""
        raw = model_id.strip() or product_name.strip() or "unknown"
        return "%s:%s" % (provider.lower(), SmartHomeCatalogSync.slugify(raw))

    @staticmethod
    def slugify(text: str) -> str:
        """Convert arbitrary text to a Weingärten catalog ID matching ``^[a-z0-9]+(-[a-z0-9]+)*$``."""
        cleaned = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
        return cleaned[:64].strip("-") or "smart-home-geraet"
