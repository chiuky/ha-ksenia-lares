"""Tests for the Lares protocol client."""

from urllib.parse import parse_qs, urlsplit

from lxml import etree
import pytest

from custom_components.ksenia_lares.base import LaresBase


@pytest.mark.asyncio
async def test_temperature_values_are_numeric(monkeypatch):
    """Temperature entities receive values that HA can aggregate."""
    client = LaresBase(
        {"username": "user", "password": "pass", "host": "panel", "port": 443}
    )

    async def fake_get(_path):
        return etree.fromstring(
            b"<laresStatus><temperature><indoor>21.5C</indoor>"
            b"<outdoor>8C</outdoor></temperature></laresStatus>"
        )

    monkeypatch.setattr(client, "get", fake_get)
    values = await client.temperatures()

    assert values[0]["temperatureValue"] == 21.5
    assert values[1]["temperatureValue"] == 8.0


@pytest.mark.asyncio
async def test_command_query_escapes_pin(monkeypatch):
    """A PIN must not be able to change the command query string."""
    client = LaresBase(
        {"username": "user", "password": "pass", "host": "panel", "port": 443}
    )
    paths = []

    async def fake_get(path):
        paths.append(path)
        return etree.fromstring(b"<cmd>cmdSent</cmd>")

    monkeypatch.setattr(client, "get", fake_get)
    assert await client.send_command("setMacro", "12&evil=1", {"macroId": 2})
    assert "pin=12%26evil%3D1" in paths[0]
    query = parse_qs(urlsplit(paths[0]).query)
    assert query["_"][0].isdigit()
