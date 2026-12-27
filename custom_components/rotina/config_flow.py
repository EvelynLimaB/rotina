from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import DOMAIN, NOTIFY_DESLIGADO
from .logic import normalizar_areas

SEM = ""


def _rotulo_area(area: str) -> str:
    return area.replace("_", " ").capitalize()


def _seletor_areas(opcoes: list[str]) -> SelectSelector:
    """Lista de temas em chips: digite para adicionar, clique no x para remover."""
    return SelectSelector(
        SelectSelectorConfig(
            options=[SelectOptionDict(value=a, label=_rotulo_area(a)) for a in opcoes],
            multiple=True,
            custom_value=True,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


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
    """Aparelhos notify disponiveis. Vazio = detectar automaticamente pelo apelido."""
    servicos = hass.services.async_services().get("notify", {})
    opcoes = {
        SEM: "Automatico (app do Home Assistant do apelido)",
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
    """Um perfil por config entry. O apelido tecnico (slug) sai do nome sozinho."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        erros: dict[str, str] = {}

        if user_input is not None:
            nome = str(user_input.get("nome") or "").strip()
            slug = (normalizar_areas(nome) or ["pessoa"])[0]

            if not nome:
                erros["nome"] = "informe um nome"

            if not erros:
                await self.async_set_unique_id(slug)
                self._abort_if_unique_id_configured()

                areas = normalizar_areas(user_input.get("areas") or "livre") or ["livre"]
                return self.async_create_entry(
                    title=nome,
                    data={
                        "slug": slug,
                        "nome": nome,
                        "areas": areas,
                        "user_id": user_input.get("user_id") or None,
                        "notify": user_input.get("notify") or None,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("nome"): str,
                    vol.Optional("areas"): _seletor_areas(["livre"]),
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
    """Edita os temas sem recriar a entry. Remover um tema apaga os contadores dele."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry = self.config_entry
        atuais = list(entry.options.get("areas", entry.data["areas"]))

        if user_input is not None:
            areas = normalizar_areas(user_input.get("areas")) or atuais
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
                    vol.Required("areas", default=atuais): _seletor_areas(atuais),
                    vol.Optional("user_id", default=dono): vol.In(
                        await _usuarios(self.hass)
                    ),
                    vol.Optional("notify", default=aparelho): vol.In(
                        opcoes_notify
                    ),
                }
            ),
        )
