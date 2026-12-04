"""Group read-only room readings under the Hisense device."""

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .const import CONF_HUMIDITY_SENSOR, CONF_TEMPERATURE_SENSOR
from .device import device_info
from .room import room_reading

SENSORS = (
    SensorEntityDescription(
        key=CONF_TEMPERATURE_SENSOR,
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key=CONF_HUMIDITY_SENSOR,
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the room readings that the user configured."""
    async_add_entities(
        HisenseRoomSensor(entry, description, source)
        for description in SENSORS
        if (source := entry.data.get(description.key))
    )


class HisenseRoomSensor(SensorEntity):
    """Expose an external room reading on the Hisense device page."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, entry: ConfigEntry, description: SensorEntityDescription, source: str
    ) -> None:
        self.entity_description = description
        self._attr_device_info = device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._source = source

    @property
    def native_value(self) -> float | None:
        """Return the reading from the original sensor."""
        return room_reading(self.hass, self._source, self.entity_description.key)

    @property
    def available(self) -> bool:
        """Follow the source reading independently of the IR emitter."""
        return self.native_value is not None

    async def async_added_to_hass(self) -> None:
        """Watch for source state changes."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(self.hass, [self._source], self._source_changed)
        )

    @callback
    def _source_changed(self, _event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()
