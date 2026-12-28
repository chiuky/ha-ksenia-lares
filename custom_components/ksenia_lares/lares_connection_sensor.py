"""Connectivity sensor for a Lares panel."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import LaresDataUpdateCoordinator


class LaresConnectionSensor(CoordinatorEntity, BinarySensorEntity):
    """Expose the coordinator connection state."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_translation_key = "connection"

    def __init__(
        self, coordinator: LaresDataUpdateCoordinator, device_info: dict
    ) -> None:
        """Initialize the connectivity sensor."""
        super().__init__(coordinator)
        self._attr_device_info = device_info
        device_id = next(iter(device_info["identifiers"]))[1]
        self._attr_unique_id = f"lares_connection_{device_id}"

    @property
    def is_on(self) -> bool:
        """Return whether the last coordinator update succeeded."""
        return self.coordinator.last_update_success
