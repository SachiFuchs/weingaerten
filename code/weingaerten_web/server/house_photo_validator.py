"""Validation and normalization helpers for house photo metadata, paths, uploads and 3D cameras."""
import base64
import logging
import math
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = ("jpg", "jpeg", "png", "webp")
CONTENT_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
AREA_IDS = ("roof", "facade", "outdoor", "general")
TGA_TRADE_IDS = ("heating", "wall_heating", "waste_water", "water_supply", "electrical")
REF_KEYS = ("materials", "companies", "components", "tga_trades", "tga_components", "tga_instances", "documents")
RESERVED_DIRS = ("_thumbs", "_trash")
PHOTO_ID_RE = re.compile(r"^p-[a-z0-9]{6,24}$")
SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\- ]*$")
SAFE_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?$")
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_THUMB_BYTES = 512 * 1024
MAX_TITLE_LEN = 160
MAX_COMMENT_LEN = 2000


class HousePhotoValidator:
    """Stateless validator and sanitizer for `HousePhotoStore` payloads and persisted JSON entries."""

    @staticmethod
    def is_allowed_image(filename: str) -> bool:
        """Return True if the filename ends with a supported image extension."""
        if "." not in filename:
            return False
        return filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

    @staticmethod
    def content_type_for(filename: str) -> str:
        """Return the MIME type for a supported image filename."""
        ext = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
        return CONTENT_TYPES.get(ext, "application/octet-stream")

    @classmethod
    def sanitize_relative_path(cls, raw: str) -> Optional[str]:
        """Validate a slash-normalized relative file path inside `house/photos/`."""
        if not isinstance(raw, str):
            return None
        cleaned = raw.replace("\\", "/").strip("/")
        if not cleaned or cleaned.startswith("/") or ":" in cleaned:
            return None
        parts = [p.strip() for p in cleaned.split("/") if p.strip()]
        if not parts or any(p in (".", "..") or p in RESERVED_DIRS for p in parts):
            return None
        if not cls.is_allowed_image(parts[-1]):
            return None
        return "/".join(parts)

    @classmethod
    def sanitize_upload_name(cls, filename: str, subfolder: str = "") -> Optional[str]:
        """Build a safe relative path for an uploaded file and optional subfolder."""
        base = os_basename(filename)
        if not cls.is_allowed_image(base):
            return None
        stem, ext = base.rsplit(".", 1)
        safe_stem = re.sub(r"[^A-Za-z0-9_\-]+", "_", stem).strip("_") or "foto"
        safe_file = f"{safe_stem[:80]}.{ext.lower()}"
        if not subfolder.strip():
            return safe_file
        sub_parts: List[str] = []
        for raw_part in subfolder.replace("\\", "/").split("/"):
            part = re.sub(r"[^A-Za-z0-9_\-]+", "_", raw_part.strip()).strip("_")
            if part and part not in RESERVED_DIRS:
                sub_parts.append(part[:50])
        return "/".join(sub_parts + [safe_file]) if sub_parts else safe_file

    @staticmethod
    def decode_base64(data_b64: Any, max_bytes: int) -> Tuple[Optional[bytes], Optional[str]]:
        """Decode a raw or data-URL base64 string while enforcing `max_bytes`."""
        if not isinstance(data_b64, str) or not data_b64.strip():
            return None, "Bilddaten fehlen."
        payload = data_b64.strip()
        if "," in payload and payload.startswith("data:"):
            payload = payload.split(",", 1)[1]
        if len(payload) > (max_bytes * 4 // 3) + 64:
            return None, "Bild überschreitet die maximale Dateigröße."
        try:
            raw = base64.b64decode(payload, validate=True)
        except Exception:
            return None, "Ungültige Base64-Bilddaten."
        if not raw or len(raw) > max_bytes:
            return None, "Ungültige Bildgröße."
        return raw, None

    @staticmethod
    def normalize_str_list(raw: Any, allowed: Optional[Tuple[str, ...]] = None) -> List[str]:
        """Return a deduplicated list of non-empty strings, optionally filtered by `allowed`."""
        if not isinstance(raw, list):
            return []
        seen = set()
        out: List[str] = []
        for item in raw:
            val = str(item or "").strip()
            if not val or len(val) > 160 or val in seen:
                continue
            if allowed is not None and val not in allowed:
                continue
            seen.add(val)
            out.append(val)
        return out

    @classmethod
    def normalize_refs(cls, raw: Any) -> Dict[str, List[str]]:
        """Normalize the 7 reference lists of a photo entry."""
        src = raw if isinstance(raw, dict) else {}
        return {
            "materials": cls.normalize_str_list(src.get("materials")),
            "companies": cls.normalize_str_list(src.get("companies")),
            "components": cls.normalize_str_list(src.get("components")),
            "tga_trades": cls.normalize_str_list(src.get("tga_trades"), TGA_TRADE_IDS),
            "tga_components": cls.normalize_str_list(src.get("tga_components")),
            "tga_instances": cls.normalize_str_list(src.get("tga_instances")),
            "documents": cls.normalize_str_list(src.get("documents")),
        }

    @classmethod
    def validate_camera(cls, raw: Any) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Validate a 3D camera object (`pos`, `focus`, `zoom`, `source`, `confidence`, `note`, `layers`)."""
        if raw is None:
            return None, None
        if not isinstance(raw, dict):
            return None, "Ungültiges Kamera-Objekt."
        pos, focus, zoom = raw.get("pos"), raw.get("focus"), raw.get("zoom", 1.0)
        if not cls._is_vec3(pos) or not cls._is_vec3(focus) or math.dist(pos, focus) <= 1e-4:
            return None, "Ungültige Kameraposition oder Blickrichtung."
        if not isinstance(zoom, (int, float)) or isinstance(zoom, bool) or not math.isfinite(zoom) or zoom <= 0:
            return None, "Ungültiger Zoom-Wert."
        source = str(raw.get("source") or "manual").strip().lower()
        if source not in ("manual", "ai"):
            source = "manual"
        confidence = raw.get("confidence")
        if confidence is not None:
            if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not (0.0 <= confidence <= 1.0):
                confidence = None
            else:
                confidence = round(float(confidence), 3)
        note = str(raw.get("note") or "").strip()[:400]
        camera: Dict[str, Any] = {
            k: v for k, v in raw.items()
            if k not in ("pos", "focus", "zoom", "source", "confidence", "note", "layers")
        }
        camera.update({
            "pos": [round(float(c), 4) for c in pos],
            "focus": [round(float(c), 4) for c in focus],
            "zoom": round(float(zoom), 4),
            "source": source,
            "confidence": confidence,
            "note": note,
        })
        layers = cls._normalize_layers(raw.get("layers"))
        if layers is not None:
            camera["layers"] = layers
        return camera, None

    @classmethod
    def normalize_entry(cls, raw: Any) -> Optional[Dict[str, Any]]:
        """Validate and normalize one persisted photo dict from `photos.json`."""
        if not isinstance(raw, dict):
            return None
        photo_id = str(raw.get("id") or "").strip()
        rel_file = cls.sanitize_relative_path(str(raw.get("file") or ""))
        if not PHOTO_ID_RE.match(photo_id) or not rel_file:
            return None
        camera, _ = cls.validate_camera(raw.get("camera"))
        taken_at = str(raw.get("taken_at") or "").strip()
        if taken_at and not SAFE_DATE_RE.match(taken_at):
            taken_at = ""
        width = raw.get("width") if isinstance(raw.get("width"), int) and raw.get("width") > 0 else None
        height = raw.get("height") if isinstance(raw.get("height"), int) and raw.get("height") > 0 else None
        orient = raw.get("orientation") if isinstance(raw.get("orientation"), int) and 1 <= raw.get("orientation") <= 8 else 1
        normalized: Dict[str, Any] = {
            k: v for k, v in raw.items()
            if k not in ("id", "file", "title", "comment", "taken_at", "added_at",
                         "width", "height", "orientation", "sha256", "rooms", "areas", "refs", "camera")
        }
        normalized.update({
            "id": photo_id,
            "file": rel_file,
            "title": str(raw.get("title") or "").strip()[:MAX_TITLE_LEN],
            "comment": str(raw.get("comment") or "").strip()[:MAX_COMMENT_LEN],
            "taken_at": taken_at,
            "added_at": str(raw.get("added_at") or "").strip()[:32],
            "width": width,
            "height": height,
            "orientation": orient,
            "sha256": str(raw.get("sha256") or "").strip().lower()[:64],
            "rooms": cls.normalize_str_list(raw.get("rooms")),
            "areas": cls.normalize_str_list(raw.get("areas"), AREA_IDS),
            "refs": cls.normalize_refs(raw.get("refs")),
            "camera": camera,
        })
        return normalized

    @staticmethod
    def _is_vec3(value: Any) -> bool:
        return (isinstance(value, list) and len(value) == 3
                and all(isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) for n in value))

    @staticmethod
    def _normalize_layers(raw: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(raw, dict):
            return None
        out: Dict[str, Any] = {}
        if isinstance(raw.get("storeys"), dict):
            out["storeys"] = {str(k): bool(v) for k, v in raw["storeys"].items() if str(k).strip()}
        for key in ("decke", "dachstuhl", "dach", "daemmung", "belag", "transp"):
            if key in raw:
                out[key] = bool(raw[key])
        if isinstance(raw.get("technik"), dict):
            out["technik"] = {str(k): bool(v) for k, v in raw["technik"].items() if str(k).strip()}
        return out or None


def os_basename(path: str) -> str:
    """Extract the final filename segment across Windows and POSIX separators."""
    return path.replace("\\", "/").rsplit("/", 1)[-1].strip()
