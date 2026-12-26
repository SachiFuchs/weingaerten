"""Start page (`/`): compact single-page overview of all applications without loading 3D."""
import logging
from typing import Sequence, Tuple

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext
from .start_icons import StartIcons

logger = logging.getLogger(__name__)

# (icon_key, tone_class, title, href, description, sublinks)
_SubLink = Tuple[str, str]
_CardDef = Tuple[str, str, str, str, str, Sequence[_SubLink]]

START_CARDS: Tuple[_CardDef, ...] = (
    (
        "haus3d", "st-blue", "Haus 3D", "/haus3d",
        "Interaktives 3D-Modell mit Geschossen, Technik, Schnitten, Ansichten & 3D-Fotos.",
        (),
    ),
    (
        "planung", "st-blue", "Planung", "/planung",
        "2D-Grundrisse, Wandansichten, Räume, Decken & Fundament.",
        (("Grundriss", "/grundriss"), ("Wände", "/waende"), ("Räume", "/raeume"),
         ("Decken", "/decken"), ("Fundament", "/planung/fundament")),
    ),
    (
        "materialien", "st-teal", "Materialien", "/katalog/materialien",
        "Baustoffe & Produkte mit Eigenschaften, Preisen, Fotos und Herstellerbezug.",
        (),
    ),
    (
        "katalog", "st-teal", "Katalog & Bauteile", "/katalog",
        "Zentrale Stammdaten: Schichtaufbauten, Bauteile, Klassen, Firmen, Adressen & Fotos.",
        (("Aufbauten", "/katalog/aufbauten"), ("Bauteile", "/katalog/bauteile"),
         ("Klassen", "/katalog/klassen"), ("Firmen & Adressen", "/katalog/firmen"),
         ("Fotos", "/fotos")),
    ),
    (
        "dokumente", "st-amber", "Dokumente", "/katalog/dokumente",
        "Erfasste Rechnungen, Angebote, Belege & Pläne mit PDF-Ansicht und Positionen.",
        (),
    ),
    (
        "tga", "st-orange", "TGA", "/katalog/tga",
        "Technische Gebäudeausrüstung: Elektro, Wasser, Abwasser & Heizung im Baum und Editor.",
        (),
    ),
    (
        "smarthome", "st-orange", "Smart Home", "/smarthome",
        "Lokale Smart-Home-Systeme, Credentials, Steuerung & Katalog-/TGA-Abgleich.",
        (("Geräte", "/smarthome/geraete"), ("Räume, Zonen & Szenen", "/smarthome/raeume"), ("Katalog-Abgleich", "/smarthome/katalog"), ("Verbindungen", "/smarthome/verbindungen")),
    ),
    (
        "heizung", "st-orange", "Heizung", "/heizung",
        "Interaktives Heizungsschema (WSB 8, Naturbo DG, Bekotec EG): Live-Monitoring, Simulation & Tagebuch.",
        (),
    ),
    (
        "mengen", "st-green", "Mengen", "/mengen",
        "Stücklisten (BOM), Flächen- & Volumenauswertungen sowie Modellvalidierung.",
        (),
    ),
    (
        "kosten", "st-green", "Kosten", "/kosten",
        "Kostenauswertung als Pivottabelle nach Jahr, Lieferanten & Kategorien.",
        (),
    ),
    (
        "admin", "st-slate", "Administration", "/homes",
        "Multi-Home-Verwaltung: Instanzen wechseln, klonen, anlegen oder umbenennen.",
        (("Homes", "/homes"),),
    ),
    (
        "ifc", "st-slate", "Export / Import (IFC)", "/ifc",
        "IFC4-Export, Upload, Vorschau, Import & Vollständigkeitsprüfung.",
        (),
    ),
    (
        "handbuch", "st-indigo", "Benutzerhandbuch", "/handbuch",
        "Schritt-für-Schritt-Anleitungen zur Bedienung aller Bereiche der Anwendung.",
        (),
    ),
    (
        "techdoku", "st-indigo", "Tech. Doku", "/techdoku",
        "Architektur, Fachmodell, Klassenübersicht, Tests & Systeminformationen.",
        (("About", "/about"),),
    ),
)


class StartPage:
    """Renders the compact single-page application launcher at `/`."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self) -> str:
        """Return the rendered HTML start page without loading 3D geometry."""
        logger.debug("Rendering start page with %d tiles", len(START_CARDS))
        tiles = "".join(self._render_card(card) for card in START_CARDS)
        body = (
            '<div class="start-page">'
            '<div class="start-head">'
            '<h1>Übersicht</h1>'
            '<p class="start-sub">Digitaler Zwilling für private Wohngebäude – 3D-Modell, Planung, Bauteile, TGA, Mengen, Kosten &amp; Dokumentation.</p>'
            '</div>'
            '<div class="start-grid">%s</div>'
            '</div>'
            % tiles
        )
        return self._context.layout.render("Start", "/", body)

    @staticmethod
    def _render_card(card: _CardDef) -> str:
        icon_key, tone, title, href, desc, sublinks = card
        sub_html = ""
        if sublinks:
            pills = "".join(
                '<a class="start-pill" href="%s">%s</a>'
                % (HtmlTools.escape(link_href), HtmlTools.escape(link_label))
                for link_label, link_href in sublinks
            )
            sub_html = '<div class="start-pills">%s</div>' % pills
        return (
            '<section class="start-card">'
            '<a class="start-card-main" href="%s">'
            '<span class="start-ico-wrap %s">%s</span>'
            '<span class="start-card-text">'
            '<span class="start-card-title">%s</span>'
            '<span class="start-card-desc">%s</span>'
            '</span>'
            '</a>'
            '%s'
            '</section>'
            % (
                HtmlTools.escape(href),
                HtmlTools.escape(tone),
                StartIcons.svg(icon_key),
                HtmlTools.escape(title),
                HtmlTools.escape(desc),
                sub_html,
            )
        )
