"""The Ksenia Lares data update coordinator."""

from asyncio import Lock, timeout
from datetime import timedelta
import logging
import time

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .base import LaresBase
from .const import (
    DATA_FAULTS,
    DATA_LOGS,
    DATA_OUTPUTS,
    DATA_PARTITIONS,
    DATA_SIMS,
    DATA_TEMPERATURES,
    DATA_ZONES,
    DEFAULT_TIMEOUT,
)

_LOGGER = logging.getLogger(__name__)


class LaresDataUpdateCoordinator(DataUpdateCoordinator):
    """Coordinate for data updates from Ksenia Lares."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: LaresBase,
        scan_interval: int,
        scan_interval_zones: int,
        scan_interval_partitions: int,
        scan_interval_temperatures: int,
        scan_interval_outputs: int,
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            name="Ksenia Lares",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self._scan_interval_zones = scan_interval_zones
        self._scan_interval_partitions = scan_interval_partitions
        self._scan_interval_temperatures = scan_interval_temperatures
        self._scan_interval_outputs = scan_interval_outputs

        # Track last update times
        self._last_zones_update: float | None = None
        self._last_partitions_update: float | None = None
        self._last_temperatures_update: float | None = None
        self._last_outputs_update: float | None = None
        self._log_refresh_lock = Lock()

    def _should_update(self, last_update: float | None, interval: int) -> bool:
        """Check if data should be updated based on interval."""
        if last_update is None:
            return True
        return time.monotonic() - last_update >= interval

    async def async_refresh_logs(self) -> list[dict] | None:
        """Fetch the event log only when explicitly requested."""
        async with self._log_refresh_lock:
            logs = await self.client.logs()
            if logs is None:
                return None

            data = dict(self.data or {})
            data[DATA_LOGS] = logs
            self.async_set_updated_data(data)
            seen_ids = getattr(self, "_seen_log_ids", set())
            new_logs = [log for log in reversed(logs) if log.get("id") not in seen_ids]
            seen_ids.update(log.get("id") for log in logs)
            self._seen_log_ids = seen_ids
            return new_logs

    async def _async_update_data(self) -> dict:
        """Fetch data from Ksenia Lares client."""
        try:
            # Several endpoint requests can run sequentially on first refresh.
            async with timeout(DEFAULT_TIMEOUT * 4):
                _LOGGER.debug("Fetching data from Lares device")

                # Update zones if interval passed
                zones = self.data.get(DATA_ZONES) if self.data else None
                if self._should_update(
                    self._last_zones_update, self._scan_interval_zones
                ):
                    updated = await self.client.zones()
                    if updated is not None:
                        zones = updated
                        self._last_zones_update = time.monotonic()
                        _LOGGER.debug("Updated zones data")

                # Update partitions if interval passed
                partitions = self.data.get(DATA_PARTITIONS) if self.data else None
                if self._should_update(
                    self._last_partitions_update, self._scan_interval_partitions
                ):
                    updated = await self.client.partitions()
                    if updated is not None:
                        partitions = updated
                        self._last_partitions_update = time.monotonic()
                        _LOGGER.debug("Updated partitions data")

                # Update temperatures if interval passed
                temperatures = self.data.get(DATA_TEMPERATURES) if self.data else None
                sims = self.data.get(DATA_SIMS) if self.data else None
                if self._should_update(
                    self._last_temperatures_update, self._scan_interval_temperatures
                ):
                    updated = await self.client.status()
                    if updated is not None:
                        temperatures = updated["temperatures"]
                        sims = updated["sims"]
                        self._last_temperatures_update = time.monotonic()
                        _LOGGER.debug("Updated temperatures data")

                # Update outputs if interval passed
                outputs = self.data.get(DATA_OUTPUTS) if self.data else None
                if self._should_update(
                    self._last_outputs_update, self._scan_interval_outputs
                ):
                    updated = await self.client.outputs()
                    if updated is not None:
                        outputs = updated
                        self._last_outputs_update = time.monotonic()
                        _LOGGER.debug("Updated outputs data")

                faults = await self.client.faults()

                # Validate that we got some data
                if zones is None and partitions is None:
                    _LOGGER.warning("No data received from Lares device")
                    raise UpdateFailed("Failed to fetch data from device")

                _LOGGER.debug(
                    "Successfully fetched data: %d zones, %d partitions, %d outputs",
                    len(zones) if zones else 0,
                    len(partitions) if partitions else 0,
                    len(outputs) if outputs else 0,
                )

                return {
                    DATA_ZONES: zones,
                    DATA_PARTITIONS: partitions,
                    DATA_TEMPERATURES: temperatures,
                    DATA_SIMS: sims,
                    DATA_FAULTS: faults,
                    DATA_OUTPUTS: outputs,
                }
        except TimeoutError as err:
            _LOGGER.error("Timeout fetching data from Lares device")
            raise UpdateFailed(f"Timeout communicating with device: {err}") from err
        except (OSError, ConnectionError) as err:
            _LOGGER.error("Network error fetching data: %s", err)
            raise UpdateFailed(f"Network error: {err}") from err
        except (KeyError, AttributeError, TypeError) as err:
            _LOGGER.error("Invalid data structure from Lares device: %s", err)
            raise UpdateFailed(f"Invalid data received: {err}") from err
        except Exception as err:  # pylint: disable=broad-except
            _LOGGER.error(
                "Unexpected error fetching data from Lares device: %s",
                err,
                exc_info=True,
            )
            raise UpdateFailed(f"Error communicating with device: {err}") from err
