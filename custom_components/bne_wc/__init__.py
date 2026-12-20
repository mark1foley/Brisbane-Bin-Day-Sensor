"""Brisbane Bin Day Sensor integration (Brisbane region councils)."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_COUNCIL, DEFAULT_COUNCIL, DOMAIN, LEGACY_TABLE_KEYS
from .data import create_collection_data

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["binary_sensor", "calendar"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a waste collection service from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    # One shared data object per service, used by the binary sensors and the
    # calendar, so the council API is only called once per update.
    hass.data[DOMAIN][entry.entry_id] = create_collection_data({**entry.data, **entry.options})

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Listen for option updates and reload
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    _LOGGER.debug("Waste collection entry set up: %s", entry.entry_id)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the config entry when options are updated."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate older config entries.

    Version 1 → 2: entries were Brisbane-only and stored the Brisbane Open Data
    table names. Add the council and drop the table names (they now live in the
    Brisbane provider). The property number is unchanged, so entity unique ids
    and history are kept.
    """
    _LOGGER.debug("Migrating entry %s from version %s", entry.entry_id, entry.version)

    if entry.version > 2:
        # Downgrade from a future version – can't handle it.
        return False

    if entry.version == 1:
        data = {k: v for k, v in entry.data.items() if k not in LEGACY_TABLE_KEYS}
        data.setdefault(CONF_COUNCIL, DEFAULT_COUNCIL)
        hass.config_entries.async_update_entry(entry, data=data, version=2)
        _LOGGER.info("Migrated entry %s to version 2 (council=%s)", entry.entry_id, data[CONF_COUNCIL])

    return True
