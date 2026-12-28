"""Tests for the config and options flows."""

from unittest.mock import AsyncMock, Mock

import pytest
import voluptuous as vol

from custom_components.ksenia_lares import config_flow as cf
from custom_components.ksenia_lares.const import (
    CONF_ALARM_PANEL_NAME,
    CONF_ALARM_PANEL_PIN,
    CONF_ALARM_PANELS,
    CONF_PARTITION_AWAY,
    CONF_PARTITION_NIGHT,
    CONF_SCENARIO_AWAY,
    CONF_SCENARIO_DISARM,
    CONF_TOGGLE_ARM_SCENARIO,
    CONF_TOGGLE_DISARM_SCENARIO,
)


def _flow_result(monkeypatch, flow):
    """Replace HA's result helpers with inspectable dictionaries."""
    monkeypatch.setattr(
        flow,
        "async_show_form",
        lambda **kwargs: {"type": "form", **kwargs},
    )
    monkeypatch.setattr(
        flow,
        "async_create_entry",
        lambda **kwargs: {"type": "create_entry", **kwargs},
    )


def _panel(name="Main", pin="1234"):
    return {
        CONF_ALARM_PANEL_NAME: name,
        CONF_ALARM_PANEL_PIN: pin,
        CONF_SCENARIO_DISARM: "Off",
        CONF_SCENARIO_AWAY: "Away",
        CONF_TOGGLE_ARM_SCENARIO: "Away",
        CONF_TOGGLE_DISARM_SCENARIO: "Off",
        CONF_PARTITION_AWAY: ["House"],
        CONF_PARTITION_NIGHT: [],
    }


class FakeClient:
    """Provide descriptions for dynamic panel forms."""

    async def partition_descriptions(self):
        return ["House", "Garage"]

    async def scenario_descriptions(self):
        return ["Off", "Away", "Night"]

    async def async_close(self):
        return None

    async def info(self):
        return {"id": "panel-1", "name": "Lares"}


def test_panel_schemas_sort_choices_and_preserve_edit_defaults():
    schema = cf.build_panel_schema(
        ["Zulu", "Alpha", None, ""],
        ["Night", "Away"],
        panel_data={
            CONF_ALARM_PANEL_NAME: "Main",
            CONF_SCENARIO_AWAY: "Away",
            CONF_SCENARIO_DISARM: "Night",
        },
        panel_name_editable=False,
    )
    keys = list(schema.schema)
    assert schema.schema[keys[0]]("Main") == "Main"
    scenario_field = next(key for key in keys if str(key) == CONF_SCENARIO_DISARM)
    assert schema.schema[scenario_field].container == ["Away", "Night"]


def test_panel_schemas_support_creation_and_management_cardinality():
    schema = cf.build_panel_schema(["A"], ["Arm"], panel_name_default="Panel 1")
    data = schema(
        {
            CONF_ALARM_PANEL_NAME: "Panel 1",
            CONF_ALARM_PANEL_PIN: "1111",
            CONF_SCENARIO_DISARM: "Arm",
            CONF_SCENARIO_AWAY: "Arm",
            CONF_TOGGLE_ARM_SCENARIO: "Arm",
            CONF_TOGGLE_DISARM_SCENARIO: "Arm",
        }
    )
    assert data[CONF_ALARM_PANEL_NAME] == "Panel 1"

    empty = cf.build_panels_management_schema([])
    single = cf.build_panels_management_schema([_panel()])
    multiple = cf.build_panels_management_schema([_panel(), _panel("Other")])
    assert len(empty.schema) == 3
    assert len(single.schema) == 3
    assert len(multiple.schema) == 3
    with pytest.raises(vol.Invalid):
        cf.STEP_SCAN_INTERVALS_SCHEMA(
            {"scan_interval_zones": 0, "scan_interval_temperatures": 9}
        )


def test_options_schema_validates_ranges():
    schema = cf.build_options_init_schema(2, 3, 60, 4)
    result = schema({})
    assert result["scan_interval_zones"] == 2
    assert result["scan_interval_temperatures"] == 60
    with pytest.raises(vol.Invalid):
        schema({"scan_interval_outputs": 301})


@pytest.mark.asyncio
async def test_validate_input_closes_client_on_success_and_failure(monkeypatch, hass):
    client = FakeClient()
    client.async_close = AsyncMock()
    monkeypatch.setattr(cf, "LaresBase", Mock(return_value=client))
    assert await cf.validate_input(hass, {}) == {"title": "Lares", "id": "panel-1"}
    client.async_close.assert_awaited_once()

    client.info = AsyncMock(return_value=None)
    client.async_close = AsyncMock()
    with pytest.raises(cf.InvalidAuth):
        await cf.validate_input(hass, {})
    client.async_close.assert_awaited_once()


