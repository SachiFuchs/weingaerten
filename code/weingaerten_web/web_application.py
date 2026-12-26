"""Wires settings, assets, core, pages and API of the web server."""
import logging
from typing import Optional

from .core_client import CoreClient
from .heating.heating_manager import HeatingManager
from .rendering.page_context import PageContext
from .rendering.page_layout import PageLayout
from .rendering.page_registry import PageRegistry
from .server.api_router import ApiRouter
from .server.home_lock import HomeLock
from .server.home_manager import HomeManager
from .server.house_photo_store import HousePhotoStore
from .server.viewpoint_store import ViewpointStore
from .server_settings import ServerSettings
from .smarthome.smart_home_manager import SmartHomeManager
from .static_assets import StaticAssets

logger = logging.getLogger(__name__)

__all__ = ["WebApplication", "ServerSettings"]


class WebApplication:
    """The objects shared by all requests."""

    def __init__(self, settings: ServerSettings, active_lock: Optional[HomeLock] = None) -> None:
        """Load the assets and the core and build pages and API.

        Args:
            settings: port, paths and start time.
            active_lock: already acquired OS-level `HomeLock` for the active home, if any.
        """
        self.settings = settings
        self.assets = StaticAssets(settings.static_dir)
        self.core = CoreClient(settings.core_dir)
        self.homes = HomeManager(settings, active_lock)
        self.viewpoints = ViewpointStore(settings)
        self.photos = HousePhotoStore(settings)
        self.smarthome = SmartHomeManager(settings, self.core)
        self.heating = HeatingManager(settings, self.smarthome)
        self.layout = PageLayout(self.assets, settings.instance_info)
        self.pages = PageRegistry(PageContext(settings, self.core, self.assets, self.layout,
                                              self.homes, self.viewpoints, self.photos,
                                              self.smarthome, self.heating))
        self.api = ApiRouter(self.core, self.homes, self.viewpoints, self.photos,
                             self.smarthome, self.heating)
