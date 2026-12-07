"""Checks the free properties (`properties` field) of an element against the property key register."""
import logging
from typing import Any, Dict, List

from ..json_values import JsonValues

logger = logging.getLogger(__name__)


class PropertyValidator:
    """Register rules for `properties`: known key, value type and unit as registered."""

    def __init__(self, model: Dict[str, Any]) -> None:
        """Args:
            model: the loaded model; `property_keys` is the register from catalog/reference/property-keys.json.
        """
        self._keys = model.get("property_keys") or {}

    def errors(self, element: Dict[str, Any]) -> List[str]:
        """Return German messages for unregistered keys and wrong types or units.

        Args:
            element: a material, component or tga-component.
        """
        properties = element.get("properties")
        if not isinstance(properties, dict):
            return []
        errors = []
        for key, entry in properties.items():
            definition = self._keys.get(key)
            if definition is None:
                errors.append("properties.%s: Schlüssel nicht im Register (catalog/reference/property-keys.json)" % key)
                continue
            if not isinstance(entry, dict):
                continue
            value = entry.get("value")
            if definition.get("type") == "number" and not JsonValues.is_number(value):
                errors.append("properties.%s: Zahl erwartet" % key)
            elif definition.get("type") == "text" and not isinstance(value, str):
                errors.append("properties.%s: Text erwartet" % key)
            elif definition.get("type") == "bool" and not isinstance(value, bool):
                errors.append("properties.%s: Ja/Nein erwartet" % key)
            elif definition.get("type") == "tags":
                errors += self._tag_errors(key, value, definition)
            if entry.get("unit") != definition.get("unit"):
                errors.append("properties.%s: Einheit '%s' statt '%s'" % (key, entry.get("unit"), definition.get("unit")))
        return errors

    @staticmethod
    def _tag_errors(key: str, value: Any, definition: Dict[str, Any]) -> List[str]:
        """Validate a `tags` property: list of unique non-empty strings (checked against `options` if set), or legacy str."""
        if isinstance(value, str):
            return []
        if not (isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)):
            return ["properties.%s: Textliste (Tags) erwartet" % key]
        errors: List[str] = []
        if len(set(value)) != len(value):
            errors.append("properties.%s: doppelter Eintrag in Liste" % key)
        options = definition.get("options")
        if isinstance(options, list) and options:
            invalid = [item for item in value if item not in options]
            if invalid:
                errors.append("properties.%s: unbekannter Wert '%s' (erlaubt: %s)"
                              % (key, ", ".join(invalid), ", ".join(options)))
        return errors
