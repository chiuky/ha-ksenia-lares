"""Tests for polling resilience."""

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

    async def temperatures(self):
        return [{"description": "indoor", "temperatureValue": 20.0}]

    async def outputs(self):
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
