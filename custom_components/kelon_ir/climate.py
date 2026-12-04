"""Control a Hisense air conditioner through a Home Assistant IR emitter."""

from asyncio import Lock, sleep
from dataclasses import dataclass, replace
from math import isfinite
from typing import Any

from homeassistant.components.climate.const import ClimateEntityFeature, HVACMode
from homeassistant.components.climate.entity import RestoreClimate
from homeassistant.components.infrared import (
    InfraredCommand,
    InfraredEmitterConsumerEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_TEMPERATURE,
    ATTR_UNIT_OF_MEASUREMENT,
    PERCENTAGE,
    UnitOfTemperature,
)
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import CONF_EMITTER, CONF_HUMIDITY_SENSOR, CONF_TEMPERATURE_SENSOR
from .protocol import (
    CARRIER_HZ,
    FAN_BITS,
    MAX_TEMPERATURE,
    MIN_TEMPERATURE,
    MODE_BITS,
    POWER_COOL_FRAME,
    encode_frame,
    encode_state_after_power_cool,
    power_cool_timings,
    raw_timings,
)

POWER_FRAME_DELAY = 0.35
DEFAULT_MODE = HVACMode.COOL
ATTR_LAST_ACTIVE_MODE = "last_active_mode"
ATTR_MANUAL_FAN_MODE = "manual_fan_mode"


@dataclass(frozen=True)
class Settings:
    """Track the last settings requested by Home Assistant."""

    mode: HVACMode = DEFAULT_MODE
    temperature: int = 24
    fan: str = "auto"
    powered: bool = False


