"""Maps the page urls to their page objects."""
import logging
from typing import Dict, List, Optional

from ..constants import CATALOG_PAGES
from ..pages.about_page import AboutPage
from ..pages.adressen_page import AdressenPage
from ..pages.decken_page import DeckenPage
from ..pages.fotos_page import FotosPage
from ..pages.fundament_page import FundamentPage
from ..pages.grundriss_page import GrundrissPage
from ..pages.haus3d_page import Haus3dPage
from ..pages.heizung_page import HeizungPage
from ..pages.homes_page import HomesPage
from ..pages.ifc_page import IfcPage
from ..pages.katalog_page import KatalogPage
from ..pages.kosten_page import KostenPage
from ..pages.mengen_page import MengenPage
from ..pages.doc_tree_page import DocTreePage
from ..pages.raeume_page import RaeumePage
from ..pages.section_overview_page import SectionOverviewPage
from ..pages.smarthome_page import SmartHomePage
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
    ("Fundament", "/planung/fundament", "Gründungszonen, Streifen- und Einzelfundamente, Standortdaten, Schnitte und Plausibilitätsprüfungen (KG 320)."),
)
KATALOG_OVERVIEW_ITEMS = (
    ("Materialien", "/katalog/materialien", "Baustoffe und Produkte mit Eigenschaften, Preisen und Herstellerbezug."),
    ("Aufbauten", "/katalog/aufbauten", "Mehrschichtige Wand-, Boden-, Decken- und Dachaufbauten aus Materialien."),
    ("Bauteile", "/katalog/bauteile", "Wiederverwendbare Bauteile wie Fenster, Türen, Treppen und Geländer."),
    ("Klassen", "/katalog/klassen", "Klassifizierung und Gruppierung von Katalogelementen."),
    ("Firmen & Adressen", "/katalog/firmen", "Hersteller, Lieferanten, Handwerker und Adressbuch mit Ansprechpartnern, Kontaktdaten und Belegliste."),
    ("Dokumente", "/katalog/dokumente", "Erfasste Rechnungen, Angebote, Belege und Pläne."),
    ("Fotos", "/fotos", "Reale Haus- und Renovierungsfotos mit Raumzuordnung und 3D-Kameraperspektiven."),
    ("TGA", "/katalog/tga", "Technische Gebäudeausrüstung (Elektro, Wasser, Abwasser, Heizung) inkl. Klassen und Bauteile."),
)
SMARTHOME_OVERVIEW_ITEMS = (
    ("Geräte", "/smarthome/geraete", "Alle Smart-Home-Geräte & Sensoren (Philips Hue, Tuya / Smart Life) mit Live-Zustand, Steuerung und Detailansicht."),
    ("Räume, Zonen & Szenen", "/smarthome/raeume", "Steuerung und Szenen-Aufruf pro Raum und Zone inkl. direktem Filter-Link zu den Geräten."),
    ("Katalog-Abgleich", "/smarthome/katalog", "Abgleich erkannter Gerätetypen mit Materialien und TGA-Komponenten inkl. 3D-Geometrie."),
    ("Verbindungen", "/smarthome/verbindungen", "Provider-Konfiguration (Philips Hue Bridge, Tuya Cloud) und Zugangsdaten im Windows Keystore."),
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
                "Übersicht über die Planungsansichten des Gebäudes – von 2D-Grundrissen über Wände, Räume und Decken bis zum Fundament.",
                PLANUNG_OVERVIEW_ITEMS,
            ),
            "/grundriss": GrundrissPage(context),
            "/waende": WaendePage(context), "/raeume": RaeumePage(context), "/decken": DeckenPage(context),
            "/planung/fundament": FundamentPage(context),
            "/katalog": SectionOverviewPage(
                context, "Katalog", "/katalog",
                "Zentrale Stammdaten und Bauelemente für das Gebäudemodell – Materialien, Aufbauten, Bauteile, Klassen, Firmen, Dokumente, Fotos und TGA.",
                KATALOG_OVERVIEW_ITEMS,
            ),
            "/fotos": FotosPage(context),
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
            "/smarthome": SectionOverviewPage(
                context, "Smart Home", "/smarthome",
                "Smart-Home-Systeme, lokale Geräte, Credentials im Windows Keystore, Steuerung sowie Katalog- und TGA-Abgleich.",
                SMARTHOME_OVERVIEW_ITEMS,
            ),
            "/smarthome/geraete": SmartHomePage(context, view="geraete"),
            "/smarthome/raeume": SmartHomePage(context, view="raeume"),
            "/smarthome/katalog": SmartHomePage(context, view="katalog"),
            "/smarthome/verbindungen": SmartHomePage(context, view="verbindungen"),
            "/heizung": HeizungPage(context),
        }
        for slug in CATALOG_PAGES:
            self._pages["/katalog/" + slug] = KatalogPage(context, slug)
        # Unified companies & address book page replaces the generic KatalogPage for /katalog/firmen
        self._pages["/katalog/firmen"] = AdressenPage(context)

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
