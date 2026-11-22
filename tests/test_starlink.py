"""Tests for a Starlink dish at the WAN port and the uplink order."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.teltonika_control.const import (
    DOMAIN,
    UPLINK_ETHERNET,
    UPLINK_MOBILE,
    UPLINK_WIFI,
)
from custom_components.teltonika_control.models import (
    derive_starlink,
    derive_uplink_order,
    has_wired_failover,
    plan_uplink_order,
)
from custom_components.teltonika_control.select import order_options

from .conftest import entity_id, find_device, mock_router
from .payloads import BASE, SERIAL, STARLINK_STATUS, payloads
from .test_integration import requests, setup_entry

# ---------------------------------------------------------------- models


def test_starlink_without_alerts_and_missing_values() -> None:
    status = derive_starlink(STARLINK_STATUS)
    assert status is not None
    assert status.downlink == pytest.approx(23102.227)
    assert status.ping_latency == pytest.approx(27.910736)
    assert status.ping_drop_rate is None
    assert status.currently_obstructed is None
    assert status.alerts == ()
    assert status.heating is False
    assert status.hardware_version == "rev4_prod1"


def test_starlink_alert_flags_as_documented() -> None:
    status = derive_starlink(
        {
            **STARLINK_STATUS,
            "currently_obstructed": False,
            "pop_ping_drop_rate": 0.25,
            "alerts": {"isHeating": True, "motorsStuck": False, "thermalThrottle": True},
        }
    )
    assert status is not None
    assert status.alerts == ("isHeating", "thermalThrottle")
    assert status.heating is True
    assert status.currently_obstructed is False
    assert status.ping_drop_rate == 0.25


@pytest.mark.parametrize("raw", [None, {}, [], "x"])
def test_no_starlink(raw: Any) -> None:
    assert derive_starlink(raw) is None


def test_has_wired_failover() -> None:
    data = payloads()
    # The sample router has a wired "lan" row, but it is not enabled.
    assert has_wired_failover(data["failover_config"]) is False
    assert has_wired_failover(payloads(starlink=True)["failover_config"]) is True


def _order(**changes: Any):
    data = payloads(starlink=True)
    data.update(changes)
    return derive_uplink_order(
        data["failover_config"],
        data["config"],
        {"wifi4"},
        data["failover_mode"],
        data["failover_members"],
        data["failover_policies"],
    )


def test_uplink_order_from_metrics() -> None:
    order = _order()
    assert order is not None
    assert order.kinds == (UPLINK_ETHERNET, UPLINK_MOBILE, UPLINK_WIFI)
    assert order.mode == "mwan"
    assert order.has_wired
    # Only the members of the "mwan" policy count, not the "balance" ones.
    assert order.members == {
        "starlink_v4": ("wan_member_mwan", 3),
        "mob1s1a1": ("mob1s1a1_member_mwan", 4),
        "wifi4": ("wan2_member_mwan", 10),
    }
    # The disabled wired "lan" row takes no part.
    assert [i.interface_id for i in order.interfaces] == ["wan", "mob1s1a1", "wan2"]


def test_plan_writes_interface_and_member_metrics() -> None:
    order = _order()
    interfaces, members = plan_uplink_order(
        order, [UPLINK_ETHERNET, UPLINK_WIFI, UPLINK_MOBILE]
    )
    assert interfaces == {"wan": "1", "wan2": "2", "mob1s1a1": "3"}
    assert members == {
        "wan_member_mwan": "1",
        "wan2_member_mwan": "2",
        "mob1s1a1_member_mwan": "3",
    }


def test_plan_keeps_metrics_that_fit() -> None:
    order = _order()
    first = plan_uplink_order(order, [UPLINK_ETHERNET, UPLINK_WIFI, UPLINK_MOBILE])
    # Apply the plan, then ask for the same order again: nothing to write.
    config = [
        {"id": row["id"], "metric": first[0].get(row["id"], row["metric"])}
        for row in payloads(starlink=True)["config"]
    ]
    members = [
        {**row, "metric": first[1].get(row["id"], row["metric"])}
        for row in payloads(starlink=True)["failover_members"]
    ]
    again = _order(config=config, failover_members=members)
    assert again.kinds == (UPLINK_ETHERNET, UPLINK_WIFI, UPLINK_MOBILE)
    assert plan_uplink_order(again, list(again.kinds)) == ({}, {})


def test_plan_rejects_unknown_or_missing_kinds() -> None:
    order = _order()
    with pytest.raises(ValueError):
        plan_uplink_order(order, [UPLINK_ETHERNET, UPLINK_WIFI])
    with pytest.raises(ValueError):
        plan_uplink_order(order, [UPLINK_ETHERNET, UPLINK_WIFI, UPLINK_WIFI])


def test_disabled_sim_slot_keeps_its_place_behind_mobile() -> None:
    data = payloads(starlink=True)
    data["failover_config"].append(
        {"id": "mob1s2a1", "name": "mob1s2a1", "enabled": "0", "network_type": "mobile"}
    )
    data["config"].append({"id": "mob1s2a1", "metric": "5"})
    data["failover_members"].append(
        {"id": "mob1s2a1_member_mwan", "interface": "mob1s2a1", "metric": "5"}
    )
    data["failover_policies"][0]["use_member"].append("mob1s2a1_member_mwan")
    order = derive_uplink_order(
        data["failover_config"],
        data["config"],
        {"wifi4"},
        data["failover_mode"],
        data["failover_members"],
        data["failover_policies"],
    )
    interfaces, members = plan_uplink_order(
        order, [UPLINK_MOBILE, UPLINK_ETHERNET, UPLINK_WIFI]
    )
    # Starlink already has metric 3 and is not written again.
    assert interfaces == {"mob1s1a1": "1", "mob1s2a1": "2", "wan2": "4"}
    assert members["mob1s2a1_member_mwan"] == "2"


def test_order_options() -> None:
    kinds = (UPLINK_ETHERNET, UPLINK_MOBILE, UPLINK_WIFI)
    options = order_options(kinds, starlink=True)
    assert len(options) == 6
    assert "starlink_wifi_mobile" in options
    assert "ethernet_wifi_mobile" in order_options(kinds, starlink=False)


# ---------------------------------------------------------------- integration


async def test_starlink_entities(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock, starlink=True)
    await setup_entry(hass, entry)

    def state(platform: str, key: str) -> str:
        return hass.states.get(entity_id(hass, platform, key)).state

    assert state("sensor", "uplink") == "ethernet"
    assert float(state("sensor", "starlink_downlink")) == pytest.approx(0.02, abs=0.01)
    assert float(state("sensor", "starlink_ping_latency")) == pytest.approx(27.9, abs=0.1)
    assert float(state("sensor", "starlink_obstructed_share")) == pytest.approx(0.13)
    assert state("sensor", "starlink_alerts") == "0"
    assert state("binary_sensor", "starlink_online") == STATE_ON
    assert state("binary_sensor", "starlink_in_use") == STATE_ON
    assert state("binary_sensor", "starlink_alert") == STATE_OFF
    assert state("select", "uplink_order") == "starlink_mobile_wifi"
    # The order select replaces the Wi-Fi/mobile priority select.
    assert state("select", "priority") == STATE_UNAVAILABLE

    device = find_device(hass, (DOMAIN, f"{SERIAL}_starlink"))
    assert device.model == "rev4_prod1"
    assert device.sw_version == "2026.11.12.mr00000"


async def test_no_starlink_entities_without_wired_uplink(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock)
    await setup_entry(hass, entry)
    assert not requests(aioclient_mock, "GET", "/starlink/status")
    assert not requests(aioclient_mock, "GET", "/failover/members/config")
    states = [s.entity_id for s in hass.states.async_all() if "starlink" in s.entity_id]
    assert states == []
    assert hass.states.get(entity_id(hass, "select", "priority")).state != STATE_UNAVAILABLE


async def test_order_select_writes_interfaces_and_members(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock, starlink=True)
    await setup_entry(hass, entry)

    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": entity_id(hass, "select", "uplink_order"),
            "option": "starlink_wifi_mobile",
        },
        blocking=True,
    )

    def written(path: str) -> list[Any]:
        return [call[2] for call in requests(aioclient_mock, "PUT", path)]

    assert written("/interfaces/config/wan") == [{"data": {"metric": "1"}}]
    assert written("/interfaces/config/wan2") == [{"data": {"metric": "2"}}]
    assert written("/interfaces/config/mob1s1a1") == [{"data": {"metric": "3"}}]
    assert written("/failover/members/config/wan_member_mwan") == [{"data": {"metric": "1"}}]
    assert written("/failover/members/config/wan2_member_mwan") == [{"data": {"metric": "2"}}]
    assert written("/failover/members/config/mob1s1a1_member_mwan") == [
        {"data": {"metric": "3"}}
    ]
    # The Wi-Fi client reconnects so that its route gets the new metric.
    assert requests(aioclient_mock, "POST", "/wireless/actions/reconnect")[0][2] == {
        "data": {"sta_id": "6"}
    }


async def test_service_rolls_back_without_internet(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock, starlink=True, internet=False)
    await setup_entry(hass, entry)

    result = await hass.services.async_call(
        DOMAIN,
        "set_uplink_order",
        {
            "entity_id": entity_id(hass, "select", "uplink_order"),
            "order": "mobile, starlink, wifi",
        },
        blocking=True,
        return_response=True,
    )
    assert result == {"success": False}
    # New metrics first, then the old ones again.
    assert [c[2]["data"]["metric"] for c in requests(aioclient_mock, "PUT", "/interfaces/config/wan")] == ["2", "3"]
    assert [
        c[2]["data"]["metric"]
        for c in requests(aioclient_mock, "PUT", "/failover/members/config/mob1s1a1_member_mwan")
    ] == ["1", "4"]


async def test_service_without_verify(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock, starlink=True, internet=False)
    await setup_entry(hass, entry)
    result = await hass.services.async_call(
        DOMAIN,
        "set_uplink_order",
        {
            "entity_id": entity_id(hass, "select", "uplink_order"),
            "order": ["starlink", "wifi", "mobile"],
            "verify": False,
        },
        blocking=True,
        return_response=True,
    )
    assert result == {"success": True}
    assert len(requests(aioclient_mock, "PUT", "/interfaces/config/wan")) == 1


async def test_service_rejects_a_bad_order(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock, starlink=True)
    await setup_entry(hass, entry)
    target = {"entity_id": entity_id(hass, "select", "uplink_order")}
    with pytest.raises(Exception, match="once"):  # noqa: B017 - vol.Invalid
        await hass.services.async_call(
            DOMAIN, "set_uplink_order", {**target, "order": "wifi, wifi"}, blocking=True
        )
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN, "set_uplink_order", {**target, "order": "starlink, wifi"}, blocking=True
        )
    assert not requests(aioclient_mock, "PUT", "/interfaces/config/wan")


async def test_balance_mode_blocks_the_order(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    # Registered first, so it wins over the "mwan" answer of mock_router.
    aioclient_mock.get(
        f"{BASE}/failover/mode/config",
        json={"success": True, "data": [{"id": "general", "mode": "balance"}]},
    )
    mock_router(aioclient_mock, starlink=True)
    await setup_entry(hass, entry)
    order = entity_id(hass, "select", "uplink_order")
    assert hass.states.get(order).state == STATE_UNAVAILABLE
    with pytest.raises(HomeAssistantError, match="balance"):
        await hass.services.async_call(
            DOMAIN,
            "set_uplink_order",
            {"entity_id": order, "order": "starlink, wifi, mobile"},
            blocking=True,
        )


async def test_starlink_buttons(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock, starlink=True)
    await setup_entry(hass, entry)
    for action in ("stow", "unstow", "reboot"):
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": entity_id(hass, "button", f"starlink_{action}")},
            blocking=True,
        )
        assert requests(aioclient_mock, "POST", f"/starlink/actions/{action}")


async def test_starlink_alerts_and_heating(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(
        aioclient_mock,
        starlink={
            **STARLINK_STATUS,
            "currently_obstructed": True,
            "alerts": {"isHeating": True, "motorsStuck": True, "roaming": False},
        },
    )
    await setup_entry(hass, entry)

    def state(platform: str, key: str) -> str:
        return hass.states.get(entity_id(hass, platform, key)).state

    assert state("sensor", "starlink_alerts") == "2"
    assert hass.states.get(entity_id(hass, "sensor", "starlink_alerts")).attributes[
        "alerts"
    ] == ["isHeating", "motorsStuck"]
    assert state("binary_sensor", "starlink_alert") == STATE_ON
    assert state("binary_sensor", "starlink_heating") == STATE_ON
    assert state("binary_sensor", "starlink_obstructed") == STATE_ON
