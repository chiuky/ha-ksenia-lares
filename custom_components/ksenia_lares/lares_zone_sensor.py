"""Implement a Lares door/window/motion sensor."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_ZONES, ZONE_STATUS_ALARM, ZONE_STATUS_NOT_USED
from .coordinator import LaresDataUpdateCoordinator


class LaresZoneSensor(CoordinatorEntity, BinarySensorEntity):
    """Implement a Lares door/window/motion sensor."""

    def __init__(
        self,
        coordinator: LaresDataUpdateCoordinator,
        idx: int,
        description: str,
        device_info: dict,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)

        self._coordinator = coordinator
        self._description = description
        self._idx = idx

        self._attr_device_info = device_info
        self._attr_device_class = "motion"
        self._attr_has_entity_name = True

        # Hide sensor if it is indicated as not used
        is_used = (
            self._coordinator.data[DATA_ZONES][self._idx]["status"]
            != ZONE_STATUS_NOT_USED
        )

        self._attr_entity_registry_enabled_default = is_used
        self._attr_entity_registry_visible_default = is_used

    @property
    def unique_id(self) -> str:
        """Return Unique ID string."""
        device_id = next(iter(self._attr_device_info["identifiers"]))[1]
        return f"lares_zone_{device_id}_{self._idx}"

    @property
    def name(self) -> str:
        """Return the name of this camera."""
        return self._description

    @property
    def is_on(self) -> bool:
        """Return the state of the sensor."""
        return (
            self._coordinator.data[DATA_ZONES][self._idx]["status"] == ZONE_STATUS_ALARM
        )

    @property
    def available(self) -> bool:
        """Return True if entity is available."""

        status = self._coordinator.data[DATA_ZONES][self._idx]["status"]

        return status != ZONE_STATUS_NOT_USED
