"""Interactive heating digital twin page (`/heizung`): live monitoring, simulation & manual log."""
import logging
from typing import Any, Dict

from ..heating.heating_schema_svg import HeatingSchemaSvg
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)


class HeizungPage:
    """Renders `/heizung` with interactive SVG schematic, scenario bar, KPIs and inspector drawer."""

    def __init__(self, context: PageContext) -> None:
        """Args:
            context: shared page services including `heating` (`HeatingManager`).
        """
        self._context = context

    def render(self) -> str:
        """Return the complete HTML for `/heizung`."""
        context = self._context
        house = context.house_or_none()
        if house is None:
            return context.core_missing_page("Heizung", "/heizung", "Heizung")
        snapshot: Dict[str, Any] = (
            context.heating.build_snapshot(refresh_live=False)
            if context.heating is not None else {}
        )
        svg_html = HeatingSchemaSvg.build()
        scripts = (
            '<script type="application/json" id="hzdata">%s</script>'
            '<script>%s</script>'
            '<script>%s</script>'
            '<script>%s</script>'
            % (
                HtmlTools.embed_json(snapshot),
                context.assets.text("heizung_svg.js"),
                context.assets.text("heizung_layout.js"),
                context.assets.text("heizung.js"),
            )
        )
        head_extra = "<style>main{max-width:none;padding:.6rem 1rem}</style>"
        body = self._body_html(svg_html) + scripts
        return context.model_page("Heizung", "/heizung", body, house, head_extra)

    @staticmethod
    def _view_controls_html() -> str:
        """Zoom slider, fit buttons, level-of-detail selector and drawer toggle."""
        return (
            '<div class="hz-view-ctrls">'
            '<button type="button" class="btn2 btn-sm" id="hz-z-out" title="Verkleinern">−</button>'
            '<input type="range" class="sh-range hz-zoom-range" id="hz-zoom" min="25" max="160" step="1" value="60" aria-label="Zoom">'
            '<button type="button" class="btn2 btn-sm" id="hz-z-in" title="Vergrößern">+</button>'
            '<b class="hz-zoom-val" id="hz-zoom-val">60 %</b>'
            '<button type="button" class="btn2 btn-sm" id="hz-z-width" title="An Breite anpassen">Breite</button>'
            '<button type="button" class="btn2 btn-sm" id="hz-z-fit" title="Gesamtplan komplett einpassen">Ganz</button>'
            '<select id="hz-detail" class="hz-detail-sel" title="Detailgrad der Boxen">'
            '<option value="auto">Details: Auto</option>'
            '<option value="all">Details: alle offen</option>'
            '<option value="none">Details: kompakt</option>'
            '</select>'
            '<button type="button" class="btn2 btn-sm" id="hz-drawer-toggle" title="Seitenpanel ein-/ausblenden">Panel ⇥</button>'
            '</div>'
        )

    @staticmethod
    def _body_html(svg_html: str) -> str:
        return (
            '<div class="hz-page">'
            '<div class="hz-head">'
            '<div><h1>Heizungssystem – Live-Monitoring &amp; Simulation</h1>'
            '<p class="sub">Weishaupt Splitblock WSB 8-A-RME-AI · Naturbo Lehm-Wandheizung (DG) · Schlüter Bekotec FBH (EG)</p></div>'
            '<div class="hz-head-actions">'
            '<div class="hz-modes" role="tablist" aria-label="Betriebsmodus">'
            '<button type="button" class="btn2 hz-mode-btn" data-mode="live">Live-Monitoring</button>'
            '<button type="button" class="btn2 hz-mode-btn" data-mode="manual">Manuell / Tagebuch</button>'
            '<button type="button" class="btn2 hz-mode-btn on" data-mode="simulation">Simulation</button>'
            '</div>'
            '<button type="button" class="btn2" id="hz-live-btn" title="Tuya / Smart-Home-Sensoren live abrufen">Live aktualisieren</button>'
            '<button type="button" class="btn" id="hz-save-btn">Zustand speichern</button>'
            '</div></div>'
            '<div class="hz-presets-bar" id="hz-presets-bar">'
            '<span class="hz-bar-lbl">Szenarien:</span>'
            '<div id="hz-preset-btns" class="hz-preset-btns"></div>'
            + HeizungPage._view_controls_html() +
            '</div>'
            '<section class="hz-fold" id="hz-fold-kpis" data-fold-auto="880">'
            '<button type="button" class="hz-fold-head" data-fold-toggle="hz-fold-kpis">'
            '<span class="hz-fold-ico">▾</span> Kennzahlen &amp; Meldungen '
            '<span class="hz-fold-mini" id="hz-kpi-mini"></span></button>'
            '<div class="hz-fold-body">'
            '<div id="hz-kpis" class="hz-kpis"></div>'
            '<div id="hz-alerts" class="hz-alerts"></div>'
            '</div></section>'
            '<div id="hz-status" class="hz-status" aria-live="polite"></div>'
            '<div class="hz-split" id="hz-split">'
            '<div class="hz-canvas-pane" id="hz-canvas-pane">'
            '<div class="hz-svg-stage" id="hz-svg-stage">' + svg_html + '</div>'
            '</div>'
            '<div class="hz-vsplit" id="hz-vsplit" title="Breite anpassen"></div>'
            '<aside class="hz-drawer" id="hz-drawer" aria-label="Inspektor und Steuerung">'
            '<div class="hz-tabs">'
            '<button type="button" class="hz-tab on" data-tab="inspector">Inspektor</button>'
            '<button type="button" class="hz-tab" data-tab="valves">Ventile (11)</button>'
            '<button type="button" class="hz-tab" data-tab="log">Tagebuch</button>'
            '<button type="button" class="hz-tab" data-tab="sources">Live-Quellen</button>'
            '</div>'
            '<div class="hz-drawer-body" id="hz-drawer-body"></div>'
            '</aside>'
            '</div></div>'
        )
