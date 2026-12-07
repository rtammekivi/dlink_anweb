from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any

import aiohttp

ERROR_INVALID_TOKEN = 10005

_STATION_RE = re.compile(
    r"^Device\.Statistics\.WiFi\.Radio\.(\d+)\.AccessPoint\.(\d+)\.AssociatedDevice\.(\d+)\.(\w+)$"
)
_NEIGHBOUR_RE = re.compile(r"^Device\.Statistics\.Neighbours\.(\d+)\.(\w+)$")

_BANDS = {"1": "2.4 GHz", "2": "5 GHz"}

STATION_PATHS = [
    "Device.Statistics.WiFi.Radio.1.AccessPoint.",
    "Device.Statistics.WiFi.Radio.2.AccessPoint.",
]
NEIGHBOUR_PATH = "Device.Statistics.Neighbours."


class AnwebError(Exception):
    pass


class AnwebConnectionError(AnwebError):
    pass


class AnwebAuthError(AnwebError):
    pass


@dataclass(slots=True)
class WifiClient:
    mac: str
    band: str | None
    signal_strength: int | None
    connected_seconds: int | None
    standard: str | None
    downlink_mbps: int | None
    uplink_mbps: int | None
    ip_address: str | None = None
    hostname: str | None = None


class AnwebClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str,
        password: str,
        timeout: float = 15,
    ) -> None:
        self._session = session
        self._base = f"http://{host}"
        self._username = username
        self._password = password
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._lock = asyncio.Lock()

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Content-Type": "application/json",
            "Origin": self._base,
            "Referer": f"{self._base}/admin/index.html",
        }
        if self._access_token:
            headers["Cookie"] = f"DMSD-Access-Token={self._access_token}"
        try:
            async with self._session.post(
                f"{self._base}{path}",
                json=payload,
                headers=headers,
                timeout=self._timeout,
            ) as resp:
                text = await resp.text()
                status = resp.status
        except (aiohttp.ClientError, TimeoutError) as err:
            raise AnwebConnectionError(f"Request to {path} failed: {err}") from err
        if status != 200:
            raise AnwebConnectionError(f"{path} returned HTTP {status}")
        if not text:
            raise AnwebConnectionError(f"{path} returned an empty response")
        try:
            data = json.loads(text)
        except ValueError as err:
            raise AnwebConnectionError(f"{path} returned non-JSON response") from err
        if not isinstance(data, dict):
            raise AnwebConnectionError(f"{path} returned unexpected payload")
        return data

    async def login(self) -> None:
        self._access_token = None
        data = await self._post(
            "/login?",
            {"login": self._username, "password": self._password, "staysigned": False},
        )
        if error := data.get("error"):
            raise AnwebAuthError(f"Login failed: {error}")
        result = data.get("result") or {}
        token = result.get("AccessToken")
        if not token:
            raise AnwebAuthError("Login returned no access token")
        self._access_token = token
        self._refresh_token = result.get("RefreshToken")

    async def logout(self) -> None:
        if not self._access_token:
            return
        try:
            await self._post(
                "/cpe",
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "Logout",
                    "params": {"Login": self._username, "RefreshToken": self._refresh_token},
                },
            )
        except AnwebError:
            pass
        finally:
            self._access_token = None
            self._refresh_token = None

    async def get_values(self, names: list[str]) -> dict[str, Any]:
        async with self._lock:
            if not self._access_token:
                await self.login()
            try:
                return await self._get_values(names)
            except AnwebAuthError:
                await self.login()
                return await self._get_values(names)

    async def _get_values(self, names: list[str]) -> dict[str, Any]:
        data = await self._post(
            "/cpe",
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "GetParameterValues",
                "params": {"ParameterNames": names},
            },
        )
        if error := data.get("error"):
            if error.get("code") == ERROR_INVALID_TOKEN:
                raise AnwebAuthError("Access token rejected")
            raise AnwebError(f"GetParameterValues failed: {error}")
        params = (data.get("result") or {}).get("ParameterList") or []
        return {p["Name"]: p.get("Value") for p in params if "Name" in p}

    async def get_wifi_clients(self) -> dict[str, WifiClient]:
        values = await self.get_values([*STATION_PATHS, NEIGHBOUR_PATH])
        return parse_clients(values)


def parse_clients(values: dict[str, Any]) -> dict[str, WifiClient]:
    stations: dict[tuple[str, str, str], dict[str, Any]] = {}
    neighbours: dict[str, dict[str, Any]] = {}
    for name, value in values.items():
        if m := _STATION_RE.match(name):
            stations.setdefault(m.group(1, 2, 3), {"radio": m.group(1)})[m.group(4)] = value
        elif m := _NEIGHBOUR_RE.match(name):
            neighbours.setdefault(m.group(1), {})[m.group(2)] = value

    hosts: dict[str, tuple[str | None, str | None]] = {}
    for entry in neighbours.values():
        mac = _norm_mac(entry.get("MACAddress"))
        if not mac:
            continue
        ip, hostname = hosts.get(mac, (None, None))
        addr = entry.get("IPAddress") or None
        if addr and (ip is None or (":" in ip and ":" not in addr)):
            ip = addr
        hostname = hostname or entry.get("Hostname") or None
        hosts[mac] = (ip, hostname)

    clients: dict[str, WifiClient] = {}
    for st in stations.values():
        mac = _norm_mac(st.get("MACAddress"))
        if not mac or st.get("Active") is False:
            continue
        ip, hostname = hosts.get(mac, (None, None))
        clients[mac] = WifiClient(
            mac=mac,
            band=_BANDS.get(st["radio"]),
            signal_strength=_int(st.get("SignalStrength")),
            connected_seconds=_int(st.get("ConnectTime")),
            standard=st.get("OperatingStandard") or None,
            downlink_mbps=_int(st.get("LastDataDownlinkRate")),
            uplink_mbps=_int(st.get("LastDataUplinkRate")),
            ip_address=ip,
            hostname=hostname,
        )
    return clients


def _norm_mac(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return value.strip().lower().replace("-", ":")


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
