"""Tests for the integration's Home Assistant entities."""

from unittest.mock import AsyncMock, Mock

from homeassistant.components.alarm_control_panel.const import AlarmControlPanelState
from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.ksenia_lares.const import (
    CONF_ALARM_PANEL_NAME,
    CONF_PARTITION_AWAY,
    CONF_PARTITION_NIGHT,
    CONF_PIN,
    CONF_SCENARIO_AWAY,
    CONF_SCENARIO_DISARM,
    CONF_SCENARIO_NIGHT,
    DATA_OUTPUTS,
    DATA_PARTITIONS,
    DATA_TEMPERATURES,
    DATA_ZONES,
    OUTPUT_STATUS_ON,
    PARTITION_STATUS_ALARM,
    PARTITION_STATUS_ARMED,
    PARTITION_STATUS_ARMED_IMMEDIATE,
    PARTITION_STATUS_ARMING,
    PARTITION_STATUS_DISARMED,
    PARTITION_STATUS_PENDING,
    ZONE_BYPASS_ON,
    ZONE_STATUS_ALARM,
    ZONE_STATUS_NORMAL,
    ZONE_STATUS_NOT_USED,
)
from custom_components.ksenia_lares.coordinator import LaresDataUpdateCoordinator
from custom_components.ksenia_lares.lares_alarm_control_panel_entity import (
    LaresAlarmControlPanelEntity,
)
from custom_components.ksenia_lares.lares_bypass_switch_sensor import (
    LaresBypassSwitchSensor,
)
from custom_components.ksenia_lares.lares_connection_sensor import LaresConnectionSensor
from custom_components.ksenia_lares.lares_output_sensor import LaresOutputSensor
from custom_components.ksenia_lares.lares_partition_sensor import LaresPartitionSensor
from custom_components.ksenia_lares.lares_scenario_button import LaresScenarioButton
from custom_components.ksenia_lares.lares_temperature_sensor import (
    LaresTemperatureSensor,
)
from custom_components.ksenia_lares.lares_toggle_button import LaresToggleButton
from custom_components.ksenia_lares.lares_zone_sensor import LaresZoneSensor


class EntityClient:
    """Fake Lares commands used by entity tests."""

    def __init__(self):
        self.activate_scenario = AsyncMock(return_value=True)
        self.bypass_zone = AsyncMock(return_value=True)
        self.switch_output = AsyncMock(return_value=True)


def _coordinator(hass, data):
    client = EntityClient()
    coordinator = LaresDataUpdateCoordinator(hass, client, 10, 10, 10, 10, 10)
    coordinator.data = data
    coordinator.last_update_success = True
    coordinator.async_refresh = AsyncMock()
    coordinator.async_request_refresh = AsyncMock()
    return coordinator


def _device():
    return {"identifiers": {("ksenia_lares", "panel-1")}, "name": "Panel"}


def _panel(**updates):
    return {
        CONF_ALARM_PANEL_NAME: "Main",
        "panel_pin": "1234",
        CONF_PARTITION_AWAY: ["House"],
        CONF_PARTITION_NIGHT: ["Night"],
        CONF_SCENARIO_AWAY: "Arm",
        CONF_SCENARIO_NIGHT: "Night arm",
        CONF_SCENARIO_DISARM: "Off",
        **updates,
    }


@pytest.mark.asyncio
async def test_basic_sensor_entities(hass):
    coordinator = _coordinator(
        hass,
        {
            DATA_ZONES: [
                {"status": ZONE_STATUS_ALARM, "bypass": ZONE_BYPASS_ON},
                {"status": ZONE_STATUS_NOT_USED, "bypass": "UN_BYPASS"},
            ],
            DATA_PARTITIONS: [{"status": PARTITION_STATUS_ARMED}],
            DATA_TEMPERATURES: [{"temperatureValue": 21.5}],
        },
    )
    device = _device()
    zone = LaresZoneSensor(coordinator, 0, "Door", device)
    assert zone.unique_id == "lares_zone_panel-1_0"
    assert zone.name == "Door" and zone.is_on and zone.available
    unused_zone = LaresZoneSensor(coordinator, 1, "Unused", device)
    assert not unused_zone.available

    partition = LaresPartitionSensor(coordinator, 0, "House", device)
    assert partition.unique_id == "lares_partition_panel-1_0"
    assert partition.native_value == PARTITION_STATUS_ARMED
    assert partition.get_status() == PARTITION_STATUS_ARMED

    temperature = LaresTemperatureSensor(coordinator, 0, "Indoor", 18.0, device)
    assert temperature.unique_id == "lares_temperature_panel-1_0"
    assert temperature.native_value == 21.5

    coordinator.last_update_success = False
    connection = LaresConnectionSensor(coordinator, device)
    assert connection.unique_id == "lares_connection_panel-1"
    assert connection.is_on is False


