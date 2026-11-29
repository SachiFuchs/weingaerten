"""Port validation rules for installable HT/KG waste-water pipes and fittings."""
import logging
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

DRAIN_LINES = ("ht", "kg")


class InstallPortValidator:
    """Checks `install.ports` of HT/KG pipes and fittings against pipe rules and `connection.ends`."""

    def __init__(self, model: Dict[str, Any]) -> None:
        """Args:
            model: the loaded model (`model["tga"]["elements"]` holds the TGA catalog).
        """
        self._tga = (model.get("tga") or {}).get("elements") or {}

    def errors(self, ref: str, element: Dict[str, Any], tga_class: Optional[Dict[str, Any]] = None) -> List[str]:
        """Return German validation error messages for `install.ports` of one HT/KG component.

        Args:
            ref: catalog element reference (e.g. `tga-component:ht-pipe-50`).
            element: component JSON dict.
            tga_class: optional TGA class dict; looked up from the model when omitted.

        Returns:
            List of German error messages (empty when valid or not applicable).
        """
        if not ref.startswith("tga-component:"):
            return []
        install = element.get("install")
        ports = install.get("ports") if isinstance(install, dict) else None
        if not isinstance(ports, list):
            return []
        params = element.get("params") or {}
        class_kind = (tga_class or self._tga.get(element.get("class")) or {}).get("kind")
        if class_kind not in ("pipe", "fitting"):
            return []
        line = (element.get("connection") or {}).get("line") or params.get("system_line")
        port_lines = {p.get("line") for p in ports if isinstance(p, dict)}
        if line not in DRAIN_LINES and not (port_lines & set(DRAIN_LINES)):
            return []
        errors = self._pipe_structure_errors(class_kind, ports)
        errors += self._port_rule_errors(ports, params, class_kind, line)
        errors += self._connection_sync_errors(element, ports, line)
        return errors

    @staticmethod
    def _pipe_structure_errors(class_kind: str, ports: List[Dict[str, Any]]) -> List[str]:
        if class_kind != "pipe":
            return []
        if len(ports) != 2:
            return ["install.ports: HT/KG-Rohr braucht 2 Anschlüsse (Muffe und Spitzende)"]
        genders = {p.get("gender") for p in ports if isinstance(p, dict)}
        if genders != {"socket", "spigot"}:
            return ["install.ports: HT/KG-Rohr braucht eine Muffe (Einfluss) und ein Spitzende (Ausfluss)"]
        return []

    @classmethod
    def _port_rule_errors(cls, ports: List[Dict[str, Any]], params: Dict[str, Any],
                          class_kind: str, line: Optional[str]) -> List[str]:
        errors: List[str] = []
        fitting_type = params.get("fitting_type")
        allowed_lines: Set[str] = {line} - {None}
        if fitting_type == "adapter" and params.get("line_to"):
            allowed_lines.add(params["line_to"])
        main = {params.get("dn"), params.get("nominal_size_dn"), params.get("dn_branch")} - {None}
        for port in ports:
            if not isinstance(port, dict):
                continue
            pid, pline, pdn = port.get("id"), port.get("line"), port.get("dn")
            if class_kind == "pipe" and port.get("angle") == "any":
                errors.append("install.ports %s: HT/KG-Rohr erlaubt nur rechtwinklige Anschlüsse (angle: right)" % pid)
            if allowed_lines and pline not in allowed_lines:
                errors.append("install.ports %s: Leitungssystem %s passt nicht zu %s" % (pid, pline, line))
            own_line = bool(pline and line and pline != line)
            expected = {params.get("dn_to")} if own_line else (
                main | {params.get("dn_to")} if fitting_type == "adapter" else main)
            if (expected - {None}) and pdn not in expected:
                errors.append("install.ports %s: DN %s passt nicht zu den Parametern" % (pid, pdn))
            errors += cls._flow_errors(port, fitting_type)
        return errors

    @staticmethod
    def _flow_errors(port: Dict[str, Any], fitting_type: Optional[str]) -> List[str]:
        pid, flow, gender = port.get("id"), port.get("flow"), port.get("gender")
        if flow is None:
            return ["install.ports %s: Fließrichtung fehlt" % pid]
        if fitting_type == "plug" or gender == "any":
            return []
        ok = (gender == "spigot" and flow == "out") or (gender == "socket" and flow == "in") or (
            gender == "socket" and flow == "out" and fitting_type == "coupling")
        return [] if ok else ["install.ports %s: Fließrichtung passt nicht zu Muffe/Spitzende" % pid]

    @staticmethod
    def _connection_sync_errors(element: Dict[str, Any], ports: List[Dict[str, Any]],
                                line: Optional[str]) -> List[str]:
        connection = element.get("connection")
        ends = connection.get("ends") if isinstance(connection, dict) else None
        if not isinstance(ends, list) or not ends:
            return []
        conn_line = connection.get("line") or line
        port_by_id = {p.get("id"): p for p in ports if isinstance(p, dict) and p.get("id") is not None}
        end_ids: Set[Any] = set()
        errors: List[str] = []
        for end in ends:
            if not isinstance(end, dict):
                continue
            eid = end.get("id")
            end_ids.add(eid)
            port = port_by_id.get(eid)
            if port is None:
                errors.append("install.ports: Anschluss %s aus connection.ends fehlt" % eid)
                continue
            end_sig = (end.get("line") or conn_line, end.get("dn"), end.get("gender"), end.get("flow"))
            port_sig = (port.get("line"), port.get("dn"), port.get("gender"), port.get("flow"))
            if end_sig != port_sig:
                errors.append("install.ports %s: Anschluss stimmt nicht mit connection.ends überein" % eid)
        for pid in port_by_id:
            if pid not in end_ids:
                errors.append("install.ports %s: Anschluss stimmt nicht mit connection.ends überein" % pid)
        return errors
