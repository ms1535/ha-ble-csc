"""BLE coordinator for Cycling Speed & Cadence (CSC) sensors."""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection

from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import (
    BluetoothChange,
    BluetoothScanningMode,
    BluetoothServiceInfoBleak,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    BATTERY_LEVEL_UUID,
    CSC_MEASUREMENT_UUID,
    DOMAIN,
    STALE_CADENCE_SECONDS,
)
from .parser import CrankSample, calculate_cadence_rpm, parse_csc_crank

_LOGGER = logging.getLogger(__name__)


class CSCCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Manage BLE connection and cadence telemetry for a CSC sensor."""

    def __init__(self, hass: HomeAssistant, address: str, name: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{address}",
        )
        self.address = address.upper()
        self.device_name = name
        self._client: BleakClient | None = None
        self._connect_lock = asyncio.Lock()
        self._last_sample: CrankSample | None = None
        self._last_nonzero_ts: float = 0.0
        self._stale_task: asyncio.Task | None = None
        self._unsub_bt: callback | None = None
        self._stopped = False
        self.data: dict[str, Any] = {
            "cadence": 0.0,
            "crank_revolutions": 0,
            "battery": None,
            "connected": False,
        }

    async def async_start(self) -> None:
        """Start listening for BLE advertisements from this sensor."""
        self._unsub_bt = bluetooth.async_register_callback(
            self.hass,
            self._handle_bluetooth_event,
            {"address": self.address},
            BluetoothScanningMode.ACTIVE,
        )
        # If the sensor is already advertising, connect right away
        if bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        ):
            self.hass.async_create_task(self._async_connect())

    async def async_stop(self) -> None:
        """Disconnect and stop listening."""
        self._stopped = True
        if self._unsub_bt:
            self._unsub_bt()
            self._unsub_bt = None
        if self._stale_task:
            self._stale_task.cancel()
            self._stale_task = None
        if self._client and self._client.is_connected:
            try:
                await self._client.disconnect()
            except BleakError:
                pass
        self._client = None

    @callback
    def _handle_bluetooth_event(
        self,
        service_info: BluetoothServiceInfoBleak,
        change: BluetoothChange,
    ) -> None:
        """Reconnect whenever the sensor wakes up and advertises."""
        if self._stopped:
            return
        if self._client is None or not self._client.is_connected:
            self.hass.async_create_task(self._async_connect())

    async def _async_connect(self) -> None:
        """Establish a GATT connection and subscribe to CSC notifications."""
        if self._stopped or self._connect_lock.locked():
            return
        async with self._connect_lock:
            if self._client and self._client.is_connected:
                return
            ble_device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if not ble_device:
                return
            try:
                _LOGGER.debug("Connecting to CSC sensor %s", self.address)
                client = await establish_connection(
                    BleakClient,
                    ble_device,
                    self.device_name,
                    disconnected_callback=self._on_disconnect,
                    max_attempts=3,
                )
                self._client = client
                self._last_sample = None

                # Read battery level if exposed
                battery = self.data.get("battery")
                try:
                    raw_batt = await client.read_gatt_char(BATTERY_LEVEL_UUID)
                    if raw_batt:
                        battery = int(raw_batt[0])
                except Exception:
                    pass

                await client.start_notify(CSC_MEASUREMENT_UUID, self._on_csc_notify)
                self._update_state(connected=True, battery=battery)
                _LOGGER.info("Connected to CSC sensor %s (%s)", self.device_name, self.address)
            except Exception as err:
                _LOGGER.debug("CSC connection to %s failed: %s", self.address, err)
                self._client = None

    @callback
    def _on_disconnect(self, _client: BleakClient) -> None:
        """Reset cadence to 0 when the sensor sleeps/disconnects."""
        _LOGGER.debug("CSC sensor %s disconnected", self.address)
        self._client = None
        self._last_sample = None
        self._update_state(cadence=0.0, connected=False)

    @callback
    def _on_csc_notify(self, _sender: Any, data: bytearray) -> None:
        """Handle incoming 0x2A5B CSC measurement notifications."""
        sample = parse_csc_crank(data)
        if sample is None:
            return

        now = time.monotonic()
        if self._last_sample is None:
            self._last_sample = sample
            self._update_state(crank_revolutions=sample.cumulative_revs)
            return

        rpm = calculate_cadence_rpm(self._last_sample, sample)
        self._last_sample = sample

        if rpm is None:
            return

        if rpm > 0.0:
            self._last_nonzero_ts = now
            self._schedule_stale_check()
            self._update_state(
                cadence=rpm,
                crank_revolutions=sample.cumulative_revs,
                connected=True,
            )
        elif now - self._last_nonzero_ts >= STALE_CADENCE_SECONDS:
            self._update_state(
                cadence=0.0,
                crank_revolutions=sample.cumulative_revs,
                connected=True,
            )

    def _schedule_stale_check(self) -> None:
        """Zero out cadence if no new crank revolution arrives within timeout."""
        if self._stale_task and not self._stale_task.done():
            self._stale_task.cancel()

        async def _watchdog() -> None:
            await asyncio.sleep(STALE_CADENCE_SECONDS)
            if time.monotonic() - self._last_nonzero_ts >= STALE_CADENCE_SECONDS:
                self._update_state(cadence=0.0)

        self._stale_task = self.hass.async_create_task(_watchdog())

    @callback
    def _update_state(self, **kwargs: Any) -> None:
        new_data = dict(self.data)
        new_data.update(kwargs)
        self.async_set_updated_data(new_data)
