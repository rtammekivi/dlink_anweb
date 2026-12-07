from __future__ import annotations

from typing import Any

import aiooui

from homeassistant.components.device_tracker import ScannerEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AnwebConfigEntry, AnwebCoordinator
from .naming import device_name


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnwebConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    tracked: set[str] = set()
    devices = dr.async_get(hass)
    if not aiooui.is_loaded():
        await aiooui.async_load()

    @callback
    def name_for(mac: str) -> str | None:
        device = devices.async_get_device(connections={(CONNECTION_NETWORK_MAC, mac)})
        if (
            device
            and device.name != mac
            and device.config_entries - {entry.entry_id}
        ):
            return None
        client = coordinator.known.get(mac)
        return device_name(mac, client.hostname if client else None, aiooui.get_vendor(mac))

    @callback
    def add_new(macs: set[str]) -> None:
        new = macs - tracked
        if not new:
            return
        tracked.update(new)
        async_add_entities(AnwebTracker(coordinator, mac, name_for(mac)) for mac in new)

    registry = er.async_get(hass)
    add_new(
        {
            e.unique_id
            for e in er.async_entries_for_config_entry(registry, entry.entry_id)
            if e.domain == "device_tracker"
        }
        | set(coordinator.data or {})
    )
    entry.async_on_unload(
        coordinator.async_add_listener(lambda: add_new(set(coordinator.data or {})))
    )


class AnwebTracker(CoordinatorEntity[AnwebCoordinator], ScannerEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_entity_registry_enabled_default = True

    def __init__(
        self, coordinator: AnwebCoordinator, mac: str, name: str | None
    ) -> None:
        super().__init__(coordinator)
        self._mac = mac
        client = coordinator.known.get(mac)
        self._attr_mac_address = mac
        self._attr_hostname = client.hostname if client else None
        self._attr_ip_address = client.ip_address if client else None
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_NETWORK_MAC, mac)},
            via_device=(DOMAIN, coordinator.config_entry.entry_id),
        )
        if name:
            self._attr_device_info["name"] = name

    @callback
    def _handle_coordinator_update(self) -> None:
        if client := (self.coordinator.data or {}).get(self._mac):
            self._attr_hostname = client.hostname or self._attr_hostname
            self._attr_ip_address = client.ip_address or self._attr_ip_address
        super()._handle_coordinator_update()

    @property
    def is_connected(self) -> bool:
        return self.coordinator.is_home(self._mac)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        client = (self.coordinator.data or {}).get(self._mac)
        if client is None:
            return None
        return {
            "band": client.band,
            "signal_strength": client.signal_strength,
            "standard": client.standard,
        }
