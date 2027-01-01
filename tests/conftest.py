"""Shared fixtures for the integration tests."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import frame
import pytest_asyncio


@pytest_asyncio.fixture
async def hass(tmp_path) -> HomeAssistant:
    """Return a minimal Home Assistant instance for coordinator tests."""
    instance = HomeAssistant(str(tmp_path))
    frame.async_setup(instance)
    return instance
