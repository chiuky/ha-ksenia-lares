"""Implement diagnostic fault status sensors for Ksenia Lares."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_FAULTS
from .coordinator import LaresDataUpdateCoordinator


class LaresFaultSensor(CoordinatorEntity, SensorEntity):
    """Expose one human-readable fault status from the panel."""

    def __init__(
        self,
        coordinator: LaresDataUpdateCoordinator,
        key: str,
        name: str,
        device_info: dict,
    ) -> None:
        """Initialize the fault sensor."""
        super().__init__(coordinator)
        self._coordinator = coordinator
        self._key = key
        self._attr_name = name
        self._attr_device_info = device_info
        self._attr_icon = "mdi:alert-circle-outline"
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_has_entity_name = True

    @property
    def unique_id(self) -> str:
        """Return the unique ID of this fault sensor."""
        device_id = next(iter(self._attr_device_info["identifiers"]))[1]
        return f"lares_fault_{device_id}_{self._key}"

    @property
    def native_value(self) -> str | None:
        """Return the current fault status."""
        return self._fault.get("status")

    @property
    def extra_state_attributes(self) -> dict:
        """Return raw values useful for diagnostics."""
        return {key: value for key, value in self._fault.items() if key != "status"}

    @property
    def _fault(self) -> dict:
        """Return this fault group's current data."""
        return (self._coordinator.data or {}).get(DATA_FAULTS, {}).get(self._key, {})
