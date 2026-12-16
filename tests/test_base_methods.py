"""Tests for Lares XML parsing, model selection, and command transport."""

from unittest.mock import AsyncMock, Mock

from lxml import etree
import pytest

from custom_components.ksenia_lares import base
from custom_components.ksenia_lares.base import LaresBase


def _client():
    return LaresBase(
        {"username": "user", "password": "pass", "host": "panel", "port": 443}
    )


@pytest.mark.asyncio
async def test_info_device_info_and_close(monkeypatch):
    client = _client()
    xml = etree.fromstring(
        b"<generalInfo><productName>Lares 48IP</productName><info1>x</info1>"
        b"<productHighRevision>1</productHighRevision><productLowRevision>2</productLowRevision>"
        b"<productBuildRevision>3</productBuildRevision></generalInfo>"
    )
    monkeypatch.setattr(client, "get", AsyncMock(return_value=xml))
    monkeypatch.setattr(base, "get_mac_address", Mock(return_value="AA:BB:CC:DD:EE:FF"))
    info = await client.info()
    assert info["id"] == "AA:BB:CC:DD:EE:FF"
    device = await client.device_info()
    assert device["model"] == "Lares 48IP"
    assert device["connections"]

    monkeypatch.setattr(base, "get_mac_address", Mock(return_value=None))
    assert (await client.info())["id"] == "panel:443"
    assert "connections" not in await client.device_info()

    session = Mock(closed=False, close=AsyncMock())
    client._session = session
    await client.async_close()
    session.close.assert_awaited_once()
    assert client._session is None
    await client.async_close()


@pytest.mark.asyncio
async def test_info_and_device_info_handle_missing_response_or_xml(monkeypatch):
    client = _client()
    monkeypatch.setattr(client, "get", AsyncMock(return_value=None))
    assert await client.info() is None
    assert await client.device_info() is None

    malformed = etree.fromstring(b"<generalInfo/>")
    monkeypatch.setattr(client, "get", AsyncMock(return_value=malformed))
    assert await client.info() is None


@pytest.mark.asyncio
async def test_descriptions_are_cached_and_parsed(monkeypatch):
    client = _client()
    client._model = "48IP"
    xml = etree.fromstring(b"<zonesDescription><zone>Front</zone></zonesDescription>")
    client.get = AsyncMock(return_value=xml)
    client.get_model = AsyncMock(return_value="48IP")
    assert await client.get_descriptions("zones.xml", ".//zone") == ["Front"]
    assert await client.zone_descriptions() == ["Front"]
    assert await client.zone_descriptions() == ["Front"]
    assert client.get.await_count == 2
    client.get = AsyncMock(return_value=None)
    assert await client.get_descriptions("missing.xml", ".//zone") is None

    class InvalidXml:
        def xpath(self, _path):
            raise TypeError("invalid xml")

    client.get = AsyncMock(return_value=InvalidXml())
    assert await client.get_descriptions("bad.xml", ".//zone") is None


@pytest.mark.asyncio
async def test_all_description_lists_are_cached(monkeypatch):
    client = _client()
    client.get_model = AsyncMock(return_value="16IP")
    client.get = AsyncMock(
        side_effect=[
            etree.fromstring(
                b"<outputsDescription><output>Relay</output></outputsDescription>"
            ),
            etree.fromstring(
                b"<partitionsDescription><partition>House</partition></partitionsDescription>"
            ),
            etree.fromstring(
                b"<scenariosDescription><scenario>Arm</scenario></scenariosDescription>"
            ),
        ]
    )
    assert await client.output_descriptions() == ["Relay"]
    assert await client.output_descriptions() == ["Relay"]
    assert await client.partition_descriptions() == ["House"]
    assert await client.partition_descriptions() == ["House"]
    assert await client.scenario_descriptions() == ["Arm"]
    assert await client.scenario_descriptions() == ["Arm"]
    assert client.get.await_count == 3


