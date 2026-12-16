"""TGA assemblies (tga-component.assembly): optional main object, TGA/material parts and internal connections."""
import logging
from typing import Any, Dict, List, Optional, Set

from ..json_values import JsonValues

logger = logging.getLogger(__name__)

# taken from the main object when the assembly has no own value
INHERITED = ("install", "placement", "connection", "cut")


class TgaAssembly:
    """Resolves TGA assemblies against the TGA and material catalogs (no nesting of assemblies)."""

    def __init__(self, elements: Dict[str, Any], materials: Optional[Dict[str, Any]] = None) -> None:
        """Args:
            elements: model["tga"]["elements"].
            materials: optional model["elements"] to resolve material:* parts.
        """
        self._elements = elements
        self._materials = materials or {}

    @staticmethod
    def is_assembly(element: Any) -> bool:
        """True for a tga-component with an assembly block."""
        return isinstance(element, dict) and isinstance(element.get("assembly"), dict)

    def main_of(self, element: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """The main object (None if omitted, unknown or itself an assembly)."""
        main_ref = (element.get("assembly") or {}).get("main")
        if not main_ref:
            return None
        main = self._elements.get(main_ref)
        return main if isinstance(main, dict) and not self.is_assembly(main) else None

    def effective(self, element: Any) -> Any:
        """The element as installed: own fields take precedence; missing inherited fields come from main (if any)."""
        if not self.is_assembly(element):
            return element
        main = self.main_of(element)
        if main is None:
            return element
        out = dict(element)
        for key in INHERITED:
            if key not in element and key in main:
                out[key] = main[key]
        out["params"] = dict(main.get("params") or {}, **(element.get("params") or {}))
        return out

    def items(self, element: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parts as [{id, ref, kind, name, count, role, poles}] (count defaults to 1)."""
        rows = []
        for item in (element.get("assembly") or {}).get("parts") or []:
            if not isinstance(item, dict):
                continue
            ref = item.get("ref")
            if isinstance(ref, str) and ref.startswith("material:"):
                mat = self._materials.get(ref) or {}
                rows.append({"id": item.get("id"), "ref": ref, "kind": "material", "name": mat.get("name"),
                             "count": int(item.get("count") or 1), "role": item.get("role"), "poles": None})
                continue
            part = self._elements.get(ref) or {}
            poles = (part.get("connection") or {}).get("poles")
            rows.append({"id": item.get("id"), "ref": ref, "kind": "tga", "name": part.get("name"),
                         "count": int(item.get("count") or 1), "role": item.get("role"),
                         "poles": int(poles) if JsonValues.is_number(poles) else None})
        return rows

    def connections(self, element: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Internal connections between assembly parts [{from, to, conductors, cable, cable_name, length, note}]."""
        rows = []
        for conn in (element.get("assembly") or {}).get("connections") or []:
            if not isinstance(conn, dict):
                continue
            cable_ref = conn.get("cable")
            cable_el = self._elements.get(cable_ref) if isinstance(cable_ref, str) else None
            length = conn.get("length")
            rows.append({
                "from": conn.get("from"), "to": conn.get("to"),
                "conductors": list(conn.get("conductors") or []),
                "cable": cable_ref, "cable_name": cable_el.get("name") if isinstance(cable_el, dict) else None,
                "length": float(length) if JsonValues.is_number(length) else None,
                "note": conn.get("note"),
            })
        return rows

    def cables(self, element: Any) -> List[Dict[str, Any]]:
        """Internal bridging cables with length for the BOM [{ref, length}]."""
        if not self.is_assembly(element):
            return []
        return [{"ref": c["cable"], "length": c["length"]} for c in self.connections(element)
                if c["cable"] and c["length"]]

    def clamps(self, element: Any) -> List[Dict[str, Any]]:
        """Clamp choice of an installed box [{role, clamp}] = the parts with a role."""
        if not self.is_assembly(element):
            return []
        return [{"role": i["role"], "clamp": i["ref"]} for i in self.items(element) if i["role"]]

    def extras(self, element: Any) -> List[Dict[str, Any]]:
        """Parts without a role (counted in the BOM next to the main object, or as sole items without main)."""
        if not self.is_assembly(element):
            return []
        return [{"ref": i["ref"], "count": i["count"]} for i in self.items(element) if not i["role"]]

    def capacity(self, element: Dict[str, Any]) -> Optional[int]:
        """Max. connections = smallest pole count of the clamps, limited by `max_connections`."""
        poles = [i["poles"] for i in self.items(element) if i["role"] and i["poles"]]
        limit = (element.get("assembly") or {}).get("max_connections")
        if JsonValues.is_number(limit):
            poles.append(int(limit))
        return min(poles) if poles else None

    def main_ports(self, element: Dict[str, Any]) -> int:
        """Number of effective connection points (own install.ports if present, else main object's)."""
        eff = self.effective(element) or {}
        return len((eff.get("install") or {}).get("ports") or [])

    def summary(self, element: Dict[str, Any]) -> Dict[str, Any]:
        """TGA_CATALOG row of an assembly."""
        main_ref = (element.get("assembly") or {}).get("main")
        return {
            "main": main_ref, "main_name": (self._elements.get(main_ref) or {}).get("name") if main_ref else None,
            "items": self.items(element), "connections": self.connections(element),
            "capacity": self.capacity(element),
            "max_connections": (element.get("assembly") or {}).get("max_connections"),
            "main_ports": self.main_ports(element),
            "has_own_install": isinstance(element.get("install"), dict),
        }

    def errors(self, element: Dict[str, Any]) -> List[str]:
        """German validation messages for main, parts (TGA & material) and internal connections."""
        if not self.is_assembly(element):
            return []
        errors: List[str] = []
        self._check_main(element, errors)
        part_ids = self._check_parts(element, errors)
        self._check_connections(element, part_ids, errors)
        return errors

    def _check_main(self, element: Dict[str, Any], errors: List[str]) -> None:
        asm = element["assembly"]
        main_ref = asm.get("main")
        if main_ref is not None:
            main = self._elements.get(main_ref)
            if main is None:
                errors.append("assembly.main: unbekannt: %s" % main_ref)
            elif self.is_assembly(main):
                errors.append("assembly.main: Baugruppe kann kein Hauptobjekt sein: %s" % main_ref)
            elif not (main.get("install") or main.get("class") == "tga-class:cable"):
                errors.append("assembly.main: Hauptobjekt ohne Einbaudaten: %s" % main_ref)
        else:
            if not isinstance(element.get("install"), dict):
                errors.append("assembly: ohne Hauptobjekt sind eigene Einbaudaten (install) erforderlich")
            if not (asm.get("parts") or []):
                errors.append("assembly.parts: ohne Hauptobjekt ist mindestens ein Bestandteil erforderlich")
        limit = asm.get("max_connections")
        if JsonValues.is_number(limit):
            count = self.main_ports(element)
            if count and limit > count:
                errors.append("assembly.max_connections: %d erlaubt, Baugruppe hat nur %d Anschlusspunkte" % (limit, count))

    def _check_parts(self, element: Dict[str, Any], errors: List[str]) -> Set[str]:
        roles: Set[str] = set()
        part_ids: Set[str] = set()
        for n, item in enumerate(element["assembly"].get("parts") or []):
            if not isinstance(item, dict):
                continue
            ref, role, part_id = item.get("ref"), item.get("role"), item.get("id")
            where = "assembly.parts[%d]" % n
            if part_id is not None:
                if part_id in part_ids:
                    errors.append("%s: id doppelt: %s" % (where, part_id))
                if int(item.get("count") or 1) != 1:
                    errors.append("%s: Bestandteil mit id hat Anzahl 1" % where)
                part_ids.add(part_id)
            if isinstance(ref, str) and ref.startswith("material:"):
                if ref not in self._materials:
                    errors.append("%s: unbekanntes Material: %s" % (where, ref))
                if role is not None:
                    errors.append("%s: Leiter %s nicht bei reinem Material erlaubt" % (where, role))
                continue
            part = self._elements.get(ref)
            if part is None:
                errors.append("%s: unbekannt: %s" % (where, ref))
                continue
            if self.is_assembly(part):
                errors.append("%s: Baugruppe in Baugruppe nicht erlaubt: %s" % (where, ref))
            if role is not None:
                if (part.get("params") or {}).get("part_type") != "clamp":
                    errors.append("%s: Leiter %s nur bei Klemmen" % (where, role))
                if role in roles:
                    errors.append("%s: Leiter %s doppelt" % (where, role))
                if int(item.get("count") or 1) != 1:
                    errors.append("%s: Klemme mit Leiter hat Anzahl 1" % where)
                roles.add(role)
        return part_ids

    def _check_connections(self, element: Dict[str, Any], part_ids: Set[str], errors: List[str]) -> None:
        conns = element["assembly"].get("connections") or []
        if not conns:
            return
        eff_ports = {p.get("id") for p in ((self.effective(element) or {}).get("install") or {}).get("ports") or []
                     if isinstance(p, dict) and p.get("id")}
        valid_nodes = set(part_ids) | eff_ports
        if element["assembly"].get("main"):
            valid_nodes.add("main")
        for n, conn in enumerate(conns):
            if not isinstance(conn, dict):
                continue
            where = "assembly.connections[%d]" % n
            src, dst = conn.get("from"), conn.get("to")
            for label, endpoint in (("from", src), ("to", dst)):
                base = str(endpoint).split(".", 1)[0] if endpoint else ""
                if base not in valid_nodes:
                    errors.append("%s.%s: unbekannter Bestandteil oder Anschlusspunkt: %s" % (where, label, endpoint))
            if src and src == dst:
                errors.append("%s: Verbindung beginnt und endet am selben Punkt (%s)" % (where, src))
            cable_ref = conn.get("cable")
            if cable_ref is not None:
                cable = self._elements.get(cable_ref)
                if cable is None:
                    errors.append("%s.cable: unbekannt: %s" % (where, cable_ref))
                elif self.is_assembly(cable):
                    errors.append("%s.cable: Baugruppe als Brückenkabel nicht erlaubt: %s" % (where, cable_ref))
            length = conn.get("length")
            if length is not None and (not JsonValues.is_number(length) or float(length) <= 0):
                errors.append("%s.length: Länge muss > 0 sein" % where)
