"""Implement a Ksenia Lares SIM status sensor."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_SIMS
from .coordinator import LaresDataUpdateCoordinator


class LaresSimSensor(CoordinatorEntity, SensorEntity):
    """Expose the credit and status details of one SIM card."""

    def __init__(
        self,
        coordinator: LaresDataUpdateCoordinator,
        idx: int,
        device_info: dict,
    ) -> None:
        """Initialize the SIM sensor."""
        super().__init__(coordinator)
        self._coordinator = coordinator
        self._idx = idx
        self._attr_device_info = device_info
        self._attr_icon = "mdi:sim"
        self._attr_has_entity_name = True

    @property
    def unique_id(self) -> str:
        """Return the unique ID of this SIM sensor."""
        device_id = next(iter(self._attr_device_info["identifiers"]))[1]
        return f"lares_sim_{device_id}_{self._idx + 1}"

    @property
    def name(self) -> str:
        """Return the SIM name."""
        return f"SIM {self._idx + 1}"

    @property
    def native_value(self) -> int | None:
        """Return the SIM credit."""
        return self._sim.get("credit")

    @property
    def extra_state_attributes(self) -> dict:
        """Return the other values reported for the SIM status."""
        return {
            "operator": self._sim.get("operator"),
            "signal_strength": self._sim.get("signal_strength"),
            "expiry": self._sim.get("expiry"),
        }

    @property
    def _sim(self) -> dict:
        """Return this SIM's current data."""
        sims = self._coordinator.data.get(DATA_SIMS, [])
        for sim in sims:
            if sim.get("id") == self._idx + 1:
                return sim
        return {}
