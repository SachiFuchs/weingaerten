"""ISO 10303-21 STEP Physical File parser and structural validator for IFC4."""
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

ENTITY_RE = re.compile(r"^#(\d+)\s*=\s*([A-Za-z0-9_]+)\s*\((.*)\)\s*$", re.S)
X2_RE = re.compile(r"\\X2\\([0-9A-Fa-f]+)\\X0\\")
X1_RE = re.compile(r"\\X\\([0-9A-Fa-f]{2})")


class StepParser:
    """Parses ISO-10303-21 `.ifc` files into structured entity tuples and validates STEP integrity."""

    @classmethod
    def parse(cls, text: str) -> Dict[str, Any]:
        """Parse a STEP file into header metadata and `{eid: (entity_type, args)}`.

        Args:
            text: raw ISO-10303-21 text.

        Returns:
            Dict with `header`, `entities`, `duplicate_ids`, and `syntax_errors`.
        """
        if "ISO-10303-21;" not in text or "DATA;" not in text:
            return {"header": {}, "entities": {}, "duplicate_ids": [], "syntax_errors": ["Kein gültiger ISO-10303-21 STEP-Header"]}
        header_text, data_text = cls._split_sections(text)
        header = cls._parse_header(header_text)
        entities: Dict[int, Tuple[str, Tuple[Any, ...]]] = {}
        duplicates: List[int] = []
        syntax_errors: List[str] = []
        for stmt in cls._iter_statements(data_text):
            match = ENTITY_RE.match(stmt)
            if not match:
                syntax_errors.append("Ungültige STEP-Zeile: %s" % stmt[:80])
                continue
            eid = int(match.group(1))
            if eid in entities:
                duplicates.append(eid)
            try:
                args = cls._parse_tuple(match.group(3))
            except ValueError as err:
                syntax_errors.append("#%d: %s" % (eid, err))
                continue
            entities[eid] = (match.group(2).upper(), args)
        logger.debug("parsed %d STEP entities (%d syntax errors)", len(entities), len(syntax_errors))
        return {"header": header, "entities": entities, "duplicate_ids": duplicates, "syntax_errors": syntax_errors}

    @classmethod
    def validate_structure(cls, parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Verify IFC4 schema, referential integrity (#id refs) and required spatial hierarchy."""
        entities = parsed["entities"]
        errors = list(parsed["syntax_errors"])
        if parsed["duplicate_ids"]:
            errors.append("Doppelte STEP-IDs: %s" % parsed["duplicate_ids"][:10])
        schema = parsed["header"].get("schema", "")
        if "IFC4" not in schema.upper():
            errors.append("Erwartet FILE_SCHEMA IFC4, gefunden: %r" % (schema,))
        dangling = cls._find_dangling_refs(entities)
        if dangling:
            errors.append("Offene STEP-Referenzen: %s" % dangling[:10])
        type_counts: Dict[str, int] = {}
        for etype, _ in entities.values():
            type_counts[etype] = type_counts.get(etype, 0) + 1
        for required in ("IFCPROJECT", "IFCBUILDING", "IFCBUILDINGSTOREY"):
            if type_counts.get(required, 0) < 1:
                errors.append("Pflichtentität fehlt: %s" % required)
        return {"ok": not errors, "errors": errors, "entity_count": len(entities),
                "dangling_refs": len(dangling), "schema": schema, "type_counts": dict(sorted(type_counts.items()))}

    @staticmethod
    def _split_sections(text: str) -> Tuple[str, str]:
        _, _, rest = text.partition("HEADER;")
        header_part, _, rest = rest.partition("ENDSEC;")
        _, _, data_rest = rest.partition("DATA;")
        data_part, _, _ = data_rest.partition("ENDSEC;")
        return header_part, data_part

    @classmethod
    def _parse_header(cls, header_text: str) -> Dict[str, str]:
        info: Dict[str, str] = {}
        for stmt in cls._iter_statements(header_text):
            upper = stmt.upper()
            if upper.startswith("FILE_SCHEMA"):
                m = re.search(r"'([^']+)'", stmt)
                if m:
                    info["schema"] = m.group(1)
            elif upper.startswith("FILE_NAME"):
                m = re.search(r"FILE_NAME\s*\(\s*'([^']*)'", stmt, re.I)
                if m:
                    info["file_name"] = cls.decode_string(m.group(1))
        return info

    @staticmethod
    def _iter_statements(section: str) -> List[str]:
        statements: List[str] = []
        buf: List[str] = []
        in_str = False
        i = 0
        n = len(section)
        while i < n:
            ch = section[i]
            if ch == "'":
                if in_str and i + 1 < n and section[i + 1] == "'":
                    buf.append("''")
                    i += 2
                    continue
                in_str = not in_str
                buf.append(ch)
            elif ch == ";" and not in_str:
                stmt = "".join(buf).strip()
                if stmt:
                    statements.append(stmt)
                buf.clear()
            else:
                buf.append(ch)
            i += 1
        return statements

    @classmethod
    def _find_dangling_refs(cls, entities: Dict[int, Tuple[str, Tuple[Any, ...]]]) -> List[int]:
        missing: List[int] = []
        seen = set()

        def walk(node: Any) -> None:
            if isinstance(node, tuple):
                if len(node) == 2 and node[0] == "_step_ref":
                    if node[1] not in entities and node[1] not in seen:
                        seen.add(node[1])
                        missing.append(node[1])
                elif len(node) >= 2 and node[0] == "_step_typed":
                    walk(node[2])
                else:
                    for item in node:
                        walk(item)

        for _, args in entities.values():
            walk(args)
        return missing

    @staticmethod
    def decode_string(raw: str) -> str:
        """Decode STEP string escapes (`''`, `\\\\`, `\\X2\\...\\X0\\`, `\\X\\..`)."""
        text = raw.replace("''", "'").replace("\\\\", "\\")
        text = X2_RE.sub(lambda m: bytes.fromhex(m.group(1)).decode("utf-16-be", errors="replace"), text)
        text = X1_RE.sub(lambda m: bytes.fromhex(m.group(1)).decode("latin-1", errors="replace"), text)
        return text

    @classmethod
    def _parse_tuple(cls, text: str) -> Tuple[Any, ...]:
        items, pos = cls._parse_list_content(text, 0, len(text))
        if pos != len(text):
            raise ValueError("Unerwartete Zeichen am Ende")
        return tuple(items)

    @classmethod
    def _parse_list_content(cls, text: str, pos: int, end: int) -> Tuple[List[Any], int]:
        items: List[Any] = []
        n = end
        while pos < n:
            while pos < n and text[pos] in " \t\r\n":
                pos += 1
            if pos >= n or text[pos] == ")":
                break
            val, pos = cls._parse_value(text, pos, n)
            items.append(val)
            while pos < n and text[pos] in " \t\r\n":
                pos += 1
            if pos < n and text[pos] == ",":
                pos += 1
        return items, pos

    @classmethod
    def _parse_value(cls, text: str, pos: int, end: int) -> Tuple[Any, int]:
        ch = text[pos]
        if ch == "$":
            return None, pos + 1
        if ch == "*":
            return ("_step_derived",), pos + 1
        if ch == "'":
            return cls._parse_str(text, pos, end)
        if ch == "(":
            sub, nxt = cls._parse_list_content(text, pos + 1, end)
            if nxt >= end or text[nxt] != ")":
                raise ValueError("Fehlende schließende Klammer")
            return tuple(sub), nxt + 1
        if ch == "#":
            m = re.match(r"#(\d+)", text[pos:end])
            if not m:
                raise ValueError("Ungültige Referenz")
            return ("_step_ref", int(m.group(1))), pos + m.end()
        if ch == ".":
            m = re.match(r"\.([A-Za-z0-9_]+)\.", text[pos:end])
            if not m:
                raise ValueError("Ungültiger Enum-Wert")
            name = m.group(1).upper()
            if name == "T":
                return True, pos + m.end()
            if name == "F":
                return False, pos + m.end()
            if name == "U":
                return None, pos + m.end()
            return ("_step_enum", name), pos + m.end()
        return cls._parse_scalar_or_typed(text, pos, end)

    @classmethod
    def _parse_str(cls, text: str, pos: int, end: int) -> Tuple[str, int]:
        i = pos + 1
        out: List[str] = []
        while i < end:
            if text[i] == "'":
                if i + 1 < end and text[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                return cls.decode_string("".join(out)).replace("''", "'"), i + 1
            out.append(text[i])
            i += 1
        raise ValueError("Unbeendeter STEP-String")

    @classmethod
    def _parse_scalar_or_typed(cls, text: str, pos: int, end: int) -> Tuple[Any, int]:
        m_typed = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", text[pos:end])
        if m_typed:
            sub, nxt = cls._parse_list_content(text, pos + m_typed.end(), end)
            if nxt >= end or text[nxt] != ")":
                raise ValueError("Unbeendeter Typed-Wert")
            val: Optional[Any] = sub[0] if len(sub) == 1 else tuple(sub)
            return ("_step_typed", m_typed.group(1).upper(), val), nxt + 1
        m_num = re.match(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?", text[pos:end])
        if m_num:
            token = m_num.group(0)
            num: Any = float(token) if ("." in token or "e" in token.lower()) else int(token)
            return num, pos + m_num.end()
        raise ValueError("Unbekanntes STEP-Token bei: %s" % text[pos:pos + 24])
