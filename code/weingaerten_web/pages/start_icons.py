"""Inline SVG icons for the application overview cards on the start page."""
import logging
from typing import Dict

logger = logging.getLogger(__name__)

_SVG_WRAP = (
    '<svg class="start-ico" viewBox="0 0 24 24" width="22" height="22" '
    'fill="none" stroke="currentColor" stroke-width="1.8" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
)

_ICON_PATHS: Dict[str, str] = {
    "haus3d": (
        '<path d="M12 2.5 3.5 7.2v9.6L12 21.5l8.5-4.7V7.2L12 2.5z"/>'
        '<path d="M3.5 7.2 12 12l8.5-4.8M12 12v9.5"/>'
    ),
    "planung": (
        '<rect x="3" y="4" width="18" height="16" rx="1.5"/>'
        '<path d="M3 10h9v10M12 14h9M16 4v6"/>'
    ),
    "materialien": (
        '<path d="M12 3 3 7.5 12 12l9-4.5L12 3z"/>'
        '<path d="M3 12l9 4.5 9-4.5M3 16.5 12 21l9-4.5"/>'
    ),
    "katalog": (
        '<rect x="3" y="3" width="7.5" height="7.5" rx="1"/>'
        '<rect x="13.5" y="3" width="7.5" height="7.5" rx="1"/>'
        '<rect x="3" y="13.5" width="7.5" height="7.5" rx="1"/>'
        '<rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1"/>'
    ),
    "dokumente": (
        '<path d="M6 2.5h8l4 4V21.5H6z"/>'
        '<path d="M14 2.5v4h4M9 11h6M9 14.5h6M9 18h4"/>'
    ),
    "tga": (
        '<path d="M13 2 5 13h6l-1 9 9-12h-6l0-8z"/>'
    ),
    "smarthome": (
        '<path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-9.5z"/>'
        '<path d="M9 15a4 4 0 0 1 6 0M12 18h.01"/>'
    ),
    "heizung": (
        '<path d="M12 2.5c2.2 3 4.5 5.2 4.5 8.5a4.5 4.5 0 1 1-9 0c0-1.6.7-3.1 1.7-4.5.3 1.4 1.1 2.2 2.1 2.5-.2-2.2.2-4.4.7-6.5z"/>'
        '<path d="M4 20.5h16"/>'
    ),
    "mengen": (
        '<path d="M4 20h16M6 16v-5M11 16V7M16 16v-8M20 16v-3"/>'
    ),
    "kosten": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M15.2 8.8A4.2 4.2 0 0 0 8.5 12a4.2 4.2 0 0 0 6.7 3.2M7.5 10.7h5.2M7.5 13.3h5.2"/>'
    ),
    "admin": (
        '<path d="M3 10.5 12 3l9 7.5"/>'
        '<path d="M5.5 9.5V20h13V9.5"/>'
        '<circle cx="12" cy="14.5" r="2.2"/>'
    ),
    "ifc": (
        '<path d="M7 7h12m0 0-3.5-3.5M19 7l-3.5 3.5"/>'
        '<path d="M17 17H5m0 0 3.5-3.5M5 17l3.5 3.5"/>'
    ),
    "handbuch": (
        '<path d="M3 5.5A2.5 2.5 0 0 1 5.5 3H12v17H5.5A2.5 2.5 0 0 0 3 22V5.5z"/>'
        '<path d="M21 5.5A2.5 2.5 0 0 0 18.5 3H12v17h6.5A2.5 2.5 0 0 1 21 22V5.5z"/>'
    ),
    "techdoku": (
        '<path d="m8 7-5 5 5 5M16 7l5 5-5 5M13.5 4.5l-3 15"/>'
    ),
}


class StartIcons:
    """Provides compact inline SVG icons for the start page tiles."""

    @staticmethod
    def svg(name: str) -> str:
        """Return the inline SVG markup for a named icon.

        Args:
            name: icon key from `_ICON_PATHS`.

        Returns:
            Inline `<svg>` HTML string; falls back to `katalog` if unknown.
        """
        inner = _ICON_PATHS.get(name, _ICON_PATHS["katalog"])
        return _SVG_WRAP % inner
