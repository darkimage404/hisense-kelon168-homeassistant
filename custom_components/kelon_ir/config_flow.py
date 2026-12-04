"""Configure a Hisense air conditioner, its emitter, and its room sensors."""

from typing import Any

import voluptuous as vol

from homeassistant.components.infrared import async_get_emitters
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME, Platform
from homeassistant.helpers import entity_registry as er, selector

from .const import CONF_EMITTER, CONF_HUMIDITY_SENSOR, CONF_TEMPERATURE_SENSOR, DOMAIN


def _sensor_selector(device_class: SensorDeviceClass, excluded: list[str]) -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(
            filter=selector.EntityWithDeviceFilterSelectorConfig(
                domain=Platform.SENSOR, device_class=device_class
            ),
            exclude_entities=excluded,
        )
    )


class HisenseConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create or reconfigure an entry from the UI."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the initial setup form."""
        return self._show_setup("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow existing installations to change their emitter and sensors."""
        return self._show_setup("reconfigure", user_input)

    def _show_setup(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry() if step_id == "reconfigure" else None
        emitters = async_get_emitters(self.hass)
        if not emitters:
            return self.async_abort(reason="no_emitters")

        registry = er.async_get(self.hass)
        excluded_sensors = [
            entity.entity_id
            for configured in self.hass.config_entries.async_entries(DOMAIN)
            for entity in er.async_entries_for_config_entry(registry, configured.entry_id)
            if entity.domain == Platform.SENSOR
        ]
        errors = {}
        if user_input is not None:
            if user_input[CONF_EMITTER] not in emitters:
                errors[CONF_EMITTER] = "invalid_emitter"
            for key in (CONF_TEMPERATURE_SENSOR, CONF_HUMIDITY_SENSOR):
                if user_input.get(key) in excluded_sensors:
                    errors[key] = "invalid_room_sensor"
            if not errors:
                if entry is None:
                    return self.async_create_entry(
                        title=user_input[CONF_NAME], data=user_input
                    )
                data = dict(entry.data)
                for key in (CONF_TEMPERATURE_SENSOR, CONF_HUMIDITY_SENSOR):
                    data.pop(key, None)
                data.update(user_input)
                return self.async_update_reload_and_abort(
                    entry, title=user_input[CONF_NAME], data=data
                )

        schema = vol.Schema({
            vol.Required(CONF_NAME, default="Hisense"): str,
            vol.Required(CONF_EMITTER): selector.EntitySelector(
                selector.EntitySelectorConfig(include_entities=emitters)
            ),
            vol.Optional(CONF_TEMPERATURE_SENSOR): _sensor_selector(
                SensorDeviceClass.TEMPERATURE, excluded_sensors
            ),
            vol.Optional(CONF_HUMIDITY_SENSOR): _sensor_selector(
                SensorDeviceClass.HUMIDITY, excluded_sensors
            ),
        })
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or (entry.data if entry else {})
            ),
            errors=errors,
        )
