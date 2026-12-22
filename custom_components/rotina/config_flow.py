from __future__ import annotations

import re

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from .const import DOMAIN, NOTIFY_DESLIGADO

SEM = ""
# o slug vira prefixo de todo entity_id; fora deste alfabeto, o Home Assistant
# slugifica o id por conta propria e o dashboard gerado aponta para o nada.
SLUG_VALIDO = re.compile(r"^[a-z0-9_]+$")


async def _usuarios(hass: HomeAssistant) -> dict[str, str]:
    """Usuarios do HA como escolha -> id. Sem usuarios de sistema."""
    opcoes = {SEM: "Automatico (detectar pelo nome)"}
    for usuario in await hass.auth.async_get_users():
        if getattr(usuario, "system_generated", False):
            continue
        if not getattr(usuario, "is_active", True):
            continue
        opcoes[usuario.id] = usuario.name or usuario.id
    return opcoes


def _notificacoes(hass: HomeAssistant) -> dict[str, str]:
    """Aparelhos notify disponiveis. Vazio = detectar automaticamente pelo slug."""
    servicos = hass.services.async_services().get("notify", {})
    opcoes = {
        SEM: "Automatico (mobile_app do slug)",
        NOTIFY_DESLIGADO: "Desligado (sem lembretes)",
    }
    for nome in sorted(servicos):
        if nome == "persistent_notification":
            continue
        if nome.startswith("mobile_app_"):
            opcoes[nome] = f"App Home Assistant: {nome[len('mobile_app_'):]}"
        else:
            opcoes[nome] = nome
    return opcoes


class RotinaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Um perfil por config entry."""

    VERSION = 1

    async def async_step_user(self, user_input=None) -> FlowResult:
        erros: dict[str, str] = {}

        if user_input is not None:
            slug = user_input["slug"].strip().lower().replace(" ", "_")
            nome = user_input["nome"].strip()

            if not nome:
                erros["nome"] = "informe um nome"
            if not SLUG_VALIDO.match(slug):
                erros["slug"] = "use apenas letras minusculas, numeros e _"

            if not erros:
                await self.async_set_unique_id(slug)
                self._abort_if_unique_id_configured()

                areas = [
                    a.strip()
                    for a in user_input.get("areas", "livre").split(",")
                    if a.strip()
                ]
                return self.async_create_entry(
                    title=nome,
                    data={
                        "slug": slug,
                        "nome": nome,
                        "areas": areas or ["livre"],
                        "user_id": user_input.get("user_id") or None,
                        "notify": user_input.get("notify") or None,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("slug"): str,
                    vol.Required("nome"): str,
                    vol.Optional("areas", default="livre"): str,
                    vol.Optional("user_id", default=SEM): vol.In(
                        await _usuarios(self.hass)
                    ),
                    vol.Optional("notify", default=SEM): vol.In(
                        _notificacoes(self.hass)
                    ),
                }
            ),
            errors=erros or None,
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
                title="",
                data={
                    **entry.options,
                    "areas": areas,
                    "user_id": user_input.get("user_id") or None,
                    "notify": user_input.get("notify") or None,
                },
            )

        dono = entry.options.get("user_id", entry.data.get("user_id", SEM)) or SEM
        opcoes_notify = _notificacoes(self.hass)
        aparelho = entry.options.get("notify", entry.data.get("notify", SEM)) or SEM
        if aparelho not in opcoes_notify:
            aparelho = SEM
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("areas", default=",".join(atuais)): str,
                    vol.Optional("user_id", default=dono): vol.In(
                        await _usuarios(self.hass)
                    ),
                    vol.Optional("notify", default=aparelho): vol.In(
                        opcoes_notify
                    ),
                }
            ),
        )
