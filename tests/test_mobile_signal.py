"""Tests for the LTE and 5G signal of a modem in 5G NSA."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.teltonika_control.models import (
    SIGNAL_LTE,
    SIGNAL_NR,
    derive_mobile_signal,
    signal_technology,
)

from .conftest import entity_id, mock_router
from .payloads import BASE, payloads
from .test_integration import setup_entry

# Answer of a RUTC50 in 5G NSA (RutOS 7.24), cell IDs and area codes left out.
CA_SIGNAL = [
    {"band": "LTE B3", "bandwidth": "20", "frequency": 1300, "primary": True,
     "rsrp": -99, "rsrq": -12, "rssi": -66, "sinr": 7},
    {"band": "LTE B3", "bandwidth": "10", "frequency": 1444, "primary": False,
     "rsrp": -101, "rsrq": -7, "rssi": -85, "sinr": 5},
    {"band": "LTE B8", "bandwidth": "10", "frequency": 3749, "primary": False,
     "rsrp": -93, "rsrq": -11, "rssi": -72, "sinr": 0},
    {"band": "5G N1", "bandwidth": "20", "frequency": 431070, "primary": False,
     "rsrp": -100, "rsrq": -11, "sinr": 7},
]
CELL_INFO = [
    {"arfcn": "N/A", "bandwidth": "20", "earfcn": 1300, "nr-arfcn": "N/A",
     "rsrp": "N/A", "rsrq": "N/A", "sinr": 7, "uarfcn": "N/A", "ue_state": 3},
    {"arfcn": "N/A", "bandwidth": "20", "earfcn": "N/A", "nr-arfcn": 431070,
     "rsrp": -99, "rsrq": -10, "sinr": 9, "uarfcn": "N/A", "ue_state": 3},
]


def test_band_names() -> None:
    assert signal_technology("LTE B3") == SIGNAL_LTE
    assert signal_technology("5G N1") == SIGNAL_NR
    assert signal_technology("NR5G n78") == SIGNAL_NR
    assert signal_technology("WCDMA 2100") is None
    assert signal_technology(None) is None


def test_carriers_split_into_lte_and_5g() -> None:
    signal = derive_mobile_signal({"ca_signal": CA_SIGNAL, "cell_info": CELL_INFO})
    lte, nr = signal[SIGNAL_LTE], signal[SIGNAL_NR]
    # LTE: the primary carrier, even though LTE B8 is stronger.
    assert (lte.band, lte.rsrp, lte.rsrq, lte.sinr) == ("LTE B3", -99, -12, 7)
    assert lte.carriers == 3
    assert lte.bands == ("LTE B3", "LTE B8", "LTE B3")
    assert (nr.band, nr.rsrp, nr.rsrq, nr.sinr) == ("5G N1", -100, -11, 7)
    assert nr.carriers == 1


def test_cells_when_there_are_no_carriers() -> None:
    signal = derive_mobile_signal({"cell_info": CELL_INFO})
    # The LTE cell has only "N/A" besides the SINR, which still counts.
    assert signal[SIGNAL_LTE].rsrp is None
    assert signal[SIGNAL_LTE].sinr == 7
    assert (signal[SIGNAL_NR].rsrp, signal[SIGNAL_NR].sinr) == (-99, 9)
    assert signal[SIGNAL_NR].band is None


def test_strongest_5g_carrier_without_primary() -> None:
    rows = [
        {"band": "5G N78", "rsrp": -110, "sinr": 1},
        {"band": "5G N1", "rsrp": -95, "sinr": 8},
    ]
    assert derive_mobile_signal({"ca_signal": rows})[SIGNAL_NR].band == "5G N1"


def test_nothing_to_split() -> None:
    assert derive_mobile_signal({}) == {}
    assert derive_mobile_signal({"ca_signal": "[]", "cell_info": None}) == {}


async def test_signal_sensors_per_technology(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    # The modem with carriers is registered first, so it wins over the plain one.
    modems = payloads()["modems"]
    modems[0]["ca_signal"] = CA_SIGNAL
    modems[0]["cell_info"] = CELL_INFO
    aioclient_mock.get(f"{BASE}/modems/status", json={"success": True, "data": modems})
    mock_router(aioclient_mock)
    await setup_entry(hass, entry)

    def state(key: str) -> str:
        return hass.states.get(entity_id(hass, "sensor", f"2-1.1_{key}")).state

    assert state("lte_band") == "LTE B3"
    assert float(state("lte_rsrp")) == -99
    assert float(state("nr_rsrp")) == -100
    assert float(state("nr_sinr")) == 7
    attrs = hass.states.get(entity_id(hass, "sensor", "2-1.1_lte_band")).attributes
    assert attrs["carriers"] == 3


async def test_no_signal_sensors_without_carriers(
    hass: HomeAssistant, aioclient_mock: Any, entry: MockConfigEntry
) -> None:
    mock_router(aioclient_mock)
    await setup_entry(hass, entry)
    assert not [s for s in hass.states.async_all("sensor") if "lte" in s.entity_id or "5g" in s.entity_id]
