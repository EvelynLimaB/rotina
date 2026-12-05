from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult

from .const import DOMAIN


class RotinaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Um perfil por config entry."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> FlowResult:
        if user_input is not None:
            slug = user_input["slug"].strip().lower().replace(" ", "_")
            await self.async_set_unique_id(slug)
            self._abort_if_unique_id_configured()

            areas = [a.strip() for a in user_input.get("areas", "livre").split(",") if a.strip()]
            return self.async_create_entry(
                title=user_input["nome"],
                data={
                    "slug": slug,
                    "nome": user_input["nome"],
                    "areas": areas or ["livre"],
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("slug"): str,
                    vol.Required("nome"): str,
                    vol.Optional("areas", default="livre"): str,
                }
            ),
        )

    @staticmethod
    def async_get_options_flow(config_entry):
        return RotinaOptionsFlow()


class RotinaOptionsFlow(config_entries.OptionsFlow):
    """Edita as areas sem recriar a entry. Remover area apaga os contadores dela."""

    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        atuais = entry.options.get("areas", entry.data["areas"])

        if user_input is not None:
            areas = [a.strip() for a in user_input.get("areas", "").split(",") if a.strip()]
            if not areas:
                areas = list(atuais)
            return self.async_create_entry(
                title="", data={**entry.options, "areas": areas}
            )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("areas", default=",".join(atuais)): str,
                }
            ),
        )
