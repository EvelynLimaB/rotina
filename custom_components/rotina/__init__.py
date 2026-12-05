from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, PLATFORMS
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config) -> bool:
    hass.data.setdefault(DOMAIN, {"by_slug": {}, "entries": {}})
    await async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    base = hass.data.setdefault(DOMAIN, {"by_slug": {}, "entries": {}})
    base["by_slug"][entry.data["slug"]] = entry.entry_id
    base["entries"][entry.entry_id] = {
        "entry": entry,
        "entities": {},
        "areas": list(entry.options.get("areas", entry.data["areas"])),
    }
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reconfigura))
    return True


async def _reconfigura(hass: HomeAssistant, entry: ConfigEntry) -> None:
    dados = hass.data.get(DOMAIN, {}).get("entries", {}).get(entry.entry_id)
    if dados:
        antigas = set(dados["areas"])
        novas = set(entry.options.get("areas", entry.data["areas"]))
        removidas = antigas - novas
        if removidas:
            registro = er.async_get(hass)
            slug = entry.data["slug"]
            for area in removidas:
                for sufixo in ("semana", "anterior", "total", "minutos"):
                    eid = registro.async_get_entity_id(
                        "number", DOMAIN, f"{slug}_estudo_area_{area}_{sufixo}"
                    )
                    if eid:
                        registro.async_remove(eid)
                eid = registro.async_get_entity_id(
                    "datetime", DOMAIN, f"{slug}_estudo_area_{area}_ultima"
                )
                if eid:
                    registro.async_remove(eid)
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    desmontou = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if desmontou:
        base = hass.data.get(DOMAIN, {})
        base.get("by_slug", {}).pop(entry.data["slug"], None)
        base.get("entries", {}).pop(entry.entry_id, None)
    return desmontou
