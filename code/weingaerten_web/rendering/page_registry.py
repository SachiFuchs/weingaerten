"""Maps the page urls to their page objects."""
import logging
from typing import Dict, List, Optional

from ..constants import CATALOG_PAGES
from ..pages.about_page import AboutPage
from ..pages.adressen_page import AdressenPage
from ..pages.decken_page import DeckenPage
from ..pages.fotos_page import FotosPage
from ..pages.grundriss_page import GrundrissPage
from ..pages.haus3d_page import Haus3dPage
from ..pages.homes_page import HomesPage
from ..pages.ifc_page import IfcPage
from ..pages.katalog_page import KatalogPage
from ..pages.kosten_page import KostenPage
from ..pages.mengen_page import MengenPage
from ..pages.doc_tree_page import DocTreePage
from ..pages.raeume_page import RaeumePage
from ..pages.section_overview_page import SectionOverviewPage
from ..pages.start_page import StartPage
from ..pages.tga_katalog_page import TgaKatalogPage
from ..pages.waende_page import WaendePage
from .page_context import PageContext

logger = logging.getLogger(__name__)

# pages that show one storey, chosen by `?storey=<id>`
STOREY_PAGES = ("/grundriss", "/waende", "/raeume", "/decken")
# pages with a document tree, node chosen by `?node=<id>`
DOC_PAGES = ("/handbuch", "/techdoku")

PLANUNG_OVERVIEW_ITEMS = (
    ("Grundriss", "/grundriss", "2D-Geschossgrundrisse mit Schnittebenen, Bemaßungen, Öffnungen und TGA-Darstellung."),
    ("Wände", "/waende", "Wandansichten, Schichtenaufbauten, Öffnungen, Bekleidungen und wandgebundene Installationen."),
    ("Räume", "/raeume", "Raumübersicht je Geschoss mit Flächen, Oberflächen, Boden- und Deckenaufbauten."),
    ("Decken", "/decken", "Bodenaufbau, Tragwerk und Deckenaufbau gemeinsam betrachten und bearbeiten."),
    ("Fotos", "/fotos", "Reale Haus- und Renovierungsfotos mit Raumzuordnung und 3D-Kameraperspektiven."),
)
KATALOG_OVERVIEW_ITEMS = (
    ("Materialien", "/katalog/materialien", "Baustoffe und Produkte mit Eigenschaften, Preisen und Herstellerbezug."),
    ("Aufbauten", "/katalog/aufbauten", "Mehrschichtige Wand-, Boden-, Decken- und Dachaufbauten aus Materialien."),
    ("Bauteile", "/katalog/bauteile", "Wiederverwendbare Bauteile wie Fenster, Türen, Treppen und Geländer."),
    ("Klassen", "/katalog/klassen", "Klassifizierung und Gruppierung von Katalogelementen."),
    ("Firmen", "/katalog/firmen", "Hersteller, Lieferanten und Handwerksbetriebe."),
    ("Adressen", "/katalog/adressen", "Adressbuch aller Firmen und Kontakte aus Dokumenten mit Funktionen, Kontaktdaten und Belegliste."),
    ("Dokumente", "/katalog/dokumente", "Erfasste Rechnungen, Angebote, Belege und Pläne."),
    ("TGA", "/katalog/tga", "Technische Gebäudeausrüstung (Elektro, Wasser, Abwasser, Heizung) inkl. Klassen und Bauteile."),
)
AUSWERTUNGEN_OVERVIEW_ITEMS = (
    ("Mengen", "/mengen", "Mengen- und Stücklisten (BOM), Flächen- und Volumenauswertungen sowie Modellvalidierung."),
    ("Kosten", "/kosten", "Kostenauswertung als Pivottabelle nach Jahr sowie Lieferanten oder Kategorien (Rechnungen und Angebote)."),
)


class PageRegistry:
    """All GET pages of the server."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context
        self._pages = {
            "/": StartPage(context),
            "/haus3d": Haus3dPage(context),
            "/planung": SectionOverviewPage(
                context, "Planung", "/planung",
                "Übersicht über die Planungsansichten des Gebäudes – von 2D-Grundrissen über Wände und Räume bis zur Fotodokumentation.",
                PLANUNG_OVERVIEW_ITEMS,
            ),
            "/grundriss": GrundrissPage(context),
            "/waende": WaendePage(context), "/raeume": RaeumePage(context), "/decken": DeckenPage(context),
            "/fotos": FotosPage(context),
            "/katalog": SectionOverviewPage(
                context, "Katalog", "/katalog",
                "Zentrale Stammdaten und Bauelemente für das Gebäudemodell – Materialien, Aufbauten, Bauteile, Klassen, Firmen, Dokumente und TGA.",
                KATALOG_OVERVIEW_ITEMS,
            ),
            "/auswertungen": SectionOverviewPage(
                context, "Auswertungen", "/auswertungen",
                "Auswertungen und Zusammenstellungen auf Basis des aktuellen Gebäudemodells.",
                AUSWERTUNGEN_OVERVIEW_ITEMS,
            ),
            "/mengen": MengenPage(context),
            "/kosten": KostenPage(context),
            "/homes": HomesPage(context), "/ifc": IfcPage(context),
            "/handbuch": DocTreePage(context, "/handbuch", "Benutzerhandbuch", "weingaerten-handbuch.md"),
            "/techdoku": DocTreePage(context, "/techdoku", "Tech.Doku", "weingaerten-techdoku.md"),
            "/about": AboutPage(context), "/katalog/tga": TgaKatalogPage(context),
            "/katalog/adressen": AdressenPage(context),
        }
        for slug in CATALOG_PAGES:
            self._pages["/katalog/" + slug] = KatalogPage(context, slug)

    def paths(self) -> List[str]:
        """Return every page url."""
        return list(self._pages)

    def has(self, path: str) -> bool:
        """Return True if path is a page url."""
        return path in self._pages

    def render(self, path: str, query: Optional[Dict[str, str]] = None) -> str:
        """Render the page of a url (see `has`); pages in STOREY_PAGES get the `storey` query value."""
        page = self._pages[path]
        query = query or {}
        if path == "/grundriss":
            return page.render(query.get("storey"), query.get("cut"))
        if path in STOREY_PAGES:
            return page.render(query.get("storey"))
        if path in DOC_PAGES:
            return page.render(query.get("node"))
        return page.render()

    def render_not_found(self) -> str:
        """Render the 404 page."""
        return self._context.layout.render("404", "", "<h1>404</h1><p>Seite nicht gefunden.</p>")
