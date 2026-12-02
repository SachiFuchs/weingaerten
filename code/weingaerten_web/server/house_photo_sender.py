"""Serves real house photos and cached thumbnails read-only via `/house-photo/<id>[/thumb]`."""
import logging
import os
from typing import Optional, Tuple

from .house_photo_store import HousePhotoStore

logger = logging.getLogger(__name__)

PREFIX = "/house-photo/"


class HousePhotoSender:
    """Resolves `/house-photo/<id>` and `/house-photo/<id>/thumb` through `HousePhotoStore`."""

    def __init__(self, store: Optional[HousePhotoStore]) -> None:
        """Args:
            store: active `HousePhotoStore` resolving ids inside `<home>/house/photos/`.
        """
        self._store = store

    @staticmethod
    def handles(path: str) -> bool:
        """Return True for URL paths under `/house-photo/`."""
        return path.startswith(PREFIX)

    def read(self, path: str) -> Optional[Tuple[bytes, str]]:
        """Return `(bytes, content_type)` for a valid photo request, else None."""
        if self._store is None or not path.startswith(PREFIX):
            return None
        parts = [p for p in path[len(PREFIX):].split("/") if p]
        if len(parts) == 1:
            photo_id, thumb = parts[0], False
        elif len(parts) == 2 and parts[1] == "thumb":
            photo_id, thumb = parts[0], True
        else:
            return None
        resolved = self._store.resolve_photo_file(photo_id, thumb=thumb)
        if resolved is None:
            return None
        abs_path, content_type = resolved
        if not os.path.isfile(abs_path):
            return None
        try:
            with open(abs_path, "rb") as handle:
                return handle.read(), content_type
        except OSError as exc:
            logger.warning("Cannot read house photo %s: %s", abs_path, exc)
            return None
