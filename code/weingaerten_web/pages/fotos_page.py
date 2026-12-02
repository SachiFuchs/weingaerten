"""Page /fotos (under Planung): real house photos with variable thumbnails, multi-select and tagging."""
import logging
from typing import Any, Dict

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext
from .photo_ref_collector import PhotoRefCollector

logger = logging.getLogger(__name__)

TITLE, URL = "Fotos", "/fotos"


class FotosPage:
    """Renders `/fotos` with embedded photo list, model references, assignment dialog and lightbox."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services including `photos` (`HousePhotoStore`).
        """
        self._context = context

    def render(self) -> str:
        """Return the complete HTML for `/fotos`."""
        context = self._context
        house = context.house_or_none()
        if house is None:
            return context.core_missing_page(TITLE, URL, TITLE)
        photos = context.photos.list_photos() if context.photos is not None else []
        photos_dir = context.photos.photos_dir() if context.photos is not None else ""
        refs = PhotoRefCollector.collect(context, house)
        payload: Dict[str, Any] = {
            "photos": photos, "photos_dir": photos_dir, "rooms": refs["rooms"],
            "areas": refs["areas"], "tga_trades": refs["tga_trades"],
            "catalog": refs["catalog"], "tga_instances": refs["tga_instances"],
        }
        body = (
            self._body_html(photos_dir)
            + '<script type="application/json" id="fotodata">%s</script>' % HtmlTools.embed_json(payload)
            + '<script>%s</script>' % context.assets.text("fotos_dialog.js")
            + '<script>%s</script>' % context.assets.text("fotos.js")
        )
        return context.model_page(TITLE, URL, body, house, "<style>main{max-width:none}</style>")

    @staticmethod
    def _body_html(photos_dir: str) -> str:
        return (
            '<div class="fotos-page">'
            '<div class="fotos-head">'
            '<div><h1>Fotos</h1>'
            '<p class="sub">Reale Bau- und Renovierungsfotos verwalten, Räumen, Materialien, Herstellern und TGA zuordnen · '
            'Ordner: <code>%s</code></p></div>'
            '<div class="fotos-head-actions">'
            '<label class="btn" for="foto-file-input">+ Fotos hochladen</label>'
            '<input type="file" id="foto-file-input" accept="image/jpeg,image/png,image/webp" multiple hidden>'
            '<button type="button" class="btn2" id="foto-rescan" title="Ordner auf neue lokal kopierte Fotos prüfen">Ordner einlesen</button>'
            '</div></div>'
            '<div class="fotos-sticky">'
            '<div class="fotos-toolbar">'
            '<div class="fotos-filters">'
            '<input type="search" id="foto-search" placeholder="Suche (Kommentar, Titel, Datei, Ordner)…">'
            '<select id="foto-filter-room"><option value="">Alle Räume / Bereiche</option></select>'
            '<select id="foto-filter-year"><option value="">Alle Jahre</option></select>'
            '<select id="foto-filter-cam">'
            '<option value="">Kamera: Alle</option><option value="any">Mit 3D-Kamera</option>'
            '<option value="manual">Kamera: Manuell</option><option value="ai">Kamera: KI-Schätzung</option>'
            '<option value="none">Ohne 3D-Kamera</option></select>'
            '<select id="foto-filter-ref"><option value="">Alle Verweise</option></select>'
            '<select id="foto-sort">'
            '<option value="date_desc">Neueste zuerst</option><option value="date_asc">Älteste zuerst</option>'
            '<option value="file_asc">Dateiname A–Z</option><option value="added_desc">Zuletzt hinzugefügt</option>'
            '</select></div>'
            '<div class="fotos-size">'
            '<span class="fotos-size-lbl">Größe:</span>'
            '<button type="button" class="sz-btn" data-size="130">S</button>'
            '<button type="button" class="sz-btn" data-size="190">M</button>'
            '<button type="button" class="sz-btn" data-size="260">L</button>'
            '<button type="button" class="sz-btn" data-size="340">XL</button>'
            '<input type="range" id="foto-size-range" min="110" max="360" step="10" value="190" title="Thumbnail-Größe">'
            '</div></div>'
            '<div class="fotos-selbar" id="foto-selbar">'
            '<div class="fotos-sel-left"><strong id="foto-count-lbl">0 Fotos</strong>'
            '<span id="foto-sel-info"></span>'
            '<button type="button" class="btn2 btn-sm" id="foto-sel-all">Alle sichtbaren</button>'
            '<button type="button" class="btn2 btn-sm" id="foto-sel-none" disabled>Auswahl aufheben</button></div>'
            '<div class="fotos-sel-right">'
            '<button type="button" class="btn btn-sm" id="foto-bulk-edit" disabled>Zuordnen / Bearbeiten…</button>'
            '<button type="button" class="btn2 btn-sm btn-danger" id="foto-bulk-del" disabled>Löschen</button>'
            '</div></div>'
            '<div id="foto-status" class="fotos-status" aria-live="polite"></div>'
            '</div>'
            '<div id="foto-dropzone" class="fotos-dropzone">Fotos hier ablegen zum Hochladen…</div>'
            '<div id="fotogrid" class="foto-grid"></div>'
            '<dialog id="foto-dlg" class="foto-dlg"></dialog>'
            '<dialog id="foto-lightbox" class="foto-lightbox"></dialog></div>'
        ) % HtmlTools.escape(photos_dir)
