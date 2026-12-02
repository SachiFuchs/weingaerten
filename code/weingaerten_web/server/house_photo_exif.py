"""Pure-stdlib EXIF and image dimension reader for JPEG, PNG and WebP house photos."""
import logging
import os
import re
import struct
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

EXIF_DATE_RE = re.compile(r"^(\d{4}):(\d{2}):(\d{2})\s+(\d{2}):(\d{2}):(\d{2})")
SOF_MARKERS = frozenset({0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF})


class HousePhotoExif:
    """Extracts dimensions, orientation, capture timestamp and description without third-party libraries."""

    @classmethod
    def inspect(cls, file_path: str) -> Dict[str, Any]:
        """Inspect an image file on disk and return `{width, height, orientation, taken_at, description}`."""
        result: Dict[str, Any] = {"width": None, "height": None, "orientation": 1, "taken_at": "", "description": ""}
        if not os.path.isfile(file_path):
            return result
        try:
            with open(file_path, "rb") as handle:
                head = handle.read(65536)
        except OSError as exc:
            logger.warning("Cannot read image header %s: %s", file_path, exc)
            return result
        if head.startswith(b"\xff\xd8"):
            cls._parse_jpeg(file_path, head, result)
        elif head.startswith(b"\x89PNG\r\n\x1a\n"):
            cls._parse_png(head, result)
        elif head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            cls._parse_webp(head, result)
        return result

    @classmethod
    def _parse_png(cls, data: bytes, result: Dict[str, Any]) -> None:
        if len(data) >= 24 and data[12:16] == b"IHDR":
            width, height = struct.unpack(">II", data[16:24])
            result["width"], result["height"] = int(width), int(height)

    @classmethod
    def _parse_webp(cls, data: bytes, result: Dict[str, Any]) -> None:
        if len(data) < 30:
            return
        chunk = data[12:16]
        if chunk == b"VP8X" and len(data) >= 30:
            width = 1 + int.from_bytes(data[24:27], "little")
            height = 1 + int.from_bytes(data[27:30], "little")
            result["width"], result["height"] = width, height
        elif chunk == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
            width, height = struct.unpack("<HH", data[26:30])
            result["width"], result["height"] = width & 0x3FFF, height & 0x3FFF
        elif chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
            bits = struct.unpack("<I", data[21:25])[0]
            result["width"] = (bits & 0x3FFF) + 1
            result["height"] = ((bits >> 14) & 0x3FFF) + 1

    @classmethod
    def _parse_jpeg(cls, file_path: str, head: bytes, result: Dict[str, Any]) -> None:
        try:
            with open(file_path, "rb") as handle:
                data = handle.read(262144) if len(head) == 65536 else head
        except OSError:
            data = head
        pos, length = 2, len(data)
        found_exif = False
        while pos + 4 <= length:
            if data[pos] != 0xFF:
                break
            while pos < length and data[pos] == 0xFF:
                pos += 1
            if pos >= length:
                break
            marker = data[pos]
            pos += 1
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                continue
            if marker == 0xDA or pos + 2 > length:
                break
            seg_len = struct.unpack(">H", data[pos:pos + 2])[0]
            seg_end = pos + seg_len
            if seg_len < 2 or seg_end > length:
                break
            payload = data[pos + 2:seg_end]
            if marker == 0xE1 and not found_exif and payload.startswith(b"Exif\x00\x00"):
                cls._parse_tiff(payload[6:], result)
                found_exif = True
            elif marker in SOF_MARKERS and len(payload) >= 5 and result["width"] is None:
                height, width = struct.unpack(">HH", payload[1:5])
                result["width"], result["height"] = int(width), int(height)
            if found_exif and result["width"] is not None:
                break
            pos = seg_end

    @classmethod
    def _parse_tiff(cls, tiff: bytes, result: Dict[str, Any]) -> None:
        if len(tiff) < 8:
            return
        endian = "<" if tiff[:2] == b"II" else (">" if tiff[:2] == b"MM" else "")
        if not endian or struct.unpack(endian + "H", tiff[2:4])[0] != 42:
            return
        ifd0_offset = struct.unpack(endian + "I", tiff[4:8])[0]
        ifd0 = cls._read_ifd(tiff, ifd0_offset, endian)
        orient = ifd0.get(0x0112)
        if isinstance(orient, int) and 1 <= orient <= 8:
            result["orientation"] = orient
        desc = ifd0.get(0x010E)
        if isinstance(desc, str) and desc.strip():
            result["description"] = desc.strip()[:300]
        taken = cls._format_exif_date(ifd0.get(0x0132))
        exif_ptr = ifd0.get(0x8769)
        if isinstance(exif_ptr, int):
            exif_ifd = cls._read_ifd(tiff, exif_ptr, endian)
            orig = cls._format_exif_date(exif_ifd.get(0x9003)) or cls._format_exif_date(exif_ifd.get(0x9004))
            if orig:
                taken = orig
        if taken:
            result["taken_at"] = taken

    @classmethod
    def _read_ifd(cls, tiff: bytes, offset: int, endian: str) -> Dict[int, Any]:
        tags: Dict[int, Any] = {}
        if offset < 0 or offset + 2 > len(tiff):
            return tags
        count = struct.unpack(endian + "H", tiff[offset:offset + 2])[0]
        cursor = offset + 2
        for _ in range(min(count, 200)):
            if cursor + 12 > len(tiff):
                break
            tag, typ, num = struct.unpack(endian + "HHI", tiff[cursor:cursor + 8])
            val_bytes = tiff[cursor + 8:cursor + 12]
            cursor += 12
            val = cls._decode_tag(tiff, typ, num, val_bytes, endian)
            if val is not None:
                tags[tag] = val
        return tags

    @staticmethod
    def _decode_tag(tiff: bytes, typ: int, num: int, val_bytes: bytes, endian: str) -> Optional[Any]:
        if typ == 3 and num == 1:
            return int(struct.unpack(endian + "H", val_bytes[:2])[0])
        if typ == 4 and num == 1:
            return int(struct.unpack(endian + "I", val_bytes)[0])
        if typ == 2 and 0 < num <= 4096:
            if num <= 4:
                raw = val_bytes[:num]
            else:
                ptr = struct.unpack(endian + "I", val_bytes)[0]
                if ptr + num > len(tiff):
                    return None
                raw = tiff[ptr:ptr + num]
            return raw.rstrip(b"\x00").decode("utf-8", "replace").strip()
        return None

    @staticmethod
    def _format_exif_date(value: Any) -> str:
        if not isinstance(value, str):
            return ""
        match = EXIF_DATE_RE.match(value.strip())
        if not match:
            return ""
        return "%s-%s-%sT%s:%s:%s" % match.groups()