class Kelon168Command(InfraredCommand):
    """Transmit one KELON168 frame at 38 kHz."""

    def __init__(self, frame: bytes) -> None:
        super().__init__(modulation=CARRIER_HZ)
        self._frame = frame

    @classmethod
    def from_settings(cls, settings: Settings, command: str) -> "Kelon168Command":
        """Build the frame for a normal remote button press."""
        return cls(encode_frame(
            settings.mode,
            settings.temperature,
            settings.fan,
            powered=settings.powered,
            command=command,
        ))

    def get_raw_timings(self) -> list[int]:
        """Get signed microsecond timings."""
        if self._frame == POWER_COOL_FRAME:
            return power_cool_timings()
        return raw_timings(self._frame)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the configured air conditioner."""
    async_add_entities([HisenseClimate(entry)])


class HisenseClimate(InfraredEmitterConsumerEntity, RestoreClimate):
    """Expose the air conditioner's assumed state and climate controls."""

    _attr_assumed_state = True
    _attr_icon = "mdi:air-conditioner"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, *(HVACMode(mode) for mode in MODE_BITS)]
    _attr_fan_modes = list(FAN_BITS)
    _attr_min_temp = MIN_TEMPERATURE
    _attr_max_temp = MAX_TEMPERATURE
    _attr_target_temperature_step = 1
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, entry: ConfigEntry) -> None:
        self._attr_unique_id = entry.entry_id
        self._attr_name = entry.title
        self._infrared_emitter_entity_id = entry.data[CONF_EMITTER]
        self._temperature_sensor = entry.data.get(CONF_TEMPERATURE_SENSOR)
        self._humidity_sensor = entry.data.get(CONF_HUMIDITY_SENSOR)
        self._settings = Settings()
        self._lock = Lock()

    @property
    def hvac_mode(self) -> HVACMode:
        """Return the last requested operating mode."""
        return self._settings.mode if self._settings.powered else HVACMode.OFF

    @property
    def native_target_temperature(self) -> int:
        """Return the configured set point."""
        return self._settings.temperature

    @property
    def fan_mode(self) -> str:
        """Return the selected fan speed."""
        return self._settings.fan

    def _sensor_state(self, entity_id: str | None) -> State | None:
        return self.hass.states.get(entity_id) if entity_id else None

    @staticmethod
    def _sensor_value(state: State) -> float | None:
        try:
            value = float(state.state)
        except ValueError:
            return None
        return value if isfinite(value) else None

    @property
    def native_current_temperature(self) -> float | None:
        """Read room temperature from the linked sensor, in Celsius."""
        if (state := self._sensor_state(self._temperature_sensor)) is None:
            return None
        unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        value = self._sensor_value(state)
        if value is None or unit not in TemperatureConverter.VALID_UNITS:
            return None
        return TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)

    @property
    def current_humidity(self) -> float | None:
        """Read room relative humidity from the linked sensor."""
        state = self._sensor_state(self._humidity_sensor)
        if state is None or state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) != PERCENTAGE:
            return None
        value = self._sensor_value(state)
        return value if value is not None and 0 <= value <= 100 else None

    @callback
    def _sensor_changed(self, _event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Keep the last active mode available across restarts."""
        return {
            ATTR_LAST_ACTIVE_MODE: self._settings.mode.value,
            ATTR_MANUAL_FAN_MODE: self._settings.fan,
        }

    async def async_added_to_hass(self) -> None:
        """Restore the assumed state without transmitting."""
        await super().async_added_to_hass()
        sensors = [
            entity_id
            for entity_id in (self._temperature_sensor, self._humidity_sensor)
            if entity_id
        ]
        if sensors:
            self.async_on_remove(
                async_track_state_change_event(self.hass, sensors, self._sensor_changed)
            )
        if (state := await self.async_get_last_state()) is None:
            return
        mode = state.state if state.state in MODE_BITS else state.attributes.get(
            ATTR_LAST_ACTIVE_MODE
        )
        climate = await self.async_get_last_climate_data()
        temperature = climate.native_target_temperature if climate else None
        fan = state.attributes.get(ATTR_MANUAL_FAN_MODE)
        self._settings = Settings(
            mode=HVACMode(mode) if mode in MODE_BITS else DEFAULT_MODE,
            temperature=self._normalize_temperature(
                temperature or self._settings.temperature
            ),
            fan=fan if fan in FAN_BITS else "auto",
            powered=state.state in MODE_BITS,
        )

    @staticmethod
    def _normalize_temperature(temperature: float) -> int:
        return min(MAX_TEMPERATURE, max(MIN_TEMPERATURE, round(temperature)))

    async def _apply(self, settings: Settings, command: str) -> None:
        if command == "power":
            await self._send_power_sequence(settings)
        elif settings.powered:
            await self._send_command(Kelon168Command.from_settings(settings, command))
        self._settings = settings
        self.async_write_ha_state()

    async def _send_power_sequence(self, settings: Settings) -> None:
        await self._send_command(Kelon168Command(POWER_COOL_FRAME))
        await sleep(POWER_FRAME_DELAY)
        if settings.powered:
            frame = encode_state_after_power_cool(
                settings.mode, settings.temperature, settings.fan
            )
            await self._send_command(Kelon168Command(frame))
            return

        fan_settings = replace(settings, mode=HVACMode.FAN_ONLY, powered=True)
        await self._send_command(Kelon168Command.from_settings(fan_settings, "mode"))
        await sleep(POWER_FRAME_DELAY)
        await self._send_command(
            Kelon168Command.from_settings(replace(fan_settings, powered=False), "power")
        )

    async def _set_mode(self, mode: HVACMode, temperature: int) -> None:
        powered = mode != HVACMode.OFF
        if not powered:
            mode = self._settings.mode
        settings = replace(
            self._settings, mode=mode, powered=powered, temperature=temperature
        )
        if powered and settings == self._settings:
            return
        command = "power" if not powered or not self._settings.powered else "mode"
        await self._apply(settings, command)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set the operating mode or switch power."""
        async with self._lock:
            await self._set_mode(hvac_mode, self._settings.temperature)

    async def async_turn_on(self) -> None:
        """Switch on in the last active mode."""
        async with self._lock:
            await self._apply(replace(self._settings, powered=True), "power")

    async def async_turn_off(self) -> None:
        """Switch off."""
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Update the set point, optionally together with the mode."""
        async with self._lock:
            temperature = self._normalize_temperature(
                kwargs.get(ATTR_TEMPERATURE, self._settings.temperature)
            )
            hvac_mode = kwargs.get("hvac_mode")
            if hvac_mode is not None and hvac_mode != self.hvac_mode:
                await self._set_mode(HVACMode(hvac_mode), temperature)
                return
            await self._apply(
                replace(self._settings, temperature=temperature), "temperature"
            )

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Update the manual fan speed."""
        async with self._lock:
            await self._apply(replace(self._settings, fan=fan_mode), "fan")
