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
