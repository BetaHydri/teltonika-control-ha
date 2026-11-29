"""The number of devices on each access point of the router."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant

from custom_components.teltonika_control.models import derive_associated

from .conftest import entity_id, mock_router
from .payloads import WIRELESS_CONFIG, WIRELESS_DEVICES, WIRELESS_STATUS
from .test_integration import setup_entry

PHONE = "aa:bb:cc:dd:ee:01"
# Has a DHCP lease named "laptop" in the sample answer.
LAPTOP = "aa:bb:cc:00:00:01"


def two_access_points() -> list[dict[str, Any]]:
    """The phone on the 2.4 GHz access point, the laptop on the 5 GHz one."""
    return [
        {
            "id": "default_radio0",
            "mode": "ap",
            "assoclist": {
                "AA:BB:CC:DD:EE:01": {"device": "radio0", "signal": -61, "inactive": 470}
            },
        },
        {
            "id": "default_radio1",
            "mode": "ap",
            "assoclist": {"AA:BB:CC:00:00:01": {"device": "radio1", "signal": -50}},
        },
    ]


def test_a_device_knows_its_access_point() -> None:
    found = derive_associated(WIRELESS_CONFIG, two_access_points(), WIRELESS_DEVICES)

    assert found[PHONE].config_id == "default_radio0"
    assert found[LAPTOP].config_id == "default_radio1"


async def test_each_access_point_counts_its_own_devices(
    hass: HomeAssistant, aioclient_mock: Any, monkeypatch: pytest.MonkeyPatch, entry: Any
) -> None:
    mock_router(aioclient_mock)
    await setup_entry(hass, entry)
    coordinator = entry.runtime_data

    async def status() -> list[dict[str, Any]]:
        return two_access_points()

    monkeypatch.setattr(coordinator.client, "async_wireless_status", status)
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    first = hass.states.get(entity_id(hass, "sensor", "ap_clients_default_radio0"))
    second = hass.states.get(entity_id(hass, "sensor", "ap_clients_default_radio1"))
    assert first.state == "1"
    assert second.state == "1"
    assert first.attributes["clients"] == [
        {
            "mac": PHONE,
            "hostname": None,
            "ip": None,
            "signal": -61,
            "inactive_seconds": 0.47,
        }
    ]
    # The name and the address come from the DHCP lease.
    assert second.attributes["clients"][0]["hostname"] == "laptop"
    assert second.attributes["clients"][0]["ip"] == "192.168.1.10"


async def test_an_access_point_without_devices_counts_zero(
    hass: HomeAssistant, aioclient_mock: Any, entry: Any
) -> None:
    mock_router(aioclient_mock)
    await setup_entry(hass, entry)

    # The sample answer has one phone on radio0, nobody on radio1.
    assert hass.states.get(entity_id(hass, "sensor", "ap_clients_default_radio0")).state == "1"
    empty = hass.states.get(entity_id(hass, "sensor", "ap_clients_default_radio1"))
    assert empty.state == "0"
    assert empty.attributes["clients"] == []


async def test_the_count_is_unknown_when_the_router_lists_no_wifi(
    hass: HomeAssistant, aioclient_mock: Any, monkeypatch: pytest.MonkeyPatch, entry: Any
) -> None:
    mock_router(aioclient_mock)
    await setup_entry(hass, entry)
    coordinator = entry.runtime_data

    async def nothing() -> list[dict[str, Any]]:
        return []

    monkeypatch.setattr(coordinator.client, "async_wireless_status", nothing)
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(entity_id(hass, "sensor", "ap_clients_default_radio0"))
    assert state.state == "unknown"
    assert "clients" not in state.attributes


def test_the_sample_answer_has_one_device() -> None:
    found = derive_associated(WIRELESS_CONFIG, WIRELESS_STATUS, WIRELESS_DEVICES)

    assert [device.config_id for device in found.values()] == ["default_radio0"]
