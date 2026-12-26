"""Forwards a checked API request to the core command and maps the answer to an HTTP status."""
import logging
from typing import Any, Dict, Optional, Tuple

from ..constants import (
    API_COMMANDS, CORE_MISSING, HEATING_API_ROUTES, HOME_API_ROUTES,
    PHOTO_API_ROUTES, SMARTHOME_API_ROUTES, VIEWPOINT_API_ROUTES,
)
from ..core_client import CoreClient
from ..heating.heating_manager import HeatingManager
from ..smarthome.smart_home_manager import SmartHomeManager
from .api_arguments import ApiArguments
from .home_manager import HomeManager
from .house_photo_store import HousePhotoStore
from .viewpoint_store import ViewpointStore

logger = logging.getLogger(__name__)


class ApiRouter:
    """POST /api/* → core command, HomeManager, ViewpointStore or HousePhotoStore."""

    def __init__(self, core: CoreClient, homes: Optional[HomeManager] = None,
                 viewpoints: Optional[ViewpointStore] = None,
                 photos: Optional[HousePhotoStore] = None,
                 smarthome: Optional[SmartHomeManager] = None,
                 heating: Optional[HeatingManager] = None) -> None:
        """Args:
            core: the core client.
            homes: optional HomeManager for `/api/homes/*` routes.
            viewpoints: optional ViewpointStore for `/api/viewpoints/*` routes.
            photos: optional HousePhotoStore for `/api/photos/*` routes.
            smarthome: optional SmartHomeManager for `/api/smarthome/*` routes.
            heating: optional HeatingManager for `/api/heating/*` routes.
        """
        self._core = core
        self._homes = homes
        self._viewpoints = viewpoints
        self._photos = photos
        self._smarthome = smarthome
        self._heating = heating

    def answer(self, path: str, request: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Return (status, JSON body) of an API call.

        Core errors become 400 with `{error, errors?}`; a successful answer is returned unchanged.
        """
        if path in HOME_API_ROUTES:
            if self._homes is None:
                return 500, {"error": "Home-Verwaltung nicht verfügbar"}
            return self._homes.handle_api(path, request)
        if path in VIEWPOINT_API_ROUTES:
            if self._viewpoints is None:
                return 500, {"error": "Standort-Verwaltung nicht verfügbar"}
            return self._viewpoints.handle_api(path, request)
        if path in PHOTO_API_ROUTES:
            if self._photos is None:
                return 500, {"error": "Foto-Verwaltung nicht verfügbar"}
            return self._photos.handle_api(path, request)
        if path in SMARTHOME_API_ROUTES:
            if self._smarthome is None:
                return 500, {"error": "Smart-Home-Verwaltung nicht verfügbar"}
            return self._smarthome.handle_api(path, request)
        if path in HEATING_API_ROUTES:
            if self._heating is None:
                return 500, {"error": "Heizungs-Verwaltung nicht verfügbar"}
            return self._heating.handle_api(path, request)
        if path not in API_COMMANDS:
            return 404, {"error": "not found"}
        if not self._core.available:
            return 500, {"error": CORE_MISSING}
        arguments = ApiArguments.for_route(path, request)
        if arguments is None:
            return 400, {"error": "invalid request"}
        logger.debug("POST %s -> %s", path, API_COMMANDS[path])
        answer = self._core.ask(API_COMMANDS[path], **arguments)
        if isinstance(answer, dict) and "error" in answer:
            body = {"error": answer["error"]}
            if isinstance(answer.get("errors"), list):
                body["errors"] = answer["errors"]
            return 400, body
        return 200, answer
