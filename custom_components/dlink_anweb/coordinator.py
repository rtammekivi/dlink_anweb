from __future__ import annotations

import logging
import time
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AnwebAuthError, AnwebClient, AnwebError, WifiClient
from .const import (
    CONF_POLL_INTERVAL,
    CONF_CONSIDER_HOME,
    DEFAULT_CONSIDER_HOME,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
    MIN_POLL_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type AnwebConfigEntry = ConfigEntry[AnwebCoordinator]


class AnwebCoordinator(DataUpdateCoordinator[dict[str, WifiClient]]):
    config_entry: AnwebConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: AnwebConfigEntry, client: AnwebClient
    ) -> None:
        interval = timedelta(
            seconds=entry.options.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=max(interval, MIN_POLL_INTERVAL),
        )
        self.client = client
        self.consider_home = entry.options.get(CONF_CONSIDER_HOME, DEFAULT_CONSIDER_HOME)
        self.last_seen: dict[str, float] = {}
        self.known: dict[str, WifiClient] = {}

    async def _async_update_data(self) -> dict[str, WifiClient]:
        try:
            clients = await self.client.get_wifi_clients()
        except AnwebAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except AnwebError as err:
            raise UpdateFailed(str(err)) from err
        now = time.monotonic()
        for mac, client in clients.items():
            self.last_seen[mac] = now
            self.known[mac] = client
        return clients

    def is_home(self, mac: str) -> bool:
        if self.data and mac in self.data:
            return True
        seen = self.last_seen.get(mac)
        return seen is not None and time.monotonic() - seen < self.consider_home