@pytest.mark.asyncio
async def test_bypass_and_output_switch_commands(hass):
    coordinator = _coordinator(
        hass,
        {
            DATA_ZONES: [{"status": ZONE_STATUS_NORMAL, "bypass": ZONE_BYPASS_ON}],
            DATA_OUTPUTS: [{"type": "RELAY", "status": OUTPUT_STATUS_ON}],
        },
    )
    device = _device()
    bypass = LaresBypassSwitchSensor(coordinator, 0, "Door", device, {CONF_PIN: "1111"})
    assert bypass.unique_id == "lares_bypass_panel-1_0" and bypass.is_on
    await bypass.async_turn_on()
    await bypass.async_turn_off()
    assert coordinator.client.bypass_zone.await_args_list[0].args == (0, "1111", True)
    with pytest.raises(NotImplementedError):
        bypass.turn_on()

    output = LaresOutputSensor(coordinator, 0, "Light", device, {CONF_PIN: "2222"})
    assert output.unique_id == "lares_output_panel-1_0" and output.is_on
    assert output._attr_icon == "mdi:lightbulb-on"
    await output.async_turn_on()
    await output.async_turn_off()
    assert coordinator.client.switch_output.await_args_list[1].args == (
        0,
        "2222",
        False,
    )
    with pytest.raises(NotImplementedError):
        output.turn_off()


@pytest.mark.asyncio
async def test_switch_errors_for_missing_pin_and_rejected_command(hass):
    coordinator = _coordinator(
        hass,
        {
            DATA_ZONES: [{"status": ZONE_STATUS_NORMAL, "bypass": "UN_BYPASS"}],
            DATA_OUTPUTS: [{"type": "RELAY", "status": "OFF"}],
        },
    )
    bypass = LaresBypassSwitchSensor(
        coordinator, 0, "Door", _device(), {CONF_PIN: None}
    )
    await bypass.async_turn_on()
    assert not coordinator.client.bypass_zone.await_count

    output = LaresOutputSensor(coordinator, 0, "Light", _device(), {CONF_PIN: None})
    await output.async_turn_off()
    assert not coordinator.client.switch_output.await_count

    coordinator.client.bypass_zone.return_value = False
    bypass._pin = "1234"
    with pytest.raises(HomeAssistantError):
        await bypass.async_turn_off()
    coordinator.client.switch_output.return_value = False
    output._pin = "1234"
    with pytest.raises(HomeAssistantError):
        await output.async_turn_on()


@pytest.mark.asyncio
async def test_scenario_button_pin_and_refresh_paths(hass):
    coordinator = _coordinator(hass, {DATA_ZONES: [], DATA_PARTITIONS: []})
    button = LaresScenarioButton(coordinator, 2, "Away", True, None, _device())
    assert button.unique_id == "lares_scenario_panel-1_2"
    with pytest.raises(HomeAssistantError, match="requires a configured"):
        await button.async_press()

    button._requires_pin = False
    await button.async_press()
    coordinator.client.activate_scenario.return_value = False
    with pytest.raises(HomeAssistantError, match="rejected scenario"):
        await button.async_press()


@pytest.mark.asyncio
async def test_alarm_panel_state_readiness_and_commands(hass):
    coordinator = _coordinator(
        hass,
        {
            DATA_PARTITIONS: [
                {"status": PARTITION_STATUS_DISARMED},
                {"status": PARTITION_STATUS_DISARMED},
            ],
            DATA_ZONES: [{"status": ZONE_STATUS_NORMAL}],
        },
    )
    panel = LaresAlarmControlPanelEntity(
        coordinator,
        _device(),
        ["House", "Night"],
        ["Off", "Arm", "Night arm"],
        _panel(),
    )
    assert panel.unique_id == "lares_control_panel_panel-1_main"
    assert panel.name == "Main (Panel)"
    assert panel.alarm_state is AlarmControlPanelState.DISARMED
    assert panel._attr_code_format is None and not panel._attr_code_arm_required

    await panel.async_alarm_arm_away()
    coordinator.client.activate_scenario.assert_awaited_with(1, "1234")
    coordinator.data[DATA_PARTITIONS][0]["status"] = PARTITION_STATUS_ARMED
    assert panel.alarm_state is AlarmControlPanelState.ARMED_AWAY
    await panel.async_alarm_disarm()
    assert coordinator.client.activate_scenario.await_args.args == (0, "1234")
    coordinator.data[DATA_PARTITIONS][0]["status"] = PARTITION_STATUS_DISARMED

    coordinator.data[DATA_PARTITIONS][0]["status"] = PARTITION_STATUS_ALARM
    assert panel.alarm_state is AlarmControlPanelState.TRIGGERED
    coordinator.data[DATA_PARTITIONS][0]["status"] = PARTITION_STATUS_DISARMED
    coordinator.data[DATA_PARTITIONS][1]["status"] = PARTITION_STATUS_ARMED
    assert panel.alarm_state is AlarmControlPanelState.ARMED_NIGHT
    coordinator.data[DATA_PARTITIONS][1]["status"] = PARTITION_STATUS_DISARMED
    coordinator.data[DATA_PARTITIONS][0]["status"] = PARTITION_STATUS_ARMED
    assert panel.alarm_state is AlarmControlPanelState.ARMED_AWAY


