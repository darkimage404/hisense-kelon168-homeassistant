"""Read and normalize the selected room sensors."""

from math import isfinite

from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import CONF_TEMPERATURE_SENSOR


def room_reading(hass: HomeAssistant, entity_id: str | None, key: str) -> float | None:
    """Return a reading in Celsius or percent relative humidity."""
    if not entity_id or (state := hass.states.get(entity_id)) is None:
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    if not isfinite(value):
        return None

    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    if key == CONF_TEMPERATURE_SENSOR:
        if unit not in TemperatureConverter.VALID_UNITS:
            return None
        return TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
    return value if unit == PERCENTAGE and 0 <= value <= 100 else None
