"""Async client for the Teltonika RutOS REST API (RutOS 7 routers)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote

import aiohttp

from .const import VPN_FAMILY
from .debug import shape_text

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20)
ACTION_TIMEOUT = aiohttp.ClientTimeout(total=45)
TOKEN_SAFETY_MARGIN = 20
DEFAULT_TOKEN_LIFETIME = 300
ERROR_CODE_UNAUTHORIZED = 120


class TeltonikaError(Exception):
    """Base error of the Teltonika client."""


class TeltonikaConnectionError(TeltonikaError):
    """The router cannot be reached."""


class TeltonikaAuthError(TeltonikaError):
    """The router rejected the credentials or the token."""


class TeltonikaApiError(TeltonikaError):
    """The router answered with an error."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


def parse_host(value: str) -> tuple[str, bool]:
    """Split user input into host[:port] and whether HTTPS is used."""
    host = value.strip().rstrip("/")
    use_ssl = True
    lowered = host.lower()
    if lowered.startswith("http://"):
        host, use_ssl = host[7:], False
    elif lowered.startswith("https://"):
        host = host[8:]
    return host.split("/", 1)[0], use_ssl


async def _read_body(response: aiohttp.ClientResponse) -> dict[str, Any]:
    try:
        body = await response.json(content_type=None)
    except (aiohttp.ContentTypeError, ValueError):
        return {}
    return body if isinstance(body, dict) else {}


def _first_error(body: dict[str, Any]) -> tuple[str | None, int | None]:
    errors = body.get("errors")
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        code = errors[0].get("code")
        return errors[0].get("error"), code if isinstance(code, int) else None
    return None, None


def _http_date(value: str | None) -> datetime | None:
    """Parse the Date header of an answer, None if missing or invalid."""
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _describe_error(err: BaseException) -> str:
    """Return a readable text for a connection error (a timeout has no text)."""
    return str(err) or type(err).__name__