@pytest.mark.asyncio
async def test_status_xml_parsers_and_invalid_responses(monkeypatch):
    client = _client()
    client.get_model = AsyncMock(return_value="48IP")
    client.get = AsyncMock(
        side_effect=[
            etree.fromstring(
                b"<zonesStatus><zone><status>ALARM</status><bypass>BYPASS</bypass></zone></zonesStatus>"
            ),
            etree.fromstring(
                b"<outputsStatus><output><status>ON</status><type>relay</type><value>255</value><noPIN>TRUE</noPIN></output></outputsStatus>"
            ),
            etree.fromstring(
                b"<partitionsStatus><partition>ARMED</partition></partitionsStatus>"
            ),
        ]
    )
    assert (await client.zones())[0]["bypass"] == "BYPASS"
    assert (await client.outputs())[0]["noPIN"] == "TRUE"
    assert (await client.partitions())[0]["status"] == "ARMED"

    client.get = AsyncMock(return_value=None)
    assert await client.zones() is None
    assert await client.outputs() is None
    assert await client.partitions() is None

    client.get_model.return_value = None
    assert await client.zones() is None
    assert await client.outputs() is None
    assert await client.partitions() is None


@pytest.mark.asyncio
async def test_temperature_and_scenario_parsers(monkeypatch):
    client = _client()
    response = etree.fromstring(
        b"<laresStatus><temperature><indoor>21.5C</indoor><outdoor>8C</outdoor>"
        b"</temperature></laresStatus>"
    )
    client.get = AsyncMock(return_value=response)
    values = await client.temperatures()
    assert values[0]["temperatureValue"] == 21.5

    scenarios = etree.fromstring(
        b"<scenariosOptions><scenario><abil>TRUE</abil><nopin>FALSE</nopin></scenario>"
        b"<scenario><abil>FALSE</abil><nopin>TRUE</nopin></scenario></scenariosOptions>"
    )
    client.get = AsyncMock(return_value=scenarios)
    assert await client.scenarios() == [
        {"id": 0, "enabled": True, "noPin": False},
        {"id": 1, "enabled": False, "noPin": True},
    ]
    client.get = AsyncMock(return_value=None)
    assert await client.temperatures() is None
    assert await client.scenarios() is None

    malformed = etree.fromstring(b"<scenariosOptions><scenario/></scenariosOptions>")
    client.get = AsyncMock(return_value=malformed)
    assert await client.scenarios() is None
    client.get = AsyncMock(return_value=etree.fromstring(b"<laresStatus/>"))
    assert await client.temperatures() is None


@pytest.mark.asyncio
async def test_status_parsers_return_none_for_malformed_elements():
    client = _client()
    client.get_model = AsyncMock(return_value="16IP")
    client.get = AsyncMock(
        return_value=etree.fromstring(b"<zonesStatus><zone/></zonesStatus>")
    )
    assert await client.zones() is None
    client.get = AsyncMock(
        return_value=etree.fromstring(b"<outputsStatus><output/></outputsStatus>")
    )
    assert await client.outputs() is None
    client.get = AsyncMock(
        return_value=etree.fromstring(
            b"<partitionsStatus><partition/></partitionsStatus>"
        )
    )
    assert await client.partitions() == [{"status": None}]