@pytest.mark.asyncio
async def test_panel_description_fetch_closes_client_on_success_and_failure(
    monkeypatch,
):
    client = FakeClient()
    client.async_close = AsyncMock()
    monkeypatch.setattr(cf, "LaresBase", Mock(return_value=client))

    assert await cf.async_get_panel_descriptions({}) == (
        ["House", "Garage"],
        ["Off", "Away", "Night"],
    )
    client.async_close.assert_awaited_once()

    client = FakeClient()
    client.scenario_descriptions = AsyncMock(side_effect=RuntimeError("offline"))
    client.async_close = AsyncMock()
    monkeypatch.setattr(cf, "LaresBase", Mock(return_value=client))
    with pytest.raises(RuntimeError, match="offline"):
        await cf.async_get_panel_descriptions({})
    client.async_close.assert_awaited_once()


@pytest.mark.asyncio
async def test_config_flow_initial_form_and_validation_errors(monkeypatch):
    flow = cf.LaresConfigFlow()
    _flow_result(monkeypatch, flow)
    result = await flow.async_step_user()
    assert result["step_id"] == "user"

    for error, expected in (
        (cf.CannotConnect(), "cannot_connect"),
        (cf.InvalidAuth(), "invalid_auth"),
        (RuntimeError("bad"), "unknown"),
    ):
        monkeypatch.setattr(cf, "validate_input", AsyncMock(side_effect=error))
        result = await flow.async_step_user({"host": "panel"})
        assert result["errors"]["base"] == expected


@pytest.mark.asyncio
async def test_config_flow_success_add_edit_delete_and_finish(monkeypatch):
    flow = cf.LaresConfigFlow()
    _flow_result(monkeypatch, flow)
    monkeypatch.setattr(cf, "validate_input", AsyncMock(return_value={"id": "id"}))
    monkeypatch.setattr(cf, "LaresBase", Mock(return_value=FakeClient()))
    monkeypatch.setattr(flow, "async_set_unique_id", AsyncMock())
    monkeypatch.setattr(flow, "_abort_if_unique_id_configured", Mock())

    result = await flow.async_step_user({"host": "panel"})
    assert result["step_id"] == "scan_intervals"
    result = await flow.async_step_scan_intervals({"scan_interval_zones": 15})
    assert result["step_id"] == "first_panel"
    await flow.async_step_first_panel(_panel())
    assert len(flow._panels) == 1

    await flow.async_step_panels({"action": "add"})
    result = await flow.async_step_add_panel(_panel())
    assert result["errors"][CONF_ALARM_PANEL_NAME] == "name_exists"
    await flow.async_step_add_panel(_panel("Second"))

    await flow.async_step_panels({"action": "edit", "panel_to_edit": "Main"})
    result = await flow.async_step_edit_panel({"target": "Main"})
    assert result["step_id"] == "edit_panel"
    await flow.async_step_edit_panel(
        {CONF_ALARM_PANEL_NAME: "Main", CONF_ALARM_PANEL_PIN: "5678"}
    )
    assert flow._panels[0][CONF_ALARM_PANEL_PIN] == "5678"

    await flow.async_step_panels({"action": "delete", "panel_to_delete": "Second"})
    assert len(flow._panels) == 1
    result = await flow.async_step_panels({"action": "done"})
    assert result["type"] == "create_entry"
    assert result["options"][CONF_ALARM_PANELS] == flow._panels


@pytest.mark.asyncio
async def test_config_flow_edit_missing_panel_and_single_delete_are_safe(monkeypatch):
    flow = cf.LaresConfigFlow()
    _flow_result(monkeypatch, flow)
    flow._panels = [_panel()]
    result = await flow.async_step_edit_panel({"target": "missing"})
    assert result["step_id"] == "panels"
    await flow.async_step_panels({"action": "delete", "panel_to_delete": "Main"})
    assert len(flow._panels) == 1


@pytest.mark.asyncio
async def test_options_flow_add_edit_delete_and_finish(monkeypatch):
    monkeypatch.setattr(cf, "LaresBase", Mock(return_value=FakeClient()))
    entry = Mock(
        data={"host": "panel"},
        options={CONF_ALARM_PANELS: [_panel(), _panel("Other")]},
    )
    flow = cf.LaresOptionsFlowHandler(entry)
    _flow_result(monkeypatch, flow)

    assert (await flow.async_step_init())["step_id"] == "init"
    await flow.async_step_init({"scan_interval_zones": 25})
    await flow.async_step_panels({"action": "add"})
    result = await flow.async_step_add_panel(_panel())
    assert result["errors"][CONF_ALARM_PANEL_NAME] == "name_exists"
    await flow.async_step_add_panel(_panel("Third"))

    await flow.async_step_panels({"action": "edit", "panel_to_edit": "Main"})
    await flow.async_step_edit_panel({"target": "Main"})
    await flow.async_step_edit_panel(
        {CONF_ALARM_PANEL_NAME: "Main", CONF_SCENARIO_AWAY: "Night"}
    )
    assert flow._panels[0][CONF_SCENARIO_AWAY] == "Night"

    await flow.async_step_panels({"action": "delete", "panel_to_delete": "Third"})
    result = await flow.async_step_panels({"action": "done"})
    assert result["type"] == "create_entry"
    assert result["data"][CONF_ALARM_PANELS] == flow._panels
