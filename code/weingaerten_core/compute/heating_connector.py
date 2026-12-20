"""Connects floor heating circuit feeds to the matching ports of their TGA manifold part."""
import logging
from typing import Any, Dict, List, Optional

from ..constants import TOLERANCE
from .heating_builder import HeatingBuilder

logger = logging.getLogger(__name__)


class HeatingConnector:
    """Snaps storey heating feeds to TGA manifold ports and marks those ports connected."""

    def __init__(self, model: Dict[str, Any]) -> None:
        """Args:
            model: computed model containing `storeys_out` and `installation`.
        """
        self._model = model

    def connect(self) -> None:
        """Connect all storey floor-heating circuits whose manifold references a TGA part."""
        installation = self._model.get("installation")
        if not isinstance(installation, dict):
            return
        parts_by_id = {p["id"]: p for p in installation.get("parts") or [] if isinstance(p, dict) and p.get("id")}
        connected_any = False
        for storey in self._model.get("storeys_out") or []:
            heating = storey.get("heating")
            if not isinstance(heating, dict):
                continue
            part_id = (heating.get("manifold") or {}).get("part")
            part = parts_by_id.get(part_id) if part_id else None
            if part is None:
                continue
            if self._connect_heating(storey.get("id") or "", heating, part):
                connected_any = True
        if connected_any:
            installation["open_ports"] = sum(
                1 for p in installation.get("parts") or [] for q in p.get("ports") or [] if q.get("status") == "open"
            )

    def _connect_heating(self, storey_id: str, heating: Dict[str, Any], part: Dict[str, Any]) -> bool:
        ports_by_id = {q["id"]: q for q in part.get("ports") or [] if isinstance(q, dict) and q.get("id")}
        pipe_z = float(heating["z"])
        changed = False
        for circuit in heating.get("circuits") or []:
            cid = circuit.get("id")
            if not cid:
                continue
            circuit_changed = False
            for feed_key, suffix in (("feed_supply", "vl"), ("feed_return", "rl")):
                port = ports_by_id.get("%s%s" % (cid, suffix))
                if port is None or not circuit.get(feed_key):
                    continue
                port_pos = [float(v) for v in port["position"]]
                circuit[feed_key] = self._attach_feed(circuit[feed_key], port_pos, pipe_z)
                port["status"] = "connected"
                port["connected_to"] = "%s.%s" % (storey_id, cid)
                circuit_changed = True
            if circuit_changed:
                circuit["length_feed"] = (
                    HeatingBuilder._length3(circuit["feed_supply"]) + HeatingBuilder._length3(circuit["feed_return"])
                )
                circuit["length"] = circuit["length_field"] + circuit["length_feed"]
                changed = True
        if changed:
            heating["length"] = sum(c["length"] for c in heating.get("circuits") or [])
            logger.debug("connected heating circuits of %s to manifold part %s", storey_id, part.get("id"))
        return changed

    @staticmethod
    def _attach_feed(feed: List[List[float]], port_pos: List[float], pipe_z: float) -> List[List[float]]:
        # Replace the old vertical riser with a straight riser from the exact TGA port up to pipe_z.
        rest = list(feed)
        if len(rest) >= 2 and abs(rest[0][2] - pipe_z) > TOLERANCE:
            rest = rest[1:]
        top = [port_pos[0], port_pos[1], pipe_z]
        if rest and abs(rest[0][0] - top[0]) <= TOLERANCE and abs(rest[0][1] - top[1]) <= TOLERANCE:
            rest = rest[1:]
        if abs(port_pos[2] - pipe_z) > TOLERANCE:
            return [port_pos, top] + rest
        return [port_pos] + rest
