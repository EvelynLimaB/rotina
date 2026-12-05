from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import AREA_NUMBERS, DOMAIN, NUMBERS


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    entidades: list[RotinaNumber] = []

    for key, (nome, minimo, maximo, passo, unidade) in NUMBERS.items():
        entidades.append(RotinaNumber(entry, key, nome, minimo, maximo, passo, unidade))

    for area in entry.data["areas"]:
        for sufixo, (nome, minimo, maximo, unidade) in AREA_NUMBERS.items():
            entidades.append(
                RotinaNumber(
                    entry,
                    f"estudo_area_{area}_{sufixo}",
                    f"{area} {nome}",
                    minimo,
                    maximo,
                    1,
                    unidade,
                )
            )

    async_add_entities(entidades)


class RotinaNumber(NumberEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: ConfigEntry, key: str, nome: str, minimo, maximo, passo, unidade) -> None:
        slug = entry.data["slug"]
        self._attr_unique_id = f"{slug}_{key}"
        self._attr_name = key.replace("_", " ")
        self._attr_native_min_value = minimo
        self._attr_native_max_value = maximo
        self._attr_native_step = passo
        self._attr_native_unit_of_measurement = unidade
        self._attr_native_value = 0
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, slug)},
            name=entry.data["nome"],
            manufacturer="Rotina",
            model="perfil",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        ultimo = await self.async_get_last_state()
        if ultimo is not None:
            try:
                self._attr_native_value = float(ultimo.state)
            except (TypeError, ValueError):
                pass

    async def async_set_native_value(self, value: float) -> None:
        self._attr_native_value = value
        self.async_write_ha_state()