@pytest.mark.asyncio
async def test_alarm_panel_rejects_unready_arming_and_bad_commands(hass):
    coordinator = _coordinator(
        hass,
        {
            DATA_PARTITIONS: [{"status": PARTITION_STATUS_DISARMED}],
            DATA_ZONES: [{"status": ZONE_STATUS_ALARM}],
        },
    )
    panel = LaresAlarmControlPanelEntity(
        coordinator,
        _device(),
        ["House"],
        ["Off", "Arm"],
        _panel(**{CONF_PARTITION_NIGHT: []}),
    )
    with pytest.raises(HomeAssistantError, match="active zones"):
        await panel.async_alarm_arm_away()
    coordinator.last_update_success = False
    with pytest.raises(HomeAssistantError, match="not connected"):
        await panel.async_alarm_arm_away()
    coordinator.last_update_success = True
    coordinator.data[DATA_ZONES][0]["status"] = ZONE_STATUS_NORMAL
    coordinator.client.activate_scenario.return_value = False
    with pytest.raises(HomeAssistantError, match="rejected scenario"):
        await panel.async_alarm_arm_away()

    coordinator.client.activate_scenario.side_effect = OSError("offline")
    with pytest.raises(HomeAssistantError, match="Unable to reach"):
        await panel.async_alarm_disarm("1234")


@pytest.mark.asyncio
async def test_alarm_panel_state_fallbacks_and_unsupported_methods(hass):
    coordinator = _coordinator(
        hass,
        {
            DATA_PARTITIONS: [
                {"status": PARTITION_STATUS_DISARMED},
                {"status": PARTITION_STATUS_DISARMED},
                {"status": PARTITION_STATUS_DISARMED},
            ],
            DATA_ZONES: [],
        },
    )
    panel = LaresAlarmControlPanelEntity(
        coordinator,
        _device(),
        ["House", "Night", "Unmapped"],
        ["Off", "Arm"],
        _panel(**{CONF_PARTITION_AWAY: ["House"], CONF_PARTITION_NIGHT: []}),
    )
    assert panel.alarm_state is AlarmControlPanelState.DISARMED
    coordinator.data[DATA_PARTITIONS][2]["status"] = PARTITION_STATUS_ARMED_IMMEDIATE
    # Unmapped partitions must not change this panel's reported state.
    assert panel.alarm_state is AlarmControlPanelState.DISARMED

    panel._options[CONF_PARTITION_NIGHT] = ["Night"]
    coordinator.data[DATA_PARTITIONS][1]["status"] = PARTITION_STATUS_PENDING
    assert panel.alarm_state is AlarmControlPanelState.PENDING
    coordinator.data[DATA_PARTITIONS][1]["status"] = PARTITION_STATUS_ARMING
    assert panel.alarm_state is AlarmControlPanelState.ARMING
    panel._options[CONF_PARTITION_NIGHT] = ["Unknown partition"]
    coordinator.data[DATA_PARTITIONS] = [{"status": PARTITION_STATUS_DISARMED}]
    assert panel.alarm_state is AlarmControlPanelState.DISARMED

    no_pin = LaresAlarmControlPanelEntity(
        coordinator,
        _device(),
        ["House"],
        ["Off", "Arm"],
        _panel(**{"panel_pin": None, "pin": None}),
    )
    assert no_pin._attr_code_arm_required
    assert no_pin._attr_code_format is not None
    for method in (
        no_pin.alarm_disarm,
        no_pin.alarm_arm_away,
        no_pin.alarm_arm_night,
        no_pin.alarm_arm_vacation,
        no_pin.alarm_arm_custom_bypass,
        no_pin.alarm_trigger,
    ):
        with pytest.raises(NotImplementedError):
            method()
    await no_pin.async_alarm_arm_home()
    await no_pin.async_alarm_arm_vacation()
    await no_pin.async_alarm_arm_custom_bypass()
    await no_pin.async_alarm_trigger()


