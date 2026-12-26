"""FOUNDATION_CHECK and FOUNDATION_SAVE: validation and atomic persistence for `house.foundation`."""
import copy
import logging
import os
from typing import Any, Dict, Optional

from ..compute.foundation_checks import FoundationChecks
from ..compute.model_computer import ModelComputer
from ..model.model_cache import ModelCache
from ..model.model_loader import ModelLoader
from ..model.model_revision import ModelRevision
from .json_file_writer import JsonFileWriter

logger = logging.getLogger(__name__)

EDITABLE_KEYS = ("site", "zones", "footings")


class FoundationEditor:
    """Validates drafts (read-only) and atomically saves foundation edits to `house/house.json`."""

    def __init__(self, cache: ModelCache) -> None:
        """Args:
            cache: shared model cache providing the home directory and write lock.
        """
        self._cache = cache

    def check(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Run read-only candidate computation and plausibility checks on a foundation draft."""
        home = self._cache.home()
        if not home:
            return {"error": "WEINGAERTEN_HOME nicht gesetzt"}
        with self._cache.lock:
            current = ModelCache.load_and_compute(home)
            candidate, err = self._simulate(home, current, request)
            if err:
                return {"valid": False, "errors": [err], "checks": []}
            new_errs = self._new_errors(current, candidate)
            checks = FoundationChecks.evaluate(candidate)
            found = candidate.get("foundation") or {}
            return {
                "valid": not new_errs,
                "errors": ["%s: %s" % (e["where"], e["message"]) for e in new_errs],
                "checks": checks,
                "area": round(float(found.get("area") or 0.0), 4),
                "zones": len(found.get("zones") or []),
                "footings": len(found.get("footings") or []),
            }

    def save(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and atomically persist `site`, `zones` and `footings` in `house/house.json`."""
        expected = request.get("expected")
        if not isinstance(expected, str) or not expected:
            return {"error": "Modellrevision (expected) fehlt"}
        home = self._cache.home()
        if not home:
            return {"error": "WEINGAERTEN_HOME nicht gesetzt"}

        with self._cache.lock:
            sig_before = ModelLoader.file_signature(home)
            current = ModelCache.load_and_compute(home)
            if ModelRevision.compute(current) != expected:
                return {"error": "Modellrevision ist veraltet – bitte Seite neu laden"}
            candidate, err = self._simulate(home, current, request)
            if err:
                return {"error": err}
            new_errs = self._new_errors(current, candidate)
            if new_errs:
                return {
                    "error": new_errs[0]["message"],
                    "errors": ["%s: %s" % (e["where"], e["message"]) for e in new_errs],
                }
            if ModelLoader.file_signature(home) != sig_before:
                return {"error": "Hausdatei wurde parallel geändert – Speichern abgebrochen"}
            house_path = os.path.join(home, "house", "house.json")
            JsonFileWriter.write(house_path, candidate["house"])
            self._cache.invalidate()
            logger.info("saved foundation planning data to %s", house_path)
            return {
                "ok": True,
                "revision": ModelRevision.compute(candidate),
                "checks": FoundationChecks.evaluate(candidate),
            }

    @staticmethod
    def _simulate(home: str, current: Dict[str, Any], request: Dict[str, Any]) -> tuple:
        if not isinstance(current.get("house"), dict) or not isinstance(current["house"].get("foundation"), dict):
            return None, "house.foundation fehlt im Modell"
        candidate = ModelLoader(home).load()
        foundation = copy.deepcopy(candidate["house"]["foundation"])
        for key in EDITABLE_KEYS:
            if key not in request:
                continue
            val = request[key]
            if val is None:
                foundation.pop(key, None)
            elif key == "site":
                if not isinstance(val, dict):
                    return None, "site muss ein Objekt sein"
                foundation["site"] = copy.deepcopy(val)
            else:
                if not isinstance(val, list):
                    return None, "%s muss eine Liste sein" % key
                if val:
                    foundation[key] = copy.deepcopy(val)
                else:
                    foundation.pop(key, None)
        candidate["house"]["foundation"] = foundation
        ModelComputer(candidate).compute()
        return candidate, None

    @staticmethod
    def _new_errors(current: Dict[str, Any], candidate: Dict[str, Any]) -> list:
        before = {(e["where"], e["message"]) for e in current.get("errors") or []}
        return [e for e in candidate.get("errors") or [] if (e["where"], e["message"]) not in before]
