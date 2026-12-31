"""Button for refreshing the Ksenia Lares event log."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import LaresDataUpdateCoordinator


class LaresLogRefreshButton(CoordinatorEntity, ButtonEntity):
    """Refresh the Lares event log on demand."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_icon = "mdi:clipboard-refresh-outline"

    def __init__(
        self, coordinator: LaresDataUpdateCoordinator, device_info: dict
    ) -> None:
        """Initialize the log refresh button."""
        super().__init__(coordinator)
        self._attr_name = "Aggiorna log"
        self._attr_device_info = device_info
        device_id = next(iter(device_info["identifiers"]))[1]
        self._attr_unique_id = f"lares_log_refresh_{device_id}"

    async def async_press(self) -> None:
        """Fetch and publish the current event log."""
        logs = await self.coordinator.async_refresh_logs()
        if logs is None:
            raise HomeAssistantError("Impossibile recuperare il log della centrale")

        for log in logs:
            event = log.get("event") or "Evento Lares"
            source = " · ".join(
                value for value in (log.get("generator"), log.get("means")) if value
            )
            details = " · ".join(
                value
                for value in (
                    log.get("timestamp"),
                    source,
                )
                if value
            )
            message = f"{event} · {details or 'Dettagli non disponibili'}"
            await self.hass.services.async_call(
                "logbook",
                "log",
                {
                    "name": event,
                    "message": message,
                    "domain": "ksenia_lares",
                    "entity_id": self.entity_id,
                },
                blocking=True,
            )
