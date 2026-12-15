from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import AREA_NUMBERS, DOMAIN, NUMBERS
from .push import empurrar_sensores


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    dados = hass.data[DOMAIN]["entries"][entry.entry_id]
    entidades: list[RotinaNumber] = []

    for key, spec in NUMBERS.items():
        entidades.append(RotinaNumber(entry, key, spec))

    for area in dados["areas"]:
        for sufixo, spec in AREA_NUMBERS.items():
            entidades.append(
                RotinaNumber(entry, f"estudo_area_{area}_{sufixo}", spec)
            )

    async_add_entities(entidades)
    for e in entidades:
        dados["entities"][e.chave] = e


class RotinaNumber(NumberEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_mode = NumberMode.BOX

    def __init__(self, entry: ConfigEntry, key: str, spec: dict) -> None:
        self.chave = key
        self._entry_id = entry.entry_id
        slug = entry.data["slug"]
        self._attr_unique_id = f"{slug}_{key}"
        # entity_id ancorado no slug: o nome do dispositivo pode ter espaco,
        # acento ou apostrofo, e o id derivado dele quebraria dashboard e pacote.
        self.entity_id = f"number.{slug}_{key}"
        self._attr_name = key.replace("_", " ")
        self._attr_native_min_value = spec["min"]
        self._attr_native_max_value = spec["max"]
        self._attr_native_step = spec.get("step", 1)
        self._attr_native_unit_of_measurement = spec.get("unit")
        self._attr_native_value = spec.get("initial", 0)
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

    @property
    def _dados(self) -> dict:
        return self.hass.data[DOMAIN]["entries"][self._entry_id]

    async def async_set_native_value(self, value: float) -> None:
        self._attr_native_value = value
        self.async_write_ha_state()
        empurrar_sensores(self.hass, self._dados)
