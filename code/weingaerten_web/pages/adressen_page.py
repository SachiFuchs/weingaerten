"""Page /katalog/firmen: unified companies and address book with multi-contacts, documents, and usage."""
import logging
from typing import Any, Dict, List

from ..catalog_enums import FORM_ENUMS
from ..rendering.html_tools import HtmlTools
from ..rendering.page_context import PageContext
from .katalog_page import KatalogPage

logger = logging.getLogger(__name__)

TITLE, URL = "Katalog – Firmen & Adressen", "/katalog/firmen"

DOC_TYPE_LABELS: Dict[str, str] = {
    "invoice": "Rechnung",
    "quote": "Angebot",
    "order_confirmation": "Auftragsbestätigung",
    "credit_note": "Gutschrift",
    "plan": "Plan",
    "datasheet": "Datenblatt",
}

CONTACT_FIELDS = ("address", "phone", "email", "contact")


class AdressenPage:
    """Renders the /katalog/adressen catalog address book page."""

    def __init__(self, context: PageContext) -> None:
        """Initialize the page with shared web services.

        Args:
            context: shared page services.
        """
        self._context = context

    def render(self) -> str:
        """Return the complete HTML document for /katalog/adressen.

        Returns:
            Rendered HTML page string.
        """
        context = self._context
        if not context.core.available:
            logger.warning("Core unavailable when rendering %s", URL)
            return context.core_missing_page(TITLE, URL, TITLE)

        house = context.core.ask("HOUSE")
        elements = context.all_elements()
        usage = context.core.ask("USAGE", all=True).get("usage", {})
        records = self.collect_records(elements)
        role_options = list(FORM_ENUMS.get("company_roles") or [])
        logger.debug("Rendering %s with %d address records", URL, len(records))

        data = {
            "records": records,
            "role_options": role_options,
            "doc_types": DOC_TYPE_LABELS,
            "usage": {rec["ref"]: usage.get(rec["ref"], []) for rec in records},
            "usage_links": KatalogPage._usage_links(house, elements),
        }
        assets = context.assets
        scripts = (
            assets.text("tip.js")
            + assets.text("common.js")
            + assets.text("katalog_layout.js")
            + assets.text("katalog_adressen.js")
        )
        body = (
            '<h1>Katalog – Firmen &amp; Adressen</h1>'
            '<div id="katgrid">'
            '<div id="katside">'
            '<div id="kattool">'
            '<button class="btn" id="adrnew">+ Firma</button>'
            '<input id="adrsearch" type="search" placeholder="Firma oder Kontakt suchen …">'
            '<span id="adrcount" class="note"></span>'
            '<div id="adrfilters" class="katfilters"></div>'
            '</div>'
            '<div id="katlist" tabindex="0"></div>'
            '</div>'
            '<div id="katsplit" title="Breite ändern"></div>'
            '<div id="katmain">'
            '<div id="kathead"><b id="katname"></b><span id="katbtns"></span></div>'
            '<div id="katdetail"></div>'
            '<div id="katvsplit" title="Höhe ändern"></div>'
            '<div id="katphotos"></div>'
            '</div>'
            '</div>'
            '<div id="kattoast"></div>'
            '<script type="application/json" id="adrdata">%s</script>'
            '<script>%s</script>'
            % (HtmlTools.embed_json(data), scripts)
        )
        return context.model_page(TITLE, URL, body, house)

    @classmethod
    def collect_records(cls, elements: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Collect all companies with their contacts, documents, and address metadata.

        Args:
            elements: mapping of catalog ref to element dictionary.

        Returns:
            Sorted list of company/address record dictionaries with embedded document references.
        """
        role_labels = dict(FORM_ENUMS.get("company_roles") or [])
        docs_by_company = cls._group_documents(elements)
        records: List[Dict[str, Any]] = []

        for ref, elem in elements.items():
            if not ref.startswith("company:"):
                continue
            docs = docs_by_company.get(ref, [])
            records.append(cls._build_record(ref, elem, docs, role_labels))

        records.sort(key=lambda item: (item["name"].casefold(), item["ref"]))
        return records

    @classmethod
    def _group_documents(cls, elements: Dict[str, Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Group document summaries by their supplier company reference."""
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for ref, elem in elements.items():
            if not ref.startswith("document:"):
                continue
            supplier = str(elem.get("supplier") or "")
            if not supplier:
                continue
            doc_type = str(elem.get("doc_type") or "")
            entry = {
                "ref": ref,
                "id": str(elem.get("id") or ""),
                "name": str(elem.get("name") or elem.get("id") or ref),
                "date": str(elem.get("date") or ""),
                "doc_type": doc_type,
                "doc_type_label": DOC_TYPE_LABELS.get(doc_type, doc_type),
                "number": elem.get("number"),
                "category": str(elem.get("category") or ""),
                "total_gross": elem.get("total_gross"),
                "currency": str(elem.get("currency") or "EUR"),
                "pdf": elem.get("pdf"),
            }
            grouped.setdefault(supplier, []).append(entry)
        for items in grouped.values():
            items.sort(key=lambda doc: (doc["date"], doc["ref"]), reverse=True)
        return grouped

    @staticmethod
    def _normalize_contacts(raw_contacts: Any) -> List[Dict[str, str]]:
        """Normalize structured company contacts into clean string dictionaries."""
        normalized: List[Dict[str, str]] = []
        if not isinstance(raw_contacts, list):
            return normalized
        for entry in raw_contacts:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            if not name:
                continue
            normalized.append({
                "name": name,
                "role": str(entry.get("role") or "").strip(),
                "phone": str(entry.get("phone") or "").strip(),
                "email": str(entry.get("email") or "").strip(),
                "notes": str(entry.get("notes") or "").strip(),
            })
        return normalized

    @classmethod
    def _has_contact_data(cls, company: Dict[str, Any]) -> bool:
        """Return True if any contact, contacts list, or address field on the company is non-empty."""
        if cls._normalize_contacts(company.get("contacts")):
            return True
        return any(str(company.get(field) or "").strip() for field in CONTACT_FIELDS)

    @classmethod
    def _build_record(
        cls,
        ref: str,
        company: Dict[str, Any],
        docs: List[Dict[str, Any]],
        role_labels: Dict[str, str],
    ) -> Dict[str, Any]:
        """Build one normalized company/address entry from a company element and its documents."""
        roles = [str(role) for role in (company.get("roles") or []) if role]
        address = str(company.get("address") or "").strip()
        contacts = cls._normalize_contacts(company.get("contacts"))
        return {
            "ref": ref,
            "id": str(company.get("id") or ref.split(":", 1)[-1]),
            "name": str(company.get("name") or company.get("id") or ref),
            "roles": roles,
            "role_labels": [role_labels.get(role, role) for role in roles],
            "contact": str(company.get("contact") or "").strip(),
            "contacts": contacts,
            "description": str(company.get("description") or "").strip(),
            "address": address,
            "phone": str(company.get("phone") or "").strip(),
            "email": str(company.get("email") or "").strip(),
            "web": str(company.get("web") or "").strip(),
            "photos": list(company.get("photos") or []),
            "file": str(company.get("file") or ""),
            "documents": docs,
            "doc_count": len(docs),
            "has_address": bool(address),
            "has_contact": cls._has_contact_data(company),
        }
