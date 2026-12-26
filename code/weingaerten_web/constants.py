"""Fixed tables of the web server: patterns, menu, catalog pages, routes."""
import logging
import re

logger = logging.getLogger(__name__)

CORE_MISSING = "Weingärten-Core fehlt – weingaerten-core.md ausführen"
LIBRARY_FILES = ("three.module.js", "OrbitControls.js")

REF_RE = re.compile(r"^(material|assembly|class|component|company|document|storey):[a-z0-9]+(-[a-z0-9]+)*$")
EDIT_RE = re.compile(r"^(material|assembly|class|component|company|tga-class|tga-component):[a-z0-9]+(-[a-z0-9]+)*$")
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CATALOG_TYPES = ("material", "assembly", "class", "component", "company", "document")

PLANUNG_URLS = ("/grundriss", "/waende", "/raeume", "/decken", "/planung/fundament")
KATALOG_URLS = ("/fotos",)
AUSWERTUNGEN_URLS = ("/mengen", "/kosten")
ADMIN_URLS = ("/homes", "/ifc")

# (label, url, is sub entry)
MENU = [("Start", "/", 0),
        ("Haus 3D", "/haus3d", 0),
        ("Planung", "/planung", 0),
        ("Grundriss", "/grundriss", 1), ("Wände", "/waende", 1), ("Räume", "/raeume", 1), ("Decken", "/decken", 1),
        ("Fundament", "/planung/fundament", 1),
        ("Katalog", "/katalog", 0),
        ("Materialien", "/katalog/materialien", 1), ("Aufbauten", "/katalog/aufbauten", 1),
        ("Bauteile", "/katalog/bauteile", 1),
        ("Klassen", "/katalog/klassen", 1), ("Firmen & Adressen", "/katalog/firmen", 1),
        ("Dokumente", "/katalog/dokumente", 1), ("Fotos", "/fotos", 1), ("TGA", "/katalog/tga", 1),
        ("Smart Home", "/smarthome", 0),
        ("Geräte", "/smarthome/geraete", 1),
        ("Räume, Zonen & Szenen", "/smarthome/raeume", 1),
        ("Katalog-Abgleich", "/smarthome/katalog", 1),
        ("Verbindungen", "/smarthome/verbindungen", 1),
        ("Heizung", "/heizung", 0),
        ("Auswertungen", "/auswertungen", 0),
        ("Mengen", "/mengen", 1), ("Kosten", "/kosten", 1),
        ("Administration", "/administration", 0),
        ("Homes", "/homes", 1),
        ("Export/Import", "/ifc", 1),
        ("Benutzerhandbuch", "/handbuch", 0), ("Tech.Doku", "/techdoku", 0), ("About", "/about", 0)]

# catalog page slug -> (element type, title, label of the "new" button)
CATALOG_PAGES = {"materialien": ("material", "Materialien", "+ Material"), "aufbauten": ("assembly", "Aufbauten", "+ Aufbau"),
                 "bauteile": ("component", "Bauteile", "+ Bauteil"), "klassen": ("class", "Klassen", "+ Klasse"),
                 "firmen": ("company", "Firmen", "+ Firma"),
                 "dokumente": ("document", "Dokumente", "")}  # documents are read-only: no "new" button

REDIRECTS = {"/start": "/", "/administration": "/homes", "/doku": "/handbuch",
             "/fundament": "/planung/fundament",
             "/katalog/adressen": "/katalog/firmen",
             "/katalog/smarthome": "/smarthome/geraete",
             "/smarthome/hue": "/smarthome/geraete"}

HOME_API_ROUTES = ("/api/homes/list", "/api/homes/switch", "/api/homes/rename",
                   "/api/homes/clone", "/api/homes/create", "/api/homes/delete")
VIEWPOINT_API_ROUTES = ("/api/viewpoints/list", "/api/viewpoints/save",
                        "/api/viewpoints/delete", "/api/viewpoints/set_default")
PHOTO_API_ROUTES = ("/api/photos/list", "/api/photos/upload", "/api/photos/update",
                    "/api/photos/camera", "/api/photos/thumb", "/api/photos/delete")
SMARTHOME_API_ROUTES = ("/api/smarthome/status", "/api/smarthome/config/save",
                        "/api/smarthome/credentials/reveal", "/api/smarthome/credentials/delete",
                        "/api/smarthome/pair", "/api/smarthome/inventory",
                        "/api/smarthome/control", "/api/smarthome/device/rename",
                        "/api/smarthome/catalog/sync",
                        "/api/smarthome/catalog/link", "/api/smarthome/part/link",
                        "/api/smarthome/lights/state")
HEATING_API_ROUTES = ("/api/heating/state", "/api/heating/save",
                      "/api/heating/simulate", "/api/heating/live")

API_COMMANDS = {"/api/house": "HOUSE", "/api/catalog": "CATALOG", "/api/resolve": "RESOLVE",
                "/api/validate": "VALIDATE", "/api/bom": "BOM", "/api/usage": "USAGE",
                "/api/element/save": "SAVE", "/api/element/delete": "DELETE",
                "/api/opening/save": "OPENING_SAVE", "/api/opening/delete": "OPENING_DELETE",
                "/api/lining/save": "LINING_SAVE", "/api/lining/delete": "LINING_DELETE",
                "/api/walls/save": "WALLS_SAVE", "/api/room/save": "ROOM_SAVE", "/api/room/delete": "ROOM_DELETE",
                "/api/part/save": "PART_SAVE", "/api/part/delete": "PART_DELETE",
                "/api/ceiling/floor": "CEILING_FLOOR_SAVE", "/api/ceiling/check": "CEILING_CHECK",
                "/api/ceiling/joists": "CEILING_JOISTS_SAVE",
                "/api/foundation/check": "FOUNDATION_CHECK", "/api/foundation/save": "FOUNDATION_SAVE",
                "/api/ifc/list": "IFC_LIST", "/api/ifc/export": "IFC_EXPORT",
                "/api/ifc/upload": "IFC_UPLOAD", "/api/ifc/preview": "IFC_PREVIEW",
                "/api/ifc/import": "IFC_IMPORT", "/api/ifc/check": "IFC_CHECK",
                "/api/ifc/delete": "IFC_DELETE"}

MAX_BODY_BYTES = 65536
MAX_IFC_BODY_BYTES = 32 * 1024 * 1024
LARGE_BODY_ROUTES = ("/api/ifc/upload", "/api/ifc/preview", "/api/photos/upload", "/api/photos/thumb",
                     "/api/ceiling/joists", "/api/ceiling/check", "/api/foundation/save", "/api/foundation/check")
