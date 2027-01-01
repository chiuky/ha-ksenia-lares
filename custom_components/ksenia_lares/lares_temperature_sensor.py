"""Implement a Lares temperature sensor."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DATA_TEMPERATURES
from .coordinator import LaresDataUpdateCoordinator


class LaresTemperatureSensor(CoordinatorEntity, SensorEntity):
    """Implement a Lares temperature sensor."""

    def __init__(
        self,
        coordinator: LaresDataUpdateCoordinator,
        idx: int,
        description: str,
        state: float | None,
        device_info: dict,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)

        self._coordinator = coordinator
        self._description = description
        self._idx = idx

        self._attr_icon = "mdi:temperature-celsius"
        self._attr_device_info = device_info
        self._attr_device_class = SensorDeviceClass.TEMPERATURE
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

        self._attr_native_value = state

        self._attr_unique_id = f"lares_temperature_sensor_{idx}"
        self._attr_has_entity_name = True

        # Hide sensor if it has no description
        is_inactive = not self._description

        self._attr_entity_registry_enabled_default = not is_inactive
        self._attr_entity_registry_visible_default = not is_inactive

    @property
    def unique_id(self) -> str:
        """Return Unique ID string."""
        device_id = next(iter(self._attr_device_info["identifiers"]))[1]
        return f"lares_temperature_{device_id}_{self._idx}"

    @property
    def name(self) -> str:
        """Return the original name of this entity, based on the API xpath."""
        return self._description

    @property
    def native_value(self) -> float | None:
        """Return the value of the temperatures."""
        return self._coordinator.data[DATA_TEMPERATURES][self._idx]["temperatureValue"]
