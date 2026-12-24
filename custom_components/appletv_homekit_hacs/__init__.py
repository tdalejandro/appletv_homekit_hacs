"""Apple TV HomeKit Enhanced integration."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er

from .const import (
    APPLE_TV_DOMAIN,
    CONF_CLOSE_APPS_COUNT,
    CONF_ENABLE_HOMEKIT_QR,
    CONF_HOMEKIT_ENTRY_ID,
    CONF_MEDIA_PLAYER_ENTITY_ID,
    PLATFORMS,
)
from . import homekit_category
from .helpers import DEFAULT_CLOSE_APPS_COUNT, clamp_close_apps_count
from .runtime import AppleTVEnhancedConfigEntry, AppleTVEnhancedRuntimeData


async def async_setup_entry(
    hass: HomeAssistant, entry: AppleTVEnhancedConfigEntry
) -> bool:
    """Set up Apple TV HomeKit Enhanced from a config entry."""
    entity_registry = er.async_get(hass)
    media_player_entity_id = entry.data[CONF_MEDIA_PLAYER_ENTITY_ID]
    source_entity = entity_registry.async_get(media_player_entity_id)

    if source_entity is None:
        raise ConfigEntryNotReady(
            f"Source entity {media_player_entity_id} is not registered"
        )

    source_entry = _source_config_entry(hass, source_entity.config_entry_id)
    entry.runtime_data = AppleTVEnhancedRuntimeData(
        media_player_entity_id=media_player_entity_id,
        remote_entity_id=_find_remote_entity_id(entity_registry, source_entity),
        source_unique_id=source_entry.unique_id if source_entry else None,
        source_device_id=source_entity.device_id,
        enable_homekit_qr=bool(
            entry.options.get(
                CONF_ENABLE_HOMEKIT_QR,
                entry.data.get(CONF_ENABLE_HOMEKIT_QR, False),
            )
        ),
        close_apps_count=clamp_close_apps_count(
            entry.options.get(
                CONF_CLOSE_APPS_COUNT,
                entry.data.get(CONF_CLOSE_APPS_COUNT, DEFAULT_CLOSE_APPS_COUNT),
            )
        ),
        homekit_entry_id=entry.data.get(CONF_HOMEKIT_ENTRY_ID),
    )

    # Publish the HomeKit proxy with the Apple TV category so the Home app draws
    # the Apple TV logo instead of a generic monitor.
    # An existing HomeKit accessory keeps being published when QR creation is
    # disabled later, so a linked accessory counts as well as the option.
    runtime_data = entry.runtime_data
    if (
        runtime_data.enable_homekit_qr or runtime_data.homekit_entry_id
    ) and homekit_category.async_install():
        entry.async_on_unload(homekit_category.async_uninstall)

    # Only options changes need a reload. Writing homekit_entry_id to entry.data
    # also fires update listeners and would reload the entry mid-setup.
    options_at_setup = dict(entry.options)

    async def _async_update_listener(
        hass: HomeAssistant, entry: AppleTVEnhancedConfigEntry
    ) -> None:
        """Reload the entry after options change."""
        if dict(entry.options) != options_at_setup:
            await hass.config_entries.async_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: AppleTVEnhancedConfigEntry
) -> bool:
    """Unload an Apple TV HomeKit Enhanced config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _source_config_entry(
    hass: HomeAssistant, config_entry_id: str | None
) -> ConfigEntry[Any] | None:
    """Resolve the source Apple TV config entry."""
    if config_entry_id is None:
        return None
    return hass.config_entries.async_get_entry(config_entry_id)


def _find_remote_entity_id(
    entity_registry: er.EntityRegistry, source_entity: er.RegistryEntry
) -> str | None:
    """Find the official Apple TV remote on the same device."""
    if source_entity.device_id is None:
        return None

    for candidate in entity_registry.entities.get_entries_for_device_id(
        source_entity.device_id
    ):
        if candidate.domain == "remote" and candidate.platform == APPLE_TV_DOMAIN:
            return candidate.entity_id

    return None
