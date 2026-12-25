"""Page /waende: wall elevations in the unified 3-column planning workbench (`wand.js`, `waende_workbench.js`)."""
import logging
from typing import Any, Dict, List, Optional

from ..catalog_enums import FORM_ENUMS
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext
from ..rendering.storey_selector import StoreySelector
from .haus3d_page import IMPORT_MAP

logger = logging.getLogger(__name__)

TITLE, URL = "Wände", "/waende"
# element types the opening and lining forms need
EMBEDDED_TYPES = ("material", "assembly", "class", "component")
# palette and port menu of the installation mode (install.js)
INSTALL_STYLE = (
    '<style>#instpal{display:block;flex:1;min-height:0;overflow:auto;padding:.4rem}'
    '.instgrp{border:1px solid #ddd;padding:.2rem .4rem}'
    '.insttree details{margin-left:1rem}.insttree>details{margin-left:0}'
    '.insttree summary{cursor:pointer;font-size:.9em;padding:1px 0}'
    '.insttree summary.off{color:#aaa}.insttree .cnt{color:#888;font-size:.85em}'
    '.insttree .items{margin-left:1rem}.instgrp b{display:block;font-size:.8em;color:#666}'
    '.instbtn{margin:2px;font-size:.85em;cursor:pointer;background:#fff;border:1px solid #bbb;padding:2px 6px}'
    '.instbtn.on{border-color:#1C69D4;background:#F2F7FD}'
    '.instmenu{background:#fff;border:1px solid #999;box-shadow:0 2px 6px rgba(0,0,0,.2);z-index:50;font-size:.9em}'
    '.institem{padding:4px 10px;cursor:pointer}.institem:hover{background:#F2F7FD}'
    '.insttab td,.insttab th{padding:2px 8px}</style>'
)
SCRIPTS = (
    "tip.js", "common.js", "front.js", "katalog_layout.js", "waende_layout.js",
    "wand.js", "lining.js", "timber_frame_geo.js", "timber_frame.js", "tga_wall.js",
    "install_tree.js", "tga_model3d_geom.js", "install.js", "waste3d.js", "water3d.js", "electric3d.js",
    "parts3d.js", "waende_workbench.js",
)


