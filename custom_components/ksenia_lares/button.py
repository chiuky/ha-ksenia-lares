"""Button entities for Ksenia Lares."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DATA_COORDINATOR, DOMAIN
from .lares_log_button import LaresLogRefreshButton
from .lares_scenario_button import LaresScenarioButton
from .lares_toggle_button import async_setup_toggle_buttons

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up enabled Lares scenario buttons."""
    coordinator = hass.data[DOMAIN][config_entry.entry_id][DATA_COORDINATOR]
    device_info = await coordinator.client.device_info()
    if device_info is None:
        _LOGGER.warning("Cannot create scenario buttons without device info")
        return

    scenarios = await coordinator.client.scenarios()
    descriptions = await coordinator.client.scenario_descriptions()
    panels = config_entry.options.get("alarm_panels", [])
    pin = next(
        (panel.get("panel_pin") for panel in panels if panel.get("panel_pin")),
        config_entry.data.get("automation_pin"),
    )

    entities = [LaresLogRefreshButton(coordinator, device_info)]
    if scenarios and descriptions:
        for scenario in scenarios:
            scenario_id = int(scenario["id"])
            description = (
                descriptions[scenario_id]
                if scenario_id < len(descriptions) and descriptions[scenario_id]
                else f"Scenario {scenario_id + 1}"
            )
            if scenario.get("enabled") and description:
                entities.append(
                    LaresScenarioButton(
                        coordinator,
                        scenario_id,
                        description,
                        not bool(scenario.get("noPin")),
                        pin,
                        device_info,
                    )
                )
    else:
        _LOGGER.info("No Lares scenarios available")

    if entities:
        _LOGGER.info("Adding %d enabled Lares scenario buttons", len(entities))
        async_add_entities(entities)

    await async_setup_toggle_buttons(
        hass, config_entry, coordinator, device_info, async_add_entities
    )
