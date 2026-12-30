"""Tests for polling resilience."""

from unittest.mock import AsyncMock

from homeassistant.helpers.update_coordinator import UpdateFailed
import pytest

from custom_components.ksenia_lares.const import (
    DATA_PARTITIONS,
    DATA_ZONES,
)
from custom_components.ksenia_lares.coordinator import LaresDataUpdateCoordinator


class FakeClient:
    """Minimal client for coordinator tests."""

    def __init__(self):
        self.fail_zones = False

    async def zones(self):
        return (
            None if self.fail_zones else [{"status": "NORMAL", "bypass": "UN_BYPASS"}]
        )

    async def partitions(self):
        return [{"status": "DISARMED"}]

    async def status(self):
        return {
            "temperatures": [{"description": "indoor", "temperatureValue": 20.0}],
            "sims": [{"id": 1, "credit": 0}],
        }

    async def outputs(self):
        return []

    async def faults(self):
        return {"central": {"status": "ok"}}

    async def logs(self):
        return []


@pytest.mark.asyncio
async def test_poll_failure_keeps_last_valid_data(hass):
    """A transient zone failure must not replace good data with None."""
    client = FakeClient()
    coordinator = LaresDataUpdateCoordinator(hass, client, 10, 1, 1, 1, 1)

    first = await coordinator._async_update_data()
    coordinator.data = first
    client.fail_zones = True
    coordinator._last_zones_update = 0

    second = await coordinator._async_update_data()

    assert second[DATA_ZONES] == first[DATA_ZONES]
    assert second[DATA_PARTITIONS] == first[DATA_PARTITIONS]


@pytest.mark.asyncio
async def test_poll_skips_resources_until_their_intervals_expire(hass, monkeypatch):
    import time

    client = FakeClient()
    coordinator = LaresDataUpdateCoordinator(hass, client, 10, 100, 100, 100, 100)
    coordinator.data = {
        DATA_ZONES: [{"status": "NORMAL"}],
        DATA_PARTITIONS: [{"status": "DISARMED"}],
    }
    now = time.monotonic()
    coordinator._last_zones_update = now
    coordinator._last_partitions_update = now
    coordinator._last_temperatures_update = now
    coordinator._last_outputs_update = now
    client.zones = AsyncMock()
    client.partitions = AsyncMock()
    client.status = AsyncMock()
    client.outputs = AsyncMock()
    client.logs = AsyncMock(return_value=[])
    assert await coordinator._async_update_data() == {
        **coordinator.data,
        "TEMPERATURES": None,
        "SIMS": None,
        "FAULTS": {"central": {"status": "ok"}},
        "OUTPUTS": None,
    }
    client.zones.assert_not_awaited()
    client.partitions.assert_not_awaited()
    client.logs.assert_not_awaited()


@pytest.mark.asyncio
async def test_refresh_logs_is_on_demand(hass):
    client = FakeClient()
    client.logs = AsyncMock(return_value=[{"id": 1, "event": "Inserimento"}])
    coordinator = LaresDataUpdateCoordinator(hass, client, 10, 1, 1, 1, 1)
    coordinator.data = {DATA_ZONES: [], DATA_PARTITIONS: []}

    assert await coordinator.async_refresh_logs() == [{"id": 1, "event": "Inserimento"}]

    assert coordinator.data["LOGS"] == [{"id": 1, "event": "Inserimento"}]
    client.logs.assert_awaited_once()


@pytest.mark.asyncio
async def test_poll_raises_update_failed_for_empty_data_and_client_errors(hass):
    client = FakeClient()
    coordinator = LaresDataUpdateCoordinator(hass, client, 10, 1, 1, 1, 1)
    client.zones = AsyncMock(return_value=None)
    client.partitions = AsyncMock(return_value=None)
    client.status = AsyncMock(return_value=None)
    client.outputs = AsyncMock(return_value=None)
    with pytest.raises(UpdateFailed, match="Failed to fetch data"):
        await coordinator._async_update_data()

    for error, expected in (
        (TimeoutError("late"), "Timeout communicating"),
        (OSError("socket"), "Network error"),
        (KeyError("status"), "Invalid data received"),
        (RuntimeError("unexpected"), "Error communicating"),
    ):
        client.zones = AsyncMock(side_effect=error)
        with pytest.raises(UpdateFailed, match=expected):
            await coordinator._async_update_data()