class WaendePage:
    """Renders the wall workbench page; elevation, cross-section and tabs are built in the browser."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services.
        """
        self._context = context

    def render(self, storey_id: Optional[str] = None) -> str:
        """Return the page HTML with house, elements and photos embedded as `wanddata`."""
        context = self._context
        if not context.core.available:
            return context.core_missing_page(TITLE, URL, TITLE)
        house = StoreySelector.view(context.core.ask("HOUSE"), storey_id)
        elements = context.all_elements()
        photos = context.photos.list_photos() if context.photos is not None else []
        data: Dict[str, Any] = {
            "house": house,
            "elements": {ref: e for ref, e in elements.items() if ref.split(":")[0] in EMBEDDED_TYPES},
            "enums": FORM_ENUMS,
            "photos": photos,
        }
        assets = context.assets
        scripts = "".join(assets.text(name) for name in SCRIPTS)
        body = (
            self._workbench_html()
            + '<div id="kattoast"></div>' + INSTALL_STYLE
            + '<script type="application/json" id="wanddata">%s</script>' % HtmlTools.embed_json(data)
            + '<script>%s</script>' % scripts
            + '<script type="module">%s</script>' % assets.text("install3d.js")
        )
        return context.model_page(TITLE, URL, body, house, IMPORT_MAP)

    @staticmethod
    def _workbench_html() -> str:
        """Build the 3-column workbench skeleton preserving all legacy editor element IDs."""
        parts: List[str] = [
            '<h1>Wände</h1><p class="sub">Öffnungen, Fassade, Innendämmung, TGA-Einbauteile und Konstruktion '
            '(Fachwerk / Ziegelwand) – Maße in cm</p>',
            '<div id="katgrid">',
            # Left column: wall list
            '<div id="katside"><div id="kattool">'
            '<label>Geschoss <select id="wfloor"></select></label>'
            '<input id="wsearch" type="search" placeholder="Suchen …" style="padding:5px 8px;flex:1;min-width:100px">'
            '<span id="katcount" class="note"></span></div>'
            '<div id="katlist"><div id="wallist"></div></div></div>',
            '<div id="katsplit" title="Breite ändern"></div>',
            # Center column: header + 2D/3D viewport over tabbed object lists
            '<div id="katmain"><div id="kathead">'
            '<button class="btn2" id="planback" type="button" style="display:none">← Zurück</button>'
            '<b id="katname"></b><span class="note" id="wtitle"></span></div>',
            '<div id="katdetail" class="wmain wb-vp">'
            '<div class="wb-vpbar"><div class="wb-tabs">'
            '<button class="wb-tab on" type="button" data-wvp="2d">2D-Ansicht</button>'
            '<button class="wb-tab" type="button" data-wvp="3d">3D-Vorschau <span class="wb-cnt">View-only</span></button>'
            '</div><div class="wb-vpctrl" id="wvp2dctrl">'
            '<label><input type="radio" name="wview" value="outside" checked> Außen</label>'
            '<label><input type="radio" name="wview" value="inside"> Innen</label>'
            '<label><input type="checkbox" id="wshowdims" checked> Maße</label>'
            '<button class="btn2" id="wmeasure" type="button" title="Abstände & Winkel messen (M) · Shift = H/V · Esc = Ende">📏 Maßband</button>'
            '</div></div>'
            '<div id="wview2d" class="wb-vpbody">'
            '<svg id="wallsvg" style="width:100%;background:#fff;touch-action:none;user-select:none"></svg>'
            '<div id="secsplit" title="Höhe des Wandquerschnitts ändern"></div>'
            '<div id="wsecbox"><div class="wb-sechead"><b>Wandquerschnitt</b>'
            '<button class="btn2 on" id="wsech" type="button">Horizontalschnitt (z)</button>'
            '<button class="btn2" id="wsecv" type="button">Vertikalschnitt (x)</button>'
            '<button class="btn2" id="wsecp" type="button">Schichtaufbau (x, z)</button>'
            '<label>x <input id="wsecx" type="number" step="5" min="0" value="150"> cm</label>'
            '<label>z <input id="wsecz" type="number" step="5" min="0" value="120"> cm</label>'
            '<span class="note">Tabelle zeigt Aufbau am Schnittpunkt (x, z)</span></div>'
            '<div class="wb-secbody"><div id="wsecsvgholder">'
            '<svg id="wsecsvg" viewBox="0 0 380 112" preserveAspectRatio="xMidYMid meet"></svg>'
            '</div><div id="wsectabwrap"></div></div></div></div>'
            '<div id="wview3d" class="wb-vpbody"><div id="prev3dbox">'
            '<div id="prev3d" style="flex:1;min-height:0;overflow:hidden;position:relative"></div>'
            '<button class="btn2" id="prev3dreset" type="button" style="margin:6px">Ansicht zurücksetzen</button>'
            '</div></div></div>',
            '<div id="wcsplit" class="hsplit" title="Höhe ändern"></div>',
            '<div id="wbottom" class="wb-bottom"><div class="wb-ltabs" id="wtabs"></div>'
            '<div class="wb-lbody">'
            '<div id="wtab-basis" class="wb-pane on"></div>'
            '<div id="wtab-openings" class="wb-pane"><div class="wb-tbar">'
            '<button class="btn" id="wedmode">Bearbeiten</button>'
            '<button class="btn2" id="opnew" style="display:none">+ Öffnung</button>'
            '<button class="btn" id="opsave" style="display:none">Speichern und zurück</button>'
            '<button class="btn2" id="wcancel" style="display:none">Abbrechen</button>'
            '</div><table id="optable"></table></div>'
            '<div id="wtab-facade" class="wb-pane"><div id="wfactable"></div></div>'
            '<div id="wtab-linings" class="wb-pane"><div id="wnbbanner"></div><div id="linbar"></div><table id="lintable"></table></div>'
            '<div id="wtab-tga" class="wb-pane"><div id="instbar"></div><div id="wtgafilters" class="wb-tbar"></div><table id="insttable"></table></div>'
            '<div id="wtab-construction" class="wb-pane"><div id="wconstbar" class="wb-tbar"></div>'
            '<div id="wbricksec"></div>'
            '<div id="tfsection"><div id="tfbar"></div><div id="tferr" style="color:#C62828;margin:.3rem 0"></div><table id="tftable"></table></div></div>'
            '<div id="wtab-photos" class="wb-pane"><div id="wphotos"></div></div>'
            '</div></div></div>',
            '<div id="wrsplit" class="vsplit" title="Breite ändern"></div>',
            # Right column: contextual palette (edit mode) over fixed detail inspector
            '<div id="wright">'
            '<div id="wpalbox"><div class="wb-panehead"><span id="wpaltitle">Objektauswahl</span>'
            '<span class="pill">Bearbeiten</span></div><div id="instpal"></div><div id="wpalctx"></div></div>'
            '<div id="prevsplit" class="wb-hide" title="Höhe der Objektauswahl ändern"></div>'
            '<div id="winspbox"><div class="wb-panehead"><span id="winsptitle">Detail-Inspektor</span>'
            '<span class="pill" id="winsptype">Wand</span></div><div id="winspbody">'
            '<div id="winspbase"></div>'
            '<div class="wpanel" id="wbasispanel" style="display:none"></div>'
            '<svg id="instsec" style="display:none;width:100%;height:76px;background:#FAFAFA;border:1px solid #ddd;margin-bottom:8px;touch-action:none"></svg>'
            '<div class="wpanel" id="instpanel" style="display:none"></div>'
            '<div class="wpanel" id="oppanel" style="display:none"></div>'
            '<div class="wpanel" id="linpanel" style="display:none"></div>'
            '<div class="wpanel" id="tfpanel" style="display:none"></div>'
            '</div></div></div></div>',
        ]
        return "".join(parts)
