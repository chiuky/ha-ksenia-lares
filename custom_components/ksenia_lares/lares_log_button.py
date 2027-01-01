"""Button for refreshing the Ksenia Lares event log."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import LaresDataUpdateCoordinator


class LaresLogRefreshButton(CoordinatorEntity, ButtonEntity):
    """Refresh the Lares event log on demand."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_icon = "mdi:clipboard-refresh-outline"
    _attr_translation_key = "log_refresh"

    def __init__(
        self, coordinator: LaresDataUpdateCoordinator, device_info: dict
    ) -> None:
        """Initialize the log refresh button."""
        super().__init__(coordinator)
        self._attr_device_info = device_info
        device_id = next(iter(device_info["identifiers"]))[1]
        self._attr_unique_id = f"lares_log_refresh_{device_id}"

    async def async_press(self) -> None:
        """Fetch and publish the current event log."""
        logs = await self.coordinator.async_refresh_logs()
        if logs is None:
            raise HomeAssistantError("Impossibile recuperare il log della centrale")

        translations = await async_get_translations(
            self.hass, self.hass.config.language, "common", {DOMAIN}
        )

        def translate(key: str) -> str:
            return translations[f"component.{DOMAIN}.common.logbook.{key}"]

        for log in logs:
            event = log.get("event") or translate("event_missing")
            generator = log.get("generator") or translate("generator_missing")
            means = log.get("means") or translate("means_missing")
            timestamp = log.get("timestamp") or translate("timestamp_missing")
            message = (
                f"{timestamp} - {translate('event_label')}: {event} · "
                f"{translate('generator_label')}: {generator} - "
                f"{translate('means_label')}: {means}"
            )
            await self.hass.services.async_call(
                "logbook",
                "log",
                {
                    "name": timestamp,
                    "message": message,
                    "domain": "ksenia_lares",
                    "entity_id": self.entity_id,
                },
                blocking=True,
            )
