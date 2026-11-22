"""Services of the Teltonika Control integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    DEFAULT_PORTAL_MINUTES,
    DOMAIN,
    ORDER_TOKEN_STARLINK,
    UPLINK_ETHERNET,
    UPLINK_MOBILE,
    UPLINK_WIFI,
)
from .coordinator import TeltonikaCoordinator
from .models import PHONE_NUMBER_HINT, clean_phone_number

ATTR_DEVICE_ID = "device_id"

SERVICE_PORTAL_MODE = "portal_mode"
SERVICE_SET_PRIORITY = "set_priority"
SERVICE_SET_UPLINK_ORDER = "set_uplink_order"
SERVICE_SCAN_WIFI = "scan_wifi"
SERVICE_JOIN_WIFI = "join_wifi"
SERVICE_FORGET_WIFI = "forget_wifi"
SERVICE_SEND_SMS = "send_sms"

MAX_SMS_LENGTH = 1224


ORDER_WORDS = {
    ORDER_TOKEN_STARLINK: UPLINK_ETHERNET,
    UPLINK_ETHERNET: UPLINK_ETHERNET,
    UPLINK_WIFI: UPLINK_WIFI,
    UPLINK_MOBILE: UPLINK_MOBILE,
}


def _uplink_order(value: Any) -> list[str]:
    """Accept ["starlink", "wifi", "mobile"] or "starlink, wifi, mobile"."""
    if isinstance(value, str):
        value = [part for part in value.replace(",", " ").replace(">", " ").split() if part]
    kinds = [ORDER_WORDS.get(str(word).strip().lower()) for word in cv.ensure_list(value)]
    if not kinds or None in kinds:
        raise vol.Invalid("Use starlink (or ethernet), wifi and mobile, best first")
    if len(set(kinds)) != len(kinds):
        raise vol.Invalid("Each uplink may appear only once")
    return [kind for kind in kinds if kind is not None]


def _phone_number(value: Any) -> str:
    """Accept a phone number with the separators people type."""
    number = clean_phone_number(cv.string(value))
    if number is None:
        raise vol.Invalid(PHONE_NUMBER_HINT)
    return number

# The router is named by device or by any of its entities (a service target).
BASE_SCHEMA = {
    vol.Optional(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string]),
    vol.Optional(ATTR_ENTITY_ID): cv.entity_ids,
}


def _device_entry_ids(device: dr.DeviceEntry) -> list[str]:
    """Return the config entry of a device on new and old Home Assistant versions.

    A device belongs to a single config entry; newer versions deprecate the
    ``config_entries`` set in favour of ``config_entry_id``.
    """
    entry_id = getattr(device, "config_entry_id", None)
    if entry_id:
        return [entry_id]
    return list(device.config_entries)


def _coordinator(hass: HomeAssistant, call: ServiceCall) -> TeltonikaCoordinator:
    device_ids = set(call.data.get(ATTR_DEVICE_ID, []))
    entity_registry = er.async_get(hass)
    for entity_id in call.data.get(ATTR_ENTITY_ID, []):
        entity = entity_registry.async_get(entity_id)
        if entity is not None and entity.device_id:
            device_ids.add(entity.device_id)

    device_registry = dr.async_get(hass)
    coordinators: dict[str, TeltonikaCoordinator] = {}
    for device_id in device_ids:
        device = device_registry.async_get(device_id)
        if device is None:
            continue
        for entry_id in _device_entry_ids(device):
            entry = hass.config_entries.async_get_entry(entry_id)
            if (
                entry is not None
                and entry.domain == DOMAIN
                and entry.state is ConfigEntryState.LOADED
            ):
                coordinators[entry.entry_id] = entry.runtime_data

    if not coordinators:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="router_not_found"
        )
    if len(coordinators) > 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="one_router_only"
        )
    return next(iter(coordinators.values()))


@callback
def async_register_services(hass: HomeAssistant) -> None:
    """Register all services."""

    async def portal_mode(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        await coordinator.async_start_portal_mode(call.data["minutes"])

    async def set_priority(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        success = await coordinator.async_set_wifi_priority(
            call.data["wifi_first"], verify=call.data["verify"]
        )
        return {"success": success}

    async def set_uplink_order(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        success = await coordinator.async_set_uplink_order(
            call.data["order"], verify=call.data["verify"]
        )
        return {"success": success}

    async def scan_wifi(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        networks = await coordinator.async_scan_wifi(call.data.get("radio"))
        return {"networks": networks}

    async def join_wifi(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        await coordinator.async_join_wifi(
            radio=call.data["radio"],
            ssid=call.data["ssid"],
            bssid=call.data.get("bssid"),
            password=call.data.get("password"),
        )

    async def forget_wifi(call: ServiceCall) -> None:
        coordinator = _coordinator(hass, call)
        await coordinator.async_forget_wifi(
            call.data.get("station_id"), call.data.get("ssid")
        )

    async def send_sms(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator(hass, call)
        used = await coordinator.async_send_sms(
            call.data["number"], call.data["message"], call.data.get("modem")
        )
        return {"sms_used": used}

    schemas: dict[str, Any] = {
        SERVICE_PORTAL_MODE: vol.Schema(
            {
                **BASE_SCHEMA,
                vol.Optional("minutes", default=DEFAULT_PORTAL_MINUTES): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=30)
                ),
            }
        ),
        SERVICE_SET_PRIORITY: vol.Schema(
            {
                **BASE_SCHEMA,
                vol.Required("wifi_first"): cv.boolean,
                vol.Optional("verify", default=True): cv.boolean,
            }
        ),
        SERVICE_SET_UPLINK_ORDER: vol.Schema(
            {
                **BASE_SCHEMA,
                vol.Required("order"): _uplink_order,
                vol.Optional("verify", default=True): cv.boolean,
            }
        ),
        SERVICE_SCAN_WIFI: vol.Schema(
            {**BASE_SCHEMA, vol.Optional("radio"): cv.string}
        ),
        SERVICE_JOIN_WIFI: vol.Schema(
            {
                **BASE_SCHEMA,
                vol.Required("radio"): cv.string,
                vol.Required("ssid"): cv.string,
                vol.Optional("bssid"): cv.string,
                vol.Optional("password"): cv.string,
            }
        ),
        SERVICE_FORGET_WIFI: vol.Schema(
            vol.All(
                {
                    **BASE_SCHEMA,
                    vol.Exclusive("station_id", "target"): cv.string,
                    vol.Exclusive("ssid", "target"): cv.string,
                },
                cv.has_at_least_one_key("station_id", "ssid"),
            )
        ),
        SERVICE_SEND_SMS: vol.Schema(
            {
                **BASE_SCHEMA,
                vol.Required("number"): _phone_number,
                vol.Required("message"): vol.All(
                    cv.string, vol.Length(min=1, max=MAX_SMS_LENGTH)
                ),
                vol.Optional("modem"): cv.string,
            }
        ),
    }
    schemas = {
        name: vol.All(schema, cv.has_at_least_one_key(ATTR_DEVICE_ID, ATTR_ENTITY_ID))
        for name, schema in schemas.items()
    }

    hass.services.async_register(
        DOMAIN, SERVICE_PORTAL_MODE, portal_mode, schemas[SERVICE_PORTAL_MODE]
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_PRIORITY,
        set_priority,
        schemas[SERVICE_SET_PRIORITY],
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_UPLINK_ORDER,
        set_uplink_order,
        schemas[SERVICE_SET_UPLINK_ORDER],
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SCAN_WIFI,
        scan_wifi,
        schemas[SERVICE_SCAN_WIFI],
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_JOIN_WIFI, join_wifi, schemas[SERVICE_JOIN_WIFI]
    )
    hass.services.async_register(
        DOMAIN, SERVICE_FORGET_WIFI, forget_wifi, schemas[SERVICE_FORGET_WIFI]
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_SMS,
        send_sms,
        schemas[SERVICE_SEND_SMS],
        supports_response=SupportsResponse.OPTIONAL,
    )
