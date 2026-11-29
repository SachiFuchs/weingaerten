"""ISO 10303-21 STEP Physical File writer for IFC4."""
import datetime
import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class StepWriter:
    """Builds STEP entity lines (`#id = IFC...(...)`) and renders a valid IFC4 file."""

    def __init__(self) -> None:
        """Initialize an empty STEP entity table and geometry deduplication caches."""
        self._lines: List[str] = []
        self._next_id = 1
        self._dir_cache: Dict[Tuple[float, ...], int] = {}
        self._point_cache: Dict[Tuple[float, ...], int] = {}
        self._placement_cache: Dict[Tuple[Any, ...], int] = {}

    @staticmethod
    def ref(entity_id: int) -> Tuple[str, int]:
        """Return a STEP entity reference token for `#entity_id`."""
        return ("_step_ref", entity_id)

    @staticmethod
    def enum(name: str) -> Tuple[str, str]:
        """Return a STEP enumeration token `.NAME.`."""
        return ("_step_enum", name)

    @staticmethod
    def typed(type_name: str, value: Any) -> Tuple[str, str, Any]:
        """Return a STEP typed-value token `TYPE_NAME(value)`."""
        return ("_step_typed", type_name, value)

    @staticmethod
    def derived() -> Tuple[str]:
        """Return the STEP derived attribute marker `*`."""
        return ("_step_derived",)

    @staticmethod
    def encode_string(text: str) -> str:
        """Encode a Python string as a STEP literal with `''` and `\\X2\\...\\X0\\` escapes."""
        parts: List[str] = []
        unicode_buf: List[str] = []

        def flush_unicode() -> None:
            if unicode_buf:
                hex_codes = "".join(ch.encode("utf-16-be").hex().upper() for ch in unicode_buf)
                parts.append("\\X2\\%s\\X0\\" % hex_codes)
                unicode_buf.clear()

        for char in text:
            code = ord(char)
            if 32 <= code <= 126:
                flush_unicode()
                if char == "'":
                    parts.append("''")
                elif char == "\\":
                    parts.append("\\\\")
                else:
                    parts.append(char)
            elif char in ("\n", "\r", "\t"):
                flush_unicode()
                parts.append(" ")
            else:
                unicode_buf.append(char)
        flush_unicode()
        return "'%s'" % "".join(parts)

    def format_value(self, value: Any) -> str:
        """Format a Python value or STEP token into STEP ASCII syntax."""
        if value is None:
            return "$"
        if isinstance(value, bool):
            return ".T." if value else ".F."
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            return self._format_float(value)
        if isinstance(value, str):
            return self.encode_string(value)
        if isinstance(value, list):
            return "(%s)" % ",".join(self.format_value(item) for item in value)
        if isinstance(value, tuple) and value:
            tag = value[0]
            if tag == "_step_ref":
                return "#%d" % value[1]
            if tag == "_step_enum":
                return ".%s." % value[1]
            if tag == "_step_typed":
                return "%s(%s)" % (value[1], self.format_value(value[2]))
            if tag == "_step_derived":
                return "*"
            return "(%s)" % ",".join(self.format_value(item) for item in value)
        return "$"

    @staticmethod
    def _format_float(value: float) -> str:
        if abs(value) < 1e-12:
            return "0."
        text = ("%.6f" % value).rstrip("0")
        return text if text.endswith(".") or "." in text else text + "."

    def add(self, entity_type: str, *args: Any) -> int:
        """Append one STEP entity instance and return its integer entity id."""
        eid = self._next_id
        self._next_id += 1
        formatted = ",".join(self.format_value(arg) for arg in args)
        self._lines.append("#%d=%s(%s);" % (eid, entity_type.upper(), formatted))
        return eid

    def point(self, coords: Tuple[float, ...]) -> int:
        """Return a cached `IfcCartesianPoint` entity id for 2D or 3D coordinates."""
        key = tuple(round(float(c), 6) for c in coords)
        if key not in self._point_cache:
            self._point_cache[key] = self.add("IFCCARTESIANPOINT", list(key))
        return self._point_cache[key]

    def direction(self, coords: Tuple[float, ...]) -> int:
        """Return a cached `IfcDirection` entity id for 2D or 3D direction ratios."""
        key = tuple(round(float(c), 6) for c in coords)
        if key not in self._dir_cache:
            self._dir_cache[key] = self.add("IFCDIRECTION", list(key))
        return self._dir_cache[key]

    def placement3d(self, origin: Tuple[float, float, float] = (0.0, 0.0, 0.0),
                    axis: Optional[Tuple[float, float, float]] = None,
                    ref_dir: Optional[Tuple[float, float, float]] = None) -> int:
        """Return a cached `IfcAxis2Placement3D` entity id."""
        key = (tuple(round(c, 6) for c in origin),
               tuple(round(c, 6) for c in axis) if axis else None,
               tuple(round(c, 6) for c in ref_dir) if ref_dir else None)
        if key not in self._placement_cache:
            p_ref = self.ref(self.point(key[0]))
            z_ref = self.ref(self.direction(key[1])) if key[1] else None
            x_ref = self.ref(self.direction(key[2])) if key[2] else None
            self._placement_cache[key] = self.add("IFCAXIS2PLACEMENT3D", p_ref, z_ref, x_ref)
        return self._placement_cache[key]

    @property
    def entity_count(self) -> int:
        """Return the number of emitted STEP entities."""
        return len(self._lines)

    def render(self, description: str, name: str, author: str = "Weingaerten") -> str:
        """Render the complete ISO-10303-21 STEP file text."""
        stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        header = [
            "ISO-10303-21;",
            "HEADER;",
            "FILE_DESCRIPTION((%s),'2;1');" % self.encode_string(description),
            "FILE_NAME(%s,%s,(%s),('Haus Weingaerten'),'Weingaerten IFC4 Exporter','Weingaerten','');"
            % (self.encode_string(name), self.encode_string(stamp), self.encode_string(author)),
            "FILE_SCHEMA(('IFC4'));",
            "ENDSEC;",
            "DATA;",
        ]
        footer = ["ENDSEC;", "END-ISO-10303-21;", ""]
        logger.debug("rendered IFC4 STEP with %d entities", len(self._lines))
        return "\n".join(header + self._lines + footer)
