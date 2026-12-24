"""Publish this integration's HomeKit proxies with the Apple TV category.

Home Assistant publishes every ``device_class: tv`` media player with the
Television HomeKit category (31), which the Home app draws as a generic
monitor. The Homebridge plugin this project is based on publishes the Apple TV
category (24) instead, which the Home app draws with the Apple TV logo.

The official HomeKit integration has no option for this, so the Television
accessory class in its type registry is wrapped. Only entities that belong to
this integration get the new category; every other TV keeps category 31. If the
registry cannot be found, nothing is changed and a warning is logged.
"""

from __future__ import annotations

import logging
from typing import Any

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CATEGORY_APPLE_TV = 24
TYPE_KEY = "TelevisionMediaPlayer"

_installed: dict[str, Any] = {"original": None, "users": 0}


def _is_proxy_entity(hass: Any, entity_id: str) -> bool:
    """Return True when the entity was created by this integration."""
    from homeassistant.helpers import entity_registry as er

    entry = er.async_get(hass).async_get(entity_id)
    return entry is not None and entry.platform == DOMAIN


def _wrap(base: type) -> type:
    """Return a subclass of the Television accessory with the Apple TV category."""

    class AppleTVHomeKitTelevision(base):  # type: ignore[misc, valid-type]
        """Television accessory published with the Apple TV category."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            try:
                if _is_proxy_entity(self.hass, self.entity_id):
                    self.category = CATEGORY_APPLE_TV
            except Exception:  # noqa: BLE001 - never break accessory creation
                _LOGGER.debug("Could not set the Apple TV HomeKit category")

    return AppleTVHomeKitTelevision


def async_install() -> bool:
    """Wrap the HomeKit Television accessory. Return True when it is active."""
    if _installed["users"]:
        _installed["users"] += 1
        return True
    try:
        from homeassistant.components.homekit.accessories import TYPES
    except ImportError:
        _LOGGER.warning(
            "HomeKit accessory registry not found; "
            "the Apple TV icon is not applied"
        )
        return False
    original = TYPES.get(TYPE_KEY)
    if original is None:
        _LOGGER.warning(
            "HomeKit %s accessory not found; the Apple TV icon is not applied",
            TYPE_KEY,
        )
        return False
    TYPES[TYPE_KEY] = _wrap(original)
    _installed["original"] = original
    _installed["users"] = 1
    return True


def async_uninstall() -> None:
    """Undo one successful ``async_install``; restore the class on the last."""
    if not _installed["users"]:
        return
    _installed["users"] -= 1
    if _installed["users"]:
        return
    original = _installed["original"]
    _installed["original"] = None
    if original is None:
        return
    try:
        from homeassistant.components.homekit.accessories import TYPES
    except ImportError:
        return
    TYPES[TYPE_KEY] = original
