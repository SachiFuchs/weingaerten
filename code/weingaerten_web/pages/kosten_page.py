"""Page /kosten: interactive pivot table of document costs by year, supplier or category."""
import logging
from typing import Any, Dict, List, Optional

from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext

logger = logging.getLogger(__name__)

TITLE, URL = "Kosten", "/kosten"

INVOICE_DOC_TYPES = ("invoice", "order_confirmation", "credit_note")
QUOTE_DOC_TYPES = ("quote",)

DOC_TYPE_LABELS: Dict[str, str] = {
    "invoice": "Rechnung",
    "order_confirmation": "Auftragsbestätigung",
    "credit_note": "Gutschrift",
    "quote": "Angebot",
}

CATEGORY_LABELS: Dict[str, str] = {
    "dachdecker-aussenwaende": "Dachdecker/Außenwände",
    "elektrik": "Elektrik",
    "garten-baustoffe": "Garten/Baustoffe",
    "heizung-kamin": "Heizung/Kamin",
    "innenausbau": "Innenausbau",
    "tueren-fenster-rollladen": "Türen/Fenster/Rollladen",
    "wasser-abwasser": "Wasser/Abwasser",
}


class KostenPage:
    """Renders the /kosten pivot evaluation page from catalog documents."""

    def __init__(self, context: PageContext) -> None:
        """Initialize the page with shared web services.

        Args:
            context: shared page services.
        """
        self._context = context

    def render(self) -> str:
        """Return the complete HTML page for /kosten.

        Returns:
            Rendered HTML document string.
        """
        context = self._context
        if not context.core.available:
            logger.warning("Core unavailable when rendering %s", URL)
            return context.core_missing_page(TITLE, URL, TITLE)

        house = context.core.ask("HOUSE")
        elements = context.all_elements()
        records = self.collect_records(elements)
        logger.debug("Rendering %s with %d cost records", URL, len(records))

        data = {"records": records}
        assets = context.assets
        body = (
            '<h1>Kosten</h1>'
            '<p class="sub">Pivottabelle der Belegkosten (Brutto in EUR) nach Jahr sowie Lieferanten oder Kategorien. '
            'Der Filter <b>Rechnungen</b> umfasst Rechnungen, Auftragsbestätigungen und Gutschriften.</p>'
            '<div id="kosten-app">'
            '<div class="kosten-toolbar">'
            '<div class="kosten-group" role="group" aria-label="Belegart-Filter">'
            '<span class="kosten-lbl">Filter:</span>'
            '<button type="button" class="btn2 on" id="kosten-flt-invoice" data-flt="invoice">Rechnungen</button>'
            '<button type="button" class="btn2" id="kosten-flt-quote" data-flt="quote">Angebote</button>'
            '</div>'
            '<div class="kosten-group" role="group" aria-label="X-Achse">'
            '<span class="kosten-lbl">X-Achse:</span>'
            '<button type="button" class="btn2 on" id="kosten-x-supplier" data-x="supplier">Lieferanten</button>'
            '<button type="button" class="btn2" id="kosten-x-category" data-x="category">Kategorien</button>'
            '</div>'
            '<div class="kosten-group" role="group" aria-label="Spaltensortierung">'
            '<span class="kosten-lbl">Sortierung:</span>'
            '<select id="kosten-sort">'
            '<option value="total">Summe absteigend</option>'
            '<option value="name">Name A–Z</option>'
            '</select>'
            '</div>'
            '<span id="kosten-summary" class="kosten-summary note"></span>'
            '</div>'
            '<div class="kosten-wrap"><table id="kosten-pivot" class="kosten-pivot"></table></div>'
            '<div id="kosten-detail" class="kosten-detail"></div>'
            '</div>'
            '<script type="application/json" id="kostendata">%s</script>'
            '<script>%s</script>'
            % (HtmlTools.embed_json(data), assets.text("common.js") + assets.text("kosten.js"))
        )
        return context.model_page(TITLE, URL, body, house)

    @classmethod
    def collect_records(cls, elements: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Extract normalized cost records from catalog elements.

        Args:
            elements: mapping of catalog ref to element dictionary.

        Returns:
            List of normalized cost records sorted by date descending.
        """
        company_names = {
            ref: str(elem.get("name") or ref)
            for ref, elem in elements.items()
            if ref.startswith("company:")
        }
        records: List[Dict[str, Any]] = []
        for ref, elem in elements.items():
            if not ref.startswith("document:"):
                continue
            record = cls._build_record(ref, elem, company_names)
            if record is not None:
                records.append(record)
        records.sort(key=lambda item: (item["date"], item["ref"]), reverse=True)
        return records

    @classmethod
    def _build_record(
        cls, ref: str, doc: Dict[str, Any], company_names: Dict[str, str]
    ) -> Optional[Dict[str, Any]]:
        """Convert one document element into a pivot record, or None if not cost-relevant."""
        doc_type = str(doc.get("doc_type") or "")
        if doc_type in INVOICE_DOC_TYPES:
            filter_group = "invoice"
        elif doc_type in QUOTE_DOC_TYPES:
            filter_group = "quote"
        else:
            return None

        raw_amount = doc.get("total_gross")
        if not isinstance(raw_amount, (int, float)):
            raw_amount = doc.get("total_net")
        if not isinstance(raw_amount, (int, float)):
            return None

        date_str = str(doc.get("date") or "")
        year = date_str[:4] if len(date_str) >= 4 and date_str[:4].isdigit() else "Unbekannt"
        supplier_ref = str(doc.get("supplier") or "")
        supplier_name = company_names.get(supplier_ref) or supplier_ref or "Unbekannt"
        category_key = str(doc.get("category") or "")
        category_label = CATEGORY_LABELS.get(category_key) or category_key or "Ohne Kategorie"

        return {
            "ref": ref,
            "name": str(doc.get("name") or doc.get("id") or ref),
            "date": date_str,
            "year": year,
            "doc_type": doc_type,
            "doc_type_label": DOC_TYPE_LABELS.get(doc_type, doc_type),
            "filter_group": filter_group,
            "supplier_ref": supplier_ref,
            "supplier": supplier_name,
            "category_key": category_key,
            "category": category_label,
            "amount": round(float(raw_amount), 2),
            "currency": str(doc.get("currency") or "EUR"),
        }
