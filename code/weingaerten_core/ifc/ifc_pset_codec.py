"""Encodes and decodes IFC4 PropertySets (`Pset_Weingaerten_*`) for human inspection and lossless roundtrip."""
import json
import logging
from typing import Any, Dict, List, Optional, Sequence

from .ifc_guid import IfcGuid
from .step_writer import StepWriter

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1800


class IfcPsetCodec:
    """Attaches and extracts `IfcPropertySet` blocks (human-readable fields + chunked JSON payloads)."""

    @classmethod
    def attach(cls, writer: StepWriter, owner_history: int, target_ids: Sequence[int],
               pset_name: str, properties: Optional[Dict[str, Any]] = None,
               json_payload: Any = None, guid_key: str = "") -> Optional[int]:
        """Write an `IfcPropertySet` and link it to `target_ids` via `IfcRelDefinesByProperties`."""
        if not target_ids:
            return None
        prop_ids: List[Tuple[str, int]] = []  # type: ignore[name-defined]
        for key, value in (properties or {}).items():
            if value is not None:
                prop_ids.append(writer.ref(cls._single_value(writer, str(key), value)))
        if json_payload is not None:
            encoded = json.dumps(json_payload, ensure_ascii=False, separators=(",", ":"))
            chunks = [encoded[i:i + CHUNK_SIZE] for i in range(0, len(encoded), CHUNK_SIZE)] or [""]
            prop_ids.append(writer.ref(cls._single_value(writer, "JsonCount", len(chunks))))
            for index, chunk in enumerate(chunks):
                prop_ids.append(writer.ref(cls._single_value(writer, "Json_%d" % index, chunk)))
        if not prop_ids:
            return None
        seed = guid_key or ("%s:%s" % (pset_name, target_ids[0]))
        pset_id = writer.add("IFCPROPERTYSET", IfcGuid.from_key("pset:" + seed),
                             writer.ref(owner_history), pset_name, None, prop_ids)
        writer.add("IFCRELDEFINESBYPROPERTIES", IfcGuid.from_key("relpset:" + seed),
                   writer.ref(owner_history), None, None,
                   [writer.ref(tid) for tid in target_ids], writer.ref(pset_id))
        return pset_id

    @staticmethod
    def _single_value(writer: StepWriter, name: str, value: Any) -> int:
        if isinstance(value, bool):
            wrapped = writer.typed("IFCBOOLEAN", value)
        elif isinstance(value, int):
            wrapped = writer.typed("IFCINTEGER", value)
        elif isinstance(value, float):
            wrapped = writer.typed("IFCREAL", value)
        elif isinstance(value, str):
            type_name = "IFCTEXT" if len(value) > 255 else "IFCLABEL"
            wrapped = writer.typed(type_name, value)
        else:
            wrapped = writer.typed("IFCTEXT", json.dumps(value, ensure_ascii=False))
        return writer.add("IFCPROPERTYSINGLEVALUE", name, None, wrapped, None)

    @staticmethod
    def read_psets(parsed: Dict[str, Any]) -> Dict[int, Dict[str, Dict[str, Any]]]:
        """Extract `{target_entity_id: {pset_name: {prop_name: value}}}` from parsed STEP entities."""
        entities = parsed["entities"]
        props_by_id: Dict[int, tuple] = {}
        for eid, (etype, args) in entities.items():
            if etype == "IFCPROPERTYSINGLEVALUE" and len(args) >= 3 and isinstance(args[0], str):
                raw_val = args[2]
                if isinstance(raw_val, tuple) and len(raw_val) >= 3 and raw_val[0] == "_step_typed":
                    raw_val = raw_val[2]
                props_by_id[eid] = (args[0], raw_val)
        result: Dict[int, Dict[str, Dict[str, Any]]] = {}
        for _, (etype, args) in entities.items():
            if etype != "IFCRELDEFINESBYPROPERTIES" or len(args) < 6:
                continue
            pset_ref = args[5]
            if not (isinstance(pset_ref, tuple) and pset_ref[0] == "_step_ref"):
                continue
            pset_ent = entities.get(pset_ref[1])
            if not pset_ent or pset_ent[0] != "IFCPROPERTYSET":
                continue
            pset_name = pset_ent[1][2] or ""
            pset_dict: Dict[str, Any] = {}
            for p_ref in pset_ent[1][4] or ():
                if isinstance(p_ref, tuple) and p_ref[0] == "_step_ref" and p_ref[1] in props_by_id:
                    k, v = props_by_id[p_ref[1]]
                    pset_dict[k] = v
            for rel_obj in args[4] or ():
                if isinstance(rel_obj, tuple) and rel_obj[0] == "_step_ref":
                    result.setdefault(rel_obj[1], {})[pset_name] = pset_dict
        return result

    @staticmethod
    def decode_json(pset: Dict[str, Any]) -> Optional[Any]:
        """Reassemble a chunked JSON payload from a decoded PropertySet dict."""
        if "JsonCount" not in pset:
            return None
        count = int(pset["JsonCount"])
        parts = [str(pset.get("Json_%d" % i, "")) for i in range(count)]
        return json.loads("".join(parts))