class TeltonikaClient:
    """Token based client for one router."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str,
        password: str,
        *,
        use_ssl: bool = True,
    ) -> None:
        scheme = "https" if use_ssl else "http"
        self._session = session
        self._host = host
        self._base_url = f"{scheme}://{host}/api"
        self._username = username
        self._password = password
        self._token: str | None = None
        self._token_expires_at = 0.0
        self._login_lock = asyncio.Lock()
        self._server_time: datetime | None = None
        self._shapes_logged: set[str] = set()

    @property
    def host(self) -> str:
        """Return host[:port] of the router."""
        return self._host

    @property
    def server_time(self) -> datetime | None:
        """Return the router clock from the Date header of the last answer."""
        return self._server_time

    async def async_login(self) -> None:
        """Log in and remember the session token."""
        try:
            async with self._session.post(
                f"{self._base_url}/login",
                json={"username": self._username, "password": self._password},
                timeout=REQUEST_TIMEOUT,
            ) as response:
                status = response.status
                body = await _read_body(response)
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("Login failed: %s", _describe_error(err))
            raise TeltonikaConnectionError(
                f"Cannot reach {self._host}: {_describe_error(err)}"
            ) from err

        if status >= 500:
            _LOGGER.debug("Login answered HTTP %s", status)
            raise TeltonikaApiError(f"Router error {status}", status=status)
        if status >= 400 or not body.get("success"):
            message, _ = _first_error(body)
            _LOGGER.debug("Login rejected: HTTP %s, router says %r", status, message)
            raise TeltonikaAuthError(message or "Login failed")

        data = body.get("data") or {}
        token = data.get("token")
        if not isinstance(token, str) or not token:
            raise TeltonikaApiError("Login response contains no token")
        try:
            lifetime = float(data.get("expires", DEFAULT_TOKEN_LIFETIME))
        except (TypeError, ValueError):
            lifetime = DEFAULT_TOKEN_LIFETIME
        _LOGGER.debug("Logged in, the session token lasts %.0f s", lifetime)
        self._token = token
        self._token_expires_at = time.monotonic() + lifetime - TOKEN_SAFETY_MARGIN

    async def async_logout(self) -> None:
        """Close the session on the router, best effort.

        RutOS keeps every login as a session until it expires and some
        firmware versions renew all of them, which makes the session daemon
        grow until the router runs out of memory. Closing a session as soon as
        it is not needed avoids that.
        """
        token, self._token = self._token, None
        if token:
            await self._async_close_session(token)

    async def _async_close_session(self, token: str) -> None:
        try:
            async with self._session.post(
                f"{self._base_url}/logout",
                headers={"Authorization": f"Bearer {token}"},
                timeout=REQUEST_TIMEOUT,
            ) as response:
                _LOGGER.debug("Logout answered HTTP %s", response.status)
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("Logout failed: %s", _describe_error(err))

    async def _async_ensure_token(self) -> str:
        if self._token and time.monotonic() < self._token_expires_at:
            return self._token
        async with self._login_lock:
            if not self._token or time.monotonic() >= self._token_expires_at:
                # The old token is still valid during the safety margin, so
                # the router can drop its session once the new login worked.
                old_token = self._token
                await self.async_login()
                if old_token:
                    await self._async_close_session(old_token)
        assert self._token is not None
        return self._token

    async def async_request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
        timeout: aiohttp.ClientTimeout = REQUEST_TIMEOUT,  # noqa: ASYNC109
        _retry: bool = True,
    ) -> Any:
        """Call the API and return the ``data`` member of the answer."""
        token = await self._async_ensure_token()
        started = time.monotonic()
        try:
            async with self._session.request(
                method,
                f"{self._base_url}{path}",
                json=json,
                params=params,
                headers={"Authorization": f"Bearer {token}"},
                timeout=timeout,
            ) as response:
                status = response.status
                body = await _read_body(response)
                self._server_time = _http_date(response.headers.get("Date")) or (
                    self._server_time
                )
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug(
                "%s %s failed after %d ms: %s",
                method,
                path,
                (time.monotonic() - started) * 1000,
                _describe_error(err),
            )
            raise TeltonikaConnectionError(
                f"Cannot reach {self._host}: {_describe_error(err)}"
            ) from err

        message, code = _first_error(body)
        self._log_answer(method, path, json, status, started, body, message, code)
        # RutOS also sends code 120 with HTTP 403 when the user's group may not
        # read or change a page. The session is fine then.
        if status == 401 or (code == ERROR_CODE_UNAUTHORIZED and status != 403):
            # A parallel request may already have logged in again.
            if self._token == token:
                self._token = None
            if _retry:
                return await self.async_request(
                    method,
                    path,
                    json=json,
                    params=params,
                    timeout=timeout,
                    _retry=False,
                )
            raise TeltonikaAuthError(message or "Token rejected")
        if status >= 400 or body.get("success") is False:
            raise TeltonikaApiError(
                message or f"{method} {path} failed with HTTP {status}",
                status=status,
                code=code,
            )
        return body.get("data")

    def _log_answer(
        self,
        method: str,
        path: str,
        sent: dict[str, Any] | None,
        status: int,
        started: float,
        body: dict[str, Any],
        message: str | None,
        code: int | None,
    ) -> None:
        """Write one debug line per request, without values and secrets.

        The line has method, path, status and duration. The structure of an
        answer (key names and types) is written once per path, so that a
        router model that answers differently can be understood from a log.
        """
        if not _LOGGER.isEnabledFor(logging.DEBUG):
            return
        elapsed = (time.monotonic() - started) * 1000
        fields = ""
        if sent:
            data = sent.get("data")
            keys = sorted(data) if isinstance(data, dict) else sorted(sent)
            fields = f" sending fields {keys}"
        if status >= 400 or body.get("success") is False:
            _LOGGER.debug(
                "%s %s -> HTTP %s in %d ms%s, router error %s: %r",
                method,
                path,
                status,
                elapsed,
                fields,
                code,
                message,
            )
            return
        _LOGGER.debug("%s %s -> HTTP %s in %d ms%s", method, path, status, elapsed, fields)
        if method == "GET" and path not in self._shapes_logged:
            self._shapes_logged.add(path)
            _LOGGER.debug("Answer structure of %s: %s", path, shape_text(body.get("data")))

    async def _async_list(self, path: str) -> list[dict[str, Any]]:
        data = await self.async_request("GET", path)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        return []

    async def async_device_status(self) -> dict[str, Any]:
        """Return model, serial number and firmware of the router."""
        data = await self.async_request("GET", "/system/device/status")
        return data if isinstance(data, dict) else {}

    async def async_interfaces_status(self) -> list[dict[str, Any]]:
        """Return all network interfaces with routes and metrics."""
        try:
            return await self._async_list("/interfaces/status")
        except TeltonikaApiError as err:
            if err.status != 403:
                raise
        # Every user of the integration needs this page, so a 403 here may also
        # mean that the router dropped the session: try once with a new one.
        await self.async_logout()
        return await self._async_list("/interfaces/status")

    async def async_interfaces_config(self) -> list[dict[str, Any]]:
        """Return the configuration of all network interfaces."""
        return await self._async_list("/interfaces/config")

    async def async_wireless_config(self) -> list[dict[str, Any]]:
        """Return access points, Wi-Fi clients and Multi AP entries."""
        return await self._async_list("/wireless/interfaces/config")

    async def async_wireless_status(self) -> list[dict[str, Any]]:
        """Return the live state of all Wi-Fi interfaces."""
        return await self._async_list("/wireless/interfaces/status")

    async def async_wireless_devices_status(self) -> list[dict[str, Any]]:
        """Return the Wi-Fi radios with their band."""
        return await self._async_list("/wireless/devices/status")

    async def async_modems_status(self) -> list[dict[str, Any]]:
        """Return the live state of all modems."""
        return await self._async_list("/modems/status")

    async def async_gps_status(self) -> dict[str, Any]:
        """Return the GPS position; routers without GPS answer with an error."""
        data = await self.async_request("GET", "/gps/position/status")
        return data if isinstance(data, dict) else {}

    async def async_usage_status(self) -> dict[str, Any]:
        """Return uptime, load, memory and the clock of the router."""
        data = await self.async_request("GET", "/system/device/usage/status")
        return data if isinstance(data, dict) else {}

    async def async_dhcp_leases(self) -> list[dict[str, Any]]:
        """Return the IPv4 DHCP leases (the clients of the router)."""
        return await self._async_list("/dhcp/leases/ipv4/status")

    async def async_wireguard_config(self) -> list[dict[str, Any]]:
        """Return the configured WireGuard instances."""
        return await self._async_list("/wireguard/config")

    async def async_failover_status(self) -> dict[str, Any]:
        """Return the failover state; the answer is keyed by interface name."""
        data = await self.async_request("GET", "/failover/status")
        return data if isinstance(data, dict) else {}

    async def async_failover_config(self) -> list[dict[str, Any]]:
        """Return the failover interfaces with their name and type."""
        return await self._async_list("/failover/interfaces/config")

    async def async_data_limit_status(self) -> list[dict[str, Any]]:
        """Return the used data and the limit of each mobile interface."""
        return await self._async_list("/data_limit/status")

    async def async_data_usage(self, period: str) -> Any:
        """Return the traffic rows ``[timestamp, rx, tx]`` of the day or month."""
        data = await self.async_request("GET", f"/data_usage/{period}/status")
        return data if isinstance(data, (dict, list)) else None

    async def async_port_forwards_config(self) -> list[dict[str, Any]]:
        """Return the port forwarding rules."""
        return await self._async_list("/firewall/port_forwards/config")

    async def async_traffic_rules_config(self) -> list[dict[str, Any]]:
        """Return the traffic rules of the firewall."""
        return await self._async_list("/firewall/traffic_rules/config")

    async def async_sms_messages(self) -> list[dict[str, Any]]:
        """Return the SMS messages stored on the router (the inbox)."""
        return await self._async_list("/messages/status")

    async def async_vpn_config(self, family: str) -> list[dict[str, Any]]:
        """Return the configured instances of a VPN type (OpenVPN, Tailscale ...)."""
        return await self._async_list(VPN_FAMILY[family].config_path)

    async def async_vpn_status(self, family: str) -> Any:
        """Return the status of a VPN type: a list, or an object keyed by instance."""
        data = await self.async_request("GET", VPN_FAMILY[family].status_path)
        return data if isinstance(data, (dict, list)) else []

    async def async_set_vpn_enabled(
        self, family: str, instance_id: str, enabled: bool
    ) -> None:
        """Switch one instance of a VPN type on or off."""
        kind = VPN_FAMILY[family]
        await self.async_request(
            "PUT",
            f"{kind.config_path}/{quote(instance_id, safe='')}",
            json={"data": {kind.enable_key: "1" if enabled else "0"}},
            timeout=ACTION_TIMEOUT,
        )

    async def async_firmware_updates(self) -> dict[str, Any]:
        """Return the firmware the router found at its update server (FOTA)."""
        data = await self.async_request("GET", "/firmware/device/updates/status")
        return data if isinstance(data, dict) else {}

    async def async_firmware_device(self) -> dict[str, Any]:
        """Return the firmware that runs on the router now (version, build date)."""
        data = await self.async_request("GET", "/firmware/device/status")
        return data if isinstance(data, dict) else {}

    async def async_firmware_progress(self) -> dict[str, Any]:
        """Return the state of the firmware download (process and percent)."""
        data = await self.async_request("GET", "/firmware/device/progress/status")
        return data if isinstance(data, dict) else {}

    async def async_firmware_download(self, channel: str | None = None) -> None:
        """Ask the router to download the firmware from its update server.

        ``channel`` is "stable" or "latest"; without it the router uses the
        type from its own FOTA settings. Nothing is installed and the router
        does not restart.
        """
        await self.async_request(
            "POST",
            "/firmware/actions/fota_download",
            json={"data": {"type": channel}} if channel else None,
            timeout=ACTION_TIMEOUT,
        )

    async def async_firmware_verify(self) -> dict[str, Any]:
        """Check the downloaded firmware file; the router answers "not found" without one.

        This is the step the router's web interface runs after a download. It
        only reads the file and does not install anything.
        """
        data = await self.async_request(
            "POST", "/firmware/actions/verify", timeout=ACTION_TIMEOUT
        )
        return data if isinstance(data, dict) else {}

    async def async_firmware_upgrade(self, keep_settings: bool = True) -> None:
        """Install the downloaded firmware; the router restarts."""
        await self.async_request(
            "POST",
            "/firmware/actions/upgrade",
            json={"data": {"keep_settings": "1"}} if keep_settings else None,
            timeout=ACTION_TIMEOUT,
        )

    async def async_send_sms(self, modem_id: str, number: str, message: str) -> int | None:
        """Send an SMS through a modem; return how many SMS parts it used."""
        data = await self.async_request(
            "POST",
            "/messages/actions/send",
            json={"data": {"modem": modem_id, "number": number, "message": message}},
            timeout=ACTION_TIMEOUT,
        )
        used = data.get("sms_used") if isinstance(data, dict) else None
        return used if isinstance(used, int) and not isinstance(used, bool) else None

    async def async_set_traffic_rule_enabled(self, rule_id: str, enabled: bool) -> None:
        """Turn one traffic rule on or off; only this field is sent."""
        await self.async_request(
            "PUT",
            f"/firewall/traffic_rules/config/{quote(rule_id, safe='')}",
            json={"data": {"enabled": "1" if enabled else "0"}},
        )

    async def async_set_port_forward_enabled(
        self, rule_id: str, enabled: bool
    ) -> None:
        """Turn one port forwarding rule on or off; only this field is sent."""
        await self.async_request(
            "PUT",
            f"/firewall/port_forwards/config/{quote(rule_id, safe='')}",
            json={"data": {"enabled": "1" if enabled else "0"}},
        )

    async def async_sim_cards_config(self) -> list[dict[str, Any]]:
        """Return the settings of the SIM slots (roaming, band, operator)."""
        return await self._async_list("/sim_cards/config")

    async def async_set_sim_roaming(self, card_id: str, allowed: bool) -> None:
        """Allow or deny data roaming of one SIM; only this field is sent."""
        await self.async_request(
            "PUT",
            f"/sim_cards/config/{quote(card_id, safe='')}",
            json={"data": {"deny_roaming": "0" if allowed else "1"}},
        )

    async def async_set_wireguard_enabled(
        self, instance_id: str, enabled: bool
    ) -> None:
        """Enable or disable a WireGuard instance."""
        await self.async_request(
            "PUT",
            f"/wireguard/config/{quote(instance_id, safe='')}",
            json={"data": {"enabled": "1" if enabled else "0"}},
        )

    async def async_restart_modem_connection(self, modem_id: str) -> None:
        """Re-establish the mobile data connection."""
        await self.async_request(
            "POST",
            f"/modems/{quote(modem_id, safe='')}/actions/restart_connection",
            timeout=ACTION_TIMEOUT,
        )

    async def async_switch_sim(self, modem_id: str) -> None:
        """Switch the modem to its next SIM slot."""
        await self.async_request(
            "POST",
            f"/modems/{quote(modem_id, safe='')}/actions/switch_sim",
            timeout=ACTION_TIMEOUT,
        )

    async def async_reboot(self) -> None:
        """Reboot the router."""
        await self.async_request(
            "POST", "/system/actions/reboot", timeout=ACTION_TIMEOUT
        )

    async def async_set_interface_metric(self, interface_id: str, metric: str) -> None:
        """Set the routing metric of a network interface."""
        await self.async_request(
            "PUT",
            f"/interfaces/config/{quote(interface_id, safe='')}",
            json={"data": {"metric": str(metric)}},
        )

    async def async_set_wireless_enabled(
        self, wireless_id: str, enabled: bool
    ) -> None:
        """Enable or disable a Wi-Fi interface such as an access point."""
        await self.async_request(
            "PUT",
            f"/wireless/interfaces/config/{quote(wireless_id, safe='')}",
            json={"data": {"enabled": "1" if enabled else "0"}},
        )

    async def async_reconnect_wifi(self, station_id: str) -> None:
        """Make a Wi-Fi client reconnect to its network."""
        await self.async_request(
            "POST",
            "/wireless/actions/reconnect",
            json={"data": {"sta_id": str(station_id)}},
            timeout=ACTION_TIMEOUT,
        )

    async def async_scan_wifi(self, radio: str) -> list[dict[str, Any]]:
        """Scan for networks with one radio."""
        data = await self.async_request(
            "POST",
            "/wireless/actions/scan",
            json={"data": {"device": radio}},
            timeout=ACTION_TIMEOUT,
        )
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        return []

    async def async_join_wifi(
        self,
        *,
        radio: str,
        ssid: str,
        bssid: str | None = None,
        password: str | None = None,
    ) -> dict[str, Any]:
        """Save a network as Wi-Fi client; the router creates the interface."""
        payload: dict[str, Any] = {"device": radio, "ssid": ssid}
        if bssid:
            payload["bssid"] = bssid
        if password:
            payload["password"] = password
        data = await self.async_request(
            "POST",
            "/wireless/actions/join",
            json={"data": payload},
            params={"use_cache": "true"},
            timeout=ACTION_TIMEOUT,
        )
        return data if isinstance(data, dict) else {}

    async def async_delete_wireless(self, wireless_id: str) -> None:
        """Remove a saved Wi-Fi interface."""
        await self.async_request(
            "DELETE",
            f"/wireless/interfaces/config/{quote(wireless_id, safe='')}",
        )

    async def async_delete_interface(self, interface_id: str) -> None:
        """Remove a network interface."""
        await self.async_request(
            "DELETE", f"/interfaces/config/{quote(interface_id, safe='')}"
        )

    async def async_multi_ap_config(self) -> list[dict[str, Any]]:
        """Return the saved networks of a Multi AP radio."""
        return await self._async_list("/wireless/multi_ap/config")

    async def async_add_multi_ap(
        self, *, ssid: str, password: str | None, priority: int
    ) -> None:
        """Add a network to the Multi AP list."""
        payload: dict[str, Any] = {
            "ssid": ssid,
            "enabled": "1",
            "priority": str(priority),
        }
        if password:
            payload["key"] = password
        await self.async_request(
            "POST", "/wireless/multi_ap/config", json={"data": payload}
        )

    async def async_set_multi_ap_priority(self, entry_id: str, priority: int) -> None:
        """Set the priority of a Multi AP list entry (lower is tried first)."""
        await self.async_request(
            "PUT",
            f"/wireless/multi_ap/config/{quote(entry_id, safe='')}",
            json={"data": {"priority": str(priority)}},
        )

    async def async_update_multi_ap_key(self, entry_id: str, password: str) -> None:
        """Change the password of a Multi AP list entry."""
        await self.async_request(
            "PUT",
            f"/wireless/multi_ap/config/{quote(entry_id, safe='')}",
            json={"data": {"key": password}},
        )

    async def async_delete_multi_ap(self, entry_id: str) -> None:
        """Remove an entry from the Multi AP list."""
        await self.async_request(
            "DELETE", f"/wireless/multi_ap/config/{quote(entry_id, safe='')}"
        )
