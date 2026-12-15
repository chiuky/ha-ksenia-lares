"""Diagnostics support for Ksenia Lares."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DATA_COORDINATOR, DOMAIN


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict:
    """Return non-sensitive diagnostics for a config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id][DATA_COORDINATOR]
    data = coordinator.data or {}

    return {
        "entry": {
            "host": entry.data.get("host"),
            "port": entry.data.get("port"),
            "use_https": entry.data.get("use_https"),
            "scan_interval": entry.data.get("scan_interval"),
        },
        "device": {
            "model": coordinator.client._model,
            "url": coordinator.client._url,
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval": str(coordinator.update_interval),
            "data_counts": {
                key: len(value) if isinstance(value, list) else value is not None
                for key, value in data.items()
            },
        },
    }
