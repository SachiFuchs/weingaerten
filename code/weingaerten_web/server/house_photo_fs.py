"""Filesystem operations for house photos: folder auto-discovery, atomic JSON persistence, thumbs and trash."""
import datetime
import hashlib
import json
import logging
import os
import shutil
import uuid
from typing import Any, Dict, List, Optional

from .house_photo_exif import HousePhotoExif
from .house_photo_validator import HousePhotoValidator, RESERVED_DIRS

logger = logging.getLogger(__name__)

META_FILENAME = "photos.json"
THUMBS_DIR = "_thumbs"
TRASH_DIR = "_trash"


class HousePhotoFs:
    """Stateless filesystem helper for `<home>/house/photos/` (JSON, auto-discovery, thumbs, `_trash`)."""

    @staticmethod
    def meta_path(root: str) -> str:
        """Return the path to `photos.json` inside `root`."""
        return os.path.join(root, META_FILENAME)

    @classmethod
    def read_entries(cls, root: str) -> List[Dict[str, Any]]:
        """Read and normalize all entries from `photos.json` (empty list if missing or unreadable)."""
        path = cls.meta_path(root)
        if not os.path.isfile(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except Exception as exc:
            logger.warning("Could not read %s: %s", path, exc)
            return []
        raw_list = data.get("photos") if isinstance(data, dict) else None
        if not isinstance(raw_list, list):
            return []
        return [item for item in (HousePhotoValidator.normalize_entry(r) for r in raw_list) if item is not None]

    @classmethod
    def write_entries(cls, root: str, items: List[Dict[str, Any]]) -> None:
        """Atomically persist `photos.json` inside `root`."""
        path = cls.meta_path(root)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "photos": items}, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)

    @classmethod
    def sync_folder(cls, root: str) -> List[Dict[str, Any]]:
        """Read `photos.json`, auto-discover newly added image files in `root`, and persist if changed."""
        items = cls.read_entries(root)
        if not os.path.isdir(root):
            return items
        known = {p["file"].casefold() for p in items}
        changed = False
        missing_by_sha: Dict[str, Dict[str, Any]] = {}
        for entry in items:
            abs_existing = os.path.join(root, *entry["file"].split("/"))
            if os.path.isfile(abs_existing):
                if not entry.get("sha256"):
                    entry["sha256"] = cls.file_sha256(abs_existing)
                    changed = True
            elif entry.get("sha256"):
                missing_by_sha.setdefault(entry["sha256"], entry)
        for folder, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in RESERVED_DIRS and not d.startswith("."))
            for name in sorted(files):
                if name == META_FILENAME or not HousePhotoValidator.is_allowed_image(name):
                    continue
                abs_file = os.path.join(folder, name)
                rel = os.path.relpath(abs_file, root).replace(os.sep, "/")
                if rel.casefold() in known:
                    continue
                digest = cls.file_sha256(abs_file)
                moved = missing_by_sha.pop(digest, None) if digest else None
                if moved is not None:
                    moved["file"] = rel
                    known.add(rel.casefold())
                    changed = True
                    continue
                items.append(cls.build_entry(rel, abs_file))
                known.add(rel.casefold())
                changed = True
        if changed:
            cls.write_entries(root, items)
        return items

    @staticmethod
    def build_entry(rel_file: str, abs_file: str) -> Dict[str, Any]:
        """Create a fresh photo metadata entry by inspecting EXIF and mtime of `abs_file`."""
        exif = HousePhotoExif.inspect(abs_file)
        now = datetime.datetime.now().isoformat(timespec="seconds")
        taken = exif.get("taken_at") or ""
        if not taken:
            try:
                taken = datetime.datetime.fromtimestamp(os.path.getmtime(abs_file)).isoformat(timespec="seconds")
            except OSError:
                taken = now
        return {
            "id": "p-" + uuid.uuid4().hex[:10],
            "file": rel_file,
            "title": "",
            "comment": exif.get("description") or "",
            "taken_at": taken,
            "added_at": now,
            "width": exif.get("width"),
            "height": exif.get("height"),
            "orientation": exif.get("orientation") or 1,
            "sha256": HousePhotoFs.file_sha256(abs_file),
            "rooms": [],
            "areas": [],
            "refs": HousePhotoValidator.normalize_refs({}),
            "camera": None,
        }

    @staticmethod
    def file_sha256(abs_file: str) -> str:
        """Compute the lowercase hex SHA-256 digest of a file on disk (empty string on error)."""
        digest = hashlib.sha256()
        try:
            with open(abs_file, "rb") as handle:
                while True:
                    chunk = handle.read(65536)
                    if not chunk:
                        break
                    digest.update(chunk)
            return digest.hexdigest()
        except OSError:
            return ""

    @staticmethod
    def enrich(root: str, entry: Dict[str, Any]) -> Dict[str, Any]:
        """Return a copy of `entry` augmented with `missing` and `has_thumb` flags."""
        abs_file = os.path.join(root, *entry["file"].split("/"))
        thumb_file = os.path.join(root, THUMBS_DIR, f"{entry['id']}.jpg")
        enriched = dict(entry)
        enriched["missing"] = not os.path.isfile(abs_file)
        enriched["has_thumb"] = os.path.isfile(thumb_file)
        return enriched

    @staticmethod
    def unique_rel_path(root: str, rel_path: str) -> str:
        """Append `-2`, `-3`, ... to the filename if `rel_path` already exists under `root`."""
        if not os.path.exists(os.path.join(root, *rel_path.split("/"))):
            return rel_path
        folder, _, name = rel_path.rpartition("/")
        stem, ext = name.rsplit(".", 1)
        idx = 2
        while True:
            cand_name = f"{stem}-{idx}.{ext}"
            cand_rel = f"{folder}/{cand_name}" if folder else cand_name
            if not os.path.exists(os.path.join(root, *cand_rel.split("/"))):
                return cand_rel
            idx += 1

    @staticmethod
    def overwrite_file(root: str, existing: Dict[str, Any], raw_img: bytes,
                       thumb_bytes: Optional[bytes], digest: str) -> None:
        """Overwrite an existing image file and refresh dimensions/EXIF/hash while keeping metadata."""
        abs_file = os.path.join(root, *existing["file"].split("/"))
        os.makedirs(os.path.dirname(abs_file), exist_ok=True)
        with open(abs_file, "wb") as handle:
            handle.write(raw_img)
        exif = HousePhotoExif.inspect(abs_file)
        existing["width"], existing["height"] = exif.get("width"), exif.get("height")
        existing["orientation"] = exif.get("orientation") or 1
        existing["sha256"] = digest
        if not existing.get("taken_at") and exif.get("taken_at"):
            existing["taken_at"] = exif["taken_at"]
        if thumb_bytes is not None:
            HousePhotoFs.write_thumb(root, existing["id"], thumb_bytes)

    @staticmethod
    def write_thumb(root: str, photo_id: str, raw: bytes) -> None:
        """Write a cached JPEG thumbnail to `<root>/_thumbs/<photo_id>.jpg`."""
        thumbs_root = os.path.join(root, THUMBS_DIR)
        os.makedirs(thumbs_root, exist_ok=True)
        with open(os.path.join(thumbs_root, f"{photo_id}.jpg"), "wb") as handle:
            handle.write(raw)

    @staticmethod
    def move_to_trash(root: str, entry: Dict[str, Any]) -> None:
        """Move the original image into `<root>/_trash/` and remove its cached thumbnail."""
        src = os.path.join(root, *entry["file"].split("/"))
        if os.path.isfile(src):
            trash_root = os.path.join(root, TRASH_DIR)
            os.makedirs(trash_root, exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            shutil.move(src, os.path.join(trash_root, f"{stamp}-{entry['id']}-{os.path.basename(src)}"))
        thumb = os.path.join(root, THUMBS_DIR, f"{entry['id']}.jpg")
        if os.path.isfile(thumb):
            try:
                os.remove(thumb)
            except OSError:
                logger.warning("Could not remove thumbnail %s", thumb)

    @staticmethod
    def resolve_safe_path(root: str, entry: Dict[str, Any], thumb: bool) -> Optional[tuple]:
        """Resolve `(abs_path, content_type)` while enforcing `commonpath` inside `root`."""
        real_root = os.path.realpath(root)
        if thumb:
            thumb_path = os.path.realpath(os.path.join(real_root, THUMBS_DIR, f"{entry['id']}.jpg"))
            if os.path.commonpath([real_root, thumb_path]) == real_root and os.path.isfile(thumb_path):
                return thumb_path, "image/jpeg"
        target = os.path.realpath(os.path.join(real_root, *entry["file"].split("/")))
        if os.path.commonpath([real_root, target]) != real_root or not os.path.isfile(target):
            return None
        return target, HousePhotoValidator.content_type_for(entry["file"])
