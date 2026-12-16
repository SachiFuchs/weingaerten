"""CEILING_JOISTS_SAVE: transactional, validated persistence of ceiling construction drafts."""
import copy
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

from ..compute.ceiling_contacts import CeilingContacts
from ..compute.model_computer import ModelComputer
from ..constants import ID_RE
from ..geometry.rect_ops import AREA_TOL, RectOps
from ..json_values import JsonValues
from ..model.model_cache import ModelCache
from ..model.model_loader import ModelLoader
from ..model.model_revision import ModelRevision
from .json_file_writer import JsonFileWriter

logger = logging.getLogger(__name__)

STOCK_TOL = 1e-4
GEOM_TOL = 1e-4
INVALID_KEYS = (
    "joists_invalid", "openings_invalid", "layer_overrides_invalid",
    "areas_invalid", "girders_invalid", "infill_invalid", "base_structure_invalid",
)


class CeilingJoistsEditor:
    """Validates and atomically saves ceiling construction changes under the model cache lock."""

    def __init__(self, cache: ModelCache) -> None:
        self._cache = cache

    def save(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Execute CEILING_JOISTS_SAVE; return `{storey, ceiling}` or `{error, errors?}`."""
        storey_id, ceiling_id = request.get("storey"), request.get("ceiling")
        expected = request.get("expected")
        if not (isinstance(storey_id, str) and ID_RE.match(storey_id)
                and isinstance(ceiling_id, str) and ID_RE.match(ceiling_id)):
            return {"error": "ungültige Geschoss- oder Decken-ID"}
        if not isinstance(expected, str) or not expected:
            return {"error": "Modellrevision (expected) fehlt"}
        if "joists" not in request:
            return {"error": "Feld joists fehlt (Objekt mit beams oder null erforderlich)"}
        joists_in = request.get("joists")
        if joists_in is not None and (not isinstance(joists_in, dict) or not isinstance(joists_in.get("beams"), list)):
            return {"error": "joists muss null oder ein Objekt mit expliziter beams-Liste sein"}

        home = self._cache.home()
        if not home:
            return {"error": "WEINGAERTEN_HOME nicht gesetzt"}

        with self._cache.lock:
            sig_before = ModelLoader.file_signature(home)
            current = ModelCache.load_and_compute(home)
            if ModelRevision.compute(current) != expected:
                return {"error": "Modellrevision ist veraltet – bitte Seite neu laden"}
            storey_ref = "storey:" + storey_id
            if storey_ref not in current["storeys"]:
                return {"error": "unbekanntes Geschoss: %s" % storey_id}
            storey = copy.deepcopy(current["storeys"][storey_ref])
            ceiling = self._find_ceiling(storey, ceiling_id)
            if ceiling is None:
                return {"error": "unbekannte Decke: %s" % ceiling_id}
            old_raw = copy.deepcopy(ceiling)
            old_computed = self._find_computed(current, storey_id, ceiling_id)
            if old_raw.get("joists") is not None and joists_in is None:
                return {"error": "Bestehende Balkenlage darf nicht mit joists=null entfernt werden (beams: [] verwenden)"}

            err = self._apply_fields(ceiling, request)
            if err:
                return {"error": err}

            candidate = ModelLoader(home).load()
            candidate["storeys"][storey_ref] = storey
            ModelComputer(candidate).compute()

            new_computed = self._find_computed(candidate, storey_id, ceiling_id)
            check_err = self._check_candidate(current, candidate, old_raw, old_computed, ceiling, new_computed, request)
            if check_err:
                return check_err
            if ModelLoader.file_signature(home) != sig_before:
                return {"error": "Geschossdatei wurde parallel geändert – Speichern abgebrochen"}

            path = os.path.join(home, "house", "storeys", storey_id + ".json")
            JsonFileWriter.write(path, storey)
            self._cache.invalidate()
            logger.debug("saved ceiling construction %s.%s", storey_id, ceiling_id)
            return {"storey": storey_id, "ceiling": ceiling_id}

    @staticmethod
    def _find_ceiling(storey: Dict[str, Any], ceiling_id: str) -> Optional[Dict[str, Any]]:
        matches = [c for c in (storey.get("ceilings") or []) if isinstance(c, dict) and c.get("id") == ceiling_id]
        return matches[0] if len(matches) == 1 else None

    @staticmethod
    def _find_computed(model: Dict[str, Any], storey_id: str, ceiling_id: str) -> Optional[Dict[str, Any]]:
        storey = next((s for s in model.get("storeys_out") or [] if s["id"] == storey_id), None)
        if storey is None:
            return None
        return next((c for c in storey.get("ceilings") or [] if c["id"] == ceiling_id), None)

    @staticmethod
    def _apply_fields(ceiling: Dict[str, Any], request: Dict[str, Any]) -> Optional[str]:
        joists_in = request.get("joists")
        if joists_in is None:
            ceiling.pop("joists", None)
        else:
            ceiling["joists"] = copy.deepcopy(joists_in)
        if "z" in request:
            if not JsonValues.is_number(request["z"]):
                return "Bezugshöhe z ist ungültig"
            ceiling["z"] = float(request["z"])
        if "layers" in request:
            if request["layers"] is None:
                ceiling.pop("layer_overrides", None)
            elif isinstance(request["layers"], list) and request["layers"]:
                ceiling["layer_overrides"] = copy.deepcopy(request["layers"])
            else:
                return "layers muss eine nicht-leere Liste sein"
        for key in ("openings", "areas", "girders"):
            if key in request:
                val = request[key]
                if val is None or val == []:
                    ceiling.pop(key, None)
                elif isinstance(val, list):
                    ceiling[key] = copy.deepcopy(val)
                else:
                    return "%s muss eine Liste sein" % key
        for key in ("infill", "base_structure"):
            if key in request:
                if request[key] is None:
                    ceiling.pop(key, None)
                elif isinstance(request[key], dict):
                    ceiling[key] = copy.deepcopy(request[key])
                else:
                    return "%s muss ein Objekt oder null sein" % key
        return None

    def _check_candidate(
        self,
        current: Dict[str, Any],
        candidate: Dict[str, Any],
        old_raw: Dict[str, Any],
        old_computed: Optional[Dict[str, Any]],
        new_raw: Dict[str, Any],
        new_computed: Optional[Dict[str, Any]],
        request: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        before = {(e["where"], e["message"]) for e in current["errors"]}
        new_errs = [e for e in candidate["errors"] if (e["where"], e["message"]) not in before]
        if new_errs:
            return {"error": new_errs[0]["message"], "errors": ["%s: %s" % (e["where"], e["message"]) for e in new_errs]}
        if new_computed is None:
            return {"error": "Decke konnte nicht berechnet werden"}
        for flag in INVALID_KEYS:
            if new_computed.get(flag):
                return {"error": "Ungültige Deckenkonstruktion (%s)" % flag}
        extra_errs = self._check_save_rules(candidate, old_raw, old_computed, new_raw, new_computed, request)
        if extra_errs:
            return {"error": extra_errs[0], "errors": extra_errs}
        return None

    def _check_save_rules(
        self,
        candidate: Dict[str, Any],
        old_raw: Dict[str, Any],
        old_computed: Optional[Dict[str, Any]],
        new_raw: Dict[str, Any],
        new_computed: Dict[str, Any],
        request: Dict[str, Any],
    ) -> List[str]:
        errors: List[str] = []
        old_beams = self._legacy_beam_signatures(old_raw, old_computed)
        new_joists = new_computed.get("joists")
        had_joists = old_raw.get("joists") is not None
        base_type = (new_computed.get("base_structure") or {}).get("type", "existing")
        old_base_type = (old_raw.get("base_structure") or {}).get("type", "existing")

        if new_joists and new_joists.get("explicit"):
            for beam in new_joists.get("beams") or []:
                is_legacy = self._matches_legacy(beam, old_beams)
                if not is_legacy:
                    if not had_joists and beam.get("area_id") is None and base_type != "wood":
                        errors.append("Neuer Balken '%s' ohne Bestandstragwerk benötigt Holzbestand oder Holzbereich"
                                      % beam["id"])
                    self._check_beam_stock(candidate, beam, errors)
                    sup = beam.get("supports") or [None, None]
                    free = beam.get("free_ends") or [False, False]
                    for idx in (0, 1):
                        if sup[idx] is None and not free[idx]:
                            errors.append("Balken '%s' Ende %d ist weder verbunden noch als frei markiert"
                                          % (beam["id"], idx + 1))

        if (request.get("base_structure") or {}).get("type") == "wood" and old_base_type != "wood":
            rem_area = float(new_computed.get("area_remainder", 0.0))
            rem_beams = [b for b in ((new_joists or {}).get("beams") or []) if b.get("area_id") is None]
            if rem_area > AREA_TOL and not rem_beams:
                errors.append("Wechsel zu Holzbalkendecke erfordert mindestens einen Balken auf der Restfläche")
        return errors

    @staticmethod
    def _check_beam_stock(model: Dict[str, Any], beam: Dict[str, Any], errors: List[str]) -> None:
        mat = model["elements"].get(beam["material"]) or {}
        stock = mat.get("timber_stock")
        if not isinstance(stock, dict):
            errors.append("Balken '%s': Material %s hat kein Katalogholz (timber_stock)" % (beam["id"], beam["material"]))
            return
        sw, sh, sl = float(stock.get("width", 0)), float(stock.get("height", 0)), float(stock.get("length", 0))
        if abs(beam["width"] - sw) > STOCK_TOL or abs(beam["height"] - sh) > STOCK_TOL:
            errors.append("Balken '%s': Querschnitt entspricht nicht dem Katalogholz" % beam["id"])
        if beam["length"] > sl + STOCK_TOL:
            errors.append("Balken '%s': Länge %.2f m überschreitet Katalogholz-Maximallänge %.2f m"
                          % (beam["id"], beam["length"], sl))

    @staticmethod
    def _legacy_beam_signatures(old_raw: Dict[str, Any], old_computed: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not old_computed or not old_computed.get("joists"):
            return []
        was_explicit = bool(old_computed["joists"].get("explicit"))
        sigs: List[Dict[str, Any]] = []
        for b in old_computed["joists"].get("beams") or []:
            if was_explicit:
                # only an unmodified legacy beam that already had no supports/free_ends remains exempt
                sup = b.get("supports") or [None, None]
                free = b.get("free_ends") or [False, False]
                if any(s is not None for s in sup) or any(free):
                    continue
            rect, _ = RectOps.rect_from_polygon(b.get("polygon"))
            if rect is None:
                continue
            sigs.append({
                "rect": rect,
                "material": b.get("material") or old_computed["joists"]["material"],
                "width": float(b.get("width") or old_computed["joists"]["width"]),
                "height": float(b.get("height") or old_computed["joists"]["height"]),
                "z0": float(b.get("z0") if b.get("z0") is not None else old_computed["joists"]["z0"]),
            })
        return sigs

    @staticmethod
    def _matches_legacy(beam: Dict[str, Any], legacy_sigs: List[Dict[str, Any]]) -> bool:
        rect = beam.get("rect")
        if rect is None:
            rect, _ = RectOps.rect_from_polygon(beam.get("polygon"))
        if rect is None:
            return False
        for sig in legacy_sigs:
            if (sig["material"] == beam["material"]
                    and abs(sig["width"] - beam["width"]) <= GEOM_TOL
                    and abs(sig["height"] - beam["height"]) <= GEOM_TOL
                    and abs(sig["z0"] - beam["z0"]) <= GEOM_TOL
                    and all(abs(sig["rect"][i] - rect[i]) <= GEOM_TOL for i in range(4))):
                return True
        return False
