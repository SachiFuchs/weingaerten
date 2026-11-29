"""Verifies IFC4 completeness via STEP validation and full sandbox roundtrip comparison."""
import logging
import os
import shutil
import tempfile
from typing import Any, Dict, List

from ..model.model_cache import ModelCache
from ..queries.bill_of_materials import BillOfMaterials
from ..queries.element_counter import COUNT_KEYS, ElementCounter
from ..queries.house_summary import HouseSummary
from .ifc_catalog_collector import IfcCatalogCollector
from .ifc_importer import IfcImporter
from .step_parser import StepParser

logger = logging.getLogger(__name__)


class IfcCompletenessChecker:
    """Tests an `.ifc` file for STEP/IFC4 validity and 100% functional completeness against a reference model."""

    @classmethod
    def check(cls, ifc_text: str, reference_model: Dict[str, Any]) -> Dict[str, Any]:
        """Compare a sandbox-imported IFC model against `reference_model` across STEP, VALIDATE, HOUSE and BOM."""
        parsed = StepParser.parse(ifc_text)
        step_check = StepParser.validate_structure(parsed)
        checks: List[Dict[str, Any]] = [
            cls._row("STEP", "IFC4 STEP-Integrität", True, step_check["ok"], step_check["ok"]),
            cls._row("STEP", "Offene #Referenzen", 0, step_check["dangling_refs"], step_check["dangling_refs"] == 0),
        ]
        payload = IfcImporter.extract_payload(ifc_text, reference_model.get("elements"))
        if "error" in payload:
            checks.append(cls._row("Import", "IFC Payload lesen", "ok", payload["error"], False))
            return cls._finish(step_check, checks)
        reimported = cls._load_in_sandbox(payload, reference_model["home"])
        scope = (payload.get("catalog") or {}).get("scope") or "used"
        cls._compare_validate(reference_model, reimported, checks, scope)
        cls._compare_house(reference_model, reimported, checks)
        cls._compare_bom(reference_model, reimported, checks)
        return cls._finish(step_check, checks)

    @staticmethod
    def _load_in_sandbox(payload: Dict[str, Any], ref_home: str) -> Dict[str, Any]:
        tmp = tempfile.mkdtemp(prefix="wg-ifc-check-")
        try:
            for sub in ("schema", "reference"):
                src = os.path.join(ref_home, "catalog", sub)
                if os.path.isdir(src):
                    shutil.copytree(src, os.path.join(tmp, "catalog", sub))
            IfcImporter._write_payload(payload, tmp, overwrite_catalog=True)
            return ModelCache.load_and_compute(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @classmethod
    def _compare_validate(cls, ref: Dict[str, Any], imp: Dict[str, Any],
                          checks: List[Dict[str, Any]], scope: str) -> None:
        checks.append(cls._row("VALIDATE", "Modell gültig (0 Fehler)", len(ref["errors"]),
                               len(imp["errors"]), len(ref["errors"]) == len(imp["errors"])))
        checks.append(cls._row("VALIDATE", "Warnungen", len(ref["warnings"]),
                               len(imp["warnings"]), len(ref["warnings"]) == len(imp["warnings"])))
        ref_counts = ElementCounter.counts(ref)
        imp_counts = ElementCounter.counts(imp)
        used_counts: Dict[str, int] = {}
        if scope == "used":
            used = IfcCatalogCollector.collect(ref, "used")["elements"]
            used_counts = {k: 0 for k in COUNT_KEYS.values()}
            for uref in used:
                used_counts[COUNT_KEYS[uref.split(":")[0]]] += 1
        for key, exp_val in ref_counts.items():
            act_val = imp_counts.get(key)
            if scope == "used" and key in used_counts:
                exp_used = used_counts[key]
                checks.append(cls._row("Zähler (verwendet)", key, exp_used, act_val,
                                       isinstance(act_val, int) and act_val >= exp_used))
            else:
                checks.append(cls._row("Zähler", key, exp_val, act_val, exp_val == act_val))

    @classmethod
    def _compare_house(cls, ref: Dict[str, Any], imp: Dict[str, Any], checks: List[Dict[str, Any]]) -> None:
        h_ref = HouseSummary(ref).build()
        h_imp = HouseSummary(imp).build()
        checks.append(cls._row("HOUSE", "Haus-ID", h_ref["id"], h_imp["id"], h_ref["id"] == h_imp["id"]))
        checks.append(cls._row("HOUSE", "BBox", h_ref["bbox"], h_imp["bbox"],
                               cls._approx_equal(h_ref["bbox"], h_imp["bbox"])))
        f_ref = (h_ref.get("foundation") or {}).get("volume")
        f_imp = (h_imp.get("foundation") or {}).get("volume")
        checks.append(cls._row("HOUSE", "Bodenplatte Volumen", f_ref, f_imp, cls._approx_equal(f_ref, f_imp)))
        checks.append(cls._row("HOUSE", "Schächte", len(h_ref["shafts"]), len(h_imp["shafts"]),
                               len(h_ref["shafts"]) == len(h_imp["shafts"])))
        for sys_key in ("waste_water", "water_supply", "electrical", "installation"):
            r_sys, i_sys = h_ref.get(sys_key), h_imp.get(sys_key)
            checks.append(cls._row("TGA", sys_key, bool(r_sys), bool(i_sys), bool(r_sys) == bool(i_sys)))
            if isinstance(r_sys, dict) and isinstance(i_sys, dict):
                for sub_key in ("runs", "parts", "terminals", "penetrations"):
                    if sub_key in r_sys:
                        checks.append(cls._row("TGA", "%s.%s" % (sys_key, sub_key), len(r_sys[sub_key]),
                                               len(i_sys.get(sub_key) or []),
                                               len(r_sys[sub_key]) == len(i_sys.get(sub_key) or [])))

    @classmethod
    def _compare_bom(cls, ref: Dict[str, Any], imp: Dict[str, Any], checks: List[Dict[str, Any]]) -> None:
        b_ref = BillOfMaterials(ref).build()
        b_imp = BillOfMaterials(imp).build()
        for key, exp_val in (b_ref.get("totals") or {}).items():
            act_val = (b_imp.get("totals") or {}).get(key)
            checks.append(cls._row("BOM", "totals.%s" % key, exp_val, act_val, cls._approx_equal(exp_val, act_val)))
        checks.append(cls._row("BOM", "Material-Positionen", len(b_ref["materials"]), len(b_imp["materials"]),
                               len(b_ref["materials"]) == len(b_imp["materials"])))
        checks.append(cls._row("BOM", "Bauteil-Positionen", len(b_ref["components"]), len(b_imp["components"]),
                               len(b_ref["components"]) == len(b_imp["components"])))

    @staticmethod
    def _approx_equal(a: Any, b: Any, tol: float = 0.002) -> bool:
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return abs(float(a) - float(b)) <= tol
        if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            return all(IfcCompletenessChecker._approx_equal(x, y, tol) for x, y in zip(a, b))
        return a == b

    @staticmethod
    def _row(category: str, name: str, expected: Any, actual: Any, ok: bool) -> Dict[str, Any]:
        return {"category": category, "name": name, "expected": expected, "actual": actual, "ok": bool(ok)}

    @staticmethod
    def _finish(step_check: Dict[str, Any], checks: List[Dict[str, Any]]) -> Dict[str, Any]:
        passed = sum(1 for row in checks if row["ok"])
        total = len(checks)
        pct = round((passed / total) * 100.0, 1) if total else 0.0
        return {
            "ok": passed == total,
            "score_pct": pct,
            "step_check": step_check,
            "checks": checks,
            "summary": {"passed": passed, "failed": total - passed, "total": total},
        }