@pytest.mark.asyncio
async def test_model_selection_descriptions_and_command_parameters(monkeypatch):
    client = _client()
    client.info = AsyncMock(return_value={"name": "Panel 128IP"})
    assert await client.get_model() == "128IP"
    client._model = None
    client.info = AsyncMock(return_value={"name": "Panel 48IP"})
    assert await client.get_model() == "48IP"
    client._model = None
    client.info = AsyncMock(return_value={"name": "Panel"})
    assert await client.get_model() == "16IP"
    client._model = None
    client.info = AsyncMock(return_value=None)
    assert await client.get_model() is None

    sent = []

    async def send(command, pin, params):
        sent.append((command, pin, params))
        return True

    client.send_command = send
    await client.activate_scenario(2, "1234")
    await client.activate_scenario(0, "1234")
    await client.bypass_zone(0, "1234", True)
    await client.bypass_zone(0, "1234", False)
    await client.switch_output(1, "1234", True)
    await client.switch_output(1, "1234", False)
    assert sent[0] == ("setMacro", "1234", {"macroId": 3})
    assert sent[1] == ("setMacro", "1234", {"macroId": 1})
    assert sent[2][2] == {"zoneId": 1, "zoneValue": 1}
    assert sent[3][2] == {"zoneId": 1, "zoneValue": 0}
    assert sent[4][2] == {"outputId": 1, "outputValue": 255}
    assert sent[5][2] == {"outputId": 1, "outputValue": 0}


@pytest.mark.asyncio
async def test_send_command_handles_success_bad_payload_and_transport_errors():
    client = _client()
    client.get = AsyncMock(return_value=etree.fromstring(b"<cmd>cmdSent</cmd>"))
    assert await client.send_command("setMacro", "12", {"macroId": 1})
    client.get = AsyncMock(return_value=None)
    assert not await client.send_command("setMacro", "12", {})
    client.get = AsyncMock(return_value=etree.fromstring(b"<cmd>bad</cmd>"))
    assert not await client.send_command("setMacro", "12", {})
    client.get = AsyncMock(side_effect=TimeoutError("late"))
    assert not await client.send_command("setMacro", "12", {})
    client.get = AsyncMock(side_effect=OSError("socket"))
    assert not await client.send_command("setMacro", "12", {})
    client.get = AsyncMock(return_value=etree.fromstring(b"<response/>"))
    assert not await client.send_command("setMacro", "12", {})
    client.get = AsyncMock(
        return_value=Mock(xpath=Mock(side_effect=AttributeError("bad")))
    )
    assert not await client.send_command("setMacro", "12", {})


class FakeResponse:
    """Async context-manager response."""

    def __init__(self, status=200, body=b"<ok/>"):
        self.status = status
        self.body = body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def read(self):
        return self.body


class FakeSession:
    """Mock aiohttp client session."""

    closed = False

    def __init__(self, response):
        self.response = response
        if isinstance(response, BaseException):
            self.get = Mock(side_effect=response)
        else:
            self.get = Mock(return_value=response)


@pytest.mark.asyncio
async def test_get_parses_xml_and_handles_http_empty_and_invalid_xml(monkeypatch):
    client = _client()
    session = FakeSession(FakeResponse())
    monkeypatch.setattr(base.aiohttp, "ClientSession", Mock(return_value=session))
    result = await client.get("info.xml")
    assert result.tag == "ok"
    assert session.get.call_args.kwargs["url"] == "https://panel:443/xml/info.xml"

    for response in (
        FakeResponse(status=503),
        FakeResponse(body=b""),
        FakeResponse(body=b"<broken>"),
    ):
        client._session = FakeSession(response)
        assert await client.get("info.xml") is None


@pytest.mark.asyncio
async def test_get_reopens_closed_session_and_catches_client_errors(monkeypatch):
    client = _client()
    closed = SimpleClosedSession()
    client._session = closed
    new_session = FakeSession(FakeResponse())
    factory = Mock(return_value=new_session)
    monkeypatch.setattr(base.aiohttp, "ClientSession", factory)
    assert (await client.get("info.xml")).tag == "ok"
    factory.assert_called_once()

    for error in (
        base.aiohttp.ClientError("client"),
        OSError("socket"),
        ValueError("bad value"),
        RuntimeError("runtime"),
    ):
        client._session = FakeSession(error)
        assert await client.get("info.xml") is None

    class BadSession:
        closed = False

        def get(self, **_kwargs):
            raise base.aiohttp.ClientError("failed before response")

    client._session = BadSession()
    assert await client.get("info.xml") is None


class SimpleClosedSession:
    """A session that was already closed."""

    closed = True
