"""Per-panel Lares arm/disarm controls."""

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_ALARM_PANEL_NAME,
    CONF_ALARM_PANELS,
    CONF_SCENARIO_AWAY,
    CONF_SCENARIO_DISARM,
    CONF_TOGGLE_ARM_SCENARIO,
    CONF_TOGGLE_DISARM_SCENARIO,
    DOMAIN,
)
from .coordinator import LaresDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

_ALARM_DOMAIN = "alarm_control_panel"
_ARMED_STATES = {"armed_away", "armed_night", "armed_custom_bypass"}


class LaresToggleButton(CoordinatorEntity, ButtonEntity):
    """Toggle one configured Lares panel with one native button."""

    _attr_device_class = None
    _attr_has_entity_name = True
    _attr_icon = "mdi:shield-sync"
    _attr_name = "Attiva/Disattiva"

    def __init__(
        self,
        hass,
        coordinator: LaresDataUpdateCoordinator,
        panel: dict,
        device_info: dict,
    ) -> None:
        """Initialize the toggle button."""
        super().__init__(coordinator)
        self._hass = hass
        self._panel = panel
        self._attr_device_info = device_info
        device_id = next(iter(device_info["identifiers"]))[1]
        panel_name = panel.get(CONF_ALARM_PANEL_NAME, "Default")
        panel_slug = panel_name.replace(" ", "_").lower()
        self._attr_unique_id = f"lares_toggle_{device_id}_{panel_slug}"
        self._attr_name = f"Attiva/Disattiva {panel_name}"

    def _alarm_entity_id(self) -> str | None:
        """Return the alarm entity ID for a configured panel."""
        device_id = next(iter(self._attr_device_info["identifiers"]))[1]
        panel_name = self._panel.get(CONF_ALARM_PANEL_NAME, "Default")
        panel_slug = panel_name.replace(" ", "_").lower()
        unique_id = f"lares_control_panel_{device_id}_{panel_slug}"
        return er.async_get(self._hass).async_get_entity_id(
            _ALARM_DOMAIN, DOMAIN, unique_id
        )

    async def async_press(self) -> None:
        """Arm or disarm this panel using its configured scenarios."""
        entity_id = self._alarm_entity_id()
        panel_name = self._panel.get(CONF_ALARM_PANEL_NAME, "Default")
        if entity_id is None:
            raise HomeAssistantError(f"Alarm panel '{panel_name}' is unavailable")

        state = self._hass.states.get(entity_id)
        if state is None:
            raise HomeAssistantError(f"Alarm entity {entity_id} is unavailable")

        if state.state == "disarmed":
            if not self._panel.get(
                CONF_TOGGLE_ARM_SCENARIO, self._panel.get(CONF_SCENARIO_AWAY)
            ):
                raise HomeAssistantError(
                    f"Panel '{panel_name}' has no activation scenario"
                )
            action = "alarm_arm_away"
        elif state.state in _ARMED_STATES:
            if not self._panel.get(
                CONF_TOGGLE_DISARM_SCENARIO, self._panel.get(CONF_SCENARIO_DISARM)
            ):
                raise HomeAssistantError(
                    f"Panel '{panel_name}' has no deactivation scenario"
                )
            action = "alarm_disarm"
        else:
            raise HomeAssistantError(
                f"Panel '{panel_name}' is not ready for this operation"
            )

        await self._hass.services.async_call(
            _ALARM_DOMAIN,
            action,
            {"entity_id": entity_id},
            blocking=True,
        )

        await self.coordinator.async_request_refresh()
        _LOGGER.info("Executed Lares toggle for panel %s", panel_name)


async def async_setup_toggle_buttons(
    hass,
    entry: ConfigEntry,
    coordinator: LaresDataUpdateCoordinator,
    device_info: dict,
    async_add_entities,
) -> None:
    """Add one integration-owned toggle button per configured panel."""
    panels = entry.options.get(CONF_ALARM_PANELS) or []
    if not panels:
        panels = [{CONF_ALARM_PANEL_NAME: "Default", **entry.options}]

    _LOGGER.info("Adding %d Lares panel toggle buttons", len(panels))
    async_add_entities(
        [LaresToggleButton(hass, coordinator, panel, device_info) for panel in panels]
    )
