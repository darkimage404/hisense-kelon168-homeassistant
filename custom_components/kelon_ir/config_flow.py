"""Configure a Hisense air conditioner and choose its infrared emitter."""

from typing import Any

import voluptuous as vol

from homeassistant.components.infrared import async_get_emitters
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_NAME
from homeassistant.helpers import selector

from .const import CONF_EMITTER, DOMAIN


class HisenseConfigFlow(ConfigFlow, domain=DOMAIN):
    """Create an entry from the UI."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the setup form."""
        emitters = async_get_emitters(self.hass)
        if not emitters:
            return self.async_abort(reason="no_emitters")

        errors = {}
        if user_input is not None:
            if user_input[CONF_EMITTER] in emitters:
                return self.async_create_entry(
                    title=user_input[CONF_NAME], data=user_input
                )
            errors[CONF_EMITTER] = "invalid_emitter"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_NAME, default="Hisense"): str,
                vol.Required(CONF_EMITTER): selector.EntitySelector(
                    selector.EntitySelectorConfig(include_entities=emitters)
                ),
            }),
            errors=errors,
        )
