"""Pages /katalog/<slug>: one catalog type, edited in the browser by `katalog.js`."""
import logging
from typing import Any, Dict

from ..catalog_enums import FORM_ENUMS
from ..catalog_labels import CatalogLabels
from ..constants import CATALOG_PAGES
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)


class KatalogPage:
    """Renders the catalog page of one element type."""

    def __init__(self, context: PageContext, slug: str) -> None:
        """Args:
            context: shared page services.
            slug: key of CATALOG_PAGES (e.g. `materialien`).
        """
        self._context = context
        self._slug = slug

    def render(self) -> str:
        """Return the page HTML; all elements and their usage are embedded as `katdata`."""
        context = self._context
        element_type, title, new_label = CATALOG_PAGES[self._slug]
        page_title, url = "Katalog – " + title, "/katalog/" + self._slug
        if not context.core.available:
            return context.core_missing_page(page_title, url, "Katalog – %s" % HtmlTools.escape(title))
        house = context.core.ask("HOUSE")
        elements = context.all_elements()
        # every element is embedded because the forms need materials and classes of other types
        usage = context.core.ask("USAGE", all=True).get("usage", {})
        tga_names = {}
        if element_type == "material":
            tga_catalog = context.core.ask("TGA_CATALOG") or {}
            tga_names = {ref: {"name": e.get("name"), "assembly": bool(e.get("assembly"))}
                         for ref, e in (tga_catalog.get("elements") or {}).items()
                         if ref.startswith("tga-component:")}
        enums = dict(FORM_ENUMS, material_suitability=CatalogLabels.property_options(context.settings.home(), "suitable_for"))
        data = {"page": element_type, "elements": elements,
                "usage": {ref: usage.get(ref, []) for ref in elements},
                "usage_links": self._usage_links(house, elements),
                "tga_names": tga_names,
                "enums": enums}
        assets = context.assets
        new_button = '<button class="btn" id="katnew">%s</button>' % HtmlTools.escape(new_label) if new_label else ""
        body = ['<h1>Katalog – %s</h1>' % HtmlTools.escape(title),
                '<div id="katgrid"><div id="katside"><div id="kattool">%s'
                '<input id="katsearch" type="search" placeholder="Suchen …">'
                '<span id="katcount" class="note"></span></div><div id="katlist" tabindex="0"></div></div>'
                '<div id="katsplit" title="Breite ändern"></div>'
                '<div id="katmain"><div id="kathead"><b id="katname"></b><span id="katbtns">'
                '<button class="btn" id="katedit">Bearbeiten</button></span></div>'
                '<div id="katdetail"></div><div id="katvsplit" title="Höhe ändern"></div><div id="katphotos"></div></div></div>'
                '<div id="kattoast"></div>' % new_button,
                '<script type="application/json" id="katdata">%s</script>' % HtmlTools.embed_json(data),
                '<script>%s</script>' % (assets.text("tip.js") + assets.text("common.js") + assets.text("front.js")
                                         + assets.text("katalog_layout.js") + assets.text("katalog_ifc.js")
                                         + assets.text("katalog_docs.js") + assets.text("katalog_mat.js")
                                         + assets.text("katalog.js"))]
        return context.model_page(page_title, url, "".join(body), house)

    @staticmethod
    def _usage_links(house: Dict[str, Any], elements: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, str]]:
        """Map raw USAGE identifiers (walls, rooms, storeys, catalog refs) to human-readable labels and URLs."""
        links: Dict[str, Dict[str, str]] = {"house": {"label": house.get("name") or "Haus", "url": "/haus3d"}}
        slug_by_type = {t: slug for slug, (t, _, _) in CATALOG_PAGES.items()}
        for ref, elem in elements.items():
            elem_type = ref.split(":")[0]
            slug = slug_by_type.get(elem_type)
            if slug:
                links[ref] = {"label": elem.get("name") or ref, "url": "/katalog/%s#%s" % (slug, ref)}
        for storey in house.get("storeys") or []:
            sid = storey.get("id") or ""
            sname = storey.get("name") or sid
            prefix = "storey:%s" % sid
            links[prefix] = {"label": sname, "url": "/grundriss?storey=%s" % sid}
            for wall in storey.get("walls") or []:
                wid = wall.get("id") or ""
                links["%s.%s" % (prefix, wid)] = {
                    "label": "%s – %s" % (sname, wall.get("name") or wid),
                    "url": "/waende?storey=%s#%s" % (sid, wid),
                }
            for room in storey.get("rooms") or []:
                rid = room.get("id") or ""
                rnum = room.get("number")
                rlabel = ("%s %s" % (rnum, room.get("name") or rid)).strip() if rnum else (room.get("name") or rid)
                links["%s.%s" % (prefix, rid)] = {
                    "label": "%s – %s" % (sname, rlabel),
                    "url": "/raeume?storey=%s#%s" % (sid, rid),
                }
        return links
