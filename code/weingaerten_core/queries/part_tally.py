"""BOM rows of the installed parts: count and length per component, stock sticks, cables, slots and penetrations."""
import logging
from typing import Any, Dict, List, Optional

from ..compute.pipe_cutter import PipeCutter
from ..json_values import JsonValues
from ..model.tga_products import TgaProducts
from .material_tally import MaterialTally

logger = logging.getLogger(__name__)


class PartTally:
    """Builds the `installation` BOM block and adds its totals."""

    # appended last to the BOM totals (in this order)
    ZERO_TOTALS = {"installation_part_count": 0, "installation_pipe_length": 0.0, "installation_slot_volume": 0.0,
                   "installation_penetration_count": 0, "installation_price": 0.0}

    def __init__(self, totals: Dict[str, Any], model: Dict[str, Any],
                 material_tally: Optional[MaterialTally] = None) -> None:
        """Args:
            totals: the BOM totals; receives the installation_* totals.
            model: the computed model (TGA catalog for stock lengths, linked materials for prices).
            material_tally: optional BOM material tally; receives panel adhesive volumes/areas.
        """
        self._totals = totals
        self._elements = (model.get("tga") or {}).get("elements") or {}
        self._materials = model.get("elements") or {}
        self._material_tally = material_tally
        self._products = TgaProducts(model)

    def block(self, installation: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Return {components, stock, cables, slots, penetrations} or None without parts."""
        if not installation or not installation["parts"]:
            return None
        parts = installation["parts"]
        cutter = PipeCutter(self._pipes(parts))
        rows: Dict[str, Dict[str, Any]] = {}
        cables: Dict[str, Dict[str, Any]] = {}
        for part in parts:
            # an assembly is bought as its main object (if any) plus its parts (clamps, extras, internal cables)
            if not (part.get("is_assembly") and not part.get("assembly_main")):
                key = part.get("assembly_main") or part["component"]
                row = rows.setdefault(key, {
                    "component": key, "name": self._name(key) if part.get("assembly_main") else part["component_name"],
                    "trade": part["trade"], "shape": part["shape"], "count": 0, "length": None,
                    "unit_price": self._price(key), "price": None, "estimated": False, "planned": False})
                row["count"] += 1
                row["estimated"] = row["estimated"] or part["estimated"]
                row["planned"] = row["planned"] or bool(part.get("planned"))
                if part["length"] is not None:
                    row["length"] = (row["length"] or 0.0) + part["length"]
                    cutter.cut(part["component"], part["length"])
                    if part["cable"]:
                        cable = cables.setdefault(part["cable"], {"cable": part["cable"], "name": self._name(part["cable"]),
                                                                  "length": 0.0, "parts": 0})
                        cable["length"] += part["length"]
                        cable["parts"] += 1
            self._assembly_rows(rows, part)
            self._assembly_cables(cables, part)
            self._panel_adhesive(part)
            for clamp in part.get("clamp_list") or []:
                # one clamp per conductor and box (the wires share it)
                row = rows.setdefault(clamp["clamp"], {
                    "component": clamp["clamp"], "name": clamp["name"], "trade": "electrical", "shape": "clamp",
                    "count": 0, "length": None, "unit_price": self._price(clamp["clamp"]), "price": None,
                    "estimated": False, "planned": False})
                row["count"] += 1
                row["planned"] = row["planned"] or bool(part.get("planned"))
        stock = cutter.stock()
        self._prices(rows, stock)
        slots = installation["slots"]
        self._totals["installation_part_count"] += len(parts)
        self._totals["installation_pipe_length"] += sum(p["length"] or 0.0 for p in parts)
        self._totals["installation_slot_volume"] += sum(s["volume"] for s in slots)
        self._totals["installation_penetration_count"] += len(installation["penetrations"])
        self._totals["installation_price"] += sum(r["price"] or 0.0 for r in rows.values())
        return {"components": [rows[k] for k in sorted(rows)], "stock": stock,
                "cables": [cables[k] for k in sorted(cables)], "slots": slots,
                "penetrations": installation["penetrations"], "open_ports": installation["open_ports"]}

    def _assembly_rows(self, rows: Dict[str, Dict[str, Any]], part: Dict[str, Any]) -> None:
        # parts of an assembly without a conductor role (TGA parts or pure materials; clamps come from clamp_list)
        for extra in part.get("assembly_extras") or []:
            shape = "material" if str(extra["ref"]).startswith("material:") else "part"
            row = rows.setdefault(extra["ref"], {
                "component": extra["ref"], "name": self._name(extra["ref"]), "trade": part["trade"], "shape": shape,
                "count": 0, "length": None, "unit_price": self._price(extra["ref"]), "price": None,
                "estimated": False, "planned": False})
            row["count"] += extra["count"]
            row["planned"] = row["planned"] or bool(part.get("planned"))

    def _assembly_cables(self, cables: Dict[str, Dict[str, Any]], part: Dict[str, Any]) -> None:
        # internal bridging cables defined on assembly.connections (e.g. looping 3 sockets)
        for item in part.get("assembly_cables") or []:
            ref = item["ref"]
            cable = cables.setdefault(ref, {"cable": ref, "name": self._name(ref), "length": 0.0, "parts": 0})
            cable["length"] += float(item["length"])
            cable["parts"] += 1

    def _panel_adhesive(self, part: Dict[str, Any]) -> None:
        # wall-heating panels mounted with adhesive (e.g. Lehmkleber 3 mm) contribute volume and inside area
        if self._material_tally is None or part.get("shape") != "panel":
            return
        element = self._elements.get(part.get("component")) or {}
        adhesive = (element.get("materials") or {}).get("adhesive")
        thickness = (element.get("params") or {}).get("adhesive_thickness")
        size = part.get("size")
        if not (isinstance(adhesive, str) and JsonValues.is_number(thickness) and float(thickness) > 0
                and isinstance(size, list) and len(size) >= 2):
            return
        area = float(size[0]) * float(size[1])
        self._material_tally.add(adhesive, "volume", area * float(thickness))
        self._material_tally.add(adhesive, "area_inside", area)

    def _pipes(self, parts: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        # stock lengths: the pipe's `stock.lengths`, else a conduit's `stock_length` parameter
        pipes = {}
        for ref in {p["component"] for p in parts if p["length"] is not None}:
            element = self._elements.get(ref) or {}
            lengths = (element.get("stock") or {}).get("lengths")
            if not lengths and JsonValues.is_number((element.get("params") or {}).get("stock_length")):
                lengths = [float(element["params"]["stock_length"])]
            if lengths:
                pipes[ref] = {"name": element.get("name"), "lengths": lengths,
                              "estimated": bool(element.get("estimated")), "note": element.get("note")}
        return pipes

    def _prices(self, rows: Dict[str, Dict[str, Any]], stock: List[Dict[str, Any]]) -> None:
        # pieces are priced per part; straight pipes per bought stick (offer = price of one stick)
        sticks: Dict[str, int] = {}
        for row in stock:
            sticks[row["component"]] = sticks.get(row["component"], 0) + row["count"]
        for row in rows.values():
            if row["unit_price"] is None:
                continue
            count = sticks.get(row["component"]) if row["length"] is not None else row["count"]
            row["price"] = row["unit_price"] * count if count is not None else None

    def _price(self, ref: str) -> Optional[float]:
        if isinstance(ref, str) and ref.startswith("material:"):
            product = (self._materials.get(ref) or {}).get("product")
            offers = product.get("offers") if isinstance(product, dict) else []
        else:
            offers = self._products.offers_of(ref)
        prices = [o["price"] for o in offers or [] if isinstance(o, dict) and JsonValues.is_number(o.get("price"))
                  and (o.get("currency") or "EUR") == "EUR"]
        return min(prices) if prices else None

    def _name(self, ref: str) -> Optional[str]:
        if isinstance(ref, str) and ref.startswith("material:"):
            return (self._materials.get(ref) or {}).get("name")
        return (self._elements.get(ref) or {}).get("name")
