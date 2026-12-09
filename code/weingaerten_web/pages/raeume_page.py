"""Page /raeume: rooms with number, usage and height, floor and wall coverings (`raum.js`)."""
import logging
from typing import Optional

from ..catalog_enums import FORM_ENUMS
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext
from ..rendering.storey_selector import StoreySelector

logger = logging.getLogger(__name__)

TITLE, URL = "Räume", "/raeume"
# element types the covering forms need (assemblies of category covering and their materials)
EMBEDDED_TYPES = ("material", "assembly")
TABS = (("floor", "Bodenbeläge"), ("wall", "Wandbeläge"), ("furniture", "Möblierung"))


class RaeumePage:
    """Renders the room page in the unified 3-column planning workbench."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self, storey_id: Optional[str] = None) -> str:
        """Return the page HTML with house and elements embedded as `raumdata` (storey `storey_id` first)."""
        context = self._context
        if not context.core.available:
            return context.core_missing_page(TITLE, URL, TITLE)
        house = StoreySelector.view(context.core.ask("HOUSE"), storey_id)
        elements = context.all_elements()
        data = {"house": house,
                "elements": {ref: e for ref, e in elements.items() if ref.split(":")[0] in EMBEDDED_TYPES},
                "enums": FORM_ENUMS}
        tabs = "".join('<button class="wb-tab rtab" data-tab="%s"%s>%s</button>'
                       % (key, ' disabled title="später"' if key == "furniture" else "", label) for key, label in TABS)
        assets = context.assets
        # unified 3-column planning workbench (list | 2D plan over tabbed tables | fixed detail inspector)
        body = ['<h1>Räume</h1><p class="sub">Raumdaten, Bodenbeläge (ganzer Raum oder Teilflächen) und Wandbeläge '
                '(Fliesenspiegel, Sockelleiste) – Maße in cm; die Raumform wird im Grundriss bearbeitet</p>',
                '<div id="katgrid"><div id="katside"><div id="kattool">'
                '<label>Geschoss <select id="rfloor"></select></label>'
                '<input id="rsearch" type="search" placeholder="Suchen …" style="padding:5px 8px;flex:1;min-width:100px">'
                '<span id="katcount" class="note"></span></div>'
                '<div id="katlist"><div id="roomlist"></div></div></div>'
                '<div id="katsplit" title="Breite ändern"></div><div id="katmain"><div id="kathead">'
                '<button class="btn2" id="planback" type="button" style="display:none">← Zurück</button>'
                '<b id="katname"></b><span class="note" id="rtitle"></span><span id="katbtns">'
                '<button class="btn" id="redmode">Bearbeiten</button>'
                '<button class="btn" id="rsave" style="display:none">Speichern und zurück</button>'
                '<button class="btn2" id="rcancel" style="display:none">Abbrechen</button></span></div>'
                '<div id="katdetail" class="wmain wb-vp">'
                '<div class="wb-vpbar"><div class="wb-tabs">'
                '<button class="wb-tab on" type="button">2D-Grundriss</button></div>'
                '<div class="wb-vpctrl"><a id="redit" href="/grundriss#edit">Raumform im Grundriss bearbeiten</a></div></div>'
                '<div class="wb-vpbody" style="overflow:auto">'
                '<div id="rsaveerr" style="color:#C62828;margin:.2rem 0"></div>'
                '<svg id="roomsvg" style="width:100%;background:#fff;border:1px solid #ddd;touch-action:none;user-select:none"></svg>'
                '</div></div>'
                '<div id="wcsplit" class="hsplit" title="Höhe ändern"></div>'
                '<div id="wbottom" class="wb-bottom">'
                '<div id="rtabs" class="wb-ltabs">' + tabs + '</div>'
                '<div class="wb-lbody"><div id="rbar"></div><table id="rtable"></table>'
                '<div id="katvsplit"></div><div id="katphotos"></div></div></div></div>'
                '<div id="wrsplit" class="vsplit" title="Breite ändern"></div>'
                '<div id="wright"><div id="winspbox"><div class="wb-panehead"><span>Detail-Inspektor</span>'
                '<span class="pill">Raum</span></div><div id="winspbody">'
                '<div id="rdata" class="wpanel" style="margin-top:0"></div>'
                '<div class="wpanel" id="rpanel" style="display:none;margin-top:10px;padding-top:10px;border-top:1px solid #E0E0E0"></div>'
                '</div></div></div></div><div id="kattoast"></div>',
                '<script type="application/json" id="raumdata">%s</script>' % HtmlTools.embed_json(data),
                '<script>%s</script>' % (assets.text("tip.js") + assets.text("common.js")
                                         + assets.text("katalog_layout.js") + assets.text("waende_layout.js")
                                         + assets.text("raum.js")
                                         + "\nWaendeLayout.init('weingaerten.raeume.');")]
        return context.model_page(TITLE, URL, "".join(body), house)
