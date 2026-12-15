"""Buttons for executing enabled Lares scenarios."""

import logging
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import LaresDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


class LaresScenarioButton(CoordinatorEntity, ButtonEntity):
    """Expose one enabled Lares scenario as a Home Assistant button."""

    _attr_icon = "mdi:play-circle-outline"
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: LaresDataUpdateCoordinator,
        scenario_id: int,
        description: str,
        requires_pin: bool,
        pin: str | None,
        device_info: dict[str, Any],
    ) -> None:
        """Initialize a scenario button."""
        super().__init__(coordinator)
        self._scenario_id = scenario_id
        self._requires_pin = requires_pin
        self._pin = pin
        self._attr_name = description
        self._attr_device_info = device_info
        device_id = next(iter(device_info["identifiers"]))[1]
        self._attr_unique_id = f"lares_scenario_{device_id}_{scenario_id}"

    async def async_press(self) -> None:
        """Execute the configured scenario."""
        if self._requires_pin and not self._pin:
            raise HomeAssistantError(
                f"Scenario '{self.name}' requires a configured alarm PIN"
            )

        pin = self._pin or ""
        if not await self.coordinator.client.activate_scenario(self._scenario_id, pin):
            raise HomeAssistantError(f"Lares rejected scenario '{self.name}'")

        _LOGGER.info("Executed Lares scenario %s (%s)", self._scenario_id, self.name)
        await self.coordinator.async_refresh()
