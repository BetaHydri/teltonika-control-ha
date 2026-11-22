"""Selects for Teltonika routers."""

from __future__ import annotations

from functools import partial
from itertools import permutations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    FAILOVER_MODE_ORDERED,
    ORDER_KINDS,
    ORDER_TOKEN_STARLINK,
    PRIORITY_MOBILE_FIRST,
    PRIORITY_WIFI_FIRST,
    UPLINK_ETHERNET,
)
from .coordinator import TeltonikaConfigEntry, TeltonikaCoordinator
from .entity import TeltonikaEntity, TeltonikaModemEntity, async_add_discovered

PARALLEL_UPDATES = 1

SIM_OPTIONS = ["sim_1", "sim_2"]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TeltonikaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the selects."""
    coordinator = entry.runtime_data
    async_add_entities([TeltonikaPrioritySelect(coordinator)])
    async_add_discovered(
        entry,
        async_add_entities,
        lambda c: (
            (("uplink_order", lambda: TeltonikaUplinkOrderSelect(c)),)
            if c.data.uplink_order is not None and c.data.uplink_order.has_wired
            else ()
        ),
    )
    async_add_discovered(
        entry,
        async_add_entities,
        lambda c: (
            (key, partial(select_class, c))
            for key, select_class in WIFI_MANAGEMENT_SELECTS
            if c.data.wireless_devices
        ),
    )
    async_add_discovered(
        entry,
        async_add_entities,
        lambda c: (
            (f"{m.get('id')}_sim", partial(TeltonikaSimSelect, c, str(m.get("id"))))
            for m in c.data.modems
            if m.get("id") and int(m.get("sim_count") or 0) == 2
        ),
    )


class TeltonikaPrioritySelect(TeltonikaEntity, SelectEntity):
    """Chooses between Wi-Fi first and mobile first."""

    _attr_translation_key = "priority"
    _attr_options = [PRIORITY_WIFI_FIRST, PRIORITY_MOBILE_FIRST]

    def __init__(self, coordinator: TeltonikaCoordinator) -> None:
        super().__init__(coordinator, "priority")

    @property
    def available(self) -> bool:
        """Return False if the router has no saved Wi-Fi network.

        Also False when a wired uplink such as Starlink is in the failover:
        then the uplink order select puts all uplinks in order, and this one
        would only move Wi-Fi against mobile data behind its back.
        """
        data = self.coordinator.data
        ordered = data.uplink_order is not None and data.uplink_order.has_wired
        return super().available and data.wifi_first is not None and not ordered

    @property
    def current_option(self) -> str | None:
        """Return the current priority."""
        wifi_first = self.coordinator.data.wifi_first
        if wifi_first is None:
            return None
        return PRIORITY_WIFI_FIRST if wifi_first else PRIORITY_MOBILE_FIRST

    async def async_select_option(self, option: str) -> None:
        """Change the priority."""
        await self.coordinator.async_set_wifi_priority(option == PRIORITY_WIFI_FIRST)


def order_token(kind: str, starlink: bool) -> str:
    """Return the word for an uplink kind in the options of the order select."""
    if kind == UPLINK_ETHERNET and starlink:
        return ORDER_TOKEN_STARLINK
    return kind


def order_kind(token: str) -> str:
    """Return the uplink kind for a word of an option."""
    return UPLINK_ETHERNET if token == ORDER_TOKEN_STARLINK else token


def order_options(kinds: tuple[str, ...], starlink: bool) -> list[str]:
    """Return every order of the given kinds as option, such as starlink_wifi_mobile."""
    ranked = sorted(kinds, key=ORDER_KINDS.index)
    return [
        "_".join(order_token(kind, starlink) for kind in option)
        for option in permutations(ranked)
    ]


class TeltonikaUplinkOrderSelect(TeltonikaEntity, SelectEntity):
    """Puts the uplinks in order: which one the failover uses first, second, third."""

    _attr_translation_key = "uplink_order"

    def __init__(self, coordinator: TeltonikaCoordinator) -> None:
        super().__init__(coordinator, "uplink_order")

    @property
    def _starlink(self) -> bool:
        return self.coordinator.data.starlink is not None

    @property
    def options(self) -> list[str]:
        """Return every order of the uplink kinds the router has."""
        order = self.coordinator.data.uplink_order
        return order_options(order.kinds, self._starlink) if order else []

    @property
    def available(self) -> bool:
        """Return False without two kinds of uplink or in load balancing mode."""
        order = self.coordinator.data.uplink_order
        return (
            super().available
            and order is not None
            and order.mode in (None, FAILOVER_MODE_ORDERED)
        )

    @property
    def current_option(self) -> str | None:
        """Return the current order."""
        order = self.coordinator.data.uplink_order
        if order is None:
            return None
        return "_".join(order_token(kind, self._starlink) for kind in order.kinds)

    async def async_select_option(self, option: str) -> None:
        """Change the order."""
        await self.coordinator.async_set_uplink_order(
            [order_kind(token) for token in option.split("_")]
        )


class TeltonikaSimSelect(TeltonikaModemEntity, SelectEntity):
    """Switches a dual SIM modem between its two slots."""

    _attr_translation_key = "sim"
    _attr_options = SIM_OPTIONS

    def __init__(self, coordinator: TeltonikaCoordinator, modem_id: str) -> None:
        super().__init__(coordinator, modem_id, "sim")

    @property
    def current_option(self) -> str | None:
        """Return the active SIM slot."""
        modem = self.modem
        if modem is None:
            return None
        slot = f"sim_{modem.get('active_sim')}"
        return slot if slot in SIM_OPTIONS else None

    async def async_select_option(self, option: str) -> None:
        """Switch the SIM; the mobile connection drops for about a minute."""
        await self.coordinator.async_switch_sim(
            self._modem_id, SIM_OPTIONS.index(option) + 1
        )


class TeltonikaFoundNetworksSelect(TeltonikaEntity, SelectEntity):
    """The networks found by the last scan that are not saved yet."""

    _attr_translation_key = "found_networks"

    def __init__(self, coordinator: TeltonikaCoordinator) -> None:
        super().__init__(coordinator, "found_networks")

    @property
    def options(self) -> list[str]:
        """Return the networks of the last scan."""
        return [network.label for network in self.coordinator.scan_results]

    @property
    def current_option(self) -> str | None:
        """Return the network that Add network would save."""
        selected = self.coordinator.selected_scan
        return selected if selected in self.options else None

    async def async_select_option(self, option: str) -> None:
        """Remember the selection."""
        self.coordinator.selected_scan = option
        self.coordinator.async_update_listeners()


class TeltonikaSavedNetworksSelect(TeltonikaEntity, SelectEntity):
    """The Wi-Fi networks saved on the router."""

    _attr_translation_key = "saved_networks"

    def __init__(self, coordinator: TeltonikaCoordinator) -> None:
        super().__init__(coordinator, "saved_networks")

    @property
    def options(self) -> list[str]:
        """Return the saved client networks and Multi AP list entries."""
        return [network.label for network in self.coordinator.data.saved_networks]

    @property
    def current_option(self) -> str | None:
        """Return the network that Remove network would delete."""
        selected = self.coordinator.selected_saved
        return selected if selected in self.options else None

    async def async_select_option(self, option: str) -> None:
        """Remember the selection."""
        self.coordinator.selected_saved = option
        self.coordinator.async_update_listeners()


WIFI_MANAGEMENT_SELECTS = (
    ("found_networks", TeltonikaFoundNetworksSelect),
    ("saved_networks", TeltonikaSavedNetworksSelect),
)
