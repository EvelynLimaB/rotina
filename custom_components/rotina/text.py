from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, TEXTS
from .push import empurrar_sensores


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    dados = hass.data[DOMAIN]["entries"][entry.entry_id]
    entidades = [RotinaText(entry, key) for key in TEXTS]
    async_add_entities(entidades)
    for e in entidades:
        dados["entities"][e.chave] = e


class RotinaText(TextEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_native_min = 0
    _attr_native_max = 255

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        self.chave = key
        self._entry_id = entry.entry_id
        slug = entry.data["slug"]
        self._attr_unique_id = f"{slug}_{key}"
        self.entity_id = f"text.{slug}_{key}"
        self._attr_name = key.replace("_", " ")
        self._attr_native_value = ""
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, slug)},
            name=entry.data["nome"],
            manufacturer="Rotina",
            model="perfil",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        ultimo = await self.async_get_last_state()
        if ultimo is not None and ultimo.state not in ("unknown", "unavailable", "none"):
            self._attr_native_value = ultimo.state

    @property
    def _dados(self) -> dict:
        return self.hass.data[DOMAIN]["entries"][self._entry_id]

    async def async_set_value(self, value: str) -> None:
        self._attr_native_value = value
        self.async_write_ha_state()
        empurrar_sensores(self.hass, self._dados)
