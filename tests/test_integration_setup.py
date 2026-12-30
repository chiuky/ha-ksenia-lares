"""Tests for config-entry setup, unload, migration, and update listeners."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from homeassistant.exceptions import ConfigEntryNotReady
import pytest

import custom_components.ksenia_lares as integration
from custom_components.ksenia_lares.const import (
    CONF_ALARM_PANEL_NAME,
    CONF_ALARM_PANEL_PIN,
    CONF_ALARM_PANELS,
    CONF_PIN,
    CONF_SCENARIO_AWAY,
    CONF_SCENARIO_DISARM,
    CONF_TOGGLE_ARM_SCENARIO,
    CONF_TOGGLE_DISARM_SCENARIO,
    DATA_COORDINATOR,
    DATA_UPDATE_LISTENER,
    DOMAIN,
)


class SetupClient:
    """Fake device connection for config-entry lifecycle tests."""

    def __init__(self, device_info=None):
        self.device_info = AsyncMock(return_value=device_info)
        self.async_close = AsyncMock()


def _entry(version=5, data=None, options=None):
    return SimpleNamespace(
        entry_id="entry",
        version=version,
        data={"host": "panel", "scan_interval": 10, **(data or {})},
        options=options or {},
        add_update_listener=Mock(return_value=Mock(name="unsubscribe")),
    )


@pytest.mark.asyncio
async def test_setup_entry_creates_coordinator_and_cleans_legacy_entities(
    hass, monkeypatch
):
    fake_hass = SimpleNamespace(
        data={},
        config_entries=SimpleNamespace(async_forward_entry_setups=AsyncMock()),
    )
    device = {"identifiers": {(DOMAIN, "panel")}, "name": "Panel"}
    client = SetupClient(device)
    coordinator = SimpleNamespace(client=client)
    monkeypatch.setattr(integration, "LaresBase", Mock(return_value=client))
    monkeypatch.setattr(
        integration, "LaresDataUpdateCoordinator", Mock(return_value=coordinator)
    )
    registry = SimpleNamespace(
        entities={
            "script.legacy": SimpleNamespace(
                entity_id="script.legacy",
                domain="script",
                unique_id="ksenia_lares_toggle_old",
            ),
            "button.legacy": SimpleNamespace(
                entity_id="button.legacy",
                domain="button",
                unique_id="lares_toggle_panel",
            ),
            "sensor.keep": SimpleNamespace(
                entity_id="sensor.keep", domain="sensor", unique_id="keep"
            ),
        },
        deleted_entities={
            ("script", "platform", "ksenia_lares_toggle_old"): object(),
            ("script", "platform", "other"): object(),
        },
        async_remove=Mock(),
        async_schedule_save=Mock(),
    )
    monkeypatch.setattr(integration.er, "async_get", Mock(return_value=registry))
    entry = _entry()

    assert await integration.async_setup_entry(fake_hass, entry)
    coordinator_args = integration.LaresDataUpdateCoordinator.call_args.args
    assert coordinator_args[2:] == (10, 10, 10, 180, 5)
    assert fake_hass.data[DOMAIN]["entry"][DATA_COORDINATOR] is coordinator
    registry.async_remove.assert_any_call("script.legacy")
    registry.async_remove.assert_any_call("button.legacy")
    assert list(registry.deleted_entities) == [("script", "platform", "other")]
    registry.async_schedule_save.assert_called_once()


@pytest.mark.asyncio
async def test_setup_entry_wraps_invalid_or_unreachable_configuration(
    hass, monkeypatch
):
    fake_hass = SimpleNamespace(data={})
    monkeypatch.setattr(integration, "LaresBase", Mock(side_effect=KeyError("host")))
    with pytest.raises(ConfigEntryNotReady, match="Invalid configuration"):
        await integration.async_setup_entry(fake_hass, _entry())

    client = SetupClient()
    monkeypatch.setattr(integration, "LaresBase", Mock(return_value=client))
    with pytest.raises(ConfigEntryNotReady, match="Unable to connect"):
        await integration.async_setup_entry(fake_hass, _entry())

    client.device_info.side_effect = TimeoutError("offline")
    with pytest.raises(ConfigEntryNotReady, match="Network error"):
        await integration.async_setup_entry(fake_hass, _entry())


@pytest.mark.asyncio
async def test_unload_closes_client_and_listener_only_after_all_platforms_unload(
    hass,
):
    fake_hass = SimpleNamespace(
        data={},
        config_entries=SimpleNamespace(
            async_forward_entry_unload=AsyncMock(return_value=True)
        ),
    )
    client = SetupClient()
    listener = Mock()
    coordinator = SimpleNamespace(client=client)
    fake_hass.data[DOMAIN] = {
        "entry": {DATA_COORDINATOR: coordinator, DATA_UPDATE_LISTENER: listener}
    }
    assert await integration.async_unload_entry(fake_hass, _entry())
    assert fake_hass.config_entries.async_forward_entry_unload.await_count == len(
        integration.PLATFORMS
    )
    client.async_close.assert_awaited_once()
    listener.assert_called_once()
    assert "entry" not in fake_hass.data[DOMAIN]

    fake_hass.data[DOMAIN]["entry"] = {
        DATA_COORDINATOR: coordinator,
        DATA_UPDATE_LISTENER: listener,
    }
    fake_hass.config_entries.async_forward_entry_unload = AsyncMock(
        side_effect=[True, False, True, True, True, True]
    )
    assert not await integration.async_unload_entry(fake_hass, _entry())
    assert "entry" in fake_hass.data[DOMAIN]


@pytest.mark.asyncio
async def test_migration_adds_legacy_defaults_and_toggle_scenarios(hass):
    fake_hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_update_entry=Mock())
    )
    entry = _entry(
        version=1,
        options={
            CONF_ALARM_PANEL_PIN: "1111",
            CONF_PIN: "2222",
            CONF_SCENARIO_AWAY: "Arm",
            CONF_SCENARIO_DISARM: "Off",
        },
    )
    assert await integration.async_migrate_entry(fake_hass, entry)
    updated = fake_hass.config_entries.async_update_entry.call_args.kwargs
    panel = updated["options"][CONF_ALARM_PANELS][0]
    assert panel[CONF_ALARM_PANEL_NAME] == "Default"
    assert panel[CONF_ALARM_PANEL_PIN] == "1111"
    assert panel[CONF_TOGGLE_ARM_SCENARIO] == "Arm"
    assert panel[CONF_TOGGLE_DISARM_SCENARIO] == "Off"
    assert updated["data"]["port"] == 80
    assert updated["version"] == 5


@pytest.mark.asyncio
async def test_migration_preserves_existing_panels_and_updates_options(hass):
    fake_hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_update_entry=Mock())
    )
    panels = [{CONF_ALARM_PANEL_NAME: "Main", CONF_SCENARIO_AWAY: "Away"}]
    entry = _entry(version=4, options={CONF_ALARM_PANELS: panels})
    assert await integration.async_migrate_entry(fake_hass, entry)
    updated = fake_hass.config_entries.async_update_entry.call_args.kwargs
    assert updated["options"][CONF_ALARM_PANELS][0][CONF_TOGGLE_ARM_SCENARIO] == "Away"


@pytest.mark.asyncio
async def test_options_listener_reloads_entry(hass):
    fake_hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_reload=AsyncMock())
    )
    await integration.options_update_listener(fake_hass, _entry())
    fake_hass.config_entries.async_reload.assert_awaited_once_with("entry")
