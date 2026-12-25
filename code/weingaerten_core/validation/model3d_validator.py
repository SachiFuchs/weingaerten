"""Semantic validation rules for `install.layout.model3d` 3D primitives of TGA components."""
import logging
from typing import Any, Dict, List, Set

from ..json_values import JsonValues

logger = logging.getLogger(__name__)

VALID_KINDS = ("box", "cylinder", "cone", "ring", "sphere", "tube", "prism", "text")
VALID_AXES = ("x", "y", "w")
VALID_PROFILES = ("flat", "round")
VALID_FACES = ("front", "back", "top", "bottom", "left", "right")
MAX_MITER_DEG = 60.0


class Model3dValidator:
    """Validates geometric and reference invariants of `install.layout.model3d`."""

    @classmethod
    def errors(cls, element: Dict[str, Any]) -> List[str]:
        """Return German validation error messages for `install.layout.model3d`.

        Args:
            element: TGA component JSON dict.

        Returns:
            List of German error messages (empty when absent or valid).
        """
        install = element.get("install")
        layout = install.get("layout") if isinstance(install, dict) else None
        model3d = layout.get("model3d") if isinstance(layout, dict) else None
        if not isinstance(model3d, dict):
            return []
        primitives = model3d.get("primitives")
        if not isinstance(primitives, list):
            return ["install.layout.model3d: primitives muss eine Liste sein"]
        ports = install.get("ports") if isinstance(install.get("ports"), list) else []
        port_ids = {p.get("id") for p in ports if isinstance(p, dict) and p.get("id")}
        assembly_part_ids = cls._assembly_part_ids(element)
        errors = cls._duplicate_id_errors(primitives)
        for index, prim in enumerate(primitives, 1):
            if not isinstance(prim, dict):
                errors.append("install.layout.model3d.primitives %d: Objekt erwartet" % index)
                continue
            errors.extend(cls._primitive_errors(index, prim, port_ids, assembly_part_ids))
        if errors:
            logger.debug("model3d validation found %d error(s) for %s", len(errors), element.get("id"))
        return errors

    @staticmethod
    def _duplicate_id_errors(primitives: List[Any]) -> List[str]:
        seen: Set[str] = set()
        dups: Set[str] = set()
        for prim in primitives:
            pid = prim.get("id") if isinstance(prim, dict) else None
            if not isinstance(pid, str) or not pid:
                continue
            if pid in seen:
                dups.add(pid)
            seen.add(pid)
        return ["install.layout.model3d.primitives: id doppelt: %s" % pid for pid in sorted(dups)]

    @staticmethod
    def _assembly_part_ids(element: Dict[str, Any]) -> Set[str]:
        asm = element.get("assembly")
        if not isinstance(asm, dict):
            return set()
        ids = {item.get("id") for item in asm.get("parts") or []
               if isinstance(item, dict) and isinstance(item.get("id"), str) and item.get("id")}
        if asm.get("main"):
            ids.add("main")
        return ids

    @classmethod
    def _primitive_errors(cls, index: int, prim: Dict[str, Any], port_ids: Set[str],
                          assembly_part_ids: Set[str]) -> List[str]:
        prefix = "install.layout.model3d.primitives %d" % index
        errors: List[str] = []
        assembly_part = prim.get("assembly_part")
        if assembly_part is not None and assembly_part not in assembly_part_ids:
            errors.append("%s: unbekanntes Unterelement assembly_part=%s" % (prefix, assembly_part))
        kind = prim.get("kind")
        if kind not in VALID_KINDS:
            return errors + ["%s: unbekannter Typ %r" % (prefix, kind)]
        validators = {
            "box": cls._box_errors,
            "cylinder": cls._cylinder_errors,
            "cone": cls._cone_errors,
            "ring": cls._ring_errors,
            "sphere": cls._sphere_errors,
            "prism": cls._prism_errors,
            "text": cls._text_errors,
        }
        if kind == "tube":
            return errors + cls._tube_errors(prefix, prim, port_ids)
        return errors + validators[kind](prefix, prim)

    @staticmethod
    def _pos_num(value: Any) -> bool:
        return JsonValues.is_number(value) and float(value) > 0.0

    @staticmethod
    def _nonneg_num(value: Any) -> bool:
        return JsonValues.is_number(value) and float(value) >= 0.0

    @classmethod
    def _arc_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        arc = prim.get("arc_angle")
        if arc is not None and (not JsonValues.is_number(arc) or not (0.0 < float(arc) <= 360.0)):
            return ["%s: arc_angle muss zwischen >0 und 360 Grad liegen" % prefix]
        return []

    @classmethod
    def _box_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        size = prim.get("size")
        if not (isinstance(size, list) and len(size) == 3 and all(cls._pos_num(v) for v in size)):
            return ["%s (Quader): size braucht 3 positive Seitenlängen [B, H, T] > 0" % prefix]
        return []

    @classmethod
    def _cylinder_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        if not cls._pos_num(prim.get("r")):
            errors.append("%s (Zylinder): Radius r muss > 0 sein" % prefix)
        if not cls._pos_num(prim.get("h")):
            errors.append("%s (Zylinder): Höhe h muss > 0 sein" % prefix)
        for key in ("cut_start", "cut_end"):
            angle = prim.get(key)
            if angle is not None and (not JsonValues.is_number(angle) or abs(float(angle)) > MAX_MITER_DEG):
                errors.append("%s (Zylinder): %s muss zwischen -60 und 60 Grad liegen" % (prefix, key))
        errors.extend(cls._arc_errors(prefix, prim))
        return errors

    @classmethod
    def _cone_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        r_bot, r_top = prim.get("r_bottom"), prim.get("r_top")
        if not cls._nonneg_num(r_bot) or not cls._nonneg_num(r_top):
            errors.append("%s (Kegel): r_bottom und r_top müssen >= 0 sein" % prefix)
        elif float(r_bot) + float(r_top) <= 0.0:
            errors.append("%s (Kegel): mindestens r_bottom oder r_top muss > 0 sein" % prefix)
        if not cls._pos_num(prim.get("h")):
            errors.append("%s (Kegel): Höhe h muss > 0 sein" % prefix)
        errors.extend(cls._arc_errors(prefix, prim))
        return errors

    @classmethod
    def _ring_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        profile = prim.get("profile", "flat")
        if profile not in VALID_PROFILES:
            errors.append("%s (Ring): profile muss 'flat' oder 'round' sein" % prefix)
        r_out, r_in = prim.get("r_outer"), prim.get("r_inner", 0.0)
        if not cls._pos_num(r_out):
            errors.append("%s (Ring): Außenradius r_outer muss > 0 sein" % prefix)
        if not cls._nonneg_num(r_in):
            errors.append("%s (Ring): Innenradius r_inner muss >= 0 sein" % prefix)
        elif cls._pos_num(r_out) and float(r_in) >= float(r_out):
            errors.append("%s (Ring): Innenradius r_inner muss kleiner als r_outer sein" % prefix)
        if profile == "flat" and not cls._pos_num(prim.get("h")):
            errors.append("%s (Ring flach): Höhe/Dicke h muss > 0 sein" % prefix)
        errors.extend(cls._arc_errors(prefix, prim))
        return errors

    @classmethod
    def _sphere_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        if not cls._pos_num(prim.get("r")):
            errors.append("%s (Kugel): Radius r muss > 0 sein" % prefix)
        phi_len = prim.get("phi_length")
        if phi_len is not None and (not JsonValues.is_number(phi_len) or not (0.0 < float(phi_len) <= 360.0)):
            errors.append("%s (Kugel): phi_length muss zwischen >0 und 360 Grad liegen" % prefix)
        theta_start = prim.get("theta_start", 0.0)
        theta_len = prim.get("theta_length", 180.0)
        if not JsonValues.is_number(theta_start) or not (0.0 <= float(theta_start) < 180.0):
            errors.append("%s (Kugel): theta_start muss in [0, 180) liegen" % prefix)
        if not JsonValues.is_number(theta_len) or not (0.0 < float(theta_len) <= 180.0):
            errors.append("%s (Kugel): theta_length muss zwischen >0 und 180 Grad liegen" % prefix)
        return errors

    @classmethod
    def _tube_errors(cls, prefix: str, prim: Dict[str, Any], port_ids: Set[str]) -> List[str]:
        errors: List[str] = []
        if not cls._pos_num(prim.get("r")):
            errors.append("%s (Rohr/Kabel): Radius r muss > 0 sein" % prefix)
        port_from, port_to = prim.get("from"), prim.get("to")
        for key, ref_id in (("from", port_from), ("to", port_to)):
            if ref_id is not None and ref_id not in port_ids:
                errors.append("%s (Rohr/Kabel): %s unbekannter Anschlusspunkt %s" % (prefix, key, ref_id))
        if port_from is not None and port_from == port_to:
            errors.append("%s (Rohr/Kabel): from und to dürfen nicht identisch sein" % prefix)
        points = prim.get("points") if isinstance(prim.get("points"), list) else []
        valid_pts = [p for p in points if isinstance(p, list) and len(p) == 3 and all(JsonValues.is_number(v) for v in p)]
        if len(valid_pts) != len(points):
            errors.append("%s (Rohr/Kabel): jeder Punkt braucht 3 Koordinaten [x, y, w]" % prefix)
        total_pts = len(valid_pts) + (1 if port_from else 0) + (1 if port_to else 0)
        if total_pts < 2:
            errors.append("%s (Rohr/Kabel): mindestens 2 Stütz- oder Anschlusspunkte erforderlich" % prefix)
        return errors

    @classmethod
    def _prism_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        if not cls._pos_num(prim.get("h")):
            errors.append("%s (Prisma): Höhe h muss > 0 sein" % prefix)
        polygon = prim.get("polygon")
        if polygon is not None:
            valid = (isinstance(polygon, list) and len(polygon) >= 3 and
                     all(isinstance(p, list) and len(p) == 2 and all(JsonValues.is_number(v) for v in p) for p in polygon))
            if not valid:
                errors.append("%s (Prisma): polygon braucht mindestens 3 2D-Punkte [u, v]" % prefix)
            return errors
        sides = prim.get("sides")
        if not isinstance(sides, int) or isinstance(sides, bool) or not (3 <= sides <= 24):
            errors.append("%s (Prisma): sides muss ganzzahlig zwischen 3 und 24 sein (oder polygon angeben)" % prefix)
        if not cls._pos_num(prim.get("r")):
            errors.append("%s (Prisma): Radius r muss > 0 sein" % prefix)
        return errors

    @classmethod
    def _text_errors(cls, prefix: str, prim: Dict[str, Any]) -> List[str]:
        errors: List[str] = []
        text = prim.get("text")
        if not isinstance(text, str) or not text.strip():
            errors.append("%s (Text): text darf nicht leer sein" % prefix)
        if not cls._pos_num(prim.get("font_size")):
            errors.append("%s (Text): font_size muss > 0 sein" % prefix)
        face = prim.get("face", "front")
        if face not in VALID_FACES:
            errors.append("%s (Text): ungültige Fläche face %r" % (prefix, face))
        return errors