@pytest.mark.asyncio
async def test_alarm_panel_command_validation_and_exception_translation(hass):
    coordinator = _coordinator(
        hass,
        {DATA_PARTITIONS: [{"status": PARTITION_STATUS_DISARMED}], DATA_ZONES: []},
    )
    panel = LaresAlarmControlPanelEntity(
        coordinator,
        _device(),
        ["House"],
        ["Off", "Arm"],
        _panel(**{CONF_PARTITION_NIGHT: []}),
    )
    panel._options[CONF_SCENARIO_DISARM] = ""
    await panel.async_alarm_disarm()
    coordinator.client.activate_scenario.assert_not_awaited()

    panel._options[CONF_SCENARIO_DISARM] = "Off"
    panel._panel_pin = None
    await panel.async_alarm_disarm()
    coordinator.client.activate_scenario.assert_not_awaited()

    for descriptions in (["Arm"], ["Off", "Arm", "Off"]):
        panel._scenario_descriptions = descriptions
        await panel.async_alarm_disarm("1234")
    coordinator.client.activate_scenario.assert_not_awaited()

    panel._scenario_descriptions = ["Off", "Arm"]
    for error, expected in (
        (KeyError("response"), "Invalid response"),
        (RuntimeError("command"), "Lares command failed"),
        (AttributeError("response"), "Invalid response"),
    ):
        coordinator.client.activate_scenario.side_effect = error
        with pytest.raises(HomeAssistantError, match=expected):
            await panel.async_alarm_disarm("1234")

    coordinator.client.activate_scenario.side_effect = None
    coordinator.client.activate_scenario.return_value = True
    await panel.async_alarm_disarm("1234")
    coordinator.async_request_refresh.assert_awaited_once()


@pytest.mark.asyncio
async def test_alarm_arm_checks_state_and_limits_reported_active_zones(hass):
    coordinator = _coordinator(
        hass,
        {
            DATA_PARTITIONS: [{"status": PARTITION_STATUS_DISARMED}],
            DATA_ZONES: [{"status": ZONE_STATUS_ALARM}] * 6,
        },
    )
    panel = LaresAlarmControlPanelEntity(
        coordinator,
        _device(),
        ["House"],
        ["Off", "Arm"],
        _panel(**{CONF_PARTITION_NIGHT: []}),
    )
    with pytest.raises(
        HomeAssistantError, match="active zones Zone 1, Zone 2, Zone 3, Zone 4, Zone 5"
    ):
        await panel.async_alarm_arm_away()
    assert panel.alarm_state is AlarmControlPanelState.DISARMED


@pytest.mark.asyncio
async def test_toggle_button_dispatches_alarm_service(hass, monkeypatch):
    from custom_components.ksenia_lares import lares_toggle_button as module

    registry = Mock()
    registry.async_get_entity_id.return_value = "alarm_control_panel.main"
    monkeypatch.setattr(module.er, "async_get", Mock(return_value=registry))
    from types import SimpleNamespace

    fake_hass = SimpleNamespace(
        states=SimpleNamespace(get=Mock(return_value=Mock(state="disarmed"))),
        services=SimpleNamespace(async_call=AsyncMock()),
    )

    coordinator = _coordinator(hass, {DATA_ZONES: [], DATA_PARTITIONS: []})
    button = LaresToggleButton(fake_hass, coordinator, _panel(), _device())
    assert button.unique_id == "lares_toggle_panel-1_main"
    await button.async_press()
    fake_hass.services.async_call.assert_awaited_with(
        "alarm_control_panel",
        "alarm_arm_away",
        {"entity_id": "alarm_control_panel.main"},
        blocking=True,
    )

    registry.async_get_entity_id.return_value = None
    with pytest.raises(HomeAssistantError, match="unavailable"):
        await button.async_press()


@pytest.mark.asyncio
async def test_toggle_button_rejects_missing_state_and_invalid_alarm_states(
    hass, monkeypatch
):
    from types import SimpleNamespace

    from custom_components.ksenia_lares import lares_toggle_button as module

    registry = Mock()
    registry.async_get_entity_id.return_value = "alarm_control_panel.main"
    monkeypatch.setattr(module.er, "async_get", Mock(return_value=registry))
    fake_hass = SimpleNamespace(
        states=SimpleNamespace(get=Mock(return_value=None)),
        services=SimpleNamespace(async_call=AsyncMock()),
    )
    coordinator = _coordinator(hass, {DATA_ZONES: [], DATA_PARTITIONS: []})
    button = LaresToggleButton(fake_hass, coordinator, _panel(), _device())
    with pytest.raises(HomeAssistantError, match="Alarm entity"):
        await button.async_press()

    fake_hass.states.get.return_value = Mock(state="arming")
    with pytest.raises(HomeAssistantError, match="not ready"):
        await button.async_press()

    button._panel["toggle_arm_scenario"] = ""
    fake_hass.states.get.return_value = Mock(state="disarmed")
    with pytest.raises(HomeAssistantError, match="no activation scenario"):
        await button.async_press()

    button._panel["toggle_disarm_scenario"] = ""
    fake_hass.states.get.return_value = Mock(state="armed_night")
    with pytest.raises(HomeAssistantError, match="no deactivation scenario"):
        await button.async_press()
