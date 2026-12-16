"""Guards IFC export against incomplete export of unsupported new ceiling constructs."""
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class CeilingIfcGuard:
    """Rejects IFC export with an object-specific message when unsupported ceiling features are present."""

    @staticmethod
    def blocker(model: Dict[str, Any]) -> Optional[str]:
        """Return an error string if any ceiling contains features not yet supported by IFC export, else None."""
        for storey_ref, storey in (model.get("storeys") or {}).items():
            sid = storey.get("id") or storey_ref
            for ceiling in storey.get("ceilings") or []:
                if not isinstance(ceiling, dict):
                    continue
                cid = ceiling.get("id") or "?"
                reason = CeilingIfcGuard._ceiling_reason(ceiling)
                if reason is not None:
                    logger.debug("IFC export blocked by %s.%s: %s", sid, cid, reason)
                    return "IFC-Export für Decke %s.%s wird noch nicht unterstützt: %s" % (sid, cid, reason)
        return None

    @staticmethod
    def _ceiling_reason(ceiling: Dict[str, Any]) -> Optional[str]:
        joists = ceiling.get("joists")
        if isinstance(joists, dict) and "beams" in joists:
            return "explizite Deckenbalken"
        if ceiling.get("openings"):
            return "Deckenöffnungen (openings)"
        if ceiling.get("layer_overrides"):
            return "lokale Deckenschichten (layer_overrides)"
        if ceiling.get("areas"):
            return "Deckenbereiche (areas)"
        if ceiling.get("girders"):
            return "deckeneigene Unterzüge (girders)"
        if ceiling.get("infill") is not None:
            return "Gefachfüllung (infill)"
        base = ceiling.get("base_structure")
        if isinstance(base, dict) and base.get("type") not in (None, "existing"):
            return "geändertes Bestandstragwerk (%s)" % base.get("type")
        return None
