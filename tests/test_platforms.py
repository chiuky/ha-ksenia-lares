"""Tests for platform setup and integration diagnostics."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.ksenia_lares import (
    alarm_control_panel,
    binary_sensor,
    button,
    diagnostics,
    sensor,
    switch,
)
from custom_components.ksenia_lares.const import (
    DATA_COORDINATOR,
    DATA_FAULTS,
    DATA_OUTPUTS,
    DATA_PARTITIONS,
    DATA_SIMS,
    DATA_TEMPERATURES,
    DATA_ZONES,
    DOMAIN,
    ZONE_STATUS_NOT_USED,
)


class PlatformClient:
    """Fake Lares endpoint responses for platform setup."""

    def __init__(self):
        self.device_info = AsyncMock(
            return_value={"identifiers": {(DOMAIN, "panel")}, "name": "Panel"}
        )
        self.zone_descriptions = AsyncMock(return_value=["Front door"])
        self.output_descriptions = AsyncMock(return_value=["Lamp"])
        self.partition_descriptions = AsyncMock(return_value=["House"])
        self.scenario_descriptions = AsyncMock(return_value=["Off", "Away"])
        self.scenarios = AsyncMock(
            return_value=[
                {"id": 0, "enabled": True, "noPin": True},
                {"id": 1, "enabled": False, "noPin": False},
            ]
        )


def _setup(hass, data):
    coordinator = SimpleNamespace(
        client=PlatformClient(),
        data=data,
        async_refresh=AsyncMock(),
    )
    hass.data.setdefault(DOMAIN, {})["entry"] = {DATA_COORDINATOR: coordinator}
    entry = Mock(entry_id="entry", data={"automation_pin": "1111"}, options={})
    added = []
    return coordinator, entry, added.append


async def test_diagnostics_exclude_credentials_and_device_url():
    coordinator = SimpleNamespace(
        client=SimpleNamespace(_model="48IP"),
        last_update_success=True,
        update_interval="0:00:10",
        data={DATA_ZONES: [1, 2]},
    )

    from custom_components.ksenia_lares.const import DATA_COORDINATOR

    hass = SimpleNamespace(data={DOMAIN: {"entry": {DATA_COORDINATOR: coordinator}}})
    entry = SimpleNamespace(
        entry_id="entry",
        data={
            "host": "private-host",
            "port": 443,
            "use_https": True,
            "scan_interval": 10,
        },
    )
    result = await diagnostics.async_get_config_entry_diagnostics(hass, entry)
    assert result["entry"] == {"port": 443, "use_https": True, "scan_interval": 10}
    assert result["device"] == {"model": "48IP"}
    assert "host" not in result["entry"]
    assert result["coordinator"]["data_counts"][DATA_ZONES] == 2


async def test_alarm_platform_falls_back_to_legacy_panel(hass):
    coordinator, entry, add = _setup(
        hass, {DATA_PARTITIONS: [{"status": "DISARMED"}], DATA_ZONES: []}
    )
    await alarm_control_panel.async_setup_entry(hass, entry, add)
    assert len(add.__self__) == 1
    coordinator.async_refresh.assert_awaited_once()


@pytest.mark.asyncio
async def test_binary_platform_filters_unused_zones_and_adds_connectivity(hass):
    _, entry, _ = _setup(
        hass,
        {
            DATA_ZONES: [
                {"status": "NORMAL", "bypass": "UN_BYPASS"},
                {"status": ZONE_STATUS_NOT_USED, "bypass": "UN_BYPASS"},
                None,
            ]
        },
    )
    added = []
    await binary_sensor.async_setup_entry(hass, entry, added.extend)
    assert len(added) == 2
    assert added[0].name == "Front door"
    assert added[1].translation_key == "connection"


@pytest.mark.asyncio
async def test_button_platform_adds_scenarios_and_panel_toggles(hass):
    _, entry, _ = _setup(hass, {DATA_ZONES: [], DATA_PARTITIONS: []})
    entry.options = {"alarm_panels": [{"panel_name": "Main", "panel_pin": "1234"}]}
    added = []
    await button.async_setup_entry(hass, entry, added.extend)
    assert len(added) == 3
    assert added[0].translation_key == "log_refresh"
    assert added[1].name == "Off"
    assert added[2].unique_id == "lares_toggle_panel_main"


@pytest.mark.asyncio
async def test_sensor_platform_adds_partition_and_temperature_entities(hass):
    _, entry, _ = _setup(
        hass,
        {
            DATA_PARTITIONS: [{"status": "DISARMED"}, None],
            DATA_TEMPERATURES: [
                {"description": "Indoor", "temperatureValue": 20.0},
                {"description": "", "temperatureValue": 10.0},
            ],
        },
    )
    added = []
    await sensor.async_setup_entry(hass, entry, added.extend)
    assert len(added) == 2
    assert [entity.name for entity in added] == ["House", "Indoor"]


@pytest.mark.asyncio
async def test_sensor_platform_adds_sim_entities(hass):
    _, entry, _ = _setup(
        hass,
        {
            DATA_PARTITIONS: [],
            DATA_TEMPERATURES: [],
            DATA_SIMS: [
                {"id": 1, "credit": 0},
                {"id": 2, "credit": 10},
            ],
        },
    )
    added = []
    await sensor.async_setup_entry(hass, entry, added.extend)
    assert [entity.name for entity in added] == ["SIM 1", "SIM 2"]
    assert added[0].native_value == 0
    assert added[1].unique_id == "lares_sim_panel_2"


@pytest.mark.asyncio
async def test_switch_platform_adds_used_zone_and_output(hass):
    _, entry, _ = _setup(
        hass,
        {
            DATA_ZONES: [
                {"status": "NORMAL", "bypass": "UN_BYPASS"},
                {"status": ZONE_STATUS_NOT_USED, "bypass": "UN_BYPASS"},
            ],
            DATA_OUTPUTS: [
                {"type": "RELAY", "status": "OFF"},
                {"type": ZONE_STATUS_NOT_USED, "status": "OFF"},
            ],
        },
    )
    entry.data = {"automation_pin": "4321"}
    added = []
    await switch.async_setup_entry(hass, entry, added.extend)
    assert len(added) == 2
    assert all(entity._pin == "4321" for entity in added)


@pytest.mark.asyncio
async def test_platform_setup_gracefully_stops_when_device_missing(hass):
    coordinator, entry, _ = _setup(hass, {DATA_ZONES: [], DATA_PARTITIONS: []})
    coordinator.client.device_info.return_value = None
    added = []
    await binary_sensor.async_setup_entry(hass, entry, added.extend)
    await button.async_setup_entry(hass, entry, added.extend)
    await sensor.async_setup_entry(hass, entry, added.extend)
    await switch.async_setup_entry(hass, entry, added.extend)
    assert added == []


@pytest.mark.asyncio
@pytest.mark.parametrize("platform", [binary_sensor, sensor, switch])
@pytest.mark.parametrize(
    "error",
    [
        OSError("offline"),
        RuntimeError("unexpected"),
        TypeError("invalid response"),
    ],
)
async def test_platform_setup_handles_client_failures(hass, platform, error):
    coordinator, entry, _ = _setup(hass, {})
    coordinator.client.device_info.side_effect = error
    added = []

    await platform.async_setup_entry(hass, entry, added.extend)

    assert added == []
    coordinator.async_refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_sensor_and_switch_platforms_accept_missing_descriptions(hass):
    coordinator, entry, _ = _setup(
        hass,
        {
            DATA_PARTITIONS: [{"status": "DISARMED"}],
            DATA_TEMPERATURES: [],
            DATA_ZONES: [{"status": "NORMAL"}],
            DATA_OUTPUTS: [{"type": "RELAY", "status": "OFF"}],
        },
    )
    coordinator.client.partition_descriptions.return_value = None
    coordinator.client.zone_descriptions.return_value = None
    coordinator.client.output_descriptions.return_value = None

    sensor_entities = []
    await sensor.async_setup_entry(hass, entry, sensor_entities.extend)
    switch_entities = []
    await switch.async_setup_entry(hass, entry, switch_entities.extend)

    assert sensor_entities == []
    assert [entity.name for entity in switch_entities] == ["Zone 0", "Output 0"]


@pytest.mark.asyncio
async def test_platforms_handle_empty_data_and_no_zone_descriptions(hass):
    coordinator, entry, _ = _setup(hass, {})
    coordinator.client.zone_descriptions.return_value = None

    binary_entities = []
    await binary_sensor.async_setup_entry(hass, entry, binary_entities.extend)
    sensor_entities = []
    await sensor.async_setup_entry(hass, entry, sensor_entities.extend)

    assert len(binary_entities) == 1  # connectivity sensor only
    assert sensor_entities == []

    coordinator.data = {DATA_ZONES: [], DATA_OUTPUTS: []}
    switch_entities = []
    await switch.async_setup_entry(hass, entry, switch_entities.extend)
    assert switch_entities == []


@pytest.mark.asyncio
async def test_sensor_platform_adds_fault_entities(hass):
    _, entry, _ = _setup(
        hass,
        {
            DATA_PARTITIONS: [],
            DATA_TEMPERATURES: [],
            DATA_FAULTS: {
                "central": {"status": "ok"},
                "gsm": {"status": "registrato alla rete", "network_ko": 0},
            },
        },
    )
    added = []
    await sensor.async_setup_entry(hass, entry, added.extend)
    assert [entity.name for entity in added] == ["Centrale", "GSM"]
    assert added[0].native_value == "ok"
    assert added[1].extra_state_attributes["network_ko"] == 0
