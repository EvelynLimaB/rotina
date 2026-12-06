from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    dados = hass.data[DOMAIN]["entries"][entry.entry_id]
    entidade = RotinaSelect(entry, dados["areas"])
    async_add_entities([entidade])
    dados["entities"]["estudo_area_select"] = entidade


class RotinaSelect(SelectEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_name = "estudo area"
    _attr_icon = "mdi:book-open-variant"

    def __init__(self, entry: ConfigEntry, areas: list[str]) -> None:
        slug = entry.data["slug"]
        self._attr_unique_id = f"{slug}_estudo_area"
        self.entity_id = f"select.{slug}_estudo_area"
        self._attr_options = list(areas)
        self._attr_current_option = areas[0] if areas else None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, slug)},
            name=entry.data["nome"],
            manufacturer="Rotina",
            model="perfil",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        ultimo = await self.async_get_last_state()
        if ultimo is not None and ultimo.state in self._attr_options:
            self._attr_current_option = ultimo.state

    async def async_select_option(self, option: str) -> None:
        self._attr_current_option = option
        self.async_write_ha_state()
