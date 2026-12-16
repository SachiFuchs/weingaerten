"""CEILING_FLOOR_SAVE: atomically assigns or clears `floor_ref` on one ceiling."""
import copy
import logging
import os
from typing import Any, Dict, Optional

from ..constants import ID_RE, TOLERANCE
from ..model.model_cache import ModelCache
from ..model.model_loader import ModelLoader
from .json_file_writer import JsonFileWriter

logger = logging.getLogger(__name__)


class CeilingFloorEditor:
    """Updates `floor_ref` of a ceiling under the cache lock with optimistic concurrency (`expected`)."""

    def __init__(self, cache: ModelCache) -> None:
        self._cache = cache

    def save(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and save `floor_ref` for `{storey, ceiling, expected, floor_ref}`."""
        storey_id = request.get("storey")
        ceiling_id = request.get("ceiling")
        if not (isinstance(storey_id, str) and ID_RE.match(storey_id)
                and isinstance(ceiling_id, str) and ID_RE.match(ceiling_id)):
            return {"error": "ungültige Geschoss- oder Decken-ID"}
        if "expected" not in request or "floor_ref" not in request:
            return {"error": "expected und floor_ref sind erforderlich"}
        expected = request.get("expected")
        target = request.get("floor_ref")
        if expected is not None and not self._valid_ref_shape(expected):
            return {"error": "expected hat ungültiges Format"}
        if target is not None and not self._valid_ref_shape(target):
            return {"error": "floor_ref muss null oder {storey, floor} sein"}

        home = self._cache.home()
        if not home:
            return {"error": "WEINGAERTEN_HOME nicht gesetzt"}

        with self._cache.lock:
            sig_before = ModelLoader.file_signature(home)
            model = ModelCache.load_and_compute(home)
            storey_ref = "storey:" + storey_id
            if storey_ref not in model["storeys"]:
                return {"error": "unbekanntes Geschoss: %s" % storey_id}
            storey = copy.deepcopy(model["storeys"][storey_ref])
            ceiling = self._find_ceiling(storey, ceiling_id)
            if ceiling is None:
                return {"error": "unbekannte Decke: %s" % ceiling_id}
            current = ceiling.get("floor_ref")
            if current != expected:
                return {"error": "Fußbodenzuordnung wurde zwischenzeitlich geändert – bitte Seite neu laden"}
            if target is not None:
                err = self._validate_target(model, storey_id, target)
                if err:
                    return {"error": err}
                ceiling["floor_ref"] = {"storey": target["storey"], "floor": target["floor"]}
            else:
                ceiling.pop("floor_ref", None)
            if ModelLoader.file_signature(home) != sig_before:
                return {"error": "Dateien wurden extern geändert – bitte neu laden"}
            path = os.path.join(home, "house", "storeys", storey_id + ".json")
            JsonFileWriter.write(path, storey)
            self._cache.invalidate()
            logger.debug("saved floor_ref for %s.%s -> %r", storey_id, ceiling_id, ceiling.get("floor_ref"))
            return {"storey": storey_id, "ceiling": ceiling_id, "floor_ref": ceiling.get("floor_ref")}

    @staticmethod
    def _valid_ref_shape(value: Any) -> bool:
        return (isinstance(value, dict) and set(value.keys()) == {"storey", "floor"}
                and isinstance(value.get("storey"), str) and bool(ID_RE.match(value["storey"]))
                and isinstance(value.get("floor"), str) and bool(ID_RE.match(value["floor"])))

    @staticmethod
    def _find_ceiling(storey: Dict[str, Any], ceiling_id: str) -> Optional[Dict[str, Any]]:
        matches = [c for c in (storey.get("ceilings") or []) if isinstance(c, dict) and c.get("id") == ceiling_id]
        return matches[0] if len(matches) == 1 else None

    @staticmethod
    def _validate_target(model: Dict[str, Any], storey_id: str, target: Dict[str, str]) -> Optional[str]:
        storeys = model.get("storeys_out") or []
        cur = next((s for s in storeys if s["id"] == storey_id), None)
        if cur is None:
            return "Geschoss nicht berechnet: %s" % storey_id
        elev = float(cur.get("elevation", 0.0))
        higher = [s for s in storeys if float(s.get("elevation", 0.0)) > elev + TOLERANCE]
        if not higher:
            return "kein nächsthöheres Geschoss vorhanden"
        next_elev = min(float(s.get("elevation", 0.0)) for s in higher)
        next_storeys = [s for s in higher if abs(float(s.get("elevation", 0.0)) - next_elev) <= TOLERANCE]
        if len(next_storeys) != 1:
            return "kein eindeutig nächsthöheres Geschoss vorhanden"
        nxt = next_storeys[0]
        if target["storey"] != nxt["id"]:
            return "Fußboden muss im eindeutig nächsthöheren Geschoss '%s' liegen" % nxt["id"]
        floor_ids = [f["id"] for f in nxt.get("floors") or []]
        if target["floor"] not in floor_ids:
            return "unbekannter Fußboden '%s' im Geschoss '%s'" % (target["floor"], nxt["id"])
        return None
